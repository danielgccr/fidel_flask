from collections import Counter, defaultdict
from contextlib import closing
import math
from pathlib import Path
import re
import sqlite3

import numpy as np
import pandas as pd

from .concepts import (
    CONCEPTS,
    KEY_FIGURES,
    Concept,
    compile_concept_pattern,
    fold_es_accents,
)
from .plot_theme import (
    ACCENT_CYAN,
    ACCENT_GOLD,
    BRAND_BLUE,
    BRAND_HEATMAP_CMAP,
    FIG_BG,
    SERIES_COLORS,
    SPINE_COLOR,
    TEXT_MUTED,
    TEXT_PRIMARY,
    create_dark_figure,
    style_axes,
    style_legend,
)
from .stopwords import strip_stage_directions, tokenize

BASE_DIR = Path(__file__).resolve().parent.parent
DB_ES_PATH = BASE_DIR / "discursos_fidel.sqlite"
DB_EN_PATH = BASE_DIR / "discursos_fidel_en.sqlite"
ANALYSIS_DIR = BASE_DIR / "analysis"
DATA_DIR = ANALYSIS_DIR / "data"
FIGURES_DIR = ANALYSIS_DIR / "figures"

DECADE_LABELS_ES = ["1959-1969", "1970-1979", "1980-1989", "1990-1999", "2000-2008"]
DECADE_LABELS_EN = ["1959-1969", "1970-1979", "1980-1989", "1990-1996"]


def assign_decade(year: int, lang: str = "es") -> str:
    if year <= 1969:
        return "1959-1969"
    if year <= 1979:
        return "1970-1979"
    if year <= 1989:
        return "1980-1989"
    if year <= 1999:
        return "1990-1996" if lang == "en" else "1990-1999"
    return "2000-2008"


def load_es_corpus() -> pd.DataFrame:
    with closing(sqlite3.connect(DB_ES_PATH)) as conn:
        df = pd.read_sql_query(
            "SELECT filename, date, titulo, texto FROM discursos_fidel ORDER BY date",
            conn,
        )
    df["date"] = pd.to_datetime(df["date"])
    df["year"] = df["date"].dt.year
    df["decade"] = df["year"].apply(lambda y: assign_decade(y, "es"))
    df["doc_type"] = "speech"
    return df


def load_en_corpus(direct_only: bool = True) -> pd.DataFrame:
    where = "WHERE doc_type IN ('speech', 'interview')" if direct_only else ""
    with closing(sqlite3.connect(DB_EN_PATH)) as conn:
        df = pd.read_sql_query(
            f"SELECT filename, date, titulo, doc_type, texto FROM discursos_fidel_en {where} ORDER BY date",
            conn,
        )
    df["date"] = pd.to_datetime(df["date"])
    df["year"] = df["date"].dt.year
    df["decade"] = df["year"].apply(lambda y: assign_decade(y, "en"))
    return df


def _split_concept_patterns(
    concepts: tuple[Concept, ...], lang: str
) -> tuple[dict[str, re.Pattern[str]], dict[str, list[re.Pattern[str]]]]:
    """Separa patrones de una palabra (rápidos sobre vocabulario) de frases multipalabra."""
    word_pats: dict[str, re.Pattern[str]] = {}
    phrase_pats: dict[str, list[re.Pattern[str]]] = {}

    for c in concepts:
        pats = c.patterns_es if lang == "es" else c.patterns_en
        if not pats:
            continue
        singles = []
        phrases = []
        for p in pats:
            pl = p.lower()
            if any(ch in pl for ch in (r"\s", ".", "-", " ")):
                # Compilar sin lookbehind/boundary inicial para activar escaneo literal en C
                phrases.append(re.compile(pl))
            else:
                singles.append(pl)
        if singles:
            word_pats[c.key] = re.compile(r"^(?:" + "|".join(singles) + r")$")
        if phrases:
            phrase_pats[c.key] = phrases
    return word_pats, phrase_pats


def _count_phrase_bounded(text: str, patterns: list[re.Pattern[str]]) -> int:
    """Cuenta apariciones de frases con límites de palabra verificados en Python."""
    total = 0
    n = len(text)
    for pat in patterns:
        for m in pat.finditer(text):
            s, e = m.span()
            if (s == 0 or not text[s - 1].isalnum()) and (
                e == n or not text[e].isalnum()
            ):
                total += 1
    return total


def analyze_corpus_concepts(
    df: pd.DataFrame,
    concepts: tuple[Concept, ...],
    *,
    lang: str,
    compute_distinctive: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """Calcula métricas estilométricas, menciones por año/década y términos distintivos."""
    word_pats, phrase_pats = _split_concept_patterns(concepts, lang)
    concept_keys = [
        c.key
        for c in concepts
        if (c.patterns_es if lang == "es" else c.patterns_en)
    ]

    # Caché por palabra única: evita re-evaluar regex sobre millones de tokens repetidos
    word_match_cache: dict[str, list[str]] = {}

    def matched_concepts_for_word(word: str) -> list[str]:
        res = word_match_cache.get(word)
        if res is None:
            res = [k for k, pat in word_pats.items() if pat.match(word)]
            word_match_cache[word] = res
        return res

    doc_rows = []
    dec_uni: dict[str, Counter[str]] = defaultdict(Counter)
    dec_bi: dict[str, Counter[str]] = defaultdict(Counter)
    dec_tokens_stream: dict[str, list[str]] = defaultdict(list)
    tot_uni: Counter[str] = Counter()
    tot_bi: Counter[str] = Counter()

    for row in df.itertuples(index=False):
        clean_text = strip_stage_directions(row.texto, lang=lang)
        all_tokens = tokenize(
            clean_text,
            lang=lang,
            remove_stopwords=False,
            strip_annotations=False,
        )
        n_words = max(1, len(all_tokens))

        if compute_distinctive:
            content_tokens = tokenize(
                clean_text,
                lang=lang,
                remove_stopwords=True,
                include_corpus=True,
                strip_annotations=False,
            )
            dec_uni[row.decade].update(content_tokens)
            tot_uni.update(content_tokens)
            bigrams = [
                f"{content_tokens[i]} {content_tokens[i + 1]}"
                for i in range(len(content_tokens) - 1)
            ]
            dec_bi[row.decade].update(bigrams)
            tot_bi.update(bigrams)
            dec_tokens_stream[row.decade].extend(content_tokens)
            n_content = len(content_tokens)
        else:
            n_content = 0

        folded_counts = Counter(
            fold_es_accents(t) if lang == "es" else t for t in all_tokens
        )
        rec = {
            "filename": row.filename,
            "year": row.year,
            "decade": row.decade,
            "doc_type": row.doc_type,
            "n_words": n_words,
            "n_content_words": n_content,
        }
        for key in concept_keys:
            rec[key] = 0

        for w, cnt in folded_counts.items():
            for key in matched_concepts_for_word(w):
                rec[key] += cnt

        if phrase_pats:
            folded_text = (
                fold_es_accents(clean_text).lower()
                if lang == "es"
                else clean_text.lower()
            )
            for key, pats in phrase_pats.items():
                rec[key] += _count_phrase_bounded(folded_text, pats)

        doc_rows.append(rec)

    doc_df = pd.DataFrame(doc_rows)

    # Agregado por década (frecuencia normalizada por 10.000 palabras + % de documentos)
    dec_order = DECADE_LABELS_ES if lang == "es" else DECADE_LABELS_EN
    dec_records = []
    for dec in dec_order:
        sub = doc_df[doc_df["decade"] == dec]
        if sub.empty:
            continue
        total_w = int(sub["n_words"].sum())
        n_docs = len(sub)
        # Riqueza léxica estandarizada sobre muestra fija de 50.000 tokens de contenido
        stream = dec_tokens_stream[dec]
        sample_size = min(50_000, len(stream))
        sttr_50k = len(set(stream[:sample_size])) if sample_size else 0
        row_out = {
            "decade": dec,
            "n_docs": n_docs,
            "total_words": total_w,
            "avg_words_per_doc": round(total_w / n_docs, 1),
            "median_words_per_doc": round(float(sub["n_words"].median()), 1),
            "vocab_per_50k_content": sttr_50k,
        }
        for key in concept_keys:
            cnt = int(sub[key].sum())
            row_out[f"{key}_count"] = cnt
            row_out[f"{key}_per10k"] = round(10_000 * cnt / total_w, 3)
            row_out[f"{key}_doc_pct"] = round(100 * float((sub[key] > 0).mean()), 1)
        dec_records.append(row_out)

    dec_df = pd.DataFrame(dec_records)

    # Agregado por año (frecuencia normalizada por 10.000 palabras)
    yr_records = []
    for yr, sub in doc_df.groupby("year"):
        total_w = int(sub["n_words"].sum())
        row_out = {"year": int(yr), "n_docs": len(sub), "total_words": total_w}
        for key in concept_keys:
            cnt = int(sub[key].sum())
            row_out[f"{key}_count"] = cnt
            row_out[f"{key}_per10k"] = round(10_000 * cnt / total_w, 3)
        yr_records.append(row_out)
    yr_df = pd.DataFrame(yr_records).sort_values("year").reset_index(drop=True)

    # Términos distintivos por década (log-odds con prior suavizado)
    def top_log_odds(
        dec_counts: dict[str, Counter[str]],
        tot_counts: Counter[str],
        top_k: int,
        min_tot: int,
    ) -> list[dict]:
        tot_n = sum(tot_counts.values())
        vocab = [w for w, c in tot_counts.items() if c >= min_tot]
        rows_out = []
        for dec in dec_order:
            d_c = dec_counts.get(dec)
            if not d_c:
                continue
            d_n = sum(d_c.values())
            rest_n = tot_n - d_n
            scored = []
            for w in vocab:
                c1 = d_c[w]
                if c1 < 20:
                    continue
                c2 = tot_counts[w] - c1
                a = 10.0
                p1 = (c1 + a) / (d_n + 2 * a)
                p2 = (c2 + a) / (rest_n + 2 * a)
                delta = math.log(p1 / (1 - p1)) - math.log(p2 / (1 - p2))
                z = delta / math.sqrt(1.0 / (c1 + a) + 1.0 / (c2 + a))
                scored.append((z, w, c1, round(10_000 * c1 / max(1, d_n), 2)))
            scored.sort(reverse=True)
            for rank, (z, w, c1, per10k) in enumerate(scored[:top_k], 1):
                rows_out.append(
                    {
                        "decade": dec,
                        "rank": rank,
                        "term": w,
                        "count": c1,
                        "per10k_content": per10k,
                        "log_odds_z": round(z, 2),
                    }
                )
        return rows_out

    distinctive = {}
    if compute_distinctive:
        distinctive = {
            "unigrams": pd.DataFrame(top_log_odds(dec_uni, tot_uni, top_k=20, min_tot=80)),
            "bigrams": pd.DataFrame(top_log_odds(dec_bi, tot_bi, top_k=12, min_tot=40)),
        }

    return doc_df, dec_df, yr_df, distinctive


def compute_es_en_comparison(
    yr_es: pd.DataFrame,
    yr_en: pd.DataFrame,
    doc_en: pd.DataFrame,
    concepts: tuple[Concept, ...],
) -> pd.DataFrame:
    """Compara series anuales 1959-1996 (ES vs EN) y contraste speech vs interview en EN."""
    es_96 = yr_es[yr_es["year"] <= 1996].set_index("year")
    en_96 = yr_en[yr_en["year"] <= 1996].set_index("year")
    common_years = sorted(set(es_96.index) & set(en_96.index))

    sp_sub = doc_en[doc_en["doc_type"] == "speech"]
    iv_sub = doc_en[doc_en["doc_type"] == "interview"]
    sp_words = int(sp_sub["n_words"].sum())
    iv_words = int(iv_sub["n_words"].sum())

    rows = []
    for c in concepts:
        if c.es_only_late or not c.patterns_en:
            continue
        col = f"{c.key}_per10k"
        s_es = es_96.loc[common_years, col]
        s_en = en_96.loc[common_years, col]
        corr = float(s_es.corr(s_en)) if s_es.std() > 0 and s_en.std() > 0 else float("nan")

        # Media ponderada 1959-1996
        es_rate = 10_000 * es_96[f"{c.key}_count"].sum() / es_96["total_words"].sum()
        en_rate = 10_000 * en_96[f"{c.key}_count"].sum() / en_96["total_words"].sum()

        # En inglés: tasa en discursos vs entrevistas
        sp_rate = 10_000 * int(sp_sub[c.key].sum()) / max(1, sp_words)
        iv_rate = 10_000 * int(iv_sub[c.key].sum()) / max(1, iv_words)
        iv_ratio = iv_rate / sp_rate if sp_rate > 0 else float("nan")

        rows.append(
            {
                "key": c.key,
                "label": c.label,
                "group": c.group,
                "es_per10k_59_96": round(float(es_rate), 2),
                "en_per10k_59_96": round(float(en_rate), 2),
                "pearson_r_annual": round(corr, 3) if not math.isnan(corr) else None,
                "en_speech_per10k": round(float(sp_rate), 2),
                "en_interview_per10k": round(float(iv_rate), 2),
                "interview_vs_speech_ratio": round(float(iv_ratio), 2)
                if not math.isnan(iv_ratio)
                else None,
            }
        )
    return pd.DataFrame(rows)


def compute_blockade_vs_embargo(df_en: pd.DataFrame, df_es: pd.DataFrame) -> pd.DataFrame:
    """Analiza la traducción de 'bloqueo' (ES) frente a 'blockade' vs 'embargo' (EN), excluyendo 'sin embargo'."""
    pat_es_bloq = compile_concept_pattern((r"bloqueo\w*",), lang="es")
    pat_es_emb = re.compile(r"(?<!sin\s)\bembargo\w*\b", re.IGNORECASE)
    pat_en_bloq = compile_concept_pattern((r"blockade\w*",), lang="en")
    pat_en_emb = compile_concept_pattern((r"embargo\w*",), lang="en")

    rows = []
    for dec_es, dec_en in [
        ("1959-1969", "1959-1969"),
        ("1970-1979", "1970-1979"),
        ("1980-1989", "1980-1989"),
        ("1990-1999", "1990-1996"),
        ("2000-2008", None),
    ]:
        sub_es = df_es[df_es["decade"] == dec_es]
        es_bloq = sum(len(pat_es_bloq.findall(t)) for t in sub_es["texto"])
        es_emb = sum(len(pat_es_emb.findall(t)) for t in sub_es["texto"])
        row = {
            "decade": dec_es,
            "es_bloqueo": es_bloq,
            "es_embargo": es_emb,
            "es_pct_bloqueo": round(100 * es_bloq / max(1, es_bloq + es_emb), 1),
        }
        if dec_en:
            sub_en = df_en[df_en["decade"] == dec_en]
            en_bloq = sum(len(pat_en_bloq.findall(t)) for t in sub_en["texto"])
            en_emb = sum(len(pat_en_emb.findall(t)) for t in sub_en["texto"])
            row.update(
                {
                    "en_blockade": en_bloq,
                    "en_embargo": en_emb,
                    "en_pct_blockade": round(100 * en_bloq / max(1, en_bloq + en_emb), 1),
                }
            )
        else:
            row.update({"en_blockade": None, "en_embargo": None, "en_pct_blockade": None})
        rows.append(row)
    return pd.DataFrame(rows)


def compute_cooccurrence(doc_es: pd.DataFrame, concepts: tuple[Concept, ...]) -> pd.DataFrame:
    """Top pares de conceptos que más co-ocurren juntos a nivel de discurso (correlación de tasa)."""
    keys = [c.key for c in concepts]
    labels = {c.key: c.label for c in concepts}
    rates = pd.DataFrame(
        {k: 10_000 * doc_es[k] / doc_es["n_words"] for k in keys}
    )
    corr = rates.corr()
    pairs = []
    for i, k1 in enumerate(keys):
        for k2 in keys[i + 1 :]:
            r = corr.loc[k1, k2]
            if not math.isnan(r):
                pairs.append(
                    {
                        "concept_a": labels[k1],
                        "concept_b": labels[k2],
                        "corr_r": round(float(r), 3),
                    }
                )
    return pd.DataFrame(pairs).sort_values("corr_r", ascending=False).reset_index(drop=True)


def save_figures(
    df_es: pd.DataFrame,
    df_en_all: pd.DataFrame,
    dec_es: pd.DataFrame,
    yr_es: pd.DataFrame,
    yr_en: pd.DataFrame,
    yr_fig_es: pd.DataFrame,
    comp_df: pd.DataFrame,
) -> list[Path]:
    """Genera las 6 figuras analíticas en analysis/figures/ con estética oscura PicoCSS."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    # 1. Cobertura anual ES vs EN (volumen de texto en KB)
    fig = create_dark_figure(figsize=(13, 5.2), dpi=150)
    ax = fig.subplots()
    years = list(range(1959, 2009))

    es_kb = (
        df_es.groupby("year")["texto"]
        .apply(lambda s: s.str.len().sum() / 1000)
        .reindex(years, fill_value=0)
    )
    en_sp_kb = (
        df_en_all[df_en_all["doc_type"] == "speech"]
        .groupby("year")["texto"]
        .apply(lambda s: s.str.len().sum() / 1000)
        .reindex(years, fill_value=0)
    )
    en_iv_kb = (
        df_en_all[df_en_all["doc_type"] == "interview"]
        .groupby("year")["texto"]
        .apply(lambda s: s.str.len().sum() / 1000)
        .reindex(years, fill_value=0)
    )

    x = np.arange(len(years))
    w = 0.42
    ax.bar(x - w / 2, es_kb.values, width=w, label="Español (cuba.cu, 1959–2008)", color=ACCENT_CYAN)
    ax.bar(x + w / 2, en_sp_kb.values, width=w, label="Inglés FBIS: discursos (1959–1996)", color="#fb923c")
    ax.bar(
        x + w / 2,
        en_iv_kb.values,
        width=w,
        bottom=en_sp_kb.values,
        label="Inglés FBIS: entrevistas (1959–1996)",
        color=ACCENT_GOLD,
    )
    ax.axvline(
        years.index(1996) + 0.5,
        color="#f87171",
        linestyle="--",
        linewidth=1.3,
        label="Corte corpus inglés (1996)",
    )
    ax.set_xticks(x[::3])
    ax.set_xticklabels([str(y) for y in years[::3]], rotation=45)
    style_axes(
        ax,
        title="Cobertura comparada por año: español (cuba.cu) vs inglés (LANIC/FBIS)",
        ylabel="Volumen de texto (KB)",
        grid_axis="y",
    )
    style_legend(ax, loc="upper right")
    p1 = FIGURES_DIR / "01_corpus_coverage_es_vs_en.png"
    fig.savefig(p1, facecolor=FIG_BG)
    saved.append(p1)

    # 2. Mapa de calor de conceptos por década en español (intensidad relativa por fila)
    ordered_concepts = list(CONCEPTS)
    mat = np.array(
        [
            [dec_es.loc[dec_es["decade"] == d, f"{c.key}_per10k"].iloc[0] for d in DECADE_LABELS_ES]
            for c in ordered_concepts
        ],
        dtype=float,
    )
    row_max = np.maximum(mat.max(axis=1, keepdims=True), 1e-9)
    mat_norm = mat / row_max

    fig = create_dark_figure(figsize=(10.5, 13.2), dpi=150)
    ax = fig.subplots()
    im = ax.imshow(mat_norm, aspect="auto", cmap=BRAND_HEATMAP_CMAP, vmin=0, vmax=1)
    ax.set_facecolor(FIG_BG)
    ax.set_xticks(range(len(DECADE_LABELS_ES)))
    ax.set_xticklabels(DECADE_LABELS_ES, fontsize=10, fontweight="bold", color=TEXT_PRIMARY)
    ax.set_yticks(range(len(ordered_concepts)))
    ax.set_yticklabels([c.label for c in ordered_concepts], fontsize=8.5, color=TEXT_PRIMARY)
    ax.tick_params(colors=TEXT_MUTED, length=0)
    for sp in ax.spines.values():
        sp.set_color(SPINE_COLOR)
        sp.set_linewidth(0.8)

    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            val = mat[i, j]
            txt_color = "#111827" if mat_norm[i, j] > 0.72 else TEXT_PRIMARY
            weight = "bold" if mat_norm[i, j] > 0.99 else "normal"
            ax.text(j, i, f"{val:.1f}", ha="center", va="center", color=txt_color, fontsize=7.8, fontweight=weight)

    ax.set_title(
        "Conceptos por década en español (menciones / 10.000 palabras; color = pico relativo)",
        color=TEXT_PRIMARY,
        fontsize=11,
        fontweight="bold",
        pad=14,
    )
    cbar = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.02)
    cbar.set_label("Intensidad relativa respecto al pico del concepto", color=TEXT_MUTED, fontsize=9)
    cbar.ax.yaxis.set_tick_params(color=TEXT_MUTED, labelcolor=TEXT_MUTED)
    cbar.outline.set_edgecolor(SPINE_COLOR)
    p2 = FIGURES_DIR / "02_concepts_heatmap_es.png"
    fig.savefig(p2, facecolor=FIG_BG)
    saved.append(p2)

    # 3. Evolución ideológica y geopolítica (ES, media móvil 3 años)
    fig = create_dark_figure(figsize=(13, 7.4), dpi=150)
    axes = fig.subplots(2, 1, sharex=True)
    yr_idx = yr_es.set_index("year").reindex(years, fill_value=0)

    top_series = [
        ("revolucion", "Revolución", SERIES_COLORS[2]),
        ("socialismo_comunismo", "Socialismo / Comunismo", SERIES_COLORS[4]),
        ("imperialismo", "Imperialismo / Yanqui", SERIES_COLORS[1]),
        ("libertad", "Libertad", SERIES_COLORS[3]),
        ("democracia", "Democracia", SERIES_COLORS[0]),
    ]
    for k, lbl, col in top_series:
        s = yr_idx[f"{k}_per10k"].rolling(3, center=True, min_periods=1).mean()
        axes[0].plot(years, s, label=lbl, color=col, linewidth=2.1)
    style_axes(
        axes[0],
        title="Eje ideológico en español (1959–2008, menciones / 10k palabras, media móvil 3 años)",
        ylabel="Menciones / 10k",
    )
    style_legend(axes[0], ncol=3, loc="upper right")

    geo_series = [
        ("estados_unidos", "Estados Unidos", SERIES_COLORS[0]),
        ("urss_bloque_socialista", "URSS / Campo socialista", SERIES_COLORS[2]),
        ("bloqueo_embargo", "Bloqueo / Embargo", SERIES_COLORS[1]),
        ("globalizacion", "Globalización", SERIES_COLORS[3]),
        ("terrorismo_exilio", "Terrorismo / Exilio", SERIES_COLORS[4]),
    ]
    for k, lbl, col in geo_series:
        s = yr_idx[f"{k}_per10k"].rolling(3, center=True, min_periods=1).mean()
        axes[1].plot(years, s, label=lbl, color=col, linewidth=2.1)
    axes[1].axvline(1991, color=TEXT_MUTED, linestyle=":", linewidth=1.2)
    axes[1].text(1991.4, axes[1].get_ylim()[1] * 0.88, "Fin URSS (1991)", fontsize=8.5, color=TEXT_MUTED)
    style_axes(
        axes[1],
        title="Eje geopolítico y agenda global en español (1959–2008)",
        xlabel="Año",
        ylabel="Menciones / 10k",
    )
    style_legend(axes[1], ncol=3, loc="upper left")
    p3 = FIGURES_DIR / "03_ideology_geopolitics_trends_es.png"
    fig.savefig(p3, facecolor=FIG_BG)
    saved.append(p3)

    # 4. Economía y estado social (ES, media móvil 3 años)
    fig = create_dark_figure(figsize=(13, 7.4), dpi=150)
    axes = fig.subplots(2, 1, sharex=True)

    econ_series = [
        ("reforma_agraria_campo", "Reforma agraria / Campo", SERIES_COLORS[3]),
        ("azucar_zafra", "Azúcar / Zafra", SERIES_COLORS[5]),
        ("deuda_fmi", "Deuda externa / FMI", SERIES_COLORS[2]),
        ("periodo_especial_energia", "Período Especial / Energía", SERIES_COLORS[4]),
        ("turismo_divisas", "Turismo / Divisas", SERIES_COLORS[0]),
    ]
    for k, lbl, col in econ_series:
        s = yr_idx[f"{k}_per10k"].rolling(3, center=True, min_periods=1).mean()
        axes[0].plot(years, s, label=lbl, color=col, linewidth=2.1)
    style_axes(
        axes[0],
        title="Ciclos económicos en los discursos de Fidel (ES, 1959–2008, media móvil 3 años)",
        ylabel="Menciones / 10k",
    )
    style_legend(axes[0], ncol=3, loc="upper right")

    soc_series = [
        ("educacion", "Educación y escuelas", SERIES_COLORS[0]),
        ("salud", "Salud y medicina", SERIES_COLORS[2]),
        ("ciencia_tecnologia", "Ciencia y biotecnología", SERIES_COLORS[4]),
        ("medio_ambiente", "Medio ambiente y clima", SERIES_COLORS[3]),
        ("derechos_humanos", "Derechos humanos", SERIES_COLORS[1]),
    ]
    for k, lbl, col in soc_series:
        s = yr_idx[f"{k}_per10k"].rolling(3, center=True, min_periods=1).mean()
        axes[1].plot(years, s, label=lbl, color=col, linewidth=2.1)
    style_axes(
        axes[1],
        title="Estado social, ciencia y nueva agenda (ES, 1959–2008)",
        xlabel="Año",
        ylabel="Menciones / 10k",
    )
    style_legend(axes[1], ncol=3, loc="upper right")
    p4 = FIGURES_DIR / "04_economy_society_trends_es.png"
    fig.savefig(p4, facecolor=FIG_BG)
    saved.append(p4)

    # 5. Contraste directo ES vs EN (1959–1996) en 6 conceptos clave
    fig = create_dark_figure(figsize=(13.5, 8.0), dpi=150)
    axes = fig.subplots(2, 3, sharex=True)
    yrs_96 = list(range(1959, 1997))
    es96 = yr_es.set_index("year").reindex(yrs_96, fill_value=0)
    en96 = yr_en.set_index("year").reindex(yrs_96, fill_value=0)

    panels = [
        ("estados_unidos", "Estados Unidos"),
        ("urss_bloque_socialista", "URSS / Campo socialista"),
        ("bloqueo_embargo", "Bloqueo / Embargo"),
        ("deuda_fmi", "Deuda externa / FMI"),
        ("turismo_divisas", "Turismo y divisas"),
        ("derechos_humanos", "Derechos humanos"),
    ]
    r_map = dict(zip(comp_df["key"], comp_df["pearson_r_annual"]))
    for ax, (k, lbl) in zip(axes.flat, panels):
        s_es = es96[f"{k}_per10k"].rolling(3, center=True, min_periods=1).mean()
        s_en = en96[f"{k}_per10k"].rolling(3, center=True, min_periods=1).mean()
        ax.plot(yrs_96, s_es, label="Español (cuba.cu)", color=ACCENT_CYAN, linewidth=2.1)
        ax.plot(yrs_96, s_en, label="Inglés (LANIC/FBIS)", color=ACCENT_GOLD, linewidth=2.0, linestyle="--")
        r_val = r_map.get(k)
        r_str = f"r = {r_val:.2f}" if r_val is not None else ""
        style_axes(ax, title=f"{lbl} ({r_str})", grid_axis="y")
    style_legend(axes[0, 0], fontsize=8.2)
    axes[0, 0].set_ylabel("Menciones / 10k", color=TEXT_MUTED)
    axes[1, 0].set_ylabel("Menciones / 10k", color=TEXT_MUTED)
    fig.suptitle(
        "Contraste temporal ES vs EN (1959–1996, media móvil 3 años)",
        color=TEXT_PRIMARY,
        fontsize=12.5,
        fontweight="bold",
    )
    p5 = FIGURES_DIR / "05_es_vs_en_comparison_1959_1996.png"
    fig.savefig(p5, facecolor=FIG_BG)
    saved.append(p5)

    # 6. Presidentes de EE. UU. y figuras históricas (ES, 1959–2008)
    fig = create_dark_figure(figsize=(13, 7.4), dpi=150)
    axes = fig.subplots(2, 1, sharex=True)
    fig_idx = yr_fig_es.set_index("year").reindex(years, fill_value=0)

    pres = [
        ("kennedy", "Kennedy", SERIES_COLORS[0]),
        ("nixon", "Nixon", "#cbd5e1"),
        ("carter", "Carter", SERIES_COLORS[3]),
        ("reagan", "Reagan", SERIES_COLORS[2]),
        ("clinton", "Clinton", SERIES_COLORS[4]),
        ("bush", "Bush", SERIES_COLORS[1]),
    ]
    for k, lbl, col in pres:
        axes[0].plot(years, fig_idx[f"{k}_count"], label=lbl, color=col, linewidth=1.9)
    style_axes(
        axes[0],
        title="Menciones anuales de presidentes de EE. UU. (corpus español, 1959–2008)",
        ylabel="Menciones absolutas",
    )
    style_legend(axes[0], ncol=6, loc="upper center")

    hist = [
        ("marti", "José Martí", SERIES_COLORS[0]),
        ("che", "Che Guevara", SERIES_COLORS[2]),
        ("lenin", "Lenin", SERIES_COLORS[4]),
        ("allende", "Allende", SERIES_COLORS[3]),
        ("gorbachov", "Gorbachov", "#cbd5e1"),
        ("chavez", "Hugo Chávez", SERIES_COLORS[1]),
    ]
    for k, lbl, col in hist:
        axes[1].plot(years, fig_idx[f"{k}_count"], label=lbl, color=col, linewidth=1.9)
    hist_max = int(fig_idx[[f"{k}_count" for k, _, _ in hist]].to_numpy().max())
    axes[1].set_ylim(bottom=0, top=max(hist_max * 1.18, 1))
    style_axes(
        axes[1],
        title="Menciones anuales de figuras históricas y políticas (corpus español, 1959–2008)",
        xlabel="Año",
        ylabel="Menciones absolutas",
    )
    style_legend(axes[1], ncol=6, loc="upper right")
    p6 = FIGURES_DIR / "06_us_presidents_and_figures_es.png"
    fig.savefig(p6, facecolor=FIG_BG)
    saved.append(p6)

    return saved


def build_markdown_report(
    dec_es: pd.DataFrame,
    dec_en: pd.DataFrame,
    comp_df: pd.DataFrame,
    bloq_df: pd.DataFrame,
    cooc_df: pd.DataFrame,
    dist_es: dict[str, pd.DataFrame],
    dist_en: dict[str, pd.DataFrame],
    dec_fig_es: pd.DataFrame,
) -> str:
    """Genera un informe Markdown reproducible con tablas y hallazgos clave."""
    lines = [
        "# Análisis NLP de los discursos de Fidel Castro (1959–2008)",
        "",
        "Contraste longitudinal por décadas sobre los dos corpus limpios del proyecto:",
        "- **Español (`discursos_fidel.sqlite`, `cuba.cu`):** 1.135 discursos y *Reflexiones* (`1959-01-01` a `2008-02-22`).",
        "- **Inglés (`discursos_fidel_en.sqlite`, LANIC/FBIS):** 1.840 textos directos (`1.366 speech` + `474 interview`, `1959-01-03` a `1996-10-04`), excluyendo 448 cables/resúmenes en tercera persona (`report_3p`) para no distorsionar la voz directa.",
        "",
        "Todas las frecuencias de conceptos están **normalizadas por cada 10.000 palabras** para evitar sesgos derivados de la distinta cantidad o longitud de discursos por época.",
        "",
        "---",
        "",
        "## 1. Evolución estilométrica y cobertura por década",
        "",
        "![Cobertura anual ES vs EN](figures/01_corpus_coverage_es_vs_en.png)",
        "",
        "### Corpus en español (1959–2008)",
        "",
        "| Década | Discursos | Palabras totales | Media palabras/discurso | Mediana | Vocabulario único / 50k tokens |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in dec_es.itertuples(index=False):
        lines.append(
            f"| {r.decade} | {r.n_docs} | {r.total_words:,} | {r.avg_words_per_doc:,.1f} | {r.median_words_per_doc:,.1f} | {r.vocab_per_50k_content:,} |"
        )

    lines += [
        "",
        "### Corpus en inglés directo (`speech` + `interview`, 1959–1996)",
        "",
        "| Década | Documentos | Palabras totales | Media palabras/doc | Mediana | Vocabulario único / 50k tokens |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in dec_en.itertuples(index=False):
        lines.append(
            f"| {r.decade} | {r.n_docs} | {r.total_words:,} | {r.avg_words_per_doc:,.1f} | {r.median_words_per_doc:,.1f} | {r.vocab_per_50k_content:,} |"
        )

    lines += [
        "",
        "---",
        "",
        "## 2. Mapa de conceptos por década (español, 1959–2008)",
        "",
        "![Mapa de calor de conceptos](figures/02_concepts_heatmap_es.png)",
        "",
        "| Bloque | Concepto | 1959–69 | 1970–79 | 1980–89 | 1990–99 | 2000–08 | Década pico |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for c in CONCEPTS:
        vals = [float(dec_es.loc[dec_es["decade"] == d, f"{c.key}_per10k"].iloc[0]) for d in DECADE_LABELS_ES]
        peak_dec = DECADE_LABELS_ES[int(np.argmax(vals))]
        lines.append(
            f"| {c.group} | {c.label} | {vals[0]:.1f} | {vals[1]:.1f} | {vals[2]:.1f} | {vals[3]:.1f} | {vals[4]:.1f} | **{peak_dec}** |"
        )

    lines += [
        "",
        "![Evolución ideológica y geopolítica](figures/03_ideology_geopolitics_trends_es.png)",
        "",
        "![Ciclos económicos y estado social](figures/04_economy_society_trends_es.png)",
        "",
        "---",
        "",
        "## 3. Contraste Español (`cuba.cu`) vs Inglés (`LANIC/FBIS`), 1959–1996",
        "",
        "![Contraste ES vs EN](figures/05_es_vs_en_comparison_1959_1996.png)",
        "",
        "### Correlación temporal y efecto de género (`interview` vs `speech` en inglés)",
        "",
        "| Concepto | ES /10k (59–96) | EN /10k (59–96) | Correlación anual *r* | EN `speech` /10k | EN `interview` /10k | Ratio entrevista/discurso |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in comp_df.sort_values("interview_vs_speech_ratio", ascending=False).itertuples(index=False):
        r_str = f"{r.pearson_r_annual:.2f}" if pd.notna(r.pearson_r_annual) else "—"
        rat_str = f"{r.interview_vs_speech_ratio:.2f}x" if pd.notna(r.interview_vs_speech_ratio) else "—"
        lines.append(
            f"| {r.label} | {r.es_per10k_59_96:.1f} | {r.en_per10k_59_96:.1f} | {r_str} | {r.en_speech_per10k:.1f} | {r.en_interview_per10k:.1f} | {rat_str} |"
        )

    lines += [
        "",
        "### Sesgo de traducción: *bloqueo* (ES) vs *blockade* / *embargo* (EN)",
        "",
        "| Década | ES `bloqueo` | ES `embargo` | % `bloqueo` (ES) | EN `blockade` | EN `embargo` | % `blockade` (EN) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in bloq_df.itertuples(index=False):
        en_b = f"{int(r.en_blockade):,}" if pd.notna(r.en_blockade) else "—"
        en_e = f"{int(r.en_embargo):,}" if pd.notna(r.en_embargo) else "—"
        en_p = f"{r.en_pct_blockade:.1f} %" if pd.notna(r.en_pct_blockade) else "—"
        lines.append(
            f"| {r.decade} | {r.es_bloqueo:,} | {r.es_embargo:,} | {r.es_pct_bloqueo:.1f} % | {en_b} | {en_e} | {en_p} |"
        )

    lines += [
        "",
        "---",
        "",
        "## 4. Presidentes de EE. UU. y figuras históricas (español, 1959–2008)",
        "",
        "![Presidentes de EE. UU. y figuras](figures/06_us_presidents_and_figures_es.png)",
        "",
        "| Figura | 1959–69 | 1970–79 | 1980–89 | 1990–99 | 2000–08 | Total |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for f in KEY_FIGURES:
        cnts = [int(dec_fig_es.loc[dec_fig_es["decade"] == d, f"{f.key}_count"].iloc[0]) for d in DECADE_LABELS_ES]
        lines.append(
            f"| {f.label} | {cnts[0]} | {cnts[1]} | {cnts[2]} | {cnts[3]} | {cnts[4]} | **{sum(cnts)}** |"
        )

    lines += [
        "",
        "---",
        "",
        "## 5. Vocabulario distintivo por década (*log-odds*)",
        "",
        "### Español (`cuba.cu`)",
        "",
    ]
    for dec in DECADE_LABELS_ES:
        u = dist_es["unigrams"]
        b = dist_es["bigrams"]
        top_u = ", ".join(u[u["decade"] == dec].head(12)["term"].tolist())
        top_b = ", ".join(b[b["decade"] == dec].head(8)["term"].tolist())
        lines.append(f"- **{dec}**")
        lines.append(f"  - *Unigramas:* {top_u}")
        lines.append(f"  - *Bigramas:* {top_b}")

    lines += [
        "",
        "### Inglés (`LANIC/FBIS`, `speech` + `interview`)",
        "",
    ]
    for dec in DECADE_LABELS_EN:
        u = dist_en["unigrams"]
        b = dist_en["bigrams"]
        top_u = ", ".join(u[u["decade"] == dec].head(12)["term"].tolist())
        top_b = ", ".join(b[b["decade"] == dec].head(8)["term"].tolist())
        lines.append(f"- **{dec}**")
        lines.append(f"  - *Unigramas:* {top_u}")
        lines.append(f"  - *Bigramas:* {top_b}")

    lines += [
        "",
        "---",
        "",
        "## 6. Principales co-ocurrencias conceptuales (español, correlación a nivel de discurso)",
        "",
        "| Concepto A | Concepto B | Correlación *r* |",
        "|---|---|---:|",
    ]
    for r in cooc_df.head(15).itertuples(index=False):
        lines.append(f"| {r.concept_a} | {r.concept_b} | {r.corr_r:.3f} |")

    return "\n".join(lines) + "\n"


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    df_es = load_es_corpus()
    df_en_direct = load_en_corpus(direct_only=True)
    df_en_all = load_en_corpus(direct_only=False)

    doc_es, dec_es, yr_es, dist_es = analyze_corpus_concepts(
        df_es, CONCEPTS + KEY_FIGURES, lang="es", compute_distinctive=True
    )
    doc_en, dec_en, yr_en, dist_en = analyze_corpus_concepts(
        df_en_direct, CONCEPTS + KEY_FIGURES, lang="en", compute_distinctive=True
    )
    dec_fig_es, yr_fig_es = dec_es, yr_es

    comp_df = compute_es_en_comparison(yr_es, yr_en, doc_en, CONCEPTS)
    bloq_df = compute_blockade_vs_embargo(df_en_direct, df_es)
    cooc_df = compute_cooccurrence(doc_es, CONCEPTS)

    # Guardar tablas CSV
    dec_es.to_csv(DATA_DIR / "concepts_by_decade_es.csv", index=False)
    dec_en.to_csv(DATA_DIR / "concepts_by_decade_en.csv", index=False)
    yr_es.to_csv(DATA_DIR / "concepts_by_year_es.csv", index=False)
    yr_en.to_csv(DATA_DIR / "concepts_by_year_en.csv", index=False)
    comp_df.to_csv(DATA_DIR / "corpus_comparison_1959_1996.csv", index=False)
    bloq_df.to_csv(DATA_DIR / "bloqueo_vs_embargo.csv", index=False)
    cooc_df.to_csv(DATA_DIR / "cooccurrence_es.csv", index=False)
    dist_es["unigrams"].to_csv(DATA_DIR / "distinctive_unigrams_es.csv", index=False)
    dist_es["bigrams"].to_csv(DATA_DIR / "distinctive_bigrams_es.csv", index=False)
    dist_en["unigrams"].to_csv(DATA_DIR / "distinctive_unigrams_en.csv", index=False)
    dist_en["bigrams"].to_csv(DATA_DIR / "distinctive_bigrams_en.csv", index=False)

    # Generar figuras
    figs = save_figures(df_es, df_en_all, dec_es, yr_es, yr_en, yr_fig_es, comp_df)

    # Generar informe Markdown
    report = build_markdown_report(
        dec_es, dec_en, comp_df, bloq_df, cooc_df, dist_es, dist_en, dec_fig_es
    )
    report_path = ANALYSIS_DIR / "informe_nlp.md"
    report_path.write_text(report, encoding="utf-8")

    print(f"Informe generado: {report_path}")
    print(f"Figuras generadas: {len(figs)} en {FIGURES_DIR}")
    print(f"CSVs exportados: 11 en {DATA_DIR}")


if __name__ == "__main__":
    main()
