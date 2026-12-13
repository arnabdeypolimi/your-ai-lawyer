"""Parse a CENDOJ judgment PDF into its header, sections, numbered legal grounds and cited laws.

CENDOJ PDFs start with a fixed header ("Roj: STS 6063/2025 - ECLI:ES:TS:2025:6063", "Órgano: ...",
"Fecha: 22/12/2025", ...) and then follow the usual structure of a Spanish judgment:

    ANTECEDENTES DE HECHO      (background; also HECHOS PROBADOS in labour cases)
    FUNDAMENTOS DE DERECHO     (legal grounds: PRIMERO.-, SEGUNDO.-, ... each with an optional title)
    FALLO / FALLAMOS / PARTE DISPOSITIVA   (the ruling)
    VOTO PARTICULAR            (dissent, optional)

A legal ground ("fundamento de derecho", FJ) is cited by its number: FJ 3 is TERCERO. A ground
heading is only accepted when its number is the next one expected, so an ordinal word starting a
line inside the text is not taken for a heading. Laws cited in the text ("art. 36.4 LAU",
"arts. 1091 y 1258 CC", "artículo 18 de la Ley de Arrendamientos Urbanos", "Real Decreto-ley
11/2020") are mapped to BOE identifiers through ALIASES and the titles of the national laws in
legalize-es (`LawResolver`); a citation that cannot be mapped keeps its text with no identifier.
"""

import re
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path

from src.compiler.parser import _fold, _word_value, normalize_article_ref

ROOT = Path(__file__).parents[2]
LAWS_DIR = ROOT / "legalize-es" / "es"

# Short names and long names used in judgments -> BOE identifier (checked against legalize-es/es).
ALIASES = {
    "lau": "BOE-A-1994-26003", "ley de arrendamientos urbanos": "BOE-A-1994-26003",
    "cc": "BOE-A-1889-4763", "codigo civil": "BOE-A-1889-4763",
    "lec": "BOE-A-2000-323", "ley de enjuiciamiento civil": "BOE-A-2000-323",
    "et": "BOE-A-2015-11430", "estatuto de los trabajadores": "BOE-A-2015-11430",
    "ce": "BOE-A-1978-31229", "constitucion": "BOE-A-1978-31229", "constitucion espanola": "BOE-A-1978-31229",
    "lopj": "BOE-A-1985-12666", "ley organica del poder judicial": "BOE-A-1985-12666",
    "ljca": "BOE-A-1998-16718", "ley de la jurisdiccion contencioso-administrativa": "BOE-A-1998-16718",
    "lgss": "BOE-A-2015-11724", "ley general de la seguridad social": "BOE-A-2015-11724",
    "trlgdcu": "BOE-A-2007-20555",
    "lph": "BOE-A-1960-10906", "ley de propiedad horizontal": "BOE-A-1960-10906",
    "cp": "BOE-A-1995-25444", "codigo penal": "BOE-A-1995-25444",
    "lecrim": "BOE-A-1882-6036", "ley de enjuiciamiento criminal": "BOE-A-1882-6036",
    "lpac": "BOE-A-2015-10565", "lrjsp": "BOE-A-2015-10566",
    "lrjs": "BOE-A-2011-15936", "ley reguladora de la jurisdiccion social": "BOE-A-2011-15936",
    "trlc": "BOE-A-2020-4859",
    # Catalan names of national laws (a Catalan letter cites them so)
    "constitucio": "BOE-A-1978-31229", "constitucio espanyola": "BOE-A-1978-31229",
    "llei d'arrendaments urbans": "BOE-A-1994-26003",
}

_HEADER_KEYS = {
    "id cendoj": "cendoj_id", "órgano": "court", "sede": "seat", "sección": "section", "fecha": "date",
    "nº de recurso": "appeal", "nº de resolución": "resolution", "procedimiento": "procedure",
    "ponente": "ponente", "tipo de resolución": "kind", "resoluciones del caso": "related",
}
# Section headings are matched in upper case only, as CENDOJ prints them: a wrapped line holding
# just "acuerdo." or "fallo." is text, not a heading.
_SECTIONS = [
    ("background", re.compile(r"^ANTECEDENTES\s+DE\s+HECHO\.?$")),
    ("facts", re.compile(r"^HECHOS\s+PROBADOS\.?$")),
    ("grounds", re.compile(r"^(FUNDAMENTOS\s+DE\s+DERECHO|FUNDAMENTOS\s+JUR[ÍI]DICOS|RAZONAMIENTOS\s+JUR[ÍI]DICOS)\.?$")),
    ("ruling", re.compile(r"^(F\s*A\s*L\s*L\s*O|F\s*A\s*L\s*L\s*A\s*M\s*O\s*S|PARTE\s+DISPOSITIVA|LA\s+SALA\s+ACUERDA|DISPONGO|ACUERDO)\s*[:.]?$")),
    ("dissent", re.compile(r"^VOTOS?\s+PARTICULAR(ES)?\b[^a-z]*$")),
]
_GROUND = re.compile(r"^(?P<ord>[A-Za-zÁÉÍÓÚáéíóú]+(?:\s+[A-Za-zÁÉÍÓÚáéíóú]+)?)\s*(?:\.\s*-|\.|-|:)\s*(?P<rest>.*)$")
_OUTCOMES = [  # first label whose pattern occurs in the ruling's opening; order matters
    # no \b at the end of the first: PDFs glue words ("Se estima parcialmenteel recurso")
    # single judges write in the first person ("Estimo", "Desestimo")
    ("partially upheld", r"\bestim(?:a|ar|amos|ando|o)\s+(?:en\s+)?(?:parte|parcialmente)"),
    # "no ha lugar a admitir" is an inadmission; "declarar no haber lugar al recurso" dismisses it
    ("not admitted", r"\binadmit(?:e|ir|imos|o)\b|\bno\s+(?:se\s+)?admit(?:e|ir|o)\b"
                     r"|\bno\s+ha(?:ber)?\s+lugar\s+a\s+(?:la\s+)?admi"),
    ("dismissed", r"\bdesestim(?:a|ar|amos|ando|o)\b|\bno\s+ha(?:ber)?\s+lugar\b"),
    ("admitted", r"\badmit(?:e|ir|imos|o)\b"),
    # "Ha lugar al recurso", "declarar haber lugar": upheld, unless "no" comes first
    ("upheld", r"\bestim(?:a|ar|amos|ando|o)\b|(?<!\bno\s)\bha(?:ber)?\s+lugar\b"),
    ("confirmed", r"\bconfirm(?:a|ar|amos|o)\b"),
    ("reversed", r"\brevoc(?:a|ar|amos|o)\b|\bcas(?:ar|amos)\b"),
]
_MAX_TITLE = 200
_NAME_GOES_ON = re.compile(r"[A-ZÁÉÍÓÚ]\w+\s+(?:de|del|de\s+la|de\s+los)\s+[A-ZÁÉÍÓÚ]")


@dataclass
class Ground:
    number: int
    label: str
    title: str
    text: str


@dataclass
class Citation:
    law: str  # as written: "LAU", "Ley 29/1994", "Código Civil"
    identifier: str  # BOE id, "" when it could not be mapped
    article: str  # canonical article number ("36", "54 bis"), "" for the whole law


@dataclass
class Judgment:
    roj: str = ""
    ecli: str = ""
    cendoj_id: str = ""
    court: str = ""
    seat: str = ""
    section: str = ""
    date: str = ""  # YYYY-MM-DD
    appeal: str = ""
    resolution: str = ""
    procedure: str = ""
    ponente: str = ""
    kind: str = ""
    related: list[str] = field(default_factory=list)
    outcome: str = ""
    background: str = ""
    facts: str = ""
    grounds: list[Ground] = field(default_factory=list)
    ruling: str = ""
    dissent: str = ""
    citations: list[Citation] = field(default_factory=list)

    def ground(self, number: int) -> Ground | None:
        return next((g for g in self.grounds if g.number == number), None)

    def to_dict(self) -> dict:
        return asdict(self)


_LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "\u00a0": " "})


def _ligatures(text: str) -> str:
    """PDF ligatures to letters. Not NFKC: that would also turn "º" into "o" ("Nº de Recurso")."""
    return text.translate(_LIGATURES)


def clean_lines(text: str) -> list[str]:
    """PDF text as lines, without the repeated 'JURISPRUDENCIA' banner and page numbers."""
    text = _ligatures(text)
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line == "JURISPRUDENCIA" or re.fullmatch(r"\d{1,3}", line):
            continue
        out.append(line)
    return out


# A numbered paragraph ("1.", "2.º-", "a)") or an ordinal heading ("SEGUNDO.-") starts a paragraph.
_PARA_START = re.compile(r"^(?:\d{1,2}\s*(?:\.º?|º)\s*-?\s*\S|[a-z]\)\s|[A-ZÁÉÍÓÚ]{4,}\s*\.\s*-)")


def _join(lines: list[str]) -> str:
    """Rejoin PDF-wrapped lines: a new paragraph after a line that ends a sentence."""
    paras: list[str] = []
    for line in lines:
        if paras and not re.search(r"[.:;»\"”)]$", paras[-1]) and not _PARA_START.match(line):
            paras[-1] += " " + line
        else:
            paras.append(line)
    return "\n\n".join(paras)


def _iso(date: str) -> str:
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", date.strip())
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else date.strip()


def _parse_header(lines: list[str], j: Judgment) -> int:
    """Fill the header fields; return the index of the first line after the header."""
    i = 0
    last = None  # the field the previous line filled

    def known(line: str) -> bool:
        key, sep, _ = line.partition(":")
        return bool(sep) and key.strip().lower() in _HEADER_KEYS

    while i < len(lines):
        line = lines[i]
        if m := re.match(r"Roj:\s*(.+?)\s*-\s*(ECLI:\S+)", line):
            j.roj, j.ecli = m.group(1).strip(), m.group(2).strip()
            i += 1
            continue
        key, sep, value = line.partition(":")
        name = _HEADER_KEYS.get(key.strip().lower()) if sep else None
        if not name:
            # a value wrapped onto the next line ("Recurso de casación para la unificación de" /
            # "doctrina"), recognised because header fields still follow it
            if last and last not in ("related", "date") and any(known(l) for l in lines[i + 1:i + 3]):
                setattr(j, last, f"{getattr(j, last)} {line.strip()}".strip())
                i += 1
                continue
            break
        last = name
        if name == "related":
            items = [value]
            while i + 1 < len(lines) and value.rstrip().endswith(","):
                i += 1
                value = lines[i]
                items.append(value)
            # One decision per line, each line but the last ending in a comma; an entry may hold
            # commas itself ("SJPI, Barcelona, núm. 36, 13-06-2024 (proc. 1416/2023),").
            j.related = [r.strip().rstrip(",").strip() for r in items if r.strip().rstrip(",").strip()]
        else:
            setattr(j, name, _iso(value) if name == "date" else value.strip())
        i += 1
    return i


def _section_of(line: str) -> str | None:
    for name, pattern in _SECTIONS:
        if pattern.match(line):
            return name
    return None


def _ordinal(words: str) -> int | None:
    tokens = words.split()
    if not tokens or len(tokens) > 2:
        return None
    values = [_word_value(t) for t in tokens]
    if any(v is None for v in values):
        return None
    if len(values) == 2:  # "vigésimo primero"
        return values[0] + values[1] if values[0] in (10, 20, 30) and values[1] < 10 else None
    return values[0]


def _split_grounds(lines: list[str]) -> tuple[str, list[Ground]]:
    """(text before the first ground, grounds) from the lines of the FUNDAMENTOS section."""
    grounds: list[Ground] = []
    intro: list[str] = []
    body: list[str] = []
    skip = 0
    upper: bool | None = None  # whether ground headings are all upper case, set by the first one
    for i, line in enumerate(lines):
        if skip:
            skip -= 1
            continue
        m = _GROUND.match(line)
        number = _ordinal(m.group("ord")) if m else None
        # Grounds keep the style of the first one: in a judgment headed "PRIMERO.-", a mixed-case
        # "Segundo.-" is a list inside a ground (the appellant's grounds of appeal), not FJ 2.
        style_ok = bool(m) and (m.group("ord").isupper() if upper else m.group("ord")[0].isupper())
        if number is not None and number == len(grounds) + 1 and style_ok:
            if upper is None:
                upper = m.group("ord").isupper()
            if grounds:
                grounds[-1].text = _join(body)
            rest = m.group("rest").strip()
            after = lines[i + 1:i + 3] + ["", ""]
            if _is_title(rest, after[0]):
                title, first = rest, ""
            elif _is_title(f"{rest} {after[0]}", after[1], wrapped=True):
                title, first, skip = f"{rest} {after[0]}", "", 1  # a title wrapped onto a second line
            else:
                title, first = "", rest
            grounds.append(Ground(number=number, label=m.group("ord").strip(), title=title, text=""))
            body = [first] if first else []
        elif grounds:
            body.append(line)
        else:
            intro.append(line)
    if grounds:
        grounds[-1].text = _join(body)
    for g in grounds:
        if not g.text and g.title:  # a one-sentence ground: its "title" is its text
            g.text, g.title = g.title, ""
    return _join(intro), grounds


# A line ending in a comma or a function word stops mid-phrase: wrapped text, never a title.
_WRAPPED_END = re.compile(r"(?:,|\b(?:a|al|de|del|el|la|las|los|lo|y|e|o|u|en|por|para|con|sin|que|se|su|sus|un|una|como))$", re.I)


def _is_title(rest: str, next_line: str, wrapped: bool = False) -> bool:
    """Is the rest of a ground's heading line a title ("Costas.") or the start of its text?

    Grounds without titles start their text on the heading line, and that text wraps: the next
    line continues the sentence, usually in lower case. A title is followed by a new paragraph
    (an upper-case start, "1.", "«"). A title wrapped onto a second line must end with a period.
    """
    if not rest or len(rest) > _MAX_TITLE or _WRAPPED_END.search(rest):
        return False
    starts_para = bool(_PARA_START.match(next_line)) or next_line[:1].isupper() or next_line[:1] in "«\"("
    if wrapped:
        return rest.endswith(".") and starts_para
    # A sentence can wrap inside a name ("…dictada por la Audiencia" / "Provincial de Madrid"):
    # a line ending in a capitalised word, followed by "Word de Word", continues that name.
    if (not rest.endswith((".", ":")) and re.search(r"\b[A-ZÁÉÍÓÚ]\w*$", rest)
            and _NAME_GOES_ON.match(next_line)):
        return False
    return starts_para


def _outcome(ruling: str) -> str:
    """The label of the ruling's first decision verb ("1.º Estimar ... 3.º Desestimar" -> upheld).

    At the same position the list order decides ("estimar parcialmente" before "estimar").
    """
    head = _fold(ruling[:600])
    found = [(m.start(), order, label) for order, (label, pattern) in enumerate(_OUTCOMES)
             if (m := re.search(pattern, head))]
    return min(found)[2] if found else ""


def parse_text(text: str, resolver: "LawResolver | None" = None) -> Judgment:
    lines = clean_lines(text)
    j = Judgment()
    start = _parse_header(lines, j)
    parts: dict[str, list[str]] = {}
    current = None
    body_lines = lines[start:]
    # An appeal judgment often quotes the lower court's FALLO in its ANTECEDENTES. When the text
    # has legal grounds, only a ruling heading after them is this judgment's ruling.
    has_grounds = any(_section_of(line) == "grounds" for line in body_lines)
    for line in body_lines:
        name = _section_of(line)
        if name == "ruling" and has_grounds and "grounds" not in parts:
            name = None
        if name and (name not in parts or name == "dissent"):
            current = name
            parts.setdefault(name, [])
            continue
        if current:
            parts[current].append(line)
    j.background = _join(parts.get("background", []))
    j.facts = _join(parts.get("facts", []))
    intro, j.grounds = _split_grounds(parts.get("grounds", []))
    if intro and not j.grounds:
        j.grounds = [Ground(number=0, label="", title="", text=intro)]  # no numbered grounds found
    j.ruling = _join(parts.get("ruling", []))
    j.dissent = _join(parts.get("dissent", []))
    j.outcome = _outcome(j.ruling)
    body = "\n".join([j.facts, *(f"{g.title}\n{g.text}" for g in j.grounds), j.ruling])
    j.citations = extract_citations(body, resolver or LawResolver())
    return j


def parse_pdf(path: Path, resolver: "LawResolver | None" = None) -> Judgment:
    from pypdf import PdfReader
    text = "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
    return parse_text(text, resolver)


# --- Cited laws -----------------------------------------------------------------------------------

_NUMBERED = (r"(?<![\w-])(?:Ley\s+Org[áa]nica|Llei\s+Org[àa]nica|L\.?\s?O\.|LO|"
             r"Real\s+Decreto[\s-]+[Ll]ey|Reial\s+Decret[\s-]+[Ll]lei|RD[\s-]?[Ll]ey|RDL|"
             r"Real\s+Decreto\s+Legislativo|Reial\s+Decret\s+Legislatiu|RD\s?Leg(?:islativo)?\.?|RDLeg|"
             r"Real\s+Decreto|Reial\s+Decret|RD|"
             r"Decreto[\s-]+[Ll]ey|Decreto\s+Legislativo|Ley|Llei)\s+\d{1,4}/\d{4}")
_ACCENTS = {"a": "[aá]", "e": "[eé]", "i": "[ií]", "o": "[oó]", "u": "[uúü]", "n": "[nñ]"}


def _accent_tolerant(alias: str) -> str:
    """ALIASES keys are folded ("codigo civil"); match them as written ("Código Civil")."""
    return "".join(_ACCENTS.get(c, re.escape(c)) for c in alias).replace("\\ ", r"\s+").replace(" ", r"\s+")


_ALIAS_ALT = "|".join(_accent_tolerant(a) for a in sorted(ALIASES, key=len, reverse=True))
_ART_NUM = r"\d+(?:\s*(?:bis|ter|qu[áa]ter|quinquies))?(?:\s*\.\s*\d+)*"
_ART_LIST = rf"{_ART_NUM}(?:\s*(?:,|y|e|i|o)\s*{_ART_NUM})*"
# Spanish and Catalan ("l'article 36 de la Constitució", "articles 36 i 37 de la Llei 29/1994")
_ARTICLE_CITE = re.compile(
    rf"\b(?:arts?\.|art[íi]culos?|articles?)\s*(?P<nums>{_ART_LIST})(?:\s*y\s+(?:ss|siguientes)\.?)?"
    rf"(?:\s*,?\s*(?:apartado|p[áa]rrafo|n[úu]mero)\s+[\wº]+)?"
    rf"\s*,?\s*(?:(?:de|del)\s+(?:la\s+|el\s+)?)?(?P<law>{_NUMBERED}|{_ALIAS_ALT})\b", re.I)
_LAW_ONLY = re.compile(rf"\b(?P<law>{_NUMBERED})\b", re.I)


_CATALAN_LAW_KINDS = [(r"^reial decret[\s-]+llei", "real decreto-ley"),
                      (r"^reial decret legislatiu", "real decreto legislativo"),
                      (r"^reial decret", "real decreto"), (r"^llei", "ley")]


def _law_key(name: str) -> str:
    """'Real Decreto-ley 11/2020' -> 'real decreto-ley 11/2020'; 'Código Civil' -> 'codigo civil'."""
    key = _fold(" ".join(name.split()))
    for catalan, spanish in _CATALAN_LAW_KINDS:  # "Reial Decret-llei 7/2019", "Llei Orgànica 1/2025"
        key = re.sub(catalan, spanish, key)
    key = re.sub(r"decreto[\s-]+ley", "decreto-ley", key)
    for short, full in ((r"rd[\s-]?ley|rdl", "real decreto-ley"), (r"rd\s?leg(?:islativo)?\.?|rdleg", "real decreto legislativo"),
                        (r"rd", "real decreto"), (r"l\.?\s?o\.|lo", "ley organica")):
        key = re.sub(rf"^(?:{short})(?=\s+\d)", full, key)
    return key


class LawResolver:
    """Maps a law as written in a judgment to its BOE identifier."""

    def __init__(self, laws_dir: Path = LAWS_DIR, numbered: dict[str, str] | None = None):
        self._laws_dir = laws_dir
        self._numbered = numbered

    def _load(self) -> dict[str, str]:
        found: dict[str, str | None] = {}
        if self._laws_dir.is_dir():
            for path in self._laws_dir.glob("*.md"):
                with path.open(encoding="utf-8") as fh:
                    head = [next(fh, "") for _ in range(12)]
                title = next((l.split(":", 1)[1].strip().strip('"') for l in head if l.startswith("title:")), "")
                if m := re.match(_NUMBERED, title, re.I):
                    key = _law_key(m.group(0))
                    found[key] = None if key in found and found[key] != path.stem else path.stem
        return {k: v for k, v in found.items() if v}  # a number shared by two laws is ambiguous

    def resolve(self, name: str) -> str:
        key = _law_key(name)
        if key in ALIASES:
            return ALIASES[key]
        if self._numbered is None:
            self._numbered = self._load()
        if m := re.match(r"rdl\s+(\d+/\d{4})$", _fold(" ".join(name.split()))):
            # "RDL" is written for both Real Decreto-ley and Real Decreto Legislativo (RDL 1/2020,
            # the TRLC): map it only when one of the two exists with that number.
            found = {self._numbered.get(f"{kind} {m.group(1)}", "")
                     for kind in ("real decreto-ley", "real decreto legislativo")} - {""}
            return found.pop() if len(found) == 1 else ""
        return self._numbered.get(key, "")


def extract_citations(text: str, resolver: LawResolver) -> list[Citation]:
    """Unique (law, article) citations in order of first appearance."""
    flat = " ".join(_ligatures(text).split())
    seen: dict[tuple[str, str], Citation] = {}
    spans = []
    for m in _ARTICLE_CITE.finditer(flat):
        law = m.group("law")
        ident = resolver.resolve(law)
        spans.append(m.span("law"))
        dotted = False
        singular = not re.match(r"arts\.|art[íi]culos|articles", m.group(0), re.I)
        for num in re.findall(_ART_NUM, m.group("nums")):
            parts = re.split(r"\s*\.\s*", num)
            if len(parts) > 1 and re.fullmatch(r"\d{1,2}", parts[0]) and re.fullmatch(r"\d{3}", parts[1]) \
                    and re.search(r"\d\.\d{3}(?!\d)", num):
                parts = [parts[0] + parts[1], *parts[2:]]  # "1.902" (Código Civil style) is article 1902
            if singular and dotted and len(parts) == 1:
                continue  # "art. 439.6 y 7": one article, so after a paragraph a bare number is another one
            dotted = len(parts) > 1
            main = parts[0]  # "36.4" -> article 36 (paragraph 4)
            article = normalize_article_ref(main) or main
            key = (ident or _law_key(law), article)
            seen.setdefault(key, Citation(law=" ".join(law.split()), identifier=ident, article=article))
    for m in _LAW_ONLY.finditer(flat):
        if any(a <= m.start() < b for a, b in spans):
            continue
        law = m.group("law")
        ident = resolver.resolve(law)
        key = (ident or _law_key(law), "")
        seen.setdefault(key, Citation(law=" ".join(law.split()), identifier=ident, article=""))
    return list(seen.values())


# --- Markdown ---------------------------------------------------------------------------------------

def to_markdown(j: Judgment, meta: dict | None = None) -> str:
    """The judgment as a note: YAML frontmatter, then the sections, one `### FJ N` per legal ground."""
    import yaml

    front = {k: v for k, v in j.to_dict().items()
             if k not in ("background", "facts", "grounds", "ruling", "dissent", "citations")}
    front["cited_laws"] = [f"{c.identifier or c.law}" + (f" art. {c.article}" if c.article else "")
                           for c in j.citations]
    front["grounds"] = len([g for g in j.grounds if g.number])
    front.update(meta or {})
    out = ["---", yaml.safe_dump(front, allow_unicode=True, sort_keys=False).strip(), "---", "",
           f"# {j.roj or 'Judgment'}" + (f" ({j.court}, {j.date})" if j.court else ""), ""]
    for heading, text in (("Antecedentes de hecho", j.background), ("Hechos probados", j.facts)):
        if text:
            out += [f"## {heading}", "", text, ""]
    if j.grounds:
        out += ["## Fundamentos de derecho", ""]
        for g in j.grounds:
            if g.number:
                out += [f"### FJ {g.number}. {g.label}" + (f". {g.title}" if g.title else ""), ""]
            out += [g.text, ""]
    for heading, text in (("Fallo", j.ruling), ("Voto particular", j.dissent)):
        if text:
            out += [f"## {heading}", "", text, ""]
    return "\n".join(out).rstrip() + "\n"
