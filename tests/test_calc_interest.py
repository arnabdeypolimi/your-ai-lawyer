"""Legal interest and deposit return. Worked examples are computed by hand from the cited articles and
the rates in the budget laws (src/calc/data/legal_interest.json)."""

import json
from datetime import date

from src.calc import common
from src.calc.interest import deposit_return, legal_interest


def test_legal_interest_single_rate_period():
    # 1,000 € from 2023-01-01 to 2023-12-31: 364 days after the start at 3.25% (Ley 31/2022).
    r = legal_interest(1000, date(2023, 1, 1), date(2023, 12, 31))
    assert r.value == round(1000 * 0.0325 * 364 / 365, 2) == 32.41
    assert any(c.identifier == "BOE-A-2022-22128" for c in r.citations)


def test_legal_interest_spans_rate_change():
    # 10,000 € from 2022-12-31 to 2023-01-31: 1 day in 2022 at 3.00% + 31 days in 2023 at 3.25%.
    r = legal_interest(10000, date(2022, 12, 30), date(2023, 1, 31))
    expected = 10000 * 0.03 * 1 / 365 + 10000 * 0.0325 * 31 / 365
    assert r.value == round(expected, 2) == 28.42
    assert len(r.steps) == 3


def test_legal_interest_2009_mid_year_change():
    # RDL 3/2009 lowered the rate from 5.5% to 4% on 1 April 2009.
    r = legal_interest(1000, date(2009, 3, 30), date(2009, 4, 2))
    # Interest runs from the day after: 31 March at 5.5%, 1-2 April at 4%.
    assert r.value == round(1000 * 0.055 * 1 / 365 + 1000 * 0.04 * 2 / 365, 2) == 0.37


def test_deposit_return_within_a_month_has_no_interest():
    r = deposit_return(900, date(2024, 1, 15), date(2024, 2, 15))
    assert r.value == 900


def test_deposit_return_after_a_month():
    # Keys 2024-01-15, interest from 2024-02-16 to 2024-07-15: 151 days at 3.25% (LAU art. 36.4).
    r = deposit_return(1000, date(2024, 1, 15), date(2024, 7, 15))
    assert r.value == 1013.45
    assert r.citations[0].identifier == "BOE-A-1994-26003" and r.citations[0].article == "36"


def test_stale_table_warning(tmp_path, monkeypatch):
    table = json.loads((common.DATA_DIR / "legal_interest.json").read_text())
    table["valid_until"] = "2024-06-30"
    (tmp_path / "legal_interest.json").write_text(json.dumps(table))
    monkeypatch.setattr(common, "DATA_DIR", tmp_path)
    late = legal_interest(1000, date(2024, 1, 1), date(2024, 12, 31))
    assert any("checked up to 2024-06-30" in w for w in late.warnings)
    early = legal_interest(1000, date(2024, 1, 1), date(2024, 3, 31))
    assert not any("checked up to" in w for w in early.warnings)


def test_data_table_is_ordered_and_sourced():
    table = json.loads((common.DATA_DIR / "legal_interest.json").read_text())
    starts = [p["from"] for p in table["periods"]]
    assert starts == sorted(starts)
    assert all(p["source"].startswith("BOE-A-") and 0 < p["rate"] < 10 for p in table["periods"])


def test_impossible_inputs_are_rejected():
    import pytest
    with pytest.raises(ValueError):
        legal_interest(-1, date(2024, 1, 1), date(2024, 2, 1))
    with pytest.raises(ValueError):
        legal_interest(100, date(2024, 2, 1), date(2024, 1, 1))
    with pytest.raises(ValueError):
        deposit_return(100, date(2024, 2, 1), date(2024, 1, 1))
