"""Where contract-review files live; hashing."""

import hashlib
from pathlib import Path


def resolve_pdf(arg: str) -> Path:
    return Path(arg).expanduser().resolve()


def review_dir(pdf: Path) -> Path:
    return pdf.parent / f"{pdf.stem}.review"


def reviewed_pdf(pdf: Path) -> Path:
    return pdf.parent / f"{pdf.stem}.reviewed.pdf"


SUMMARY_MARKER = "<!-- your-ai-lawyer: contract summary -->"


def summary_md(pdf: Path) -> Path:
    """Optional plain-language summary written in client mode. Its first line is SUMMARY_MARKER."""
    return pdf.parent / f"{pdf.stem}.summary.md"


def _starts_with(path: Path, marker: str) -> bool:
    try:
        with path.open(encoding="utf-8") as f:
            return f.readline().strip() == marker
    except (OSError, UnicodeDecodeError):
        return False


def is_our_summary(path: Path) -> bool:
    """True only for a summary this tool wrote; a user's own file of the same name is never touched."""
    return _starts_with(path, SUMMARY_MARKER)


LETTER_MARKER = "<!-- your-ai-lawyer: draft letter -->"


def letter_md(pdf: Path) -> Path:
    """Draft letter to the other party, written by `src.contract.letter`. Its first line is LETTER_MARKER."""
    return pdf.parent / f"{pdf.stem}.letter.md"


def letter_pdf(pdf: Path) -> Path:
    """The same letter as a PDF, ready to print or attach."""
    return pdf.parent / f"{pdf.stem}.letter.pdf"


def is_our_letter(path: Path) -> bool:
    return _starts_with(path, LETTER_MARKER)


def file_md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()
