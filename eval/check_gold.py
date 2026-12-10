"""Check every gold question against the raw law text.

Each item names the law and article that answer it and an `evidence` phrase that must
appear in that article's text (case- and accent-insensitive). Run:

    uv run python -m eval.check_gold            # exit 1 if any item fails
    uv run python -m eval.check_gold --suggest  # for failures, list articles containing the phrase
"""

import argparse
import json
import sys
import unicodedata
from functools import cache
from pathlib import Path

from src.compiler.parser import LawDocument, normalize_article_ref, parse_law

ROOT = Path(__file__).parents[1]
GOLD = Path(__file__).parent / "gold_questions.jsonl"


def fold(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower())
    return " ".join("".join(c for c in text if unicodedata.category(c) != "Mn").split())


@cache
def load_law(identifier: str) -> LawDocument | None:
    for path in (ROOT / "legalize-es").glob(f"*/{identifier}.md"):
        return parse_law(path)
    return None


def load_gold(path: Path = GOLD) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def check_item(item: dict) -> list[str]:
    """Problems with one gold item; empty when it is verified.

    The evidence phrase must be non-empty, appear in the expected article, and appear in no
    other article of that law (other than the item's other accepted answers), so a phrase
    common to many articles cannot verify the wrong one.
    """
    if not item.get("expected"):
        return ["no expected answer"]
    problems = []
    for exp in item["expected"]:
        if not str(exp.get("evidence", "")).strip():
            problems.append(f"{exp.get('identifier')} art. {exp.get('article')}: empty evidence")
            continue
        law = load_law(exp["identifier"])
        if law is None:
            problems.append(f"{exp['identifier']} not found in legalize-es")
            continue
        number = normalize_article_ref(exp["article"])
        texts = [f"{a.title}\n{a.text}" for a in law.articles if a.number == number]
        evidence = fold(exp["evidence"])
        if not texts:
            problems.append(f"{exp['identifier']} has no article {exp['article']!r}")
        elif not any(evidence in fold(t) for t in texts):
            problems.append(f"{exp['identifier']} art. {exp['article']} does not contain {exp['evidence']!r}")
        else:
            accepted = {normalize_article_ref(e["article"]) for e in item["expected"]
                        if e["identifier"] == exp["identifier"]}
            others = sorted({a.number for a in law.articles
                             if a.number not in accepted and evidence in fold(f"{a.title}\n{a.text}")})
            if others:
                problems.append(f"{exp['identifier']} evidence {exp['evidence']!r} also appears in art. "
                                f"{', '.join(others[:5])}; use a phrase unique to art. {exp['article']}")
    return problems


def suggest(exp: dict) -> list[str]:
    law = load_law(exp["identifier"])
    if law is None:
        return []
    return [f"{a.number}: {a.title[:70]}" for a in law.articles
            if fold(exp["evidence"]) in fold(f"{a.title}\n{a.text}")][:8]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--suggest", action="store_true")
    args = parser.parse_args()
    items = load_gold()
    ids = [i["id"] for i in items]
    failed = 0
    if len(ids) != len(set(ids)):
        print("duplicate ids"); failed += 1
    for item in items:
        problems = check_item(item)
        if problems:
            failed += 1
            print(f"FAIL {item['id']}: " + "; ".join(problems))
            if args.suggest:
                for exp in item["expected"]:
                    for line in suggest(exp):
                        print(f"     {exp['identifier']} {line}")
    print(f"{len(items) - failed}/{len(items)} gold items verified against the law text")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
