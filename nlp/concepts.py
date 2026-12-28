from dataclasses import dataclass
import re

ACCENT_MAP = {
    "a": "[aáàäâ]",
    "á": "[aáàäâ]",
    "e": "[eéèëê]",
    "é": "[eéèëê]",
    "i": "[iíìïî]",
    "í": "[iíìïî]",
    "o": "[oóòöô]",
    "ó": "[oóòöô]",
    "u": "[uúùüû]",
    "ú": "[uúùüû]",
    "ü": "[uúùüû]",
}


@dataclass(frozen=True)
class Concept:
    key: str
    label: str
    group: str
    patterns_es: tuple[str, ...]
    patterns_en: tuple[str, ...] = ()
    es_only_late: bool = False


CONCEPTS: tuple[Concept, ...] = (
    # 1. Ideología y sistema político
    Concept(
        key="revolucion",
        label="Revolución",
        group="Ideología",
        patterns_es=(r"revolucion\w*",),
        patterns_en=(r"revolution\w*",),
    ),
    Concept(
        key="socialismo_comunismo",
        label="Socialismo y comunismo",
        group="Ideología",
        patterns_es=(r"socialis\w*", r"comunis\w*", r"marxis\w*", r"leninis\w*"),
        patterns_en=(r"socialis\w*", r"communis\w*", r"marxis\w*", r"leninis\w*"),
    ),
    Concept(
        key="imperialismo",
        label="Imperialismo / Yanqui",
        group="Ideología",
        patterns_es=(r"imperialis\w*", r"yanqui\w*", r"yanki\w*"),
        patterns_en=(r"imperialis\w*", r"yankee\w*"),
    ),
    Concept(
        key="capitalismo_neolib",
        label="Capitalismo y neoliberalismo",
        group="Ideología",
        patterns_es=(r"capitalis\w*", r"neoliberal\w*"),
        patterns_en=(r"capitalis\w*", r"neoliberal\w*"),
    ),
    Concept(
        key="libertad",
        label="Libertad",
        group="Ideología",
        patterns_es=(r"libertad\w*",),
        patterns_en=(r"freedom\w*", r"libert(?:y|ies)"),
    ),
    Concept(
        key="democracia",
        label="Democracia",
        group="Ideología",
        patterns_es=(r"democra\w*",),
        patterns_en=(r"democra\w*",),
    ),
    Concept(
        key="patria_soberania",
        label="Patria y soberanía",
        group="Ideología",
        patterns_es=(r"patria", r"soberani\w*", r"independencia"),
        patterns_en=(r"homeland", r"fatherland", r"sovereignt\w*", r"independence"),
    ),
    # 2. Geopolítica y alianzas
    Concept(
        key="estados_unidos",
        label="Estados Unidos",
        group="Geopolítica",
        patterns_es=(r"estados\s+unidos", r"norteamerican\w*", r"estadounidens\w*", r"washington"),
        patterns_en=(r"united\s+states", r"u\.s\.(?:a\.)?", r"washington"),
    ),
    Concept(
        key="bloqueo_embargo",
        label="Bloqueo / Embargo",
        group="Geopolítica",
        patterns_es=(r"bloqueo\w*", r"(?<!sin\s)embargo\w*"),
        patterns_en=(r"blockade\w*", r"embargo\w*"),
    ),
    Concept(
        key="urss_bloque_socialista",
        label="URSS y campo socialista",
        group="Geopolítica",
        patterns_es=(
            r"urss",
            r"sovietic\w*",
            r"campo\s+socialista",
            r"paises\s+socialistas",
            r"rda",
            r"rusia",
        ),
        patterns_en=(
            r"ussr",
            r"soviet\w*",
            r"socialist\s+(?:bloc|camp|countries)",
            r"gdr",
            r"russia\w*",
        ),
    ),
    Concept(
        key="america_latina",
        label="América Latina y Caribe",
        group="Geopolítica",
        patterns_es=(
            r"america\s+latina",
            r"latinoameric\w*",
            r"caribe\w*",
            r"chile\w*",
            r"nicaragu\w*",
            r"el\s+salvador",
            r"granada",
            r"venezuel\w*",
        ),
        patterns_en=(
            r"latin\s+america\w*",
            r"caribbean",
            r"chile\w*",
            r"nicaragu\w*",
            r"el\s+salvador",
            r"grenada",
            r"venezuel\w*",
        ),
    ),
    Concept(
        key="internacionalismo_tercer_mundo",
        label="Internacionalismo y Tercer Mundo",
        group="Geopolítica",
        patterns_es=(
            r"internacionalis\w*",
            r"tercer\s+mundo",
            r"no\s+alineados",
            r"viet\s*nam\w*",
            r"angola\w*",
            r"africa\w*",
            r"solidaridad",
        ),
        patterns_en=(
            r"internationalis\w*",
            r"third\s+world",
            r"nonaligned",
            r"non-aligned",
            r"vietnam\w*",
            r"angola\w*",
            r"africa\w*",
            r"solidarity",
        ),
    ),
    # 3. Economía y modelo productivo
    Concept(
        key="reforma_agraria_campo",
        label="Reforma agraria y campo",
        group="Economía",
        patterns_es=(r"latifundi\w*", r"campesin\w*", r"agricult\w*", r"agrari\w*"),
        patterns_en=(r"latifundi\w*", r"peasant\w*", r"farmer\w*", r"agricultur\w*", r"agrarian"),
    ),
    Concept(
        key="azucar_zafra",
        label="Azúcar y zafra",
        group="Economía",
        patterns_es=(r"azucar\w*", r"caña", r"zafra\w*"),
        patterns_en=(r"sugar\w*", r"cane", r"zafra"),
    ),
    Concept(
        key="trabajo_obreros",
        label="Trabajo y clase obrera",
        group="Economía",
        patterns_es=(r"trabajo", r"trabajador\w*", r"obrer\w*", r"sindicat\w*"),
        patterns_en=(r"work", r"worker\w*", r"labor", r"labour", r"trade\s+union\w*"),
    ),
    Concept(
        key="deuda_fmi",
        label="Deuda externa y FMI/BM",
        group="Economía",
        patterns_es=(r"deuda\w*", r"fondo\s+monetario", r"fmi", r"banco\s+mundial"),
        patterns_en=(r"debt\w*", r"international\s+monetary\s+fund", r"imf", r"world\s+bank"),
    ),
    Concept(
        key="periodo_especial_energia",
        label="Período Especial y energía",
        group="Economía",
        patterns_es=(r"periodo\s+especial", r"combustible\w*", r"petroleo", r"energi\w*", r"electricidad"),
        patterns_en=(r"special\s+period", r"fuel\w*", r"oil", r"petroleum", r"energy", r"electricity"),
    ),
    Concept(
        key="turismo_divisas",
        label="Turismo y divisas",
        group="Economía",
        patterns_es=(r"turis\w*", r"hotel\w*", r"dolar\w*", r"divisa\w*"),
        patterns_en=(r"touris\w*", r"hotel\w*", r"dollar\w*", r"hard\s+currency"),
    ),
    # 4. Estado social y cultura
    Concept(
        key="educacion",
        label="Educación y escuelas",
        group="Sociedad",
        patterns_es=(r"educaci\w*", r"escuela\w*", r"maestr\w*", r"alfabetiz\w*", r"universidad\w*", r"profesor\w*"),
        patterns_en=(r"education\w*", r"school\w*", r"teacher\w*", r"literacy", r"universit\w*", r"professor\w*"),
    ),
    Concept(
        key="salud",
        label="Salud y medicina",
        group="Sociedad",
        patterns_es=(r"salud", r"medic\w*", r"hospital\w*", r"policlinic\w*", r"enfermer\w*"),
        patterns_en=(r"health", r"doctor\w*", r"medic\w*", r"hospital\w*", r"nurse\w*"),
    ),
    Concept(
        key="ciencia_tecnologia",
        label="Ciencia y biotecnología",
        group="Sociedad",
        patterns_es=(r"ciencia\w*", r"cientific\w*", r"investigaci\w*", r"biotecnolog\w*", r"tecnolog\w*"),
        patterns_en=(r"science\w*", r"scientif\w*", r"scientist\w*", r"research", r"biotechnolog\w*", r"technolog\w*"),
    ),
    Concept(
        key="juventud",
        label="Juventud y estudiantes",
        group="Sociedad",
        patterns_es=(r"joven\w*", r"juventud\w*", r"estudiant\w*", r"pioner\w*"),
        patterns_en=(r"youth\w*", r"young\s+people", r"student\w*", r"pioneer\w*"),
    ),
    Concept(
        key="mujeres",
        label="Mujeres",
        group="Sociedad",
        patterns_es=(r"mujer\w*", r"femenin\w*"),
        patterns_en=(r"wom[ae]n", r"female\w*"),
    ),
    # 5. Defensa, paz y conflicto
    Concept(
        key="defensa_guerra",
        label="Defensa, armas y guerra",
        group="Defensa",
        patterns_es=(r"guerra\w*", r"ejercito\w*", r"armas", r"milicia\w*", r"tropas", r"defensa"),
        patterns_en=(r"war\w*", r"army", r"armed\s+forces", r"weapons?", r"militia\w*", r"troops", r"defense"),
    ),
    Concept(
        key="paz_desarme",
        label="Paz y desarme nuclear",
        group="Defensa",
        patterns_es=(r"paz", r"desarme", r"nuclear\w*", r"carrera\s+armamentista"),
        patterns_en=(r"peace", r"disarmament", r"nuclear", r"arms\s+race"),
    ),
    Concept(
        key="terrorismo_exilio",
        label="Terrorismo y exilio/Miami",
        group="Defensa",
        patterns_es=(r"terroris\w*", r"mercenari\w*", r"mafia\w*", r"miami"),
        patterns_en=(r"terroris\w*", r"mercenar\w*", r"mafia\w*", r"miami"),
    ),
    # 6. Movilización y consignas
    Concept(
        key="pueblo_masas",
        label="Pueblo y masas",
        group="Movilización",
        patterns_es=(r"pueblo\w*", r"masas"),
        patterns_en=(r"people\w*", r"masses"),
    ),
    Concept(
        key="companeros",
        label="Compañeros / Comrades",
        group="Movilización",
        patterns_es=(r"compañer\w*",),
        patterns_en=(r"comrade\w*",),
    ),
    Concept(
        key="consignas",
        label="Consignas (Patria/Socialismo o Muerte)",
        group="Movilización",
        patterns_es=(r"patria\s+o\s+muerte", r"socialismo\s+o\s+muerte", r"venceremos"),
        patterns_en=(r"fatherland\s+or\s+death", r"homeland\s+or\s+death", r"socialism\s+or\s+death", r"we\s+(?:will|shall)\s+win"),
    ),
    # 7. Agenda global y tardía
    Concept(
        key="globalizacion",
        label="Globalización",
        group="Agenda global",
        patterns_es=(r"globalizaci\w*",),
        patterns_en=(r"globalization", r"globalisation"),
    ),
    Concept(
        key="medio_ambiente",
        label="Medio ambiente y clima",
        group="Agenda global",
        patterns_es=(r"medio\s+ambiente", r"ecolog\w*", r"climatic\w*", r"planeta", r"biocombustible\w*", r"etanol"),
        patterns_en=(r"environment\w*", r"ecolog\w*", r"climate", r"planet"),
    ),
    Concept(
        key="derechos_humanos",
        label="Derechos humanos",
        group="Agenda global",
        patterns_es=(r"derechos\s+humanos",),
        patterns_en=(r"human\s+rights",),
    ),
    Concept(
        key="religion_iglesia",
        label="Religión, Iglesia y Papa",
        group="Agenda global",
        patterns_es=(r"iglesia\w*", r"religi\w*", r"cristian\w*", r"catolic\w*", r"papa"),
        patterns_en=(r"church\w*", r"religi\w*", r"christian\w*", r"catholic\w*", r"pope"),
    ),
    # Solo tramo tardío en español (post-1996)
    Concept(
        key="batalla_de_ideas",
        label="Batalla de Ideas",
        group="Agenda tardía (ES)",
        patterns_es=(r"batalla\s+de\s+ideas", r"capital\s+humano", r"trabajadores\s+sociales", r"instructores\s+de\s+arte"),
        es_only_late=True,
    ),
    Concept(
        key="alba_chavez",
        label="Chávez / ALBA",
        group="Agenda tardía (ES)",
        patterns_es=(r"chavez", r"alba", r"bolivarian\w*"),
        es_only_late=True,
    ),
    Concept(
        key="iraq_posada",
        label="Iraq / Posada Carriles",
        group="Agenda tardía (ES)",
        patterns_es=(r"iraq\w*", r"irak\w*", r"posada\s+carriles"),
        es_only_late=True,
    ),
)

# Figuras clave (presidentes de EE. UU. y referentes políticos) para análisis específico
KEY_FIGURES: tuple[Concept, ...] = (
    Concept("kennedy", "Kennedy", "Presidentes EE. UU.", (r"kennedy",), (r"kennedy",)),
    Concept("nixon", "Nixon", "Presidentes EE. UU.", (r"nixon",), (r"nixon",)),
    Concept("carter", "Carter", "Presidentes EE. UU.", (r"carter",), (r"carter",)),
    Concept("reagan", "Reagan", "Presidentes EE. UU.", (r"reagan",), (r"reagan",)),
    Concept("clinton", "Clinton", "Presidentes EE. UU.", (r"clinton",), (r"clinton",)),
    Concept("bush", "Bush", "Presidentes EE. UU.", (r"bush",), (r"bush",)),
    Concept("marti", "José Martí", "Figuras históricas", (r"marti",), (r"marti",)),
    Concept("che", "Che Guevara", "Figuras históricas", (r"che", r"guevara"), (r"che", r"guevara")),
    Concept("lenin", "Lenin", "Figuras históricas", (r"lenin",), (r"lenin",)),
    Concept("gorbachov", "Gorbachov", "Figuras históricas", (r"gorbachov", r"gorbachev"), (r"gorbachev",)),
    Concept("allende", "Allende", "Figuras históricas", (r"allende",), (r"allende",)),
    Concept("chavez", "Hugo Chávez", "Figuras históricas", (r"chavez",), (r"chavez",)),
)


def _accentize_es_pattern(raw_pattern: str) -> str:
    """Expande vocales literales de un patrón regex español para aceptar tildes."""
    out: list[str] = []
    i = 0
    in_class = False
    while i < len(raw_pattern):
        ch = raw_pattern[i]
        if ch == "\\" and i + 1 < len(raw_pattern):
            out.append(raw_pattern[i : i + 2])
            i += 2
            continue
        if ch == "[":
            in_class = True
            out.append(ch)
        elif ch == "]":
            in_class = False
            out.append(ch)
        elif not in_class and ch.lower() in ACCENT_MAP:
            out.append(ACCENT_MAP[ch.lower()])
        else:
            out.append(ch)
        i += 1
    return "".join(out)


FOLD_ES_TABLE = str.maketrans(
    "áàäâéèëêíìïîóòöôúùüûÁÀÄÂÉÈËÊÍÌÏÎÓÒÖÔÚÙÜÛ",
    "aaaaeeeeiiiioooouuuuAAAAEEEEIIIIOOOOUUUU",
)


def fold_es_accents(text: str) -> str:
    """Plegado ultrarrápido de tildes en vocales (conservando la ñ)."""
    return text.translate(FOLD_ES_TABLE)


def compile_concept_pattern(
    patterns: tuple[str, ...],
    *,
    lang: str = "es",
    pre_folded: bool = False,
) -> re.Pattern[str] | None:
    """Compila una tupla de patrones de concepto con límites de palabra rápidos (\\b)."""
    if not patterns:
        return None
    expanded = []
    for pat in patterns:
        if pre_folded:
            p = pat.lower()
        else:
            p = _accentize_es_pattern(pat) if lang == "es" else pat
        # Usar \b cuando empieza/acaba en carácter de palabra para permitir optimización en C
        left = r"\b" if p[0].isalnum() else r"(?<!\w)"
        right = r"\b" if (p[-1].isalnum() or p.endswith(r"\w*")) else r"(?!\w)"
        expanded.append(f"{left}(?:{p}){right}")
    flags = 0 if pre_folded else re.IGNORECASE
    return re.compile("|".join(expanded), flags)


def compile_combined_concepts(
    concepts: tuple[Concept, ...],
    *,
    lang: str = "es",
) -> re.Pattern[str]:
    """Compila todos los conceptos en una única regex con grupos nombrados (1 sola pasada)."""
    groups = []
    for c in concepts:
        pats = c.patterns_es if lang == "es" else c.patterns_en
        if not pats:
            continue
        inner = "|".join(p.lower() for p in pats)
        groups.append(rf"(?P<{c.key}>(?<!\w)(?:{inner})(?!\w))")
    return re.compile("|".join(groups))
