"""Building blocks for deterministic contract rules.

A rule is a function that takes a `Context` (the passages, the facts read from them and the output
language) and returns a list of findings in the `findings.json` shape and `Unchecked` notes. A rule
that lacks a fact it needs returns an `Unchecked` note, never a finding: nothing is guessed.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Callable

LAU = "BOE-A-1994-26003"
LAU_TITLE = "Ley 29/1994, de 24 de noviembre, de Arrendamientos Urbanos"

# In-force dates of the LAU reforms the rules depend on. Source: legalize-es git history of
# es/BOE-A-1994-26003.md, checked 2026-12-10 (see docs/rules/lau.md).
LEY_4_2013 = date(2013, 6, 6)      # BOE-A-2013-5941: Art. 11 withdrawal after six months
RDL_21_2018 = date(2018, 12, 19)   # BOE-A-2018-17293: repealed 2019-01-24
RDL_7_2019 = date(2019, 3, 6)      # BOE-A-2019-3108: Arts. 9, 18, 20, 36.5
LEY_12_2023 = date(2023, 5, 26)    # BOE-A-2023-12203: Art. 20.1 fees on every landlord


@dataclass(frozen=True)
class Fact:
    value: object
    passage: int
    quote: str


@dataclass(frozen=True)
class Unchecked:
    rule: str
    reason: str


@dataclass
class Context:
    passages: list[dict]
    facts: dict[str, Fact]
    language: str = "en"
    sentences: list[tuple[int, str]] = field(default_factory=list)

    def fact(self, name: str):
        f = self.facts.get(name)
        return f.value if f else None

    def msg(self, messages: dict[str, str], **values) -> str:
        template = messages.get(self.language) or messages["en"]
        return template.format(**values)


Rule = Callable[[Context], list]


def finding(rule_id: str, passage: int, quote: str | None, confidence: str, issue: str,
            comment: str, article: str, *more_articles: str) -> dict:
    return {
        "passage": passage,
        "quote": quote,
        "confidence": confidence,
        "issue": issue,
        "comment": comment,
        "citations": [{"identifier": LAU, "article": a, "title": LAU_TITLE} for a in (article, *more_articles)],
        "source": "rule",
        "rule": rule_id,
    }


def in_rdl_21_2018_window(signed: date) -> bool:
    """True for contracts signed while RDL 21/2018 was in force or before RDL 7/2019 took over."""
    return RDL_21_2018 <= signed < RDL_7_2019
