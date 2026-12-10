"""Pack the search index and compiled notes into one archive for a GitHub release.

    uv run python scripts/pack_index.py [--out dist] [--name index-es]

Writes <out>/<name>.tar.gz, <name>.tar.gz.sha256 and <name>.json (what is inside). Stop any running
/index first: the archive is a copy of data/chroma as it is on disk. Upload the three files as
assets of a GitHub release; `uv run python -m src.indexer.fetch` downloads and checks them.
"""

import argparse
import hashlib
import json
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

from src.compiler.parser import PARSER_VERSION  # noqa: E402

CONTENTS = ("data/chroma", "knowledge")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def collection_counts(chroma_dir: Path) -> dict:
    import chromadb
    client = chromadb.PersistentClient(path=str(chroma_dir))
    return {c.name: c.count() for c in client.list_collections()}


def pack(root: Path, out_dir: Path, name: str) -> tuple[Path, dict]:
    missing = [c for c in CONTENTS if not (root / c).exists()]
    if missing:
        raise SystemExit(f"Nothing to pack: {', '.join(missing)} missing. Run /index first.")
    out_dir.mkdir(parents=True, exist_ok=True)
    archive = out_dir / f"{name}.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for item in CONTENTS:
            tar.add(root / item, arcname=item)
    digest = sha256(archive)
    (out_dir / f"{archive.name}.sha256").write_text(f"{digest}  {archive.name}\n")
    manifest = {
        "archive": archive.name,
        "sha256": digest,
        "bytes": archive.stat().st_size,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "parser_version": PARSER_VERSION,
        "collections": collection_counts(root / "data" / "chroma"),
        "contents": list(CONTENTS),
    }
    (out_dir / f"{name}.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return archive, manifest


def main() -> None:
    parser = argparse.ArgumentParser(prog="pack_index")
    parser.add_argument("--out", default="dist")
    parser.add_argument("--name", default="index-es")
    args = parser.parse_args()
    archive, manifest = pack(ROOT, ROOT / args.out, args.name)
    print(f"Wrote {archive} ({manifest['bytes'] / 1e9:.2f} GB), sha256 {manifest['sha256']}")
    print(f"Collections: {manifest['collections']}")


if __name__ == "__main__":
    main()
