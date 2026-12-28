import argparse
import calendar
from contextlib import closing
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
import re
import sqlite3

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_SOURCE_DIR = BASE_DIR / "DHCastro-master" / "TextCollection"
DEFAULT_DB_PATH = BASE_DIR / "discursos_fidel_en.sqlite"
TABLE_NAME = "discursos_fidel_en"

FILENAME_RE = re.compile(r"^(\d{4})_(\d{2})[a-z]{2}_(\d{2})(?:-\d+)?\.txt$")

LANIC_CHROME_RE = re.compile(
    r"^[\s.\ufffc•\-\*]*$|^[\s•\-\*]*Home\s*$", re.IGNORECASE
)
CORRECTION_RE = re.compile(
    r"^\s*(?:correction\s+to\b|erratum\b|the\s+following\s+correction\s+pertains\b)",
    re.IGNORECASE | re.MULTILINE,
)
BODY_START_RE = re.compile(
    r"[\[\(](?:FBIS\s+Translated\s+)?(?:Text|Excerpts?|Summary|Report|Passages?)[\]\)]",
    re.IGNORECASE,
)
STATE_DEPT_HEADER_RE = re.compile(
    r"^(?:(?:CONFIDENTIAL|UNCLASSIFIED|SECRET|LIMITED\s+OFFICIAL\s+USE)\s+)?"
    r"(?:Control:\s*\d+.*?)?"
    r"(?:FROM:\s*.*?\bTO:\s*Secretary\s+of\s+State.*?(?:PRIORITY|ROUTINE|IMMEDIATE|ACTION|DEFERRED|\d+\s*[ap]\.?m\.?|Noon\.?)\s*)",
    re.IGNORECASE | re.DOTALL,
)
EDITORIAL_BRACKET_RE = re.compile(
    r"\[[\"'\u201c\u2018`]?(?:Speech|Interview|Report|Excerpts?|Text|Address|Remarks|"
    r"News\s+conference|Press\s+conference|Statement|Message|Letter|Article|"
    r"Colloquy|Discussion|Dialogue|Conversation|Comments?|Opening|Closing)"
    r"[^\]]{5,1200}\]",
    re.IGNORECASE,
)
FBIS_WIRE_RE = re.compile(
    r"^(?:[A-Z]{2}\d{6,10}\b|FBIS-[A-Z]{3}-\d{2}-|FULL\s+TEXT\s+OF\s+ARTICLE|"
    r"Havana\s+(?:Domestic|Television|Radio|Tele\s+Rebelde|Cubavision|International|Prensa)|"
    r".*\b\d{4}\s+GMT\s+\d{1,2}\s+[A-Z][a-z]{2}\s+\d{2}\b)",
    re.IGNORECASE,
)
TRAILING_END_RE = re.compile(r"(?:\s*-+\s*END\s*-+\s*|\s*\|\s*)+$", re.IGNORECASE)

INTERVIEW_HINT_RE = re.compile(
    r"\b(?:interview|press\s+conference|news\s+conference|q\s*&\s*a|"
    r"answers?\s+questions|question-and-answer|colloquy|dialogue\s+with|"
    r"reporters?|journalists?|correspondents?|talk\s+show)\b|"
    r"\[(?:question|reporter|journalist|interviewer|moderator|unidentified\s+reporter|"
    r"shriver|walters|rather|stone|minelli|mankiewicz)\]",
    re.IGNORECASE,
)
THIRD_PERSON_ACTION_RE = re.compile(
    r"\b(?:Fidel\s+)?Castro\s+"
    r"(?:said|stated|met|attended|spoke|arrived|visited|held|toured|received|"
    r"addressed|has\s+|was\s+|is\s+|expressed|congratulated|sent|called|told|"
    r"reiterated|stressed|emphasized|affirmed|praised|condemned|rejected|"
    r"denounced|declared|announced|warned|urged|asked|recalled|noted|pointed|"
    r"added|explained|concluded|opened|closed|gave|made|hailed|thanked|"
    r"presided|participated|inaugurated|chaired|hosted|welcomed|bade|"
    r"delivered|departed|returned|left|signed|talked|replied|commented|"
    r"interviewed|conferred|reviewed|inspected|decorated|awarded|offered)\b",
    re.IGNORECASE,
)
WIRE_REPORT_RE = re.compile(
    r"\b(?:TO:\s*Secretary\s+of\s+State|\((?:AP|UPI|AFP|EFE|REUTERS|TASS|DPA|ANSA)\)\s*--|"
    r"Radioteletype\s+in\s+(?:English|French|Spanish)\s+to\s+Agency\s+Offices)\b",
    re.IGNORECASE,
)


def parse_date_from_filename(filename: str) -> datetime:
    match = FILENAME_RE.match(filename)
    if not match:
        raise ValueError(f"Nombre de archivo no reconocido: {filename}")
    year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
    max_day = calendar.monthrange(year, month)[1]
    day = max(1, min(day, max_day))
    return datetime(year, month, day)


def classify_doc_type(titulo: str, header: str, body: str) -> str:
    """Clasifica un documento FBIS en 'speech', 'interview' o 'report_3p'."""
    meta = f"{titulo}\n{header}"
    head_body = body[:1200]

    # Resúmenes explícitos o telegramas diplomáticos / cables de agencia en 3.ª persona
    if re.search(r"[\[\(](?:Summary|Report)[\]\)]", header, re.IGNORECASE):
        return "report_3p"

    # Contar señales de 1.ª persona vs narración en 3.ª persona sobre Castro
    first_person = len(re.findall(r"\b(?:I|we|our|us|my|me)\b", body[:4000]))
    third_person_castro = len(THIRD_PERSON_ACTION_RE.findall(body[:4000]))
    castro_mentions = len(re.findall(r"\bCastro\b", head_body, re.IGNORECASE))
    has_qa_turns = (
        len(re.findall(r"\[(?:Question|Reporter|Castro|Answer)[^\]]*\]", body[:4000], re.I))
        >= 2
    )

    if WIRE_REPORT_RE.search(meta) and first_person < 10:
        return "report_3p"

    # Narración en 3.ª persona (cable/crónica sobre Castro, no discurso directo)
    if (
        not has_qa_turns
        and (third_person_castro >= 2 or (third_person_castro >= 1 and castro_mentions >= 2))
        and (first_person <= third_person_castro * 2 or (len(body) < 4000 and first_person < 6))
    ):
        return "report_3p"

    # Entrevistas / ruedas de prensa / diálogos con turnos
    if has_qa_turns or INTERVIEW_HINT_RE.search(meta):
        if not has_qa_turns and len(body) < 3000 and third_person_castro >= 1 and first_person < 5:
            return "report_3p"
        return "interview"

    return "speech"


def extract_clean_english_doc(path: Path) -> dict | None:
    """Extrae título, tipo y cuerpo limpio de un archivo FBIS/LANIC."""
    raw = path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
    cleaned = raw.replace("\ufffc", "").replace("\xa0", " ").replace("\xad", "")

    lines = cleaned.split("\n")
    while lines and LANIC_CHROME_RE.match(lines[0]):
        lines.pop(0)
    cleaned = "\n".join(lines).strip()

    # Descartar vacíos, placeholders ("blank", "FULL TEXT OF") y erratas FBIS
    if len(cleaned) < 100 or CORRECTION_RE.search(cleaned[:400]):
        return None

    # Extraer título evitando cabeceras FBIS-LAT y líneas de teletipo
    titulo = ""
    for ln in lines[:12]:
        candidate = re.sub(r"\s+", " ", ln).strip()
        if not candidate or LANIC_CHROME_RE.match(candidate):
            continue
        if re.match(r"^(?:FBIS-[A-Z]{3}-|FULL\s+TEXT\s+OF\s+ARTICLE)", candidate, re.I):
            continue
        if re.match(r"^[A-Z]{2}\d{6,10}\b", candidate):
            continue
        if candidate.startswith("["):
            continue
        # Si el título lleva pegada la línea de teletipo (p. ej. "Title FL2211172593 ...")
        candidate = re.split(r"\s+[A-Z]{2}\d{6,10}\b", candidate, maxsplit=1)[0].strip()
        if candidate:
            titulo = candidate
            break
    if not titulo:
        titulo = path.stem

    # Separar cabecera FBIS del cuerpo del texto
    m_body = BODY_START_RE.search(cleaned[:3500])
    if m_body:
        header = cleaned[: m_body.end()]
        body = cleaned[m_body.end() :].strip()
    else:
        m_ed = EDITORIAL_BRACKET_RE.search(cleaned[:2500])
        if m_ed:
            header = cleaned[: m_ed.end()]
            body = cleaned[m_ed.end() :].strip()
        else:
            paras = [
                re.sub(r"\s+", " ", blk).strip()
                for blk in re.split(r"\n\s*\n", cleaned)
                if blk.strip()
            ]
            idx = 0
            while idx < min(len(paras), 5):
                blk = paras[idx]
                if (
                    blk == titulo
                    or FBIS_WIRE_RE.match(blk)
                    or re.match(
                        r"^(?:No\.\s*\d+|ISSUED\s+BY\s+THE\s+EMBASSY|"
                        r"SPEECH\s+OF\s+DR\.?\s+FIDEL|DR\.?\s+FIDEL\s+CASTRO)",
                        blk,
                        re.I,
                    )
                ):
                    idx += 1
                else:
                    break
            header = "\n\n".join(paras[:idx])
            body = "\n\n".join(paras[idx:])

    # Quitar cabecera de cable del Departamento de Estado si quedó al inicio
    m_sd = STATE_DEPT_HEADER_RE.match(body)
    if m_sd:
        header = (header + "\n" + body[: m_sd.end()]).strip()
        body = body[m_sd.end() :].strip()

    body = TRAILING_END_RE.sub("", body).strip()
    body_paras = [
        re.sub(r"\s+", " ", blk).strip()
        for blk in re.split(r"\n\s*\n", body)
        if blk.strip() and blk.strip() != "|"
    ]
    # Quitar posible "-END-" residual al final del último párrafo
    if body_paras:
        body_paras[-1] = TRAILING_END_RE.sub("", body_paras[-1]).strip()
        if not body_paras[-1]:
            body_paras.pop()

    texto = "\n\n".join(body_paras)
    if len(texto) < 100:
        return None

    doc_type = classify_doc_type(titulo, header, texto)
    return {
        "date": parse_date_from_filename(path.name),
        "filename": path.name,
        "titulo": titulo,
        "doc_type": doc_type,
        "texto": texto,
        "n_chars": len(texto),
    }


def deduplicate_records(records: list[dict], window_days: int = 5) -> tuple[list[dict], int]:
    """Elimina duplicados exactos (cualquier fecha) y casi idénticos en ±window_days días."""
    records_sorted = sorted(records, key=lambda r: (r["date"], -r["n_chars"], r["filename"]))
    kept: list[dict] = []
    kept_sigs: list[tuple[datetime, int, str]] = []
    seen_exact: set[str] = set()
    dropped = 0

    for rec in records_sorted:
        norm_full = re.sub(r"\W+", " ", rec["texto"].lower()).strip()
        if norm_full in seen_exact:
            dropped += 1
            continue

        sig = norm_full[:2000]
        is_dup = False
        # Comparar con elementos recientes dentro de la ventana de días
        for idx in range(len(kept_sigs) - 1, -1, -1):
            k_date, k_len, k_sig = kept_sigs[idx]
            if (rec["date"] - k_date).days > window_days:
                break
            len_ratio = min(rec["n_chars"], k_len) / max(1, max(rec["n_chars"], k_len))
            if len_ratio < 0.85:
                continue
            if SequenceMatcher(None, sig, k_sig).ratio() >= 0.90:
                is_dup = True
                break
        if is_dup:
            dropped += 1
        else:
            seen_exact.add(norm_full)
            kept.append(rec)
            kept_sigs.append((rec["date"], rec["n_chars"], sig))

    return kept, dropped


def build_english_database(
    source_dir: Path = DEFAULT_SOURCE_DIR,
    db_path: Path = DEFAULT_DB_PATH,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Limpia, deduplica y carga el corpus inglés FBIS/LANIC en SQLite."""
    files = sorted(p for p in source_dir.iterdir() if p.suffix == ".txt")
    parsed: list[dict] = []
    skipped = 0

    for path in files:
        rec = extract_clean_english_doc(path)
        if rec is None:
            skipped += 1
        else:
            parsed.append(rec)

    deduped, duplicates_removed = deduplicate_records(parsed)
    df = pd.DataFrame(deduped).sort_values(["date", "filename"]).reset_index(drop=True)

    with closing(sqlite3.connect(db_path)) as conn:
        df.to_sql(TABLE_NAME, conn, if_exists="replace", index=False)

    stats = {
        "source_files": len(files),
        "skipped_invalid": skipped,
        "duplicates_removed": duplicates_removed,
        "final_rows": len(df),
    }
    return df, stats


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Limpia y carga el corpus en inglés de Fidel Castro (LANIC/FBIS, 1959-1996) en SQLite."
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=DEFAULT_SOURCE_DIR,
        help="Directorio con los archivos .txt originales.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="Ruta de salida de la base de datos SQLite.",
    )
    args = parser.parse_args()

    df, stats = build_english_database(args.source, args.output)
    type_counts = df["doc_type"].value_counts().to_dict()
    total_chars = int(df["n_chars"].sum())
    print(
        f"Base de datos inglesa construida en {args.output.name}: "
        f"{stats['final_rows']} documentos ({df['date'].min().date()} a {df['date'].max().date()}), "
        f"{total_chars:,} caracteres."
    )
    print(
        f"  Archivos fuente: {stats['source_files']} | "
        f"Descartados (vacíos/erratas): {stats['skipped_invalid']} | "
        f"Duplicados eliminados: {stats['duplicates_removed']}"
    )
    print(f"  Por tipo: {type_counts}")


if __name__ == "__main__":
    main()
