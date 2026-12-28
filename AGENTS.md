# Proyecto Fidel Castro

Webapp en Flask (*Ecos del huracán Ruz, originario de Birán*) para buscar menciones en los discursos de Fidel Castro (1959–2008) y realizar análisis NLP sobre el corpus.

## Entorno y ejecución

- **Gestor de proyecto y dependencias:** `uv` (`pyproject.toml`, `.python-version`, `uv.lock`).
- **Instalar / sincronizar entorno:** `uv sync`
- **Arrancar la webapp:** `uv run flask run` (configurada en `.flaskenv` en `http://127.0.0.1:8006`).
- **Reconstruir la base de datos en español desde los HTML locales:** `uv run python fidel.py` (opcionalmente `--scrape` para refrescar `discursos.txt` desde `cuba.cu`).
- **Reconstruir la base de datos en inglés desde `DHCastro-master/`:** `uv run python fidel_en.py`.
- **Ejecutar el análisis NLP bilingüe y regenerar informe, CSVs y gráficas:** `uv run python -m nlp.analyze`.

## Estructura y base de datos

- `discursos_fidel.sqlite`: base de datos SQLite **ubicada en la misma carpeta raíz del proyecto** (junto a `app.py`).
  - Tabla `discursos_fidel` con **1.135 discursos** en español (`1959-01-01` a `2008-02-22`).
  - Columnas: `uris` (`TEXT`), `date` (`TIMESTAMP`), `filename` (`TEXT`), `texto` (`TEXT`), `titulo` (`TEXT`).
- `discursos_fidel_en.sqlite`: base de datos SQLite en inglés (LANIC/FBIS vía `DHCastro-master/TextCollection`, `1959-01-03` a `1996-10-04`).
  - Tabla `discursos_fidel_en` con **2.288 documentos** deduplicados y clasificados (`1.366 speech`, `474 interview`, `448 report_3p`).
  - Columnas: `date` (`TIMESTAMP`), `filename` (`TEXT`), `titulo` (`TEXT`), `doc_type` (`TEXT`), `texto` (`TEXT`), `n_chars` (`INTEGER`).
- `app.py`: aplicación Flask (`/`, `/results/<term>/`, `/results/<term>/export`, `/analisis`, `/analisis/figures/<filename>`, `/analisis/data/<filename>`).
- `templates/` y `static/css/styles.css`: interfaz con PicoCSS y Font Awesome (`base.html`, `biran.html`, `biran_results.html`, `biran_no_results.html`, `analisis.html`).
- `fidel.py` y `fidel_en.py`: scripts de limpieza y volcado a SQLite para los corpus en español e inglés.
- `nlp/`: utilidades, *stopwords* bilingües (`stopwords_es.txt`, `stopwords_corpus.txt`, `stopwords_en.txt`, `stopwords_corpus_en.txt`, `stopwords.py`), mapa de conceptos (`concepts.py`) y pipeline de análisis longitudinal (`analyze.py`).
- `analysis/`: resultados generados por `nlp/analyze.py` (`informe_nlp.md`, 11 CSVs en `analysis/data/` y 6 gráficas PNG en `analysis/figures/`).
- `discursos/` y `DHCastro-master/`: fuentes originales descargadas (`1.135` HTMLs de `cuba.cu` y `2.402` `.txt` de LANIC/FBIS).
- `discursos.txt` y `consultas_fidel`: listado de URLs descargadas y consultas SQL de prueba.

## Pasos

### Completados
- [x] Extraer los discursos y descargarlos (`discursos/`, 1.135 HTMLs)
- [x] Cargar los discursos (`fidel.py`)
- [x] Construir la base de datos SQLite (`discursos_fidel.sqlite` en la raíz del proyecto)
- [x] Inicializar el proyecto con `uv` (`pyproject.toml`, `.python-version`, `uv.lock`)
- [x] Corregir y completar la webapp en Flask/JavaScript (`app.py`, `templates/`, `static/css/styles.css`): ruta local a SQLite, `SECRET_KEY`, búsqueda segura/insensible a mayúsculas, tildes y `\xa0`, extractos resaltados seguros (`row.extract`), paginación `?page=`, gráfico de menciones reales por año, gestión de búsquedas guardadas/favoritos, compartir y exportación CSV/JSON
- [x] Completar la limpieza del corpus (`fidel.py` y `discursos_fidel.sqlite`) y retirar residuos (`fidel.db`, `discursos/discursos.txt`): recuperados 7 discursos truncados por `items[-1]`, decodificados escapes hex CP1252 (`f150197e.html`, `f030299e.html`), eliminadas cabeceras/separadores taquigráficos y normalizados `\xa0`, `\xad` y títulos
- [x] Definir las _stopwords_ en español (`nlp/stopwords_es.txt`, `nlp/stopwords_corpus.txt` y `nlp/stopwords.py`): 802 stopwords generales depuradas desde `Alir3z4/stop-words` + 108 específicas del corpus más filtro de acotaciones entre paréntesis
- [x] Limpiar, deduplicar, clasificar y cargar el corpus en inglés 1959–1996 (`fidel_en.py` → `discursos_fidel_en.sqlite`, 2.288 documentos: 1.366 `speech`, 474 `interview`, 448 `report_3p`) y añadir _stopwords_ en inglés (`nlp/stopwords_en.txt`: 357 + `nlp/stopwords_corpus_en.txt`: 170, más filtro de acotaciones FBIS `[...]`)
- [x] Definir los conceptos de interés bilingües (`nlp/concepts.py`: 36 conceptos en 8 bloques + 12 figuras clave, contemplando el corte de 1996 en inglés)
- [x] Realizar el análisis NLP longitudinal por décadas y contraste ES vs EN (`nlp/analyze.py` → `analysis/informe_nlp.md`, 11 CSVs en `analysis/data/` y 6 gráficas en `analysis/figures/`)
- [x] Integrar la pestaña `/analisis` en la webapp Flask (`app.py`, `templates/base.html`, `templates/analisis.html`, `static/css/styles.css`): navegación superior, KPIs, gráficas, tablas filtrables por bloque enlazadas al buscador, contraste ES vs EN, léxico distintivo y descarga directa de CSVs

### En curso / Pendientes
- *(Sin pasos pendientes en la hoja de ruta; posibles ampliaciones: buscador bilingüe sobre `discursos_fidel_en.sqlite` o comparador de dos términos en la misma gráfica)*
