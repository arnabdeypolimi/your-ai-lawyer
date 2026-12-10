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


def is_our_summary(path: Path) -> bool:
    """True only for a summary this tool wrote; a user's own file of the same name is never touched."""
    try:
        with path.open(encoding="utf-8") as f:
            return f.readline().strip() == SUMMARY_MARKER
    except (OSError, UnicodeDecodeError):
        return False


def file_md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()
