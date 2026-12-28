import base64
from contextlib import closing
from io import BytesIO
import math
import os
from pathlib import Path
import re
import sqlite3

from dotenv import load_dotenv
from flask import Flask, Response, abort, flash, redirect, render_template, request, url_for
from markupsafe import Markup, escape
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
import pandas as pd

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("FIDEL_DB_PATH", BASE_DIR / "discursos_fidel.sqlite"))
PER_PAGE = 15
CORPUS_START_YEAR = 1959
CORPUS_END_YEAR = 2008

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


def build_extract(texto: str, pattern: re.Pattern[str], radius: int = 120) -> Markup:
    """Extrae un fragmento seguro con la primera coincidencia resaltada en <mark>."""
    match = pattern.search(texto)
    if not match:
        snippet = re.sub(r"\s+", " ", texto[: radius * 2]).strip()
        return Markup(escape(snippet))

    start, end = match.span()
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


def search_discursos(term: str) -> tuple[pd.DataFrame, re.Pattern[str]]:
    """Busca menciones del término en SQLite mediante consulta parametrizada."""
    pattern = build_term_pattern(term)

    def count_matches(texto: str | None) -> int:
        if not texto:
            return 0
        return len(pattern.findall(texto))

    query = """
        WITH scored AS MATERIALIZED (
            SELECT titulo, date, uris, texto, count_matches(texto) AS no_words
            FROM discursos_fidel
        )
        SELECT titulo, date, uris, texto, no_words
        FROM scored
        WHERE no_words > 0
        ORDER BY no_words DESC, date DESC;
    """

    with closing(sqlite3.connect(DB_PATH)) as db:
        db.create_function("count_matches", 1, count_matches)
        df = pd.read_sql_query(query, db)

    return df, pattern


def render_mentions_plot(mentions_by_year: pd.Series, term: str) -> str:
    """Genera el gráfico de menciones por año en base64 (PNG)."""
    min_year = min(CORPUS_START_YEAR, int(mentions_by_year.index.min()))
    max_year = max(CORPUS_END_YEAR, int(mentions_by_year.index.max()))
    full_series = mentions_by_year.reindex(
        range(min_year, max_year + 1), fill_value=0
    )

    fig = Figure(figsize=(12, 5))
    fig.set_tight_layout(True)
    ax = fig.subplots()
    ax.plot(full_series.index, full_series.values, marker="o", markersize=3)
    ax.set_title(f"Menciones de «{term}» en los discursos de Fidel")
    ax.set_xlabel("Año")
    ax.set_ylabel("Menciones")
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.grid(True, linestyle="--", alpha=0.4)

    buf = BytesIO()
    fig.savefig(buf, format="png")
    return base64.b64encode(buf.getbuffer()).decode("ascii")


@app.route("/", methods=("GET", "POST"))
def index():
    if request.method == "POST":
        term = request.form.get("search", "").strip()

        if not term:
            flash("Debes especificar un término de búsqueda.")
        else:
            return redirect(url_for("results", term=term))

    return render_template("biran.html", title="Ecos de Ruz, de Birán")


@app.route("/results/<path:term>/", methods=["GET"])
def results(term: str):
    term = term.strip()
    if not term:
        flash("Debes especificar un término de búsqueda.")
        return redirect(url_for("index"))

    df, pattern = search_discursos(term)

    if df.empty:
        return render_template(
            "biran_no_results.html", term=term, title="No hay resultados"
        )

    n_records = len(df)
    dates = pd.to_datetime(df["date"])
    df["year"] = dates.dt.year
    df["date"] = dates.dt.strftime("%Y-%m-%d")

    total = int(df["no_words"].sum())
    avg_discurso = round(total / n_records, 2)

    mentions_by_year = df.groupby("year")["no_words"].sum().sort_values(ascending=False)
    most_common_yr = int(mentions_by_year.index[0])
    least_common_yr = int(mentions_by_year.index[-1])

    total_pages = max(1, math.ceil(n_records / PER_PAGE))
    page = request.args.get("page", 1, type=int) or 1
    page = max(1, min(page, total_pages))
    start = (page - 1) * PER_PAGE
    records = df.iloc[start : start + PER_PAGE].copy()
    records["extract"] = records["texto"].apply(lambda t: build_extract(t, pattern))
    records = records.drop(columns=["texto"])

    plot_data = render_mentions_plot(mentions_by_year, term)

    return render_template(
        "biran_results.html",
        data=records,
        total=total,
        total_records=n_records,
        term=term,
        title=f"{n_records} resultados para «{term}»",
        most_common=most_common_yr,
        least_common=least_common_yr,
        plot=plot_data,
        avg=avg_discurso,
        page=page,
        total_pages=total_pages,
        has_prev=page > 1,
        has_next=page < total_pages,
    )


@app.route("/results/<path:term>/export", methods=["GET"])
def export_results(term: str):
    term = term.strip()
    if not term:
        abort(400)

    fmt = request.args.get("format", "csv").lower()
    if fmt not in {"csv", "json"}:
        abort(400)

    df, _ = search_discursos(term)
    if df.empty:
        abort(404)

    dates = pd.to_datetime(df["date"])
    export_df = pd.DataFrame(
        {
            "year": dates.dt.year,
            "date": dates.dt.strftime("%Y-%m-%d"),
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
