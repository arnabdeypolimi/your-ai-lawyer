"""Deterministic contract rules: run them over a contract's passages and merge with Claude's findings.

CLI: `uv run python -m src.contract.rules <pdf>` prints the facts read, the rule findings and the
checks that could not run, and writes them to `<stem>.review/rules.json` for reference. `annotate`
runs the rules again from passages.json, so rules.json is never the source of truth.
"""

import re
from dataclasses import asdict
from datetime import date

from src.compiler.parser import normalize_article_ref
from src.contract.rules.base import Context, Unchecked
from src.contract.rules.facts import extract_facts, sentences
from src.contract.rules.lau import RULES, UNCHECKED_MESSAGES

ALL_RULES = list(RULES)
_LEASE = re.compile(r"arrend|alquiler|inquilin", re.IGNORECASE)
DISCLAIMER_4_2 = {
    "en": "Rule checks assume the LAU's mandatory rules apply; they do not detect dwellings over 300 m² "
          "or with an annual rent over 5.5 times the minimum wage (Art. 4.2 LAU).",
    "es": "Las reglas asumen que se aplican las normas imperativas de la LAU; no detectan viviendas de más "
          "de 300 m² o con renta anual superior a 5,5 veces el SMI (art. 4.2 LAU).",
}


def run_rules(passages: list[dict], language: str = "en", rules=None) -> dict:
    facts = extract_facts(passages)
    ctx = Context(passages=passages, facts=facts, language=language, sentences=sentences(passages))
    findings, notes = [], []
    looks_like_lease = any(_LEASE.search(s) for _, s in ctx.sentences)
    if ctx.fact("use") != "dwelling":
        if ctx.fact("use") is None and looks_like_lease:
            notes.append(Unchecked("lau", ctx.msg(UNCHECKED_MESSAGES["no_use"])))
    else:
        for rule in rules if rules is not None else ALL_RULES:
            for item in rule(ctx):
                (notes if isinstance(item, Unchecked) else findings).append(item)
        notes.append(Unchecked("lau", ctx.msg(DISCLAIMER_4_2)))
    return {
        "facts": {
            name: {"value": f.value.isoformat() if isinstance(f.value, date) else f.value,
                   "passage": f.passage, "quote": f.quote}
            for name, f in facts.items() if f.passage >= 0
        },
        "findings": findings,
        "unchecked": [asdict(n) for n in notes],
    }


def _cited(item: dict) -> set[tuple[str, str]]:
    return {(c["identifier"], normalize_article_ref(str(c["article"])))
            for c in item.get("citations") or [] if isinstance(c, dict) and c.get("article") and c.get("identifier")}


def merge(review: dict, rule_findings: list[dict]) -> dict:
    """Review with rule findings added. Claude's findings on the same passage citing the same law
    article as a rule finding are dropped as duplicates; the rule finding is kept."""
    taken = {(f["passage"], key) for f in rule_findings for key in _cited(f)}
    kept = [f for f in review.get("findings", [])
            if not any((f.get("passage"), key) in taken for key in _cited(f))]
    return {**review, "findings": [*rule_findings, *kept]}
