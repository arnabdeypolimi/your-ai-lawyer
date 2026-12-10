"""CLI: run the rental rules over a contract that `extract` has read."""

import argparse
import json
import sys

from rich.console import Console

from src.config import get_language
from src.contract.paths import file_md5, resolve_pdf, review_dir
from src.contract.rules import run_rules

console = Console()


def _fail(message: str) -> None:
    console.print(message, style="red", markup=False, highlight=False, soft_wrap=True)
    sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(prog="rules")
    parser.add_argument("pdf")
    args = parser.parse_args()

    pdf = resolve_pdf(args.pdf)
    if not pdf.exists():
        _fail(f"File not found: {pdf}")
    passages_path = review_dir(pdf) / "passages.json"
    try:
        doc = json.loads(passages_path.read_text())
    except (OSError, ValueError):
        _fail(f"No readable review data for {pdf}. Run extract first.")
    if not isinstance(doc, dict) or doc.get("source_md5") != file_md5(pdf):
        _fail("The contract changed since it was read; run extract again.")
    result = run_rules(doc.get("passages") or [], get_language())
    out = review_dir(pdf) / "rules.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False))

    console.print("Facts read:", style="bold")
    for name, fact in result["facts"].items():
        console.print(f"- {name} = {fact['value']} (passage {fact['passage']}: \"{fact['quote']}\")",
                      markup=False, highlight=False, soft_wrap=True)
    console.print(f"Rule findings: {len(result['findings'])}", style="bold")
    for f in result["findings"]:
        cite = ", ".join(f"Art. {c['article']}" for c in f["citations"])
        console.print(f"- [{f['confidence']}] passage {f['passage']} {f['rule']} ({cite}): {f['issue']}",
                      markup=False, highlight=False, soft_wrap=True)
    if result["unchecked"]:
        console.print("Not checked:", style="bold")
        for n in result["unchecked"]:
            console.print(f"- {n['reason']}", markup=False, highlight=False, soft_wrap=True)
    console.print(f"Wrote {out}", markup=False, highlight=False, soft_wrap=True)


if __name__ == "__main__":
    main()
