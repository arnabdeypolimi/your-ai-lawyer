"""Semantic search over the legal knowledge base."""

import argparse
import sys
from pathlib import Path

import chromadb
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel

from src.indexer.keyword import BM25_DIR, DOCS_FILE
from src.store import embedding_model, get_collections, open_chroma
from src.query.links import law_url

ROOT = Path(__file__).parents[2]
CHROMA_DIR = ROOT / "data" / "chroma"

console = Console()


def _get_collections(client: chromadb.ClientAPI):
    return get_collections(client)


# Retrieval: keyword (BM25) and vector hits are merged by reciprocal-rank fusion, then scaled by
# a mild prior for primary, in-force law. Measured on eval/gold_questions.jsonl (eval/README.md).
RRF_K = 60
POOL = 50  # hits taken from each list before fusion

# How much the vector ranking counts next to BM25, by the embedding model recorded in the
# collection's metadata. A collection without one was built with ChromaDB's default English
# model, whose ranking of Spanish law made fused results worse than BM25 alone (article@10
# 0.48 -> 0.34), so it does not count.
DENSE_WEIGHTS: dict[str, float] = {"multilingual-e5-small": 1.0}

# Questions are usually answered by laws in force and by primary legislation rather than by
# orders or resolutions; a small prior lets those win close calls without hiding the rest.
RANK_WEIGHTS = {
    "constitucion": 1.0, "ley": 1.0, "ley_organica": 1.0, "ley_foral": 1.0,
    "real_decreto_legislativo": 1.0, "decreto_legislativo": 1.0,
    "real_decreto_ley": 0.9, "decreto_ley": 0.9, "real_decreto": 0.9, "decreto": 0.9, "reglamento": 0.9,
}
OTHER_RANK_WEIGHT = 0.75
NOT_IN_FORCE_WEIGHT = 0.7

_keyword_index = None  # (docs.json path, its stat stamp, loaded index or None)


def prior(meta: dict) -> float:
    weight = RANK_WEIGHTS.get(meta.get("rank", ""), OTHER_RANK_WEIGHT)
    if meta.get("status", "in_force") != "in_force":
        weight *= NOT_IN_FORCE_WEIGHT
    return weight


def dense_weight(collection) -> float:
    return DENSE_WEIGHTS.get(embedding_model(collection), 0.0)


def fuse(rankings: list[tuple[list[str], float]]) -> dict[str, float]:
    """Weighted reciprocal-rank fusion of ranked id lists."""
    scores: dict[str, float] = {}
    for ids, weight in rankings:
        if weight <= 0:
            continue
        for pos, doc_id in enumerate(ids):
            scores[doc_id] = scores.get(doc_id, 0.0) + weight / (RRF_K + pos + 1)
    return scores


def keyword_index():
    """The keyword index in BM25_DIR, or None; reloaded whenever it is rebuilt."""
    global _keyword_index
    from src.indexer.keyword import KeywordIndex
    docs = BM25_DIR / DOCS_FILE
    try:
        st = docs.stat()
    except FileNotFoundError:
        _keyword_index = None
        return None
    stamp = (st.st_ino, st.st_mtime_ns)
    if _keyword_index is None or _keyword_index[:2] != (docs, stamp):
        try:
            loaded = KeywordIndex.load(BM25_DIR)
        except RuntimeError as exc:  # CorruptIndexError, or a load that kept overlapping a rebuild
            console.print(f"[yellow]{escape(str(exc))} Searching by vectors only.[/yellow]")
            loaded = None
        _keyword_index = (docs, stamp, loaded)
    return _keyword_index[2]


def _result(kind: str, doc: str, meta: dict, score: float) -> dict:
    return {
        "type": kind,
        "identifier": meta["identifier"],
        "title": meta.get("title", ""),
        "country": meta.get("country", ""),
        "jurisdiction": meta.get("jurisdiction", ""),
        "rank": meta.get("rank", ""),
        "status": meta.get("status", ""),
        "last_updated": meta.get("last_updated", ""),
        "source_url": meta.get("source_url", ""),
        "source_path": meta.get("source_path", ""),
        "article_num": meta.get("article_num", "") if kind == "raw" else "",
        "article_label": meta.get("article_label", "") if kind == "raw" else "",
        "text": (doc or "")[:600],
        "score": score,
    }


def search(
    query: str,
    country: str | None = None,
    rank: str | None = None,
    n_results: int = 5,
    raw: bool = False,
) -> list[dict]:
    """Return search results as a list of dicts, best first, one per law and article."""
    if not CHROMA_DIR.exists():
        console.print("[red]Index not found. Run /index first.[/red]")
        sys.exit(1)

    client = open_chroma(CHROMA_DIR)
    compiled_col, raw_col = _get_collections(client)

    filters = {k: v for k, v in (("country", country), ("rank", rank)) if v}
    where: dict = {}
    if len(filters) == 2:
        where = {"$and": [{k: {"$eq": v}} for k, v in filters.items()]}
    elif filters:
        (k, v), = filters.items()
        where = {k: {"$eq": v}}

    pool = max(POOL, n_results * 5)
    found: dict[str, tuple[str, str, dict]] = {}  # doc id -> (kind, text, metadata)
    rankings: list[tuple[list[str], float]] = []

    def vector_hits(col, kind: str, weight: float) -> None:
        if weight <= 0 or col.count() == 0:
            return
        kwargs = {"query_texts": [query], "n_results": min(pool, col.count())}
        if where:
            kwargs["where"] = where
        res = col.query(**kwargs)
        for doc_id, doc, meta in zip(res["ids"][0], res["documents"][0], res["metadatas"][0]):
            found.setdefault(doc_id, (kind, doc, meta))
        rankings.append((res["ids"][0], weight))

    # With a keyword index, vectors count only from a model that helps on Spanish law (DENSE_WEIGHTS);
    # without one they are all there is.
    keywords = keyword_index()
    if not raw:
        vector_hits(compiled_col, "compiled", 1.0 if keywords is None else dense_weight(compiled_col))

    if keywords is None:
        if raw_col.count() > 0:
            console.print("[yellow]No keyword index, so results are from vector search only and much less "
                          "accurate. Build it: uv run python -m src.indexer.embed --keyword-only[/yellow]")
        vector_hits(raw_col, "raw", 1.0)
    else:
        vector_hits(raw_col, "raw", dense_weight(raw_col))
        # The keyword index holds compiled notes too (ids "compiled:..."); --raw leaves them out.
        hits = keywords.query(query, pool, filters, raw_only=raw)
        for kind, col in (("compiled", compiled_col), ("raw", raw_col)):
            missing = [doc_id for doc_id, _, _ in hits
                       if doc_id not in found and doc_id.startswith("compiled:") == (kind == "compiled")]
            if missing:
                got = col.get(ids=missing, include=["documents", "metadatas"])
                for doc_id, doc, meta in zip(got["ids"], got["documents"], got["metadatas"]):
                    found[doc_id] = (kind, doc, meta)
        rankings.append(([doc_id for doc_id, _, _ in hits if doc_id in found], 1.0))

    fused = fuse(rankings)
    results = [
        _result(found[doc_id][0], found[doc_id][1], found[doc_id][2], score * prior(found[doc_id][2]))
        for doc_id, score in fused.items()
    ]

    # Best first, one entry per law and article (a compiled note and its law's text outside any
    # article are different results).
    seen: dict[str, dict] = {}
    for r in sorted(results, key=lambda x: x["score"], reverse=True):
        key = f"{r['type']}:{r['identifier']}:{r['article_num']}"
        if key not in seen:
            seen[key] = r

    return list(seen.values())[:n_results]


def citation_suffix(result: dict) -> str:
    """", Artículo 36" or ", Disposición final única (df1)": the label, plus the citable number when the label hides it."""
    number = result.get("article_num", "")
    if not number:
        return ""
    label = result.get("article_label") or f"Art. {number}"
    return f", {label}" if number in label else f", {label} ({number})"


STATUS_LABELS = {
    "in_force": "in force",
    "repealed": "REPEALED",
    "expired": "EXPIRED",
    "annulled": "ANNULLED",
}


def status_text(result: dict) -> str:
    """"in force (consolidated text updated 2023-05-25)"; anything not in force is shown in red."""
    status = result.get("status", "")
    label = escape(STATUS_LABELS.get(status, status or "unknown"))
    if status != "in_force":
        label = f"[bold red]{label}[/bold red]"
    if result.get("last_updated"):
        label += f" (consolidated text updated {escape(str(result['last_updated']))})"
    return label


def print_results(results: list[dict]) -> None:
    if not results:
        console.print("[yellow]No results found.[/yellow]")
        return

    for i, r in enumerate(results, 1):
        # Law text and titles contain square brackets ("[sic]", "[/{sector}]") that rich would
        # read as markup, dropping text or raising MarkupError, so every value is escaped.
        citation = escape(f"[{r['identifier']}{citation_suffix(r)}]")
        header = f"{i}. {escape(r['title'][:65])} {citation}"
        body = (
            f"[dim]Rank:[/dim] {escape(str(r['rank']))}  "
            f"[dim]Jurisdiction:[/dim] {escape(str(r['jurisdiction']))}  "
            f"[dim]Score:[/dim] {r['score']:.4f}  "
            f"[dim]Status:[/dim] {status_text(r)}\n\n"
            f"{escape(r['text'].strip())}\n\n"
            f"[dim]Source: {escape(str(r['source_path']))}[/dim]"
        )
        url = law_url(r["identifier"], r.get("source_url", ""))
        if url:
            body += f"\n[dim]Official text: {escape(url)}[/dim]"
        console.print(Panel(body, title=header, border_style="blue"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Search the legal knowledge base")
    parser.add_argument("query", nargs="?", help="Search query")
    parser.add_argument("--country", help="Filter by country code")
    parser.add_argument("--rank", help="Filter by legal rank")
    parser.add_argument("--n", type=int, default=5, help="Number of results (default: 5)")
    parser.add_argument("--raw", action="store_true", help="Search raw chunks only")
    args = parser.parse_args()

    if not args.query:
        parser.print_help()
        sys.exit(1)

    results = search(args.query, country=args.country, rank=args.rank, n_results=args.n, raw=args.raw)
    print_results(results)


if __name__ == "__main__":
    main()
