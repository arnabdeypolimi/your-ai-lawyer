"""Rule eval: run the rental rules over the contract set and score them against expected.json.

No index and no LLM needed. Run:

    uv run python -m eval.run_rules            # prints precision, recall and every mismatch
    uv run python -m eval.run_rules --json out.json

Each contract in eval/contracts/<name>/ has `contract.txt` (passages separated by a blank line,
numbered from 1 in order) and `expected.json`:

    {"note": "...", "facts": {"deposit_months": 2, ...}, "flags": [{"rule": "lau.deposit", "passage": 9}]}

A rule finding is correct when its rule and passage match an expected flag. Precision is correct
findings / all findings; recall is matched flags / all flags. Expected facts are checked too.
"""

import argparse
import json
from pathlib import Path

from src.contract.rules import run_rules

CONTRACTS_DIR = Path(__file__).parent / "contracts"


def load_contract(path: Path) -> list[dict]:
    blocks = [b.strip() for b in (path / "contract.txt").read_text().split("\n\n") if b.strip()]
    return [{"id": i, "page": 1, "text": text} for i, text in enumerate(blocks, 1)]


def evaluate(contracts_dir: Path = CONTRACTS_DIR) -> dict:
    rows, tp, fp, fn, fact_errors = [], 0, 0, 0, []
    for path in sorted(p for p in contracts_dir.iterdir() if (p / "contract.txt").exists()):
        expected = json.loads((path / "expected.json").read_text())
        result = run_rules(load_contract(path), "en")
        got = {(f["rule"], f["passage"]) for f in result["findings"]}
        want = {(f["rule"], f["passage"]) for f in expected["flags"]}
        tp += len(got & want)
        fp += len(got - want)
        fn += len(want - got)
        for name, value in expected.get("facts", {}).items():
            actual = result["facts"].get(name, {}).get("value")
            if actual != value:
                fact_errors.append({"contract": path.name, "fact": name, "expected": value, "got": actual})
        rows.append({
            "contract": path.name,
            "false_positives": sorted(got - want),
            "missed": sorted(want - got),
            "unchecked": [n["rule"] for n in result["unchecked"] if n["rule"] != "lau"],
        })
    return {
        "precision": tp / (tp + fp) if tp + fp else 1.0,
        "recall": tp / (tp + fn) if tp + fn else 1.0,
        "true_positives": tp, "false_positives": fp, "missed": fn,
        "contracts": rows, "fact_errors": fact_errors,
    }


def main() -> None:
    parser = argparse.ArgumentParser(prog="run_rules")
    parser.add_argument("--json", help="also write the full report to this file")
    args = parser.parse_args()
    report = evaluate()
    print(f"Contracts: {len(report['contracts'])}")
    print(f"Precision: {report['precision']:.1%} ({report['true_positives']} correct, {report['false_positives']} wrong)")
    print(f"Recall:    {report['recall']:.1%} ({report['missed']} missed)")
    for row in report["contracts"]:
        if row["false_positives"] or row["missed"]:
            print(f"- {row['contract']}: wrong {row['false_positives']} missed {row['missed']}")
    for err in report["fact_errors"]:
        print(f"- {err['contract']}: fact {err['fact']} expected {err['expected']!r}, got {err['got']!r}")
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":
    main()
