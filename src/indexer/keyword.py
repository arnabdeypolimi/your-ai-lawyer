"""Keyword (BM25) index over the raw law chunks.

Built from the `raw_chunks` Chroma collection, so it always holds the same documents as the
vector index. Each document is scored as "<law title>\n<text>": an article on its own rarely
names its law ("Artículo 36. Fianza"), and the title carries the words people search with
("arrendamientos urbanos"). Text is lower-cased, stripped of Spanish stopwords and stemmed with
the Snowball Spanish stemmer.

Files in `data/bm25/`: the bm25s matrix and vocabulary, plus `docs.json` with each document's
Chroma id and the metadata search filters and ranks on.
"""

import json
import shutil
from pathlib import Path

import bm25s
import numpy as np
import Stemmer

ROOT = Path(__file__).parents[2]
BM25_DIR = ROOT / "data" / "bm25"
DOCS_FILE = "docs.json"
FORMAT_VERSION = 1
PAGE = 20000
META_FIELDS = ("identifier", "article_num", "country", "rank", "status")

_stemmer = Stemmer.Stemmer("spanish")


def tokenize(texts: list[str]):
    return bm25s.tokenize(texts, stopwords="es", stemmer=_stemmer, show_progress=False)


def doc_text(title: str, text: str) -> str:
    return f"{title}\n{text}" if title else text


def build(raw_col, out_dir: Path = BM25_DIR) -> int:
    """Index every document of the raw_chunks collection into out_dir; return the count.

    The index is written to a sibling folder and moved into place, so a crash or a search running
    meanwhile never sees a matrix from one build with ids from another. An empty collection
    removes any older index, which would point at documents that are gone.
    """
    ids: list[str] = []
    meta: dict[str, list[str]] = {f: [] for f in META_FIELDS}
    texts: list[str] = []
    total = raw_col.count()
    for offset in range(0, total, PAGE):
        page = raw_col.get(offset=offset, limit=PAGE, include=["documents", "metadatas"])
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


class KeywordIndex:
    def __init__(self, retriever: bm25s.BM25, docs: dict):
        self.retriever = retriever
        self.ids: list[str] = docs["ids"]
        self.meta = {f: docs[f] for f in META_FIELDS}

    @classmethod
    def load(cls, path: Path = BM25_DIR) -> "KeywordIndex | None":
        """The saved index, or None when it has not been built or is from another format version."""
        docs_path = path / DOCS_FILE
        if not docs_path.exists():
            return None
        docs = json.loads(docs_path.read_text())
        if docs.get("version") != FORMAT_VERSION:
            return None
        return cls(bm25s.BM25.load(str(path), mmap=True, show_progress=False), docs)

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

    def query(self, text: str, k: int, where: dict[str, str] | None = None) -> list[tuple[str, float, dict]]:
        """Top-k (chroma id, BM25 score, metadata) for one query; zero-score documents are left out."""
        tokens = tokenize([text])
        if not tokens.vocab:
            return []
        k = min(k, len(self.ids))
        mask = self.mask(where or {})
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
