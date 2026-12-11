"""Download a prebuilt search index instead of building it with /index.

    uv run python -m src.indexer.fetch                 # latest release of this repository
    uv run python -m src.indexer.fetch --url <manifest URL or path> [--force]

Downloads the manifest <name>.json and each archive part it lists (GitHub limits a release asset to
2 GiB) from the same release, and checks every part's SHA-256 and the whole archive's. It then
unpacks the parts in one streaming pass into a staging folder under data/, checking each member, and
only at the end moves data/chroma into place.

- An existing data/chroma stops it unless --force, which moves it to data/chroma.old-<timestamp>.
- Existing files under knowledge/ are never overwritten: only missing notes are added, and the compile
  tracker (data/index.json, data/manifest.json) gets entries only for laws it does not know yet.
- Any failure before the final move leaves the repository unchanged; a failed move puts the old index
  back.
- The keyword (BM25) index is not shipped: it is rebuilt from the new data/chroma (about 2 minutes),
  so it always matches it.

Disk space: the parts (the compressed archive) plus the unpacked index, at the same time.
"""

import argparse
import hashlib
import json
import re
import shutil
import sys
import tarfile
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path, PurePosixPath

from rich.console import Console

ROOT = Path(__file__).parents[2]
RELEASE_URL = "https://github.com/arnabdeypolimi/your-ai-lawyer/releases/latest/download/index-es.json"
ALLOWED = ("data/chroma", "knowledge")
TRACKER_FILES = ("data/index.json", "data/manifest.json")

console = Console()


class FetchError(Exception):
    pass


def _download(url: str, dest: Path) -> str:
    """Copy or download `url` to `dest`; return the final URL after redirects."""
    if "://" not in url:
        shutil.copyfile(Path(url).expanduser(), dest)
        return url
    request = urllib.request.Request(url, headers={"User-Agent": "your-ai-lawyer-fetch"})
    with urllib.request.urlopen(request, timeout=60) as response, dest.open("wb") as out:
        total = int(response.headers.get("Content-Length") or 0)
        done = 0
        while block := response.read(1 << 20):
            out.write(block)
            done += len(block)
            if total and sys.stderr.isatty():
                sys.stderr.write(f"\r  {done / total:6.1%} of {total / 1e9:.2f} GB")
                sys.stderr.flush()
        final = response.geturl()
    if total and sys.stderr.isatty():
        sys.stderr.write("\n")
    return final


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _pin_release(url: str, opener=None) -> str:
    """Turn `.../releases/latest/download/<file>` into `.../releases/download/<tag>/<file>`.

    Only the first redirect is followed: GitHub then sends release assets on to a signed CDN address
    whose path cannot be used to find the other parts. Pinning the tag also keeps every part from the
    same release.
    """
    if "/releases/latest/download/" not in url:
        return url
    opener = opener or urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "your-ai-lawyer-fetch"})
    try:
        opener.open(request, timeout=60)
    except urllib.error.HTTPError as exc:
        location = exc.headers.get("Location", "") if exc.code in (301, 302, 303, 307, 308) else ""
        if "/releases/download/" in location:
            return urllib.parse.urljoin(url, location)
        if exc.code == 404:
            raise FetchError(f"No prebuilt index is published at {url} yet. Build it with /index instead.")
        raise
    return url


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _check_member(m: tarfile.TarInfo) -> None:
    name = m.name[2:] if m.name.startswith("./") else m.name
    parts = PurePosixPath(name).parts
    allowed = any(name == a or name.startswith(a + "/") for a in (*ALLOWED, *TRACKER_FILES))
    if name.startswith("/") or ".." in parts or not allowed:
        raise FetchError(f"Unexpected path in the archive: {m.name}")
    if m.issym() or m.islnk():
        raise FetchError(f"Links are not allowed in the archive: {m.name}")


class _Chain:
    """Read several files as one stream (the archive parts, in order), deleting each once read."""

    def __init__(self, paths: list[Path]):
        self._paths, self._file = list(paths), None

    def read(self, size: int = -1) -> bytes:
        while True:
            if self._file is None:
                if not self._paths:
                    return b""
                self._current = self._paths.pop(0)
                self._file = self._current.open("rb")
            data = self._file.read(size)
            if data:
                return data
            self._file.close()
            self._current.unlink()
            self._file = None


def _download_parts(url: str, tmp: Path) -> list[Path]:
    """Download the manifest and its parts into `tmp` and check every checksum."""
    manifest_path = tmp / "manifest.json"
    url = _pin_release(url)
    try:
        _download(url, manifest_path)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise FetchError(f"No prebuilt index is published at {url} yet. Build it with /index instead.")
        raise
    from src.store import COLLECTIONS
    try:
        manifest = json.loads(manifest_path.read_text())
        parts = [(Path(p["file"]).name, int(p["bytes"]), str(p["sha256"])) for p in manifest["parts"]]
        expected = str(manifest["sha256"])
        models = manifest.get("embedding_models") or {}
        old_models = {name: models.get(name, "") for name in COLLECTIONS}
    except (ValueError, KeyError, TypeError, AttributeError):
        raise FetchError(f"{url} is not an index manifest.")
    from src.indexer.embedding import MODEL_NAME
    old_models = {name: model for name, model in old_models.items() if model != MODEL_NAME}
    if old_models:
        # Checked before downloading: /index would refuse such an index and search would ignore its vectors.
        used = ", ".join(f"{name}: {model or 'ChromaDB default'}" for name, model in old_models.items())
        raise FetchError(f"The prebuilt index at {url} was built with another embedding model ({used}), "
                         f"not {MODEL_NAME}. Rebuild locally instead: uv run python -m src.indexer.embed --rebuild")
    # Parts come from the release the manifest was served from ("latest" resolved once), so a release
    # published during the download cannot mix two indexes.
    # Parts sit beside the manifest in the same release (the URL is pinned to a tag above). Never use
    # the address after redirects: for GitHub that is a signed CDN URL, not the release folder.
    base = url.rsplit("/", 1)[0] if "/" in url else "."
    whole, paths = hashlib.sha256(), []
    for name, size, digest in parts:
        local = tmp / name
        console.print(f"Downloading {name} ({size / 1e9:.2f} GB)", markup=False, highlight=False)
        _download(f"{base}/{name}", local)
        h = hashlib.sha256()
        with local.open("rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
                whole.update(block)
        if h.hexdigest() != digest:
            raise FetchError(f"Checksum mismatch in {name}: the download was damaged. Nothing was changed; "
                             "run the fetch again.")
        paths.append(local)
    if whole.hexdigest() != expected:
        raise FetchError("The parts do not form the archive the manifest describes. Nothing was changed.")
    return paths


def _unpack(paths: list[Path], staging: Path) -> None:
    """One streaming pass: check each member, then extract it."""
    try:
        with tarfile.open(fileobj=_Chain(paths), mode="r|gz") as tar:
            for member in tar:
                _check_member(member)
                tar.extract(member, staging, filter="data")
    except tarfile.TarError as exc:
        raise FetchError(f"Could not unpack the archive: {exc}. Nothing was changed.")


def _embedding_functions(value) -> list[dict]:
    """Every embedding-function entry ("embedding_function", "sparse_embedding_function", ...) in a
    parsed collection config, however deeply nested; a non-dict entry is returned as is, to be refused."""
    found = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key.endswith("embedding_function") and item is not None:
                found.append(item)
            found.extend(_embedding_functions(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(_embedding_functions(item))
    return found


def _allowed_embedding_function(ef) -> bool:
    """Fail closed: only our model, ChromaDB's local default, or an entry that names no function.

    ChromaDB builds the named function for every type except "legacy" (some code paths ignore the
    type), so any entry with a name must name an allowed function. Both allowed ones ignore their
    stored config, so it needs no check.
    """
    from src.indexer.embedding import MODEL_NAME
    if not isinstance(ef, dict):
        return False
    if "name" in ef:
        return ef["name"] in (MODEL_NAME, "default")
    return ef.get("type") in ("legacy", "unknown")


_TABLE_SQL = re.compile(r"CREATE\s+TABLE\s", re.IGNORECASE)
# The one virtual table ChromaDB creates, matched exactly: a free-form name pattern could swallow a
# different module ('"a"USING/**/evil(x USING fts5(').
_FTS_SQL = re.compile(r"CREATE VIRTUAL TABLE embedding_fulltext_search USING fts5\(")
_INDEX_SQL = re.compile(r"CREATE\s+(UNIQUE\s+)?INDEX\s", re.IGNORECASE)


def _plain_schema_object(kind: str, name: str, sql: str | None) -> bool:
    """A table, fts5 virtual table or index as ChromaDB creates it; fail closed on anything else.

    The SQL must start with the statement (no leading comment), so it cannot hide a trigger or view.
    """
    if kind == "index":
        return (sql is None and str(name).startswith("sqlite_autoindex_")) or bool(sql and _INDEX_SQL.match(sql))
    if kind == "table":
        return bool(sql and (_TABLE_SQL.match(sql) or _FTS_SQL.match(sql)))
    return False


# Pickle opcodes that only build plain data (dicts, lists, tuples, strings, numbers, bytes). Anything
# else can import and call code when unpickled (GLOBAL, STACK_GLOBAL, REDUCE, BUILD, INST, OBJ, ...).
_DATA_OPCODES = frozenset({
    "PROTO", "FRAME", "STOP", "MARK", "POP", "POP_MARK", "DUP",
    "NONE", "NEWTRUE", "NEWFALSE", "INT", "BININT", "BININT1", "BININT2", "LONG", "LONG1", "LONG4",
    "FLOAT", "BINFLOAT", "STRING", "BINSTRING", "SHORT_BINSTRING", "UNICODE", "BINUNICODE",
    "SHORT_BINUNICODE", "BINUNICODE8", "BINBYTES", "SHORT_BINBYTES", "BINBYTES8", "BYTEARRAY8",
    "EMPTY_DICT", "DICT", "SETITEM", "SETITEMS", "EMPTY_LIST", "LIST", "APPEND", "APPENDS",
    "EMPTY_TUPLE", "TUPLE", "TUPLE1", "TUPLE2", "TUPLE3", "EMPTY_SET", "ADDITEMS", "FROZENSET",
    "PUT", "BINPUT", "LONG_BINPUT", "MEMOIZE", "GET", "BINGET", "LONG_BINGET",
})


def _check_pickles(chroma_dir: Path) -> None:
    """Refuse pickle files that do more than build plain data.

    Each vector segment has an index_metadata.pickle. ChromaDB's Rust backend reads it as data, but
    its Python segment code still has a pickle.load path, which would run code from a crafted file.
    The files ChromaDB writes hold only dicts of strings and ints, so anything else is refused.
    """
    import pickletools
    for path in chroma_dir.rglob("*"):
        if not path.is_file() or not path.name.lower().endswith(".pickle"):
            continue
        try:
            for opcode, _, _ in pickletools.genops(path.read_bytes()):
                if opcode.name not in _DATA_OPCODES:
                    raise FetchError(f"{path.name} in the archive's index can run code when loaded "
                                     f"(pickle opcode {opcode.name}). It was not installed. Nothing was changed.")
        except FetchError:
            raise
        except Exception as exc:
            raise FetchError(f"{path.name} in the archive's index is not a readable pickle ({exc}). "
                             "It was not installed. Nothing was changed.")


def _check_embedding_functions(chroma_dir: Path) -> None:
    """Refuse an index whose collections record an embedding function other than the project's.

    ChromaDB rebuilds the embedding function stored in a collection's config when it opens it. A
    downloaded index naming another one could make opening it load remote model code or send every
    query to a remote API (see the ChromaDB code-injection advisories GHSA-f4j7-r4q5-qw2c and
    GHSA-36p7-vc44-83pf). The SQLite file is read directly, so nothing is built before the check.
    """
    import sqlite3
    from src.indexer.embedding import MODEL_NAME
    db = chroma_dir / "chroma.sqlite3"
    if not db.is_file():
        raise FetchError("The archive's data/chroma has no chroma.sqlite3. Nothing was changed.")
    # Only chroma.sqlite3 and segment folders at the top. A write-ahead log (chroma.sqlite3-wal/-shm)
    # is applied when ChromaDB opens the database, so the checked content could differ from what it
    # uses; names are compared ignoring case, as macOS file systems do. A packed index has none.
    extra = [p.name for p in chroma_dir.iterdir() if not p.is_dir() and p.name.lower() != "chroma.sqlite3"]
    if extra:
        raise FetchError(f"The archive's index has unexpected files ({', '.join(extra[:5])}), such as SQLite "
                         "journal files. It was not installed. Nothing was changed.")
    _check_pickles(chroma_dir)
    try:
        con = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)  # as_uri escapes #, ? and %
        try:
            # Only plain tables and indexes, as ChromaDB creates. A trigger fires when ChromaDB later
            # writes to its own database and could rewrite a config after this check; a view could show
            # this check other rows than ChromaDB uses. SQLite decides what an object is by parsing its
            # SQL, not by the type label, which a crafted file can set freely, so both are checked.
            odd = [f"{t} {n}" for t, n, sql in con.execute("SELECT type, name, sql FROM sqlite_master")
                   if not _plain_schema_object(t, n, sql)]
            if odd:
                raise FetchError(f"The archive's index contains SQLite objects ChromaDB does not create "
                                 f"({', '.join(odd[:5])}). It was not installed. Nothing was changed.")
            rows = con.execute("SELECT name, config_json_str, schema_str FROM collections").fetchall()
            # Not read for embedding functions by ChromaDB 1.5, but checked too in case a later version does.
            rows += [("embeddings_queue_config", raw, None) for (raw,) in
                     con.execute("SELECT config_json_str FROM embeddings_queue_config").fetchall()]
        finally:
            con.close()
    except sqlite3.Error as exc:
        raise FetchError(f"The archive's index could not be read ({exc}). Nothing was changed.")
    for name, *configs in rows:
        for raw in configs:
            try:
                parsed = json.loads(raw) if raw else {}
                found = _embedding_functions(parsed)
            except (ValueError, RecursionError):
                raise FetchError(f"Collection {name} in the archive has an unreadable config. Nothing was changed.")
            for ef in found:
                if not _allowed_embedding_function(ef):
                    shown = ef.get("name") if isinstance(ef, dict) else ef
                    raise FetchError(f"Collection {name} in the archive uses the embedding function "
                                     f"{shown!r}, not {MODEL_NAME}. It was not installed. Nothing was changed.")


def _merge_missing(src: Path, dest: Path) -> tuple[int, int]:
    """Move files from `src` that do not exist under `dest`; never overwrite. (added, kept)."""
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


def _merge_tracker(src: Path, dest: Path) -> int:
    """Add the tracker entries of `src` (a JSON object) whose keys `dest` does not have."""
    if not src.exists():
        return 0
    try:
        new = json.loads(src.read_text())
        old = json.loads(dest.read_text()) if dest.exists() else {}
    except ValueError:
        return 0
    missing = {k: v for k, v in new.items() if k not in old}
    if missing:
        dest.write_text(json.dumps({**old, **missing}, indent=2, ensure_ascii=False) + "\n")
    return len(missing)


def fetch(url: str, root: Path = ROOT, force: bool = False) -> Path:
    chroma = root / "data" / "chroma"
    if chroma.exists() and any(chroma.iterdir()) and not force:
        raise FetchError(f"{chroma} already exists. Use --force to move it aside and replace it.")
    (root / "data").mkdir(parents=True, exist_ok=True)
    # Downloads and staging live under data/ so the final move is a rename on the same disk, and so a
    # multi-GB download does not fill a small system temp folder.
    with tempfile.TemporaryDirectory(dir=root / "data", prefix=".fetch-") as tmp:
        tmp = Path(tmp)
        staging = tmp / "unpacked"
        _unpack(_download_parts(url, tmp), staging)
        if not (staging / "data" / "chroma").is_dir():
            raise FetchError("The archive has no data/chroma. Nothing was changed.")
        _check_embedding_functions(staging / "data" / "chroma")
        moved = None
        if chroma.exists():
            moved = chroma.with_name(f"chroma.old-{datetime.now():%Y%m%d-%H%M%S}")
            chroma.rename(moved)
        try:
            (staging / "data" / "chroma").rename(chroma)
        except OSError as exc:
            if moved is not None:
                moved.rename(chroma)
            raise FetchError(f"Could not move the new index into place ({exc}); the old index was kept.")
        # The keyword index belonged to the index just replaced; main() builds a new one.
        from src.indexer import keyword
        keyword.clear(root / "data" / "bm25")
        # Notes and tracker entries only once the index is in place, so a failed swap changes nothing.
        added, kept = _merge_missing(staging / "knowledge", root / "knowledge")
        tracked = sum(_merge_tracker(staging / f, root / f) for f in TRACKER_FILES)
    if moved is not None:
        console.print(f"Moved the old index to {moved}", markup=False, highlight=False)
    console.print(f"Compiled notes: {added} added, {kept} existing kept unchanged; tracker entries added: {tracked}.",
                  markup=False, highlight=False)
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
    from src.indexer import keyword
    from src.store import get_collections, open_chroma
    console.print("Building the keyword index (about 2 minutes)...", markup=False, highlight=False)
    try:
        compiled_col, raw_col = get_collections(open_chroma(chroma))
        n = keyword.build(raw_col, compiled_col=compiled_col)
    except Exception as exc:
        console.print(f"The index was installed in {chroma}, but building the keyword index failed: {exc}. "
                      "Retry with: uv run python -m src.indexer.embed --keyword-only",
                      style="red", markup=False, highlight=False, soft_wrap=True)
        sys.exit(1)
    console.print(f"Keyword index: {n} docs.", markup=False, highlight=False)
    console.print(f"Index ready in {chroma}. Try: /qa ¿Cuánto puede ser la fianza de un alquiler?",
                  markup=False, highlight=False)


if __name__ == "__main__":
    main()
