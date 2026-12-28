import base64
from contextlib import closing
from functools import lru_cache
from io import BytesIO
import math
import os
from pathlib import Path
import re
import sqlite3
import threading

from dotenv import load_dotenv
from flask import (
    Flask,
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from markupsafe import Markup, escape
from matplotlib.ticker import MaxNLocator
import pandas as pd
from werkzeug.middleware.proxy_fix import ProxyFix

from nlp.concepts import CONCEPTS, KEY_FIGURES, fold_es_accents
from nlp.plot_theme import (
    ACCENT_CYAN,
    ACCENT_GOLD,
    BRAND_BLUE,
    FIG_BG,
    TEXT_PRIMARY,
    create_dark_figure,
    style_axes,
)

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("FIDEL_DB_PATH", BASE_DIR / "discursos_fidel.sqlite"))
ANALYSIS_DIR = BASE_DIR / "analysis"
ANALYSIS_DATA_DIR = ANALYSIS_DIR / "data"
ANALYSIS_FIGURES_DIR = ANALYSIS_DIR / "figures"
PER_PAGE = 15
CORPUS_START_YEAR = 1959
CORPUS_END_YEAR = 2008

CONCEPT_SEARCH_TERMS: dict[str, str] = {
    "revolucion": "revolución",
    "socialismo_comunismo": "socialismo",
    "imperialismo": "imperialismo",
    "capitalismo_neolib": "capitalismo",
    "libertad": "libertad",
    "democracia": "democracia",
    "patria_soberania": "patria",
    "estados_unidos": "Estados Unidos",
    "bloqueo_embargo": "bloqueo",
    "urss_bloque_socialista": "URSS",
    "america_latina": "América Latina",
    "internacionalismo_tercer_mundo": "Tercer Mundo",
    "reforma_agraria_campo": "reforma agraria",
    "azucar_zafra": "azúcar",
    "trabajo_obreros": "trabajo",
    "deuda_fmi": "deuda externa",
    "periodo_especial_energia": "período especial",
    "turismo_divisas": "turismo",
    "educacion": "educación",
    "salud": "salud",
    "ciencia_tecnologia": "ciencia",
    "juventud": "juventud",
    "mujeres": "mujeres",
    "defensa_guerra": "guerra",
    "paz_desarme": "paz",
    "terrorismo_exilio": "terrorismo",
    "pueblo_masas": "pueblo",
    "companeros": "compañeros",
    "consignas": "Patria o Muerte",
    "globalizacion": "globalización",
    "medio_ambiente": "medio ambiente",
    "derechos_humanos": "derechos humanos",
    "religion_iglesia": "iglesia",
    "batalla_de_ideas": "Batalla de Ideas",
    "alba_chavez": "Chávez",
    "iraq_posada": "Posada Carriles",
    "kennedy": "Kennedy",
    "nixon": "Nixon",
    "carter": "Carter",
    "reagan": "Reagan",
    "clinton": "Clinton",
    "bush": "Bush",
    "marti": "Martí",
    "che": "Che",
    "lenin": "Lenin",
    "gorbachov": "Gorbachov",
    "allende": "Allende",
    "chavez": "Chávez",
}

SUGGESTION_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "Ideología y consignas",
        (
            "revolución",
            "socialismo",
            "imperialismo",
            "capitalismo",
            "libertad",
            "democracia",
            "Patria o Muerte",
            "Batalla de Ideas",
        ),
    ),
    (
        "Geopolítica",
        (
            "Estados Unidos",
            "bloqueo",
            "URSS",
            "América Latina",
            "Tercer Mundo",
            "terrorismo",
            "globalización",
            "derechos humanos",
        ),
    ),
    (
        "Economía y sociedad",
        (
            "reforma agraria",
            "azúcar",
            "deuda externa",
            "período especial",
            "turismo",
            "educación",
            "salud",
            "ciencia",
            "medio ambiente",
        ),
    ),
    (
        "Figuras clave",
        (
            "Martí",
            "Che",
            "Lenin",
            "Kennedy",
            "Nixon",
            "Reagan",
            "Clinton",
            "Bush",
            "Allende",
            "Gorbachov",
            "Chávez",
        ),
    ),
)


def get_all_suggestion_terms() -> list[str]:
    """Lista deduplicada de términos clave para el autocompletado del buscador."""
    seen: set[str] = set()
    terms: list[str] = []
    for _, group_terms in SUGGESTION_GROUPS:
        for t in group_terms:
            key = t.lower()
            if key not in seen:
                seen.add(key)
                terms.append(t)
    for t in CONCEPT_SEARCH_TERMS.values():
        key = t.lower()
        if key not in seen:
            seen.add(key)
            terms.append(t)
    return terms

ACCENT_MAP = {
    "a": "[aáàäâ]",
    "á": "[aáàäâ]",
    "à": "[aáàäâ]",
    "ä": "[aáàäâ]",
    "â": "[aáàäâ]",
    "e": "[eéèëê]",
    "é": "[eéèëê]",
    "è": "[eéèëê]",
    "ë": "[eéèëê]",
    "ê": "[eéèëê]",
    "i": "[iíìïî]",
    "í": "[iíìïî]",
    "ì": "[iíìïî]",
    "ï": "[iíìïî]",
    "î": "[iíìïî]",
    "o": "[oóòöô]",
    "ó": "[oóòöô]",
    "ò": "[oóòöô]",
    "ö": "[oóòöô]",
    "ô": "[oóòöô]",
    "u": "[uúùüû]",
    "ú": "[uúùüû]",
    "ù": "[uúùüû]",
    "ü": "[uúùüû]",
    "û": "[uúùüû]",
}

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-fidel-secret-key")
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)


def build_term_pattern(term: str) -> re.Pattern[str]:
    """Construye una regex insensible a mayúsculas, tildes y espacios duros."""
    words = term.split()
    parts = [
        "".join(ACCENT_MAP.get(ch.lower(), re.escape(ch)) for ch in word)
        for word in words
    ]
    body = r"\s+".join(parts)
    prefix = r"(?<!\w)" if re.match(r"\w", words[0][0]) else ""
    suffix = r"(?!\w)" if re.match(r"\w", words[-1][-1]) else ""
    return re.compile(f"{prefix}{body}{suffix}", re.IGNORECASE)


_INDEX_LOCK = threading.Lock()
_SEARCH_INDEX: list[tuple[int, str, str, int, str, str]] | None = None


def _get_search_index() -> list[tuple[int, str, str, int, str, str]]:
    """Carga una sola vez en RAM un índice plegado compacto (~45 MB, 1 byte/carácter)."""
    global _SEARCH_INDEX
    if _SEARCH_INDEX is not None:
        return _SEARCH_INDEX

    with _INDEX_LOCK:
        if _SEARCH_INDEX is not None:
            return _SEARCH_INDEX

        with closing(sqlite3.connect(DB_PATH)) as db:
            rows = db.execute(
                "SELECT rowid, titulo, date, uris, texto FROM discursos_fidel"
            ).fetchall()

        index: list[tuple[int, str, str, int, str, str]] = []
        for rowid, titulo, dt, uri, txt in rows:
            date_str = str(dt)[:10]
            year = int(date_str[:4])
            # Plegar tildes (conservando ñ), pasar a minúsculas y 1-a-1 a latin-1 (1 byte/char)
            folded = (
                fold_es_accents((txt or "").lower())
                .encode("latin-1", errors="replace")
                .decode("latin-1")
                .replace("\n", " ")
            )
            index.append((rowid, titulo, date_str, year, uri, folded))

        _SEARCH_INDEX = index
        return _SEARCH_INDEX


def build_extract_at(texto: str, start: int, length: int, radius: int = 120) -> Markup:
    """Extrae un fragmento seguro con la coincidencia en [start:start+length] resaltada."""
    if start < 0 or length <= 0:
        snippet = re.sub(r"\s+", " ", texto[: radius * 2]).strip()
        return Markup(escape(snippet))

    end = min(len(texto), start + length)
    left_bound = max(0, start - radius)
    right_bound = min(len(texto), end + radius)

    prefix = re.sub(r"\s+", " ", texto[left_bound:start]).lstrip()
    matched = re.sub(r"\s+", " ", texto[start:end])
    suffix = re.sub(r"\s+", " ", texto[end:right_bound]).rstrip()

    lead = "…" if left_bound > 0 else ""
    tail = "…" if right_bound < len(texto) else ""
    return Markup(
        f"{lead}{escape(prefix)}<mark>{escape(matched)}</mark>{escape(suffix)}{tail}"
    )


def build_extract(texto: str, pattern: re.Pattern[str], radius: int = 120) -> Markup:
    """Extrae un fragmento seguro con la primera coincidencia resaltada en <mark>."""
    match = pattern.search(texto)
    if not match:
        return build_extract_at(texto, -1, 0, radius=radius)
    start, end = match.span()
    return build_extract_at(texto, start, end - start, radius=radius)


def _fetch_texts_by_rowid(rowids: list[int]) -> dict[int, str]:
    """Lee de SQLite solo los textos necesarios para los 15 resultados de la página actual."""
    if not rowids:
        return {}
    placeholders = ",".join("?" * len(rowids))
    with closing(sqlite3.connect(DB_PATH)) as db:
        rows = db.execute(
            f"SELECT rowid, texto FROM discursos_fidel WHERE rowid IN ({placeholders})",
            rowids,
        ).fetchall()
    return {rowid: txt for rowid, txt in rows}


@lru_cache(maxsize=64)
def cached_search(normalized_term: str) -> dict | None:
    """Busca menciones usando el índice compacto en RAM y cachea resultados y gráfico."""
    folded_term = fold_es_accents(normalized_term.lower())
    use_fast_find = all(ord(ch) < 256 for ch in folded_term)
    matches: list[dict] = []

    if use_fast_find:
        needle = folded_term
        nlen = len(needle)
        check_left = needle[0].isalnum()
        check_right = needle[-1].isalnum()

        for rowid, titulo, date_str, year, uri, folded in _get_search_index():
            count = 0
            first_pos = -1
            idx = 0
            text_len = len(folded)
            while True:
                pos = folded.find(needle, idx)
                if pos == -1:
                    break
                end = pos + nlen
                if (not check_left or pos == 0 or not folded[pos - 1].isalnum()) and (
                    not check_right or end == text_len or not folded[end].isalnum()
                ):
                    if first_pos == -1:
                        first_pos = pos
                    count += 1
                idx = end
            if count:
                matches.append(
                    {
                        "rowid": rowid,
                        "titulo": titulo,
                        "date": date_str,
                        "year": year,
                        "uris": uri,
                        "no_words": count,
                        "first_pos": first_pos,
                        "match_len": nlen,
                    }
                )
    else:
        pattern = build_term_pattern(normalized_term)
        with closing(sqlite3.connect(DB_PATH)) as db:
            rows = db.execute(
                "SELECT rowid, titulo, date, uris, texto FROM discursos_fidel"
            ).fetchall()
        for rowid, titulo, dt, uri, txt in rows:
            found = list(pattern.finditer(txt or ""))
            if found:
                date_str = str(dt)[:10]
                start, end = found[0].span()
                matches.append(
                    {
                        "rowid": rowid,
                        "titulo": titulo,
                        "date": date_str,
                        "year": int(date_str[:4]),
                        "uris": uri,
                        "no_words": len(found),
                        "first_pos": start,
                        "match_len": end - start,
                    }
                )

    if not matches:
        return None

    # Desempate: más menciones primero y, a igualdad, fecha más reciente primero
    matches.sort(key=lambda r: (r["no_words"], r["date"]), reverse=True)

    df = pd.DataFrame(matches)
    n_records = len(df)
    total = int(df["no_words"].sum())
    avg_discurso = round(total / n_records, 2)

    mentions_by_year = df.groupby("year")["no_words"].sum().sort_values(ascending=False)
    most_common_yr = int(mentions_by_year.index[0])
    least_common_yr = int(mentions_by_year.index[-1])
    plot_data = render_mentions_plot(mentions_by_year, normalized_term)

    return {
        "df": df,
        "total_records": n_records,
        "total": total,
        "avg": avg_discurso,
        "most_common": most_common_yr,
        "least_common": least_common_yr,
        "plot": plot_data,
    }


def search_discursos(term: str) -> tuple[pd.DataFrame, re.Pattern[str]]:
    """Interfaz de búsqueda compatible (devuelve DataFrame de resultados y patrón)."""
    normalized = " ".join(term.split())
    pattern = build_term_pattern(normalized)
    res = cached_search(normalized)
    if res is None:
        return pd.DataFrame(), pattern
    return res["df"].copy(), pattern


def render_mentions_plot(mentions_by_year: pd.Series, term: str) -> str:
    """Genera el gráfico de menciones por año en base64 (PNG) con estética oscura."""
    min_year = min(CORPUS_START_YEAR, int(mentions_by_year.index.min()))
    max_year = max(CORPUS_END_YEAR, int(mentions_by_year.index.max()))
    full_series = mentions_by_year.reindex(
        range(min_year, max_year + 1), fill_value=0
    )

    fig = create_dark_figure(figsize=(12.5, 4.6), dpi=120)
    ax = fig.subplots()

    xs = full_series.index.to_numpy()
    ys = full_series.values

    ax.fill_between(xs, ys, 0, color=BRAND_BLUE, alpha=0.24, zorder=2)
    ax.plot(
        xs,
        ys,
        color=ACCENT_CYAN,
        linewidth=2.1,
        marker="o",
        markersize=4,
        markerfacecolor=ACCENT_CYAN,
        markeredgecolor=FIG_BG,
        markeredgewidth=0.9,
        zorder=3,
    )

    # Destacar el año pico con el dorado de la estrella de favoritos
    peak_idx = int(ys.argmax())
    peak_x, peak_y = int(xs[peak_idx]), int(ys[peak_idx])
    if peak_y > 0:
        ax.scatter(
            [peak_x],
            [peak_y],
            color=ACCENT_GOLD,
            edgecolor=FIG_BG,
            linewidth=1.3,
            s=64,
            zorder=4,
        )
        x_offset = 10 if peak_x < (min_year + max_year) / 2 else -10
        ha = "left" if x_offset > 0 else "right"
        ax.annotate(
            f"{peak_x}: {peak_y}",
            xy=(peak_x, peak_y),
            xytext=(x_offset, 4),
            textcoords="offset points",
            color=ACCENT_GOLD,
            fontsize=8.8,
            fontweight="bold",
            ha=ha,
            va="bottom",
            zorder=5,
        )

    style_axes(
        ax,
        title=f"Menciones de «{term}» en los discursos de Fidel ({min_year}–{max_year})",
        xlabel="Año",
        ylabel="Menciones",
        grid_axis="y",
    )
    ax.set_xlim(min_year - 0.8, max_year + 0.8)
    ax.set_ylim(bottom=0, top=max(peak_y * 1.16, 1))
    ax.yaxis.set_major_locator(MaxNLocator(integer=True, nbins=6))

    buf = BytesIO()
    fig.savefig(buf, format="png", facecolor=FIG_BG)
    return base64.b64encode(buf.getbuffer()).decode("ascii")


@app.route("/", methods=("GET", "POST"))
def index():
    if request.method == "POST":
        term = request.form.get("search", "").strip()

        if not term:
            flash("Debes especificar un término de búsqueda.")
        else:
            return redirect(url_for("results", term=term))

    return render_template(
        "biran.html",
        title="Ecos de Ruz, de Birán",
        suggestion_groups=SUGGESTION_GROUPS,
        all_suggestions=get_all_suggestion_terms(),
    )


@app.route("/results/<path:term>/", methods=["GET"])
def results(term: str):
    term = " ".join(term.split())
    if not term:
        flash("Debes especificar un término de búsqueda.")
        return redirect(url_for("index"))

    res = cached_search(term)

    if res is None:
        return render_template(
            "biran_no_results.html",
            term=term,
            title="No hay resultados",
            quick_suggestions=(
                "libertad",
                "revolución",
                "Estados Unidos",
                "bloqueo",
                "reforma agraria",
                "período especial",
                "deuda externa",
                "Martí",
                "Che",
                "Bush",
            ),
        )

    df = res["df"]
    n_records = res["total_records"]

    total_pages = max(1, math.ceil(n_records / PER_PAGE))
    page = request.args.get("page", 1, type=int) or 1
    page = max(1, min(page, total_pages))
    start = (page - 1) * PER_PAGE
    records = df.iloc[start : start + PER_PAGE].copy()

    texts_map = _fetch_texts_by_rowid(records["rowid"].tolist())
    records["extract"] = [
        build_extract_at(texts_map.get(rid, ""), pos, mlen)
        for rid, pos, mlen in zip(
            records["rowid"], records["first_pos"], records["match_len"]
        )
    ]

    return render_template(
        "biran_results.html",
        data=records,
        total=res["total"],
        total_records=n_records,
        term=term,
        title=f"{n_records} resultados para «{term}»",
        most_common=res["most_common"],
        least_common=res["least_common"],
        plot=res["plot"],
        avg=res["avg"],
        page=page,
        total_pages=total_pages,
        has_prev=page > 1,
        has_next=page < total_pages,
    )


@app.route("/results/<path:term>/export", methods=["GET"])
def export_results(term: str):
    term = " ".join(term.split())
    if not term:
        abort(400)

    fmt = request.args.get("format", "csv").lower()
    if fmt not in {"csv", "json"}:
        abort(400)

    res = cached_search(term)
    if res is None:
        abort(404)

    df = res["df"]
    export_df = pd.DataFrame(
        {
            "year": df["year"],
            "date": df["date"],
            "titulo": df["titulo"],
            "menciones": df["no_words"],
            "url": df["uris"],
        }
    )

    slug = re.sub(r"[^\w-]+", "_", term.lower()).strip("_") or "busqueda"

    if fmt == "json":
        payload = export_df.to_json(orient="records", force_ascii=False, indent=2)
        return Response(
            payload,
            mimetype="application/json; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="discursos_{slug}.json"'
            },
        )

    csv_data = export_df.to_csv(index=False)
    return Response(
        "\ufeff" + csv_data,
        mimetype="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="discursos_{slug}.csv"'
        },
    )


def load_analysis_context() -> dict | None:
    """Carga los CSVs generados por nlp/analyze.py para la vista /analisis."""
    required = [
        "concepts_by_decade_es.csv",
        "concepts_by_decade_en.csv",
        "corpus_comparison_1959_1996.csv",
        "bloqueo_vs_embargo.csv",
        "cooccurrence_es.csv",
        "distinctive_unigrams_es.csv",
        "distinctive_bigrams_es.csv",
        "distinctive_unigrams_en.csv",
        "distinctive_bigrams_en.csv",
    ]
    if not all((ANALYSIS_DATA_DIR / name).exists() for name in required):
        return None

    dec_es = pd.read_csv(ANALYSIS_DATA_DIR / "concepts_by_decade_es.csv")
    dec_en = pd.read_csv(ANALYSIS_DATA_DIR / "concepts_by_decade_en.csv")
    comp_df = pd.read_csv(ANALYSIS_DATA_DIR / "corpus_comparison_1959_1996.csv")
    bloq_df = pd.read_csv(ANALYSIS_DATA_DIR / "bloqueo_vs_embargo.csv")
    cooc_df = pd.read_csv(ANALYSIS_DATA_DIR / "cooccurrence_es.csv")
    uni_es = pd.read_csv(ANALYSIS_DATA_DIR / "distinctive_unigrams_es.csv")
    bi_es = pd.read_csv(ANALYSIS_DATA_DIR / "distinctive_bigrams_es.csv")
    uni_en = pd.read_csv(ANALYSIS_DATA_DIR / "distinctive_unigrams_en.csv")
    bi_en = pd.read_csv(ANALYSIS_DATA_DIR / "distinctive_bigrams_en.csv")

    decades_es = dec_es["decade"].tolist()
    decades_en = dec_en["decade"].tolist()

    concept_rows = []
    groups: list[str] = []
    for c in CONCEPTS:
        if c.group not in groups:
            groups.append(c.group)
        vals = [
            float(dec_es.loc[dec_es["decade"] == d, f"{c.key}_per10k"].iloc[0])
            for d in decades_es
        ]
        peak_idx = max(range(len(vals)), key=lambda i: vals[i])
        concept_rows.append(
            {
                "key": c.key,
                "label": c.label,
                "group": c.group,
                "rates": vals,
                "peak_idx": peak_idx,
                "peak_decade": decades_es[peak_idx],
                "search_term": CONCEPT_SEARCH_TERMS.get(c.key, c.label),
            }
        )

    figure_rows = []
    for f in KEY_FIGURES:
        cnts = [
            int(dec_es.loc[dec_es["decade"] == d, f"{f.key}_count"].iloc[0])
            for d in decades_es
        ]
        peak_idx = max(range(len(cnts)), key=lambda i: cnts[i])
        figure_rows.append(
            {
                "label": f.label,
                "group": f.group,
                "counts": cnts,
                "total": sum(cnts),
                "peak_idx": peak_idx,
                "search_term": CONCEPT_SEARCH_TERMS.get(f.key, f.label),
            }
        )

    comp_rows = []
    for r in comp_df.sort_values("interview_vs_speech_ratio", ascending=False).itertuples(index=False):
        comp_rows.append(
            {
                "label": r.label,
                "group": r.group,
                "search_term": CONCEPT_SEARCH_TERMS.get(r.key, r.label),
                "es_rate": r.es_per10k_59_96,
                "en_rate": r.en_per10k_59_96,
                "corr_r": None if pd.isna(r.pearson_r_annual) else float(r.pearson_r_annual),
                "en_speech": r.en_speech_per10k,
                "en_interview": r.en_interview_per10k,
                "iv_ratio": None if pd.isna(r.interview_vs_speech_ratio) else float(r.interview_vs_speech_ratio),
            }
        )

    bloq_rows = []
    for r in bloq_df.itertuples(index=False):
        bloq_rows.append(
            {
                "decade": r.decade,
                "es_bloqueo": int(r.es_bloqueo),
                "es_embargo": int(r.es_embargo),
                "es_pct_bloqueo": float(r.es_pct_bloqueo),
                "en_blockade": None if pd.isna(r.en_blockade) else int(r.en_blockade),
                "en_embargo": None if pd.isna(r.en_embargo) else int(r.en_embargo),
                "en_pct_blockade": None if pd.isna(r.en_pct_blockade) else float(r.en_pct_blockade),
            }
        )

    def pack_distinctive(decades: list[str], u_df: pd.DataFrame, b_df: pd.DataFrame) -> list[dict]:
        packed = []
        for dec in decades:
            packed.append(
                {
                    "decade": dec,
                    "unigrams": u_df[u_df["decade"] == dec].head(12)["term"].tolist(),
                    "bigrams": b_df[b_df["decade"] == dec].head(8)["term"].tolist(),
                }
            )
        return packed

    csv_files = sorted(p.name for p in ANALYSIS_DATA_DIR.glob("*.csv"))

    return {
        "kpis": {
            "es_docs": int(dec_es["n_docs"].sum()),
            "en_docs": int(dec_en["n_docs"].sum()),
            "total_words_m": round(
                (int(dec_es["total_words"].sum()) + int(dec_en["total_words"].sum())) / 1_000_000,
                1,
            ),
            "n_concepts": len(CONCEPTS),
            "n_figures": len(KEY_FIGURES),
        },
        "decades_es": decades_es,
        "decades_en": decades_en,
        "stylo_es": dec_es.to_dict(orient="records"),
        "stylo_en": dec_en.to_dict(orient="records"),
        "groups": groups,
        "concepts": concept_rows,
        "figures_table": figure_rows,
        "comparison": comp_rows,
        "bloqueo": bloq_rows,
        "distinctive_es": pack_distinctive(decades_es, uni_es, bi_es),
        "distinctive_en": pack_distinctive(decades_en, uni_en, bi_en),
        "cooccurrences": cooc_df.head(15).to_dict(orient="records"),
        "csv_files": csv_files,
    }


@app.route("/analisis", methods=["GET"])
@app.route("/analisis/", methods=["GET"])
def analisis():
    ctx = load_analysis_context()
    return render_template(
        "analisis.html",
        title="Análisis NLP por décadas · Ecos de Birán",
        analysis=ctx,
    )


@app.route("/analisis/figures/<path:filename>", methods=["GET"])
def analysis_figure(filename: str):
    if not filename.endswith(".png"):
        abort(404)
    return send_from_directory(ANALYSIS_FIGURES_DIR, filename)


@app.route("/analisis/data/<path:filename>", methods=["GET"])
def analysis_csv(filename: str):
    if not filename.endswith(".csv"):
        abort(404)
    return send_from_directory(ANALYSIS_DATA_DIR, filename, as_attachment=True)
