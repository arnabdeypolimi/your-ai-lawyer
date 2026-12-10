"""Shared pieces of the calculators: the result shape, citations, data tables."""

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from src.query.links import law_url

DATA_DIR = Path(__file__).parent / "data"

CC = "BOE-A-1889-4763"          # Código Civil
LAU = "BOE-A-1994-26003"        # Ley de Arrendamientos Urbanos
ET = "BOE-A-2015-11430"         # Estatuto de los Trabajadores
LEC = "BOE-A-2000-323"          # Ley de Enjuiciamiento Civil
LOPJ = "BOE-A-1985-12666"       # Ley Orgánica del Poder Judicial
LPAC = "BOE-A-2015-10565"       # Ley 39/2015, del Procedimiento Administrativo Común
RD_2001_1983 = "BOE-A-1983-20906"
RDL_6_2022 = "BOE-A-2022-4972"


@dataclass(frozen=True)
class Citation:
    identifier: str
    article: str = ""
    note: str = ""

    def text(self) -> str:
        art = f", Art. {self.article}" if self.article else ""
        return f"[{self.identifier}{art}]" + (f" {self.note}" if self.note else "")


@dataclass
class Result:
    name: str
    value: object
    formula: str
    inputs: dict
    citations: list[Citation]
    steps: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        def plain(v):
            return v.isoformat() if isinstance(v, date) else v
        return {
            "calculator": self.name,
            "result": plain(self.value),
            "formula": self.formula,
            "inputs": {k: plain(v) for k, v in self.inputs.items()},
            "steps": self.steps,
            "citations": [{"identifier": c.identifier, "article": c.article, "note": c.note,
                           "url": law_url(c.identifier)} for c in self.citations],
            "warnings": self.warnings,
        }

    def to_text(self) -> str:
        value = self.value.isoformat() if isinstance(self.value, date) else self.value
        lines = [f"{self.name}: {value}", "", f"Formula: {self.formula}", "", "Inputs:"]
        lines += [f"- {k}: {'not given' if v is None else v.isoformat() if isinstance(v, date) else v}"
                  for k, v in self.inputs.items()]
        if self.steps:
            lines += ["", "Steps:", *(f"- {s}" for s in self.steps)]
        lines += ["", "Law:"]
        lines += [f"- {c.text()} {law_url(c.identifier)}".rstrip() for c in self.citations]
        if self.warnings:
            lines += ["", "Check:", *(f"- {w}" for w in self.warnings)]
        lines += ["", "A calculation aid, not legal advice. Check the inputs and the cited articles."]
        return "\n".join(lines)


def load_table(name: str) -> dict:
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def parse_date(text: str) -> date:
    return date.fromisoformat(text)


def stale_warning(table: dict, name: str, *dates: date) -> list[str]:
    """Warn when a date asked about is later than the date the table was last checked."""
    valid_until = parse_date(table["valid_until"])
    late = [d for d in dates if d > valid_until]
    if not late:
        return []
    return [f"The {name} table was checked up to {valid_until.isoformat()}; {max(late).isoformat()} is later. "
            f"{table.get('valid_until_note', 'A later law may have changed it.')}"]


def add_months(d: date, months: int) -> date:
    """Date-to-date month arithmetic; a missing day becomes the last day of the month (CC art. 5.1)."""
    import calendar
    month_index = d.month - 1 + months
    year, month = d.year + month_index // 12, month_index % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def money(x: float) -> float:
    return round(x + 1e-9, 2)
