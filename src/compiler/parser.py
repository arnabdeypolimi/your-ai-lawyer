"""Parse raw law markdown files from legalize-* submodules."""

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import frontmatter


@dataclass
class Article:
    number: str  # canonical: "36", "54 bis", "213-1", "1.1-1", "da1", "dt38", "df1", "dd1"
    title: str
    text: str
    label: str = ""  # the heading as written, without its title: "Artículo ciento uno", "Disposición final única"
    kind: str = "article"  # "article" or "disposition"


@dataclass
class LawDocument:
    identifier: str
    title: str
    country: str
    rank: str
    publication_date: str
    last_updated: str
    status: str
    source: str
    department: str
    jurisdiction: str  # e.g. "es" or "es-ct"
    scope: str
    raw_path: Path
    body: str
    articles: list[Article] = field(default_factory=list)
    # Text that belongs to no article or disposition: preamble, chapter headings, annexes, signatures.
    unattached: list[str] = field(default_factory=list)


# --- Spanish number words ---------------------------------------------------------

def _fold(text: str) -> str:
    """Lowercase and strip accents."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


_CARDINALS = {
    "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
    "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
    "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiun": 21,
    "veintiuno": 21, "veintiuna": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24,
    "veinticinco": 25, "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29,
    "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80,
    "noventa": 90, "cien": 100, "ciento": 100, "doscientos": 200, "trescientos": 300,
    "cuatrocientos": 400, "quinientos": 500, "seiscientos": 600, "setecientos": 700,
    "ochocientos": 800, "novecientos": 900, "mil": 1000,
}

# Ordinals in masculine form; feminine (-a) forms are folded onto these.
_ORDINAL_UNITS = {
    "primero": 1, "primer": 1, "segundo": 2, "tercero": 3, "tercer": 3, "cuarto": 4, "quinto": 5,
    "sexto": 6, "septimo": 7, "setimo": 7, "octavo": 8, "noveno": 9, "nono": 9,
}
_ORDINAL_TENS = {
    "decimo": 10, "vigesimo": 20, "trigesimo": 30, "cuadragesimo": 40, "quincuagesimo": 50,
    "sexagesimo": 60, "septuagesimo": 70, "octogesimo": 80, "nonagesimo": 90, "centesimo": 100,
}
_ORDINALS = {
    **_ORDINAL_UNITS, **_ORDINAL_TENS, "unico": 1, "undecimo": 11, "duodecimo": 12,
}


def _word_value(word: str) -> int | None:
    word = _fold(word)
    if word in _CARDINALS:
        return _CARDINALS[word]
    masculine = word[:-1] + "o" if word.endswith("a") else word
    if masculine in _ORDINALS:
        return _ORDINALS[masculine]
    # Fused compound ordinals: "decimotercero", "vigesimoprimera".
    for prefix, tens in _ORDINAL_TENS.items():
        if masculine.startswith(prefix) and masculine != prefix:
            remainder = masculine[len(prefix):]
            # The joining "o" is sometimes elided: "decimoctavo" = "decimo" + "(o)ctavo".
            unit = _ORDINAL_UNITS.get(remainder) or _ORDINAL_UNITS.get("o" + remainder)
            if unit:
                return tens + unit
    return None


def spanish_number(words: str) -> int | None:
    """Value of a spelled Spanish cardinal or ordinal ("ciento uno", "vigésima primera"), else None."""
    tokens = words.split()
    if not tokens:
        return None
    total = 0
    for i, token in enumerate(tokens):
        if _fold(token) == "y" and 0 < i < len(tokens) - 1:
            continue
        value = _word_value(token)
        if value is None:
            return None
        total = max(total, 1) * 1000 if value == 1000 else total + value
    return total


def _take_number_words(text: str) -> tuple[int, str, str] | None:
    """Read the longest run of number words at the start of text: (value, words, rest)."""
    tokens = re.findall(r"\S+|\s+", text)
    words: list[str] = []
    consumed = 0
    best = None
    for tok in tokens:
        if tok.isspace():
            consumed += len(tok)
            continue
        bare = tok.rstrip(".:,;")
        if _fold(bare) == "y" or _word_value(bare) is not None:
            words.append(bare)
            consumed += len(bare)
            value = spanish_number(" ".join(words))
            if value is not None:
                best = (value, " ".join(words), text[consumed:])
            if bare != tok:  # punctuation ends the number
                break
        else:
            break
    return best


# --- Heading recognition ----------------------------------------------------------

_SUFFIXES = (
    "bis|ter|qu[aá]ter|quinquies|sexies|septies|octies|nonies|decies|undecies|duodecies|"
    "terdecies|qu[aá]terdecies|quindecies|sexdecies|septdecies|octodecies|novodecies|"
    "vicies|semel|sexvicies"
)
_ARTICLE_WORD = re.compile(r"^(Art[ií]culo|ART[IÍ]CULO|Art\.)\s+", re.IGNORECASE)
_DIGIT_NUMBER = re.compile(
    rf"^(\d+(?:[.\-]\d+)*)([a-z](?![\w]))?(?:\s*\.?\s*[ºª°])?(?:[\s.\-]*({_SUFFIXES})\b)?",
    re.IGNORECASE,
)
_WORD_SUFFIX = re.compile(rf"^[\s.\-]*({_SUFFIXES})\b", re.IGNORECASE)
_ROMAN = re.compile(r"^(?=[IVXL])(L?X{0,3})(IX|IV|V?I{0,3})\b")
_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50}


def _roman_value(numeral: str) -> int:
    total = 0
    for i, ch in enumerate(numeral):
        value = _ROMAN_VALUES[ch]
        nxt = _ROMAN_VALUES[numeral[i + 1]] if i + 1 < len(numeral) else 0
        total += -value if value < nxt else value
    return total
_DISPOSITION = re.compile(
    r"^Disposici[oó]n\s+(adicional|transitoria|final|derogatoria)\b", re.IGNORECASE
)
_DISPOSITION_CODES = {"adicional": "da", "transitoria": "dt", "final": "df", "derogatoria": "dd"}
_STRUCTURAL = re.compile(
    r"^(LIBRO|T[IÍ]TULO|CAP[IÍ]TULO|SECCI[OÓ]N|Secci[oó]n\s|SUBSECCI[OÓ]N|PARTE\b|ANEXO|Anexo\b|"
    r"ANEJO|Anejo\b|PRE[AÁ]MBULO|Pre[aá]mbulo$|EXPOSICI[OÓ]N DE MOTIVOS|Exposici[oó]n de motivos$|"
    r"DISPOSICIONES\s+(ADICIONALES|TRANSITORIAS|FINALES|DEROGATORIAS)|"
    r"Disposiciones\s+(adicionales|transitorias|finales|derogatorias)$|Dado en\b|DISPONGO|"
    r"[ÍI]NDICE$)"
)
_MAX_TITLE = 200
# Stored on every raw index doc; bump when parsing changes which articles a law has.
PARSER_VERSION = 2
QUOTE_SPAN = 60  # paragraphs an unclosed « may cover before it is ignored


def _clean_heading_line(line: str) -> str:
    """Drop markdown heading marks and bold/italic emphasis."""
    line = re.sub(r"^#{1,6}\s+", "", line.strip())
    return re.sub(r"\*\*|__", "", line).strip()


def _accepts_rest(rest: str) -> bool:
    """A heading's number is followed by nothing, punctuation, or a capitalised title."""
    if not rest.strip():
        return True
    if rest[0] in ".:-–—)":
        return True
    stripped = rest.lstrip()
    return rest[0].isspace() and (stripped[0].isupper() or stripped[0] in "«(\"")


def _split_title(rest: str) -> tuple[str, str]:
    """Return (title, leading_text) from what follows the heading number."""
    title = re.sub(r"^[\s.:\-–—]+", "", rest).strip()
    if len(title) > _MAX_TITLE:
        return "", title
    if title.endswith(".") and not title.endswith(".."):
        title = title[:-1].rstrip()
    return title, ""


def _match_article(line: str) -> tuple[str, str, str] | None:
    """(canonical number, label, rest) for an article heading line, else None."""
    word = _ARTICLE_WORD.match(line)
    if not word:
        return None
    after = line[word.end():]
    digits = _DIGIT_NUMBER.match(after)
    if digits:
        number = digits.group(1) + (digits.group(2) or "").lower()
        if digits.group(3):
            number += " " + _fold(digits.group(3))
        rest = after[digits.end():]
        label_end = word.end() + digits.end()
    else:
        spelled = _take_number_words(after)
        roman = _ROMAN.match(after) if not spelled else None
        if spelled:
            value, words, rest = spelled
        elif roman and roman.group(0):
            value, rest = _roman_value(roman.group(0)), after[roman.end():]
        else:
            return None
        number = str(value)
        suffix = _WORD_SUFFIX.match(rest)
        if suffix:
            number += " " + _fold(suffix.group(1))
            rest = rest[suffix.end():]
        label_end = len(line) - len(rest)
    if not _accepts_rest(rest):
        return None
    label = line[:label_end].rstrip(" .º°ª")
    return number, label, rest


def _match_disposition(line: str) -> tuple[str, str, str] | None:
    head = _DISPOSITION.match(line)
    if not head:
        return None
    code = _DISPOSITION_CODES[_fold(head.group(1))]
    after = line[head.end():]
    number, rest = "1", after
    digits = re.match(r"^\s+(\d+)\s*\.?\s*[ºª°]?", after)
    spelled = _take_number_words(after.lstrip()) if not digits else None
    if digits:
        number, rest = digits.group(1), after[digits.end():]
    elif spelled:
        number, rest = str(spelled[0]), spelled[2]
    suffix = _WORD_SUFFIX.match(rest)
    canonical = code + number
    if suffix:
        canonical += " " + _fold(suffix.group(1))
        rest = rest[suffix.end():]
    if not _accepts_rest(rest):
        return None
    label = line[: len(line) - len(rest)].rstrip(" .")
    return canonical, label, rest


def _match_heading(line: str) -> Article | None:
    clean = _clean_heading_line(line)
    if not clean or clean.startswith("«"):
        return None
    for kind, matcher in (("article", _match_article), ("disposition", _match_disposition)):
        hit = matcher(clean)
        if hit:
            number, label, rest = hit
            title, text = _split_title(rest)
            return Article(number=number, title=title, text=text, label=label, kind=kind)
    return None


def _is_structural(line: str) -> bool:
    stripped = line.strip()
    if re.match(r"^#{1,4}\s", stripped):
        return True
    clean = _clean_heading_line(stripped)
    return len(clean) < _MAX_TITLE and bool(_STRUCTURAL.match(clean))


# --- Parsing ------------------------------------------------------------------------

def _paragraphs(body: str) -> list[str]:
    """Split the body into paragraphs: blank-line separated, and every heading line on its own."""
    out: list[str] = []
    for block in re.split(r"\n\s*\n", body):
        current: list[str] = []
        for line in block.splitlines():
            if _match_heading(line) or _is_structural(line):
                if current:
                    out.append("\n".join(current))
                    current = []
                out.append(line)
            else:
                current.append(line)
        if current:
            out.append("\n".join(current))
    return [p.strip() for p in out if p.strip()]


def _extract_articles(body: str) -> tuple[list[Article], list[str]]:
    articles: list[Article] = []
    unattached: list[str] = []
    current: Article | None = None
    current_parts: list[str] = []

    def close() -> None:
        nonlocal current, current_parts
        if current is not None:
            current.text = "\n\n".join(current_parts).strip()
            articles.append(current)
        current, current_parts = None, []

    # Text quoted from another law (an amending law's «...» block) can contain its own
    # article and section headings. Track an open « across paragraphs and treat headings
    # inside it as body text. Quotes are sometimes never closed in the source, so a quote
    # stops counting after QUOTE_SPAN paragraphs or at a markdown heading (`#`), which the
    # consolidated texts only use for the law's own structure.
    quote_open_for = 0  # paragraphs since an unclosed « opened; 0 = not inside a quote

    for para in _paragraphs(body):
        first_line = para.splitlines()[0]
        if first_line.lstrip().startswith("#") and not first_line.lstrip("# ").startswith("«"):
            quote_open_for = 0
        in_quote = quote_open_for > 0
        heading = _match_heading(first_line) if "\n" not in para and not in_quote else None
        balance = para.count("«") - para.count("»")
        if balance > 0 and not in_quote:
            quote_open_for = 1
        elif in_quote:
            quote_open_for = 0 if balance < 0 or quote_open_for >= QUOTE_SPAN else quote_open_for + 1
        if in_quote and current is not None:
            current_parts.append(para)
            continue
        if heading:
            close()
            current = heading
            current_parts = [heading.text] if heading.text else []
            heading.text = ""
        elif _is_structural(first_line) and "\n" not in para:
            close()
            unattached.append(_clean_heading_line(para))
        elif current is not None:
            current_parts.append(para)
        elif para.startswith("# "):
            continue  # the law's title line; already in metadata
        else:
            unattached.append(para)
    close()
    return articles, unattached


def parse_law(path: Path) -> LawDocument:
    post = frontmatter.load(str(path))
    meta = post.metadata
    body = post.content

    # Derive jurisdiction: prefer explicit field, else infer from path parent dir name
    jurisdiction = meta.get("jurisdiction") or meta.get("country", "")
    parent = path.parent.name
    if parent and parent != path.parent.parent.name:
        jurisdiction = parent  # e.g. "es-ct"

    doc = LawDocument(
        identifier=meta.get("identifier", path.stem),
        title=meta.get("title", ""),
        country=meta.get("country", ""),
        rank=meta.get("rank", ""),
        publication_date=str(meta.get("publication_date", "")),
        last_updated=str(meta.get("last_updated", "")),
        status=meta.get("status", ""),
        source=meta.get("source", ""),
        department=meta.get("department", ""),
        jurisdiction=jurisdiction,
        scope=meta.get("scope", ""),
        raw_path=path,
        body=body,
    )

    doc.articles, doc.unattached = _extract_articles(body)
    return doc


def normalize_article_ref(ref: str) -> str:
    """Canonical article number for a citation as people write it.

    "Art. 36" -> "36", "54bis" -> "54 bis", "3.º" -> "3", "ciento uno" -> "101",
    "artículo único" -> "1", "disposición transitoria cuarta" -> "dt4", "DF1" -> "df1".
    Numbers like "36.1" or "1.1-1" are kept as written.
    """
    text = re.sub(r"\s+", " ", str(ref)).strip()
    text = re.sub(r"^art(?:[ií]culo)?\.?\s*(?=\d)", "Art. ", text, flags=re.IGNORECASE)
    short = re.match(rf"^(da|dt|df|dd)\s*(\d+)\s*[ºª°]?(?:\s*({_SUFFIXES}))?$", text, re.IGNORECASE)
    if short:
        return short.group(1).lower() + short.group(2) + (f" {_fold(short.group(3))}" if short.group(3) else "")
    heading = _match_heading(text)
    if heading is None and not _ARTICLE_WORD.match(text) and not _DISPOSITION.match(text):
        heading = _match_heading(f"Artículo {text}")
    if heading is None:
        return text.lower()
    return heading.number


def iter_laws(submodule_dir: Path, country: str | None = None) -> list[Path]:
    """Return all .md law files under submodule_dir, optionally filtered by country dir."""
    root = Path(submodule_dir)
    if country:
        dirs = [root / country]
        # also include regional dirs like es-ct, es-md
        dirs += sorted(root.glob(f"{country}-*"))
    else:
        dirs = [d for d in root.iterdir() if d.is_dir() and not d.name.startswith(".")]

    paths = []
    for d in dirs:
        if d.exists():
            paths.extend(sorted(d.glob("*.md")))
    return paths
