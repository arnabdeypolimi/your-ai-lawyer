"""Render the draft letter's Markdown as an A4 PDF (Times, no extra dependency).

Only the Markdown that `letter.render` produces is understood: `**bold**`, `*italic*`, `\\*` for a
literal asterisk (user text is escaped that way), a line
break for a line ending in two spaces, numbered items (`1. `), bullets (`- `), lines indented by
three spaces (the body of a numbered claim) and blank lines between paragraphs.
"""

import re
import unicodedata
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

try:  # widths of the standard fonts, to wrap lines; pypdf is pinned, but stay usable without them
    from pypdf._codecs.core_font_metrics import CORE_FONT_METRICS
except ImportError:  # pragma: no cover
    CORE_FONT_METRICS = {}

CREATOR = "your-ai-lawyer: draft letter"
WIDTH, HEIGHT, MARGIN = 595.0, 842.0, 72.0
SIZE, LEADING, PARA_GAP, INDENT = 11.0, 14.5, 7.0, 18.0
FONTS = {"regular": ("F1", "Times-Roman"), "bold": ("F2", "Times-Bold"), "italic": ("F3", "Times-Italic")}

_INLINE = re.compile(r"(\*\*.+?\*\*|\*[^*\s](?:.*?[^*\s])?\*)")
_ITEM = re.compile(r"^(\d+\.|-)\s+(.*)$")


def _width(text: str, style: str) -> float:
    widths = getattr(CORE_FONT_METRICS.get(FONTS[style][1]), "character_widths", {})
    return sum(widths.get(ch, 500) for ch in text) * SIZE / 1000


_STAR = "\ue000"  # stands for an escaped asterisk while emphasis is parsed


def _runs(text: str) -> list[tuple[str, str]]:
    """Split `a **b** *c*` into (style, text) runs; `\\*` is a literal asterisk."""
    out = []
    for part in _INLINE.split(text.replace("\\*", _STAR)):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            style, part = "bold", part[2:-2]
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            style, part = "italic", part[1:-1]
        else:
            style = "regular"
        out.append((style, part.replace(_STAR, "*")))
    return out


def _split_wide(word: str, style: str, max_width: float) -> list[str]:
    """A token wider than the column (a long URL) in pieces that fit."""
    pieces, piece = [], ""
    for ch in word:
        if piece and _width(piece + ch, style) > max_width:
            pieces.append(piece)
            piece = ""
        piece += ch
    return pieces + [piece] if piece else pieces


def _wrap(text: str, max_width: float) -> list[list[tuple[str, str]]]:
    """Lines of (style, text) fitting max_width. A space between words is kept across a change of
    style ("devolver **dos**"), and a token wider than the line is split."""
    tokens: list[tuple[str, str, str]] = []  # style, word, what precedes it: "", "space" or "break"
    space = False
    for style, chunk in _runs(text):
        for piece in re.findall(r"\s+|\S+", chunk):
            if piece.isspace():
                space = True
                continue
            for i, part in enumerate(_split_wide(piece, style, max_width)):
                tokens.append((style, part, "break" if i else ("space" if space else "")))
                space = False
    lines, line, used = [], [], 0.0
    for style, word, before in tokens:
        glued = (" " if before == "space" else "") + word
        if line and (before == "break" or (before == "space" and used + _width(glued, style) > max_width)):
            lines.append(line)
            line, used = [], 0.0
        piece = glued if line else word
        line.append((style, piece))
        used += _width(piece, style)
    if line:
        lines.append(line)
    return lines


def _blocks(markdown: str) -> list[tuple[float, str, str]]:
    """(indent, label, text) per printed paragraph; text "" is a blank gap; label is "1." or "-"."""
    out: list[tuple[float, str, str]] = []
    para: list[str] = []

    def flush(indent: float = 0.0, label: str = "") -> None:
        if para:
            out.append((indent, label, " ".join(para)))
            para.clear()

    for raw in markdown.splitlines():
        if raw.strip().startswith("<!--"):
            continue
        if not raw.strip():
            flush()
            out.append((0.0, "", ""))
            continue
        indent = INDENT if raw.startswith("   ") else 0.0
        line = raw.strip()
        item = _ITEM.match(line) if not indent else None
        if item:
            flush()
            label = "•" if item.group(1) == "-" else item.group(1)
            out.append((INDENT, label, item.group(2)))
        elif raw.endswith("  "):  # hard line break: its own line, no gap after
            flush()
            out.append((indent, "", line))
        else:
            flush()
            out.append((indent, "", line))
    flush()
    return out


def _fits(ch: str) -> bool:
    try:
        ch.encode("cp1252")
        return True
    except UnicodeEncodeError:
        return False


def unprintable(text: str) -> set[str]:
    """Characters the PDF's standard fonts cannot print (anything outside Windows-1252)."""
    return {ch for ch in text if not ch.isspace() and not _fits(ch)}


def _plain(text: str) -> str:
    """Text the font can print: an unsupported letter becomes its base letter ("Ș" -> "S"), else "?"."""
    out = []
    for ch in text:
        if _fits(ch):
            out.append(ch)
            continue
        base = "".join(c for c in unicodedata.normalize("NFKD", ch) if not unicodedata.combining(c))
        base = {"Ł": "L", "ł": "l", "Đ": "D", "đ": "d"}.get(ch, base)
        out.append(base if base and all(_fits(c) for c in base) else "?")
    return "".join(out)


def _hex(text: str) -> str:
    return "<" + text.encode("cp1252", errors="replace").hex() + ">"


def write_pdf(markdown: str, out_path: Path) -> int:
    """Write the letter as a PDF; returns the number of pages."""
    markdown = _plain(markdown)
    pages: list[list[str]] = [[]]
    y = HEIGHT - MARGIN
    blank_run = 0

    def new_page() -> None:
        nonlocal y
        pages.append([])
        y = HEIGHT - MARGIN

    def put(x: float, line: list[tuple[str, str]]) -> None:
        ops = ["BT", f"1 0 0 1 {x:.2f} {y:.2f} Tm"]
        for style, word in line:
            ops.append(f"/{FONTS[style][0]} {SIZE:g} Tf {_hex(word)} Tj")
        ops.append("ET")
        pages[-1].append(" ".join(ops))

    for indent, label, text in _blocks(markdown):
        if not text:
            blank_run += 1
            if blank_run <= 2:  # two blank lines in a row leave room for the signature
                y -= PARA_GAP if blank_run == 1 else LEADING * 2
            continue
        blank_run = 0
        lines = _wrap(text, WIDTH - 2 * MARGIN - indent)
        for i, line in enumerate(lines):
            if y - LEADING < MARGIN:
                new_page()
            y -= LEADING
            if i == 0 and label:
                put(MARGIN, [("regular", label)])
            put(MARGIN + indent, line)

    writer = PdfWriter()
    for ops in pages:
        page = writer.add_blank_page(width=WIDTH, height=HEIGHT)
        fonts = DictionaryObject()
        for key, base in FONTS.values():
            fonts[NameObject(f"/{key}")] = DictionaryObject({
                NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject(f"/{base}"),
                NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
            })
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): fonts})
        stream = DecodedStreamObject()
        stream.set_data("\n".join(ops).encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    writer.add_metadata({"/Creator": CREATOR, "/Title": "Draft letter"})
    writer.write(str(out_path))
    return len(pages)


def is_our_pdf(path: Path) -> bool:
    """True only for a letter PDF this tool wrote; a user's own file of that name is never touched."""
    try:
        return (PdfReader(str(path)).metadata or {}).get("/Creator") == CREATOR
    except Exception:
        return False
