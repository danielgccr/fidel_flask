import argparse
from contextlib import closing
from datetime import datetime
from pathlib import Path
import re
import sqlite3
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Comment, NavigableString, Tag
import pandas as pd
import requests

BASE_DIR = Path(__file__).resolve().parent
DISCURSOS_DIR = BASE_DIR / "discursos"
URIS_FILE = BASE_DIR / "discursos.txt"
DB_PATH = BASE_DIR / "discursos_fidel.sqlite"
TABLE_NAME = "discursos_fidel"
INDEX_URL = "http://www.cuba.cu/gobierno/discursos/"

BLOCK_TAGS = {
    "p",
    "div",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "blockquote",
    "li",
    "tr",
    "center",
    "pre",
}

HEX_ESCAPE_RE = re.compile(r"\\([0-9A-Fa-f]{2})")

TAQ_HEADER_RE = re.compile(
    r"^\(?\s*(?:departamento\s+(?:de\s+)?)?versi[oó]n(?:es)?\s+ta[qg]u[ií]gr[aá][fr]ic[ao]s?\b.*\)?$",
    re.I,
)
TAQ_CONT_RE = re.compile(
    r"^(?:del\s+(?:gobierno\s+revolucionario|consejo\s+de\s+estado)"
    r"|de\s+las\s+oficinas\s+del\s+primer\s+ministro"
    r"|consejo\s+de\s+estado"
    r"|gobierno\s+revolucionario"
    r"|primer\s+ministro)\)?\.?$",
    re.I,
)
LEADING_META_RE = re.compile(
    r"^("
    r"(?:parte\s+del\s+)?discurso\s+(?:pronuncia[d]?o|del\s+(?:comandante|presidente|dr\.?)|en\s+)"
    r"|palabras\s+(?:pronunciadas|del\s+(?:comandante|presidente))"
    r"|intervenci[oó]n\s+(?:pronunciada|hecha|del\s+(?:comandante|presidente)|de\s+fidel|en\s+la\s+)"
    r"|comparecencia\s+(?:especial\s+)?(?:del|de\s+fidel|en\s+)"
    r"|entrevista\s+(?:concedida|del\s+|al\s+|a\s+fidel|realizada)"
    r"|conversaci[oó]n\s+(?:del|de\s+fidel|sostenida)"
    r"|conferencia\s+de\s+prensa"
    r"|alocuci[oó]n\s+(?:del|pronunciada)"
    r"|declaraci[oó]n\s+(?:pol[ií]tica|de\s+su\s+excelencia|del\s+(?:comandante|presidente|gobierno)|con\s+motivo\s+de\s+)"
    r"|proyecto\s+de\s+mensaje"
    r"|mensaje\s+(?:del\s+(?:comandante|presidente)|de\s+fidel|enviado|dirigido)"
    r"|conclusiones\s+(?:del\s+(?:comandante|presidente)|de\s+fidel)"
    r"|reflexi[oó]n(?:es)?\s+(?:del\s+(?:comandante|compa[ñn]ero)|de\s+fidel)"
    r"|proclama\s+(?:de\s+un\s+adversario|del\s+comandante)"
    r"|comunicado\s+conjunto$"
    r"|editorial$"
    r"|nota\s+(?:aclaratoria\s+del\s+presidente|informativa$)"
    r"|lo\s+(?:esencial\s+de\s+lo\s+)?que\s+dijo\s+(?:el\s+presidente|fidel)\b"
    r"|traducci[oó]n\s+al\s+espa[ñn]ol"
    r"|fidel\s+castro\s+ruz[.,\s]"
    r"|dr\.?\s+fidel\s+castro\s+ruz[.,\s]"
    r"|comandante\s+(?:en\s+jefe\s+)?fidel\s+castro\s+ruz"
    r"|versi[oó]n\s+(?:taquigr|del\s+discurso|esteno)"
    r"|\(?\s*a[ñn]o\s+de\s+"
    r")",
    re.I,
)

MONTHS = (
    r"(?:enero|febrero|marzo|abril|mayo|junio|julio|"
    r"agosto|septiembre|setiembre|octubre|noviembre|diciembre)"
)
DATE_LINE_RE = re.compile(
    rf"^(?:(?:ciudad\s+de\s+)?la\s+habana|santiago\s+de\s+cuba)?[,\s]*"
    rf"(?:(?:\d{{1,2}}\s+de\s+{MONTHS}\s+de[l]?\s+\d{{4}})"
    rf"|(?:{MONTHS}\s+\d{{1,2}}\s+de[l]?\s+\d{{4}}))\.?$",
    re.I,
)
SEPARATOR_RE = re.compile(r"^[-_=*.•·—–\s]+$")


def decode_hex_escapes(text: str) -> str:
    """Decodifica secuencias hexadecimales CP1252 literales (p. ej. \\F1 -> ñ)."""
    return HEX_ESCAPE_RE.sub(
        lambda m: bytes([int(m.group(1), 16)]).decode("cp1252"), text
    )


def normalize_text(text: str) -> str:
    """Normaliza espacios duros, guiones suaves, escapes hex y espacios redundantes."""
    text = decode_hex_escapes(text)
    text = text.replace("\xa0", " ").replace("\xad", "")
    return re.sub(r"\s+", " ", text).strip()


def scrape_uris(output_path: Path = URIS_FILE) -> list[str]:
    """Descarga el índice de discursos en español desde cuba.cu y guarda discursos.txt."""
    response = requests.get(INDEX_URL, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    uris = [
        urljoin(INDEX_URL, link.get("href"))
        for link in soup.find_all("a")
        if link.string == "Español" and link.get("href")
    ]
    output_path.write_text("\n".join(uris) + "\n", encoding="utf-8")
    return uris


def load_uris(uris_path: Path = URIS_FILE) -> list[str]:
    return [
        line.strip()
        for line in uris_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def parse_date_from_uri(uri: str) -> datetime:
    parts = uri.split("/")
    filename = parts[-1]
    year = parts[-3]
    day_month = re.findall(r"\d+", filename)[0][:-2]
    return datetime.strptime(day_month + year, "%d%m%Y")


def extract_clean_speech(html_path: Path) -> tuple[str, str]:
    """Extrae el título y el cuerpo limpio del discurso desde su HTML original."""
    with html_path.open(encoding="cp1252") as fp:
        soup = BeautifulSoup(fp, "html.parser")

    title = normalize_text(soup.title.get_text()) if soup.title else "Sin título"
    if not title:
        title = "Sin título"

    body = soup.body or soup
    for tag in body.find_all(["script", "style", "noscript"]):
        tag.decompose()

    paragraphs: list[str] = []
    buf: list[str] = []

    def flush() -> None:
        cleaned = normalize_text("".join(buf))
        if cleaned:
            paragraphs.append(cleaned)
        buf.clear()

    def walk(node) -> None:
        if isinstance(node, Comment):
            return
        if isinstance(node, NavigableString):
            buf.append(str(node))
            return
        if not isinstance(node, Tag):
            return
        name = node.name.lower()
        if name == "br":
            flush()
            return
        if name in BLOCK_TAGS:
            flush()
            for child in node.children:
                walk(child)
            flush()
        else:
            for child in node.children:
                walk(child)

    walk(body)
    flush()

    # 1. Localizar el marcador de Versiones Taquigráficas en la cabecera inicial
    taq_idx = None
    chars_seen = 0
    for idx, para in enumerate(paragraphs[:8]):
        if chars_seen > 2500:
            break
        if TAQ_HEADER_RE.match(para):
            taq_idx = idx
            while taq_idx + 1 < len(paragraphs) and TAQ_CONT_RE.match(
                paragraphs[taq_idx + 1]
            ):
                taq_idx += 1
            break
        chars_seen += len(para)

    start = taq_idx + 1 if taq_idx is not None else 0

    # 2. Eliminar metadatos iniciales restantes, duplicados de título y fechas sueltas
    norm_title = re.sub(r"[\W_]+", "", title.lower())
    while start < min(len(paragraphs), 10):
        para = paragraphs[start]
        norm_para = re.sub(r"[\W_]+", "", para.lower())
        is_title_dup = bool(
            norm_title
            and norm_para
            and len(norm_para) >= 6
            and (
                norm_para == norm_title
                or (len(norm_para) >= 12 and norm_para in norm_title)
                or (
                    len(norm_title) >= 15
                    and norm_title in norm_para
                    and len(para) < len(title) + 80
                )
            )
        )
        if (
            TAQ_HEADER_RE.match(para)
            or TAQ_CONT_RE.match(para)
            or LEADING_META_RE.match(para)
            or DATE_LINE_RE.match(para)
            or is_title_dup
            or SEPARATOR_RE.match(para)
        ):
            start += 1
        else:
            break

    # 3. Quitar separadores de Versiones Taquigráficas en recopilaciones multiparte
    cleaned_paragraphs = [
        para
        for para in paragraphs[start:]
        if not TAQ_HEADER_RE.match(para) and not TAQ_CONT_RE.match(para)
    ]

    return title, "\n\n".join(cleaned_paragraphs)


def build_database(
    uris_path: Path = URIS_FILE,
    discursos_dir: Path = DISCURSOS_DIR,
    db_path: Path = DB_PATH,
) -> pd.DataFrame:
    """Reconstruye discursos_fidel.sqlite desde los HTML descargados."""
    uris = load_uris(uris_path)
    records = []

    for uri in uris:
        filename = uri.split("/")[-1]
        html_path = discursos_dir / filename
        titulo, texto = extract_clean_speech(html_path)
        records.append(
            {
                "uris": uri,
                "date": parse_date_from_uri(uri),
                "filename": filename,
                "texto": texto,
                "titulo": titulo,
            }
        )

    df = pd.DataFrame(records)
    with closing(sqlite3.connect(db_path)) as conn:
        df.to_sql(TABLE_NAME, conn, if_exists="replace", index=False)
    return df


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Limpia los discursos HTML de Fidel Castro y reconstruye discursos_fidel.sqlite."
    )
    parser.add_argument(
        "--scrape",
        action="store_true",
        help="Actualiza discursos.txt consultando cuba.cu antes de reconstruir la BD.",
    )
    args = parser.parse_args()

    if args.scrape:
        uris = scrape_uris()
        print(f"Índice actualizado: {len(uris)} URLs guardadas en {URIS_FILE.name}")

    df = build_database()
    total_chars = int(df["texto"].str.len().sum())
    print(
        f"Base de datos reconstruida en {DB_PATH.name}: "
        f"{len(df)} discursos ({df['date'].min().date()} a {df['date'].max().date()}), "
        f"{total_chars:,} caracteres."
    )


if __name__ == "__main__":
    main()
