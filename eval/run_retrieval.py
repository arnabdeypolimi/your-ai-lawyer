"""Retrieval eval: does search return the law and article that answer each gold question?

Needs a built index (/index). No LLM involved. Run:

    uv run python -m eval.run_retrieval            # prints the score table
    uv run python -m eval.run_retrieval --json out.json --misses
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from src.store import open_chroma

import chromadb

from src.compiler.parser import normalize_article_ref
from src.query.search import CHROMA_DIR, search

from eval.check_gold import load_gold

KS = (1, 5, 10)


def rank_of(results: list[dict], expected: list[dict], with_article: bool) -> int | None:
    """1-based position of the first result matching any expected answer, else None."""
    wanted = {(e["identifier"], normalize_article_ref(e["article"]) if with_article else "") for e in expected}
    for pos, r in enumerate(results, 1):
        key = (r["identifier"], r.get("article_num", "") if with_article else "")
        if key in wanted:
            return pos
    return None


class IndexNotReady(Exception):
    pass


def check_index(items: list[dict]) -> list[str]:
    """Raise if the raw index is empty; return expected laws that are missing from it.

    A law missing from the index is a data gap, not a retrieval miss, so it is reported
    separately instead of being scored as a failure of search.
    """
    if not CHROMA_DIR.exists():
        raise IndexNotReady("Index not found. Run /index first.")
    client = open_chroma(CHROMA_DIR)
    names = {c.name for c in client.list_collections()}
    if "raw_chunks" not in names or client.get_collection("raw_chunks").count() == 0:
        raise IndexNotReady("The raw_chunks collection is empty. Run /index first.")
    raw = client.get_collection("raw_chunks")
    laws = sorted({e["identifier"] for i in items for e in i["expected"]})
    return [law for law in laws if not raw.get(where={"identifier": law}, limit=1, include=[])["ids"]]


def evaluate(items: list[dict], n: int = max(KS)) -> list[dict]:
    rows = []
    for item in items:
        results = search(item["question"], n_results=n, raw=True)
        rows.append({
            "id": item["id"],
            "area": item["area"],
            "law_rank": rank_of(results, item["expected"], with_article=False),
            "article_rank": rank_of(results, item["expected"], with_article=True),
            "top": [f"{r['identifier']}:{r.get('article_num', '')}" for r in results[:3]],
        })
    return rows


def score(rows: list[dict]) -> dict:
    def hits(field: str, k: int, subset: list[dict]) -> float:
        return sum(1 for r in subset if r[field] and r[field] <= k) / len(subset) if subset else 0.0

    by_area = defaultdict(list)
    for r in rows:
        by_area[r["area"]].append(r)
    table = {"all": rows, **by_area}
    return {
        name: {"n": len(subset),
               **{f"law@{k}": round(hits("law_rank", k, subset), 3) for k in KS},
               **{f"article@{k}": round(hits("article_rank", k, subset), 3) for k in KS}}
        for name, subset in table.items()
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", type=Path, help="write per-question rows and scores here")
    parser.add_argument("--misses", action="store_true", help="list questions whose article is not in the top 10")
    args = parser.parse_args()

    items = load_gold()
    try:
        missing = check_index(items)
    except IndexNotReady as exc:
        raise SystemExit(str(exc))
    if missing:
        print(f"Not scored, law not in the index: {', '.join(missing)}")
        items = [i for i in items if not any(e["identifier"] in missing for e in i["expected"])]
    rows = evaluate(items)
    scores = score(rows)
    header = f"{'area':<14}{'n':>4}" + "".join(f"{c:>12}" for c in [f"law@{k}" for k in KS] + [f"article@{k}" for k in KS])
    print(header)
    for name, s in scores.items():
        print(f"{name:<14}{s['n']:>4}" + "".join(f"{s[c]:>12.2f}" for c in header.split()[2:]))
    if args.misses:
        for r in rows:
            if not r["article_rank"]:
                print(f"miss {r['id']} ({r['area']}): law rank {r['law_rank']}, top: {', '.join(r['top'])}")
    if args.json:
        args.json.write_text(json.dumps({"scores": scores, "rows": rows}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
