from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path
import re
import unicodedata

NLP_DIR = Path(__file__).resolve().parent
STOPWORDS_ES_PATH = NLP_DIR / "stopwords_es.txt"
STOPWORDS_CORPUS_PATH = NLP_DIR / "stopwords_corpus.txt"
STOPWORDS_EN_PATH = NLP_DIR / "stopwords_en.txt"
STOPWORDS_CORPUS_EN_PATH = NLP_DIR / "stopwords_corpus_en.txt"

TOKEN_RE_ES = re.compile(r"[a-záéíóúüñ]+", re.IGNORECASE)
TOKEN_RE_EN = re.compile(r"[a-z]+", re.IGNORECASE)

# Acotaciones taquigráficas en español: (APLAUSOS), (RISAS),
# (EXCLAMACIONES DE: "¡VIVA!"), (DEL PÚBLICO LE DICEN ALGO), (OVACIÓN), etc.
STAGE_DIRECTION_ES_RE = re.compile(
    r"\(\s*(?:"
    r"aplausos|risas|exclamaciones|ovaci[oó]n|abucheos|ininteligible|"
    r"silbidos|pausa|aprobaci[oó]n|voces|coro|"
    r"(?:del\s+p[uú]blico\s+)?le\s+dicen\s+algo"
    r")[^()]{0,120}\)",
    re.IGNORECASE,
)

# Acotaciones y marcas de hablante/transcripción FBIS en inglés entre corchetes:
# [applause], [laughter], [passage indistinct], [Question], [Castro], [Reporter], etc.
STAGE_DIRECTION_EN_RE = re.compile(r"\[[^\[\]]{1,120}\]")


def strip_accents(text: str) -> str:
    """Elimina tildes de vocales conservando la ñ."""
    normalized = unicodedata.normalize("NFD", text)
    out = []
    for ch in normalized:
        if unicodedata.category(ch) == "Mn":
            # Conservar la virgulilla sobre la n (ñ / Ñ)
            if out and out[-1] in ("n", "N") and ch == "\u0303":
                out.append(ch)
            continue
        out.append(ch)
    return unicodedata.normalize("NFC", "".join(out))


@lru_cache(maxsize=8)
def load_word_list(path: Path) -> frozenset[str]:
    """Carga un archivo de stopwords ignorando líneas vacías y comentarios (#)."""
    words: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        word = line.strip().lower()
        if word and not word.startswith("#"):
            words.add(word)
    return frozenset(words)


def get_stopwords(
    *,
    lang: str = "es",
    include_corpus: bool = True,
    extra: Iterable[str] | None = None,
    accent_insensitive: bool = False,
) -> set[str]:
    """Devuelve el conjunto de stopwords ('es' o 'en'), incluyendo capa del corpus."""
    lang = lang.lower()
    if lang == "es":
        base_path, corpus_path = STOPWORDS_ES_PATH, STOPWORDS_CORPUS_PATH
    elif lang == "en":
        base_path, corpus_path = STOPWORDS_EN_PATH, STOPWORDS_CORPUS_EN_PATH
    else:
        raise ValueError(f"Idioma no soportado: {lang!r} (usa 'es' o 'en')")

    words = set(load_word_list(base_path))
    if include_corpus:
        words |= load_word_list(corpus_path)
    if extra:
        words |= {w.strip().lower() for w in extra if w and w.strip()}
    if accent_insensitive and lang == "es":
        words |= {strip_accents(w) for w in words}
    return words


def strip_stage_directions(text: str, *, lang: str = "es") -> str:
    """Elimina acotaciones taquigráficas (ES entre paréntesis; EN entre corchetes FBIS)."""
    if lang.lower() == "en":
        return STAGE_DIRECTION_EN_RE.sub(" ", text)
    return STAGE_DIRECTION_ES_RE.sub(" ", text)


def tokenize(
    text: str,
    *,
    lang: str = "es",
    remove_stopwords: bool = True,
    include_corpus: bool = True,
    strip_annotations: bool = True,
    min_len: int = 2,
    extra_stopwords: Iterable[str] | None = None,
) -> list[str]:
    """Tokeniza un texto en minúsculas filtrando acotaciones y stopwords."""
    lang = lang.lower()
    if strip_annotations:
        text = strip_stage_directions(text, lang=lang)

    token_re = TOKEN_RE_EN if lang == "en" else TOKEN_RE_ES
    tokens = [tok.lower() for tok in token_re.findall(text)]
    if min_len > 1:
        tokens = [tok for tok in tokens if len(tok) >= min_len]

    if not remove_stopwords:
        return tokens

    sw = get_stopwords(lang=lang, include_corpus=include_corpus, extra=extra_stopwords)
    return [tok for tok in tokens if tok not in sw]
