"""Download a prebuilt search index instead of building it with /index.

    uv run python -m src.indexer.fetch                 # latest release of this repository
    uv run python -m src.indexer.fetch --url <archive URL or path> [--force]

Downloads <name>.tar.gz and its .sha256 file, checks the checksum, and unpacks data/chroma/ and
knowledge/ into the repository. An existing data/chroma is kept unless --force, which moves it to
data/chroma.old-<timestamp> (nothing is deleted).
"""

import argparse
import hashlib
import shutil
import sys
import tarfile
import tempfile
import urllib.request
from datetime import datetime
from pathlib import Path

from rich.console import Console

ROOT = Path(__file__).parents[2]
RELEASE_URL = "https://github.com/arnabdeypolimi/your-ai-lawyer/releases/latest/download/index-es.tar.gz"
ALLOWED = ("data/chroma", "knowledge")

console = Console()


class FetchError(Exception):
    pass


def _download(url: str, dest: Path) -> None:
    if "://" not in url:
        shutil.copyfile(Path(url).expanduser(), dest)
        return
    request = urllib.request.Request(url, headers={"User-Agent": "your-ai-lawyer-fetch"})
    with urllib.request.urlopen(request) as response, dest.open("wb") as out:
        total = int(response.headers.get("Content-Length") or 0)
        done = 0
        while block := response.read(1 << 20):
            out.write(block)
            done += len(block)
            if total:
                console.print(f"\r{done / total:5.1%} of {total / 1e9:.2f} GB", end="")
    console.print()


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _check_members(tar: tarfile.TarFile) -> None:
    for m in tar.getmembers():
        name = m.name.lstrip("./")
        if not any(name == a or name.startswith(a + "/") for a in ALLOWED) or ".." in Path(name).parts:
            raise FetchError(f"Unexpected path in the archive: {m.name}")
        if m.issym() or m.islnk():
            raise FetchError(f"Links are not allowed in the archive: {m.name}")


def fetch(url: str, root: Path = ROOT, force: bool = False) -> Path:
    chroma = root / "data" / "chroma"
    if chroma.exists() and any(chroma.iterdir()) and not force:
        raise FetchError(f"{chroma} already exists. Use --force to move it aside and replace it.")
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "index.tar.gz"
        checksum = Path(tmp) / "index.sha256"
        console.print(f"Downloading {url}", markup=False, highlight=False)
        _download(url, archive)
        _download(url + ".sha256", checksum)
        expected = checksum.read_text().split()[0].strip().lower()
        actual = _sha256(archive)
        if actual != expected:
            raise FetchError(f"Checksum mismatch: expected {expected}, got {actual}. Not unpacked.")
        with tarfile.open(archive, "r:gz") as tar:
            _check_members(tar)
            if chroma.exists():
                moved = chroma.with_name(f"chroma.old-{datetime.now():%Y%m%d-%H%M%S}")
                chroma.rename(moved)
                console.print(f"Moved the old index to {moved}", markup=False, highlight=False)
            tar.extractall(root, filter="data")
    return chroma


def main() -> None:
    parser = argparse.ArgumentParser(prog="fetch")
    parser.add_argument("--url", default=RELEASE_URL, help="archive URL or local path (its .sha256 must sit beside it)")
    parser.add_argument("--force", action="store_true", help="replace an existing data/chroma (moved aside, not deleted)")
    args = parser.parse_args()
    try:
        chroma = fetch(args.url, force=args.force)
    except (FetchError, OSError) as exc:
        console.print(str(exc), style="red", markup=False, highlight=False, soft_wrap=True)
        sys.exit(1)
    console.print(f"Index ready in {chroma}. Try: /qa ¿Cuánto puede ser la fianza de un alquiler?",
                  markup=False, highlight=False)


if __name__ == "__main__":
    main()
