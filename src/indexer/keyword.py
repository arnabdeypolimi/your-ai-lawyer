"""Keyword (BM25) index over the raw law chunks and the compiled notes.

Built from the `raw_chunks` and `compiled` Chroma collections, so it always holds the same documents
as the vector index (compiled notes are told apart by their `compiled:` id). Without the notes, a
note could only be found by vector search and would always lose the rank fusion to articles found by
both searches. Each document is scored as "<law title>\n<text>": an article on its own rarely
names its law ("Artículo 36. Fianza"), and the title carries the words people search with
("arrendamientos urbanos"). Text is lower-cased, stripped of Spanish stopwords and stemmed with
the Snowball Spanish stemmer.

Files in `data/bm25/`: the bm25s matrix and vocabulary, plus `docs.json` with each document's
Chroma id and the metadata search filters and ranks on.
"""

import json
import shutil
import time
from pathlib import Path

import bm25s
import numpy as np
import Stemmer

ROOT = Path(__file__).parents[2]
BM25_DIR = ROOT / "data" / "bm25"
DOCS_FILE = "docs.json"
FORMAT_VERSION = 2  # 2: compiled notes are indexed too
PAGE = 20000
LOAD_TRIES = 20  # a load that overlaps a rebuild's swap is retried, LOAD_WAIT seconds apart
LOAD_WAIT = 0.1
STALE_BUILD = 120  # seconds: an older staging folder is left over from a build that stopped
META_FIELDS = ("identifier", "article_num", "country", "rank", "status")

_stemmer = Stemmer.Stemmer("spanish")


def tokenize(texts: list[str]):
    return bm25s.tokenize(texts, stopwords="es", stemmer=_stemmer, show_progress=False)


def doc_text(title: str, text: str) -> str:
    return f"{title}\n{text}" if title else text


def clear(out_dir: Path = BM25_DIR) -> None:
    """Remove the index, e.g. when the collections it was built from are deleted or replaced.

    Search then falls back to vector search instead of ranking with documents that are gone.
    """
    shutil.rmtree(out_dir, ignore_errors=True)


class CorruptIndexError(RuntimeError):
    pass


def build(raw_col, out_dir: Path = BM25_DIR, compiled_col=None) -> int:
    """Index every document of the raw_chunks (and compiled) collections into out_dir; return the count.

    The index is written to a sibling folder and moved into place, so a crash never leaves a matrix
    from one build with ids from another; `KeywordIndex.load` retries a load that overlapped the
    swap. An empty collection removes any older index, which would point at documents that are gone.
    """
    ids: list[str] = []
    meta: dict[str, list[str]] = {f: [] for f in META_FIELDS}
    texts: list[str] = []
    for col in (raw_col, compiled_col):
        if col is None:
            continue
        for offset in range(0, col.count(), PAGE):
            page = col.get(offset=offset, limit=PAGE, include=["documents", "metadatas"])
            for doc_id, text, m in zip(page["ids"], page["documents"], page["metadatas"]):
                ids.append(doc_id)
                texts.append(doc_text(m.get("title", ""), text or ""))
                for f in META_FIELDS:
                    meta[f].append(str(m.get(f, "") or ""))
    if not ids:
        shutil.rmtree(out_dir, ignore_errors=True)
        return 0
    retriever = bm25s.BM25()
    retriever.index(tokenize(texts), show_progress=False)
    staging, old = out_dir.with_name(out_dir.name + ".new"), out_dir.with_name(out_dir.name + ".old")
    for d in (staging, old):
        shutil.rmtree(d, ignore_errors=True)
    staging.mkdir(parents=True)
    retriever.save(str(staging), show_progress=False)
    (staging / DOCS_FILE).write_text(json.dumps({"version": FORMAT_VERSION, "ids": ids, **meta}, ensure_ascii=False))
    if out_dir.exists():
        out_dir.rename(old)
    staging.rename(out_dir)
    shutil.rmtree(old, ignore_errors=True)
    return len(ids)


def _building(staging: Path) -> bool:
    """A build is writing `staging` now; a staging folder older than STALE_BUILD is a leftover."""
    try:
        return time.time() - staging.stat().st_mtime < STALE_BUILD
    except FileNotFoundError:
        return False


def _stamp(path: Path) -> tuple[int, int]:
    st = path.stat()
    return st.st_ino, st.st_mtime_ns


class KeywordIndex:
    def __init__(self, retriever: bm25s.BM25, docs: dict):
        self.retriever = retriever
        self.ids: list[str] = docs["ids"]
        self.meta = {f: docs[f] for f in META_FIELDS}
        self._raw = np.array([not i.startswith("compiled:") for i in self.ids], dtype=bool)

    @classmethod
    def load(cls, path: Path = BM25_DIR) -> "KeywordIndex | None":
        """The saved index, or None when it has not been built or is from another format version.

        `build` swaps a new index in with two renames. A load that reads ids from one build and the
        matrix from the next, or that falls between the renames, is detected and retried.
        """
        docs_path = path / DOCS_FILE
        swapping = path.with_name(path.name + ".new")
        for _ in range(LOAD_TRIES):
            try:
                before = _stamp(docs_path)
                docs = json.loads(docs_path.read_text())
                if docs.get("version") != FORMAT_VERSION:
                    return None
                retriever = bm25s.BM25.load(str(path), mmap=True, show_progress=False)
                if _stamp(docs_path) == before:
                    return cls(retriever, docs)
            except FileNotFoundError:
                if not swapping.exists() and not docs_path.exists():
                    return None  # not built (or removed), not mid-swap
            except ValueError:  # unreadable docs.json or matrix: a rebuild may be writing it
                pass
            time.sleep(LOAD_WAIT)
        if docs_path.exists() and not _building(swapping):
            # Nothing is rebuilding it, so a file is missing or damaged rather than mid-swap.
            raise CorruptIndexError(f"The keyword index in {path} is incomplete or damaged. Rebuild it: "
                                    "uv run python -m src.indexer.embed --keyword-only")
        raise RuntimeError(f"The keyword index in {path} kept changing while it was loaded; try again.")

    def __len__(self) -> int:
        return len(self.ids)

    def mask(self, where: dict[str, str]) -> np.ndarray | None:
        """1.0 for documents whose metadata equals every value in `where`, else 0.0."""
        if not where:
            return None
        keep = np.ones(len(self.ids), dtype=bool)
        for field, value in where.items():
            keep &= np.array(self.meta[field]) == value
        return keep.astype(np.float32)

    def query(self, text: str, k: int, where: dict[str, str] | None = None,
              raw_only: bool = False) -> list[tuple[str, float, dict]]:
        """Top-k (chroma id, BM25 score, metadata) for one query; zero-score documents are left out.

        raw_only leaves compiled notes out before ranking, so they take none of the k places.
        """
        tokens = tokenize([text])
        if not tokens.vocab:
            return []
        k = min(k, len(self.ids))
        mask = self.mask(where or {})
        if raw_only:
            mask = self._raw.astype(np.float32) if mask is None else mask * self._raw
        if mask is not None and not mask.any():
            return []
        docs, scores = self.retriever.retrieve(tokens, k=k, show_progress=False, weight_mask=mask)
        out = []
        for i, score in zip(docs[0], scores[0]):
            if score <= 0:
                continue
            i = int(i)
            out.append((self.ids[i], float(score), {f: self.meta[f][i] for f in META_FIELDS}))
        return out
