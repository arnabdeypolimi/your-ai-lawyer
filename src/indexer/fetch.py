"""Download a prebuilt search index instead of building it with /index.

    uv run python -m src.indexer.fetch                 # latest release of this repository
    uv run python -m src.indexer.fetch --url <archive URL or path> [--force]

Downloads the manifest <name>.json, then each archive part it lists (GitHub limits a release asset
to 2 GiB), checks every part's and the whole archive's SHA-256, and unpacks data/chroma/ and
knowledge/ into the repository. An existing data/chroma is kept unless --force, which moves it to
data/chroma.old-<timestamp>. Existing files under knowledge/ are never overwritten: only notes that
are missing are added. Everything is unpacked into a staging folder first, so a failed download or
unpacking leaves the repository as it was.
"""

import argparse
import hashlib
import json
import shutil
import sys
import tarfile
import tempfile
import urllib.request
from datetime import datetime
from pathlib import Path

from rich.console import Console

ROOT = Path(__file__).parents[2]
RELEASE_URL = "https://github.com/arnabdeypolimi/your-ai-lawyer/releases/latest/download/index-es.json"
ALLOWED = ("data/chroma", "knowledge")

console = Console()


class FetchError(Exception):
    pass


def _download(url: str, dest: Path) -> None:
    if "://" not in url:
        shutil.copyfile(Path(url).expanduser(), dest)
        return
    request = urllib.request.Request(url, headers={"User-Agent": "your-ai-lawyer-fetch"})
    with urllib.request.urlopen(request, timeout=60) as response, dest.open("wb") as out:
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


def _download_archive(url: str, tmp: Path) -> Path:
    """Download the manifest and its parts into `tmp`, check every checksum, return the joined archive."""
    manifest_path = tmp / "manifest.json"
    _download(url, manifest_path)
    try:
        manifest = json.loads(manifest_path.read_text())
        parts = [(Path(p["file"]).name, int(p["bytes"]), str(p["sha256"])) for p in manifest["parts"]]
        expected = str(manifest["sha256"])
    except (ValueError, KeyError, TypeError):
        raise FetchError(f"{url} is not an index manifest.")
    base = url.rsplit("/", 1)[0] if "/" in url else "."
    archive = tmp / "index.tar.gz"
    with archive.open("wb") as out:
        for name, size, digest in parts:
            local = tmp / name
            console.print(f"Downloading {name} ({size / 1e9:.2f} GB)", markup=False, highlight=False)
            _download(f"{base}/{name}", local)
            if _sha256(local) != digest:
                raise FetchError(f"Checksum mismatch in {name}. Nothing was changed; run the fetch again.")
            with local.open("rb") as f:
                shutil.copyfileobj(f, out)
            local.unlink()
    actual = _sha256(archive)
    if actual != expected:
        raise FetchError(f"Checksum mismatch: expected {expected}, got {actual}. Nothing was changed.")
    return archive


def _merge_missing(src: Path, dest: Path) -> tuple[int, int]:
    """Copy files from `src` that do not exist under `dest`; never overwrite. (added, kept)."""
    added = kept = 0
    if not src.is_dir():
        return 0, 0
    for path in sorted(src.rglob("*")):
        if not path.is_file():
            continue
        target = dest / path.relative_to(src)
        if target.exists():
            kept += 1
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), target)
        added += 1
    return added, kept


def fetch(url: str, root: Path = ROOT, force: bool = False) -> Path:
    chroma = root / "data" / "chroma"
    if chroma.exists() and any(chroma.iterdir()) and not force:
        raise FetchError(f"{chroma} already exists. Use --force to move it aside and replace it.")
    (root / "data").mkdir(parents=True, exist_ok=True)
    # Downloads and staging live under data/ so the final move is a rename on the same disk, and so a
    # 6 GB download does not fill a small system temp folder.
    with tempfile.TemporaryDirectory(dir=root / "data", prefix=".fetch-") as tmp:
        tmp = Path(tmp)
        archive = _download_archive(url, tmp)
        staging = tmp / "unpacked"
        try:
            with tarfile.open(archive, "r:gz") as tar:
                _check_members(tar)
                tar.extractall(staging, filter="data")
        except tarfile.TarError as exc:
            raise FetchError(f"Could not unpack the archive: {exc}. Nothing was changed.")
        if not (staging / "data" / "chroma").is_dir():
            raise FetchError("The archive has no data/chroma. Nothing was changed.")
        if chroma.exists():
            moved = chroma.with_name(f"chroma.old-{datetime.now():%Y%m%d-%H%M%S}")
            chroma.rename(moved)
            console.print(f"Moved the old index to {moved}", markup=False, highlight=False)
        (staging / "data" / "chroma").rename(chroma)
        added, kept = _merge_missing(staging / "knowledge", root / "knowledge")
        console.print(f"Compiled notes: {added} added, {kept} existing kept unchanged.", markup=False, highlight=False)
    return chroma


def main() -> None:
    parser = argparse.ArgumentParser(prog="fetch")
    parser.add_argument("--url", default=RELEASE_URL, help="manifest URL or local path (the parts must sit beside it)")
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
