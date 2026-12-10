"""Deadline helper: CC art. 5, LEC arts. 130 and 133, Ley 39/2015 art. 30, RD 2001/1983 art. 45."""

import sys
from datetime import date

import pytest

from src.calc.__main__ import main
from src.calc.deadlines import deadline
from src.calc.holidays import easter_sunday, national_holidays


def test_easter():
    assert easter_sunday(2024) == date(2024, 3, 31)
    assert easter_sunday(2025) == date(2025, 4, 20)
    assert easter_sunday(2026) == date(2026, 4, 5)


def test_national_holidays_2025():
    days = national_holidays(2025)
    assert date(2025, 4, 18) in days  # Viernes Santo
    assert date(2025, 1, 6) not in days  # replaceable by a region (art. 45.1.d)
    assert len(days) == 9


def test_court_days_skip_august():
    # Notified Friday 2025-07-25: 4 working days in July, August excluded, then 16 in September.
    assert deadline(date(2025, 7, 25), 20).value == date(2025, 9, 22)


def test_court_days_skip_christmas_period_after_reform():
    # Notified 2023-12-20: 21, 22 count; 24 Dec to 6 Jan excluded; 8 Jan is the 3rd working day.
    assert deadline(date(2023, 12, 20), 3).value == date(2024, 1, 8)


def test_court_days_before_reform_only_24_and_31_december():
    # Notified 2021-12-22: 23, 27, 28, 29, 30 count (24, 31 and 25 excluded; 26 Sunday).
    assert deadline(date(2021, 12, 22), 5).value == date(2021, 12, 30)


def test_court_saturdays_counted_before_ley_13_2009():
    # Before 2010-05-04 LEC art. 130.2 excluded only Sundays, holidays and August.
    # Notified Thursday 2008-11-13: 14, 15 (Saturday), 17, 18, 19 count; 16 is Sunday.
    assert deadline(date(2008, 11, 13), 5).value == date(2008, 11, 19)
    # The same count after the reform skips the Saturday.
    assert deadline(date(2025, 11, 13), 5).value == date(2025, 11, 20)
    # 24 December 2009 was still a working day.
    assert deadline(date(2009, 12, 23), 1).value == date(2009, 12, 24)


def test_administrative_saturdays_counted_before_ley_39_2015():
    # Ley 30/1992 art. 48.1: only Sundays and holidays excluded. 2014-05-01 is a holiday (notification day).
    assert deadline(date(2014, 5, 1), 10, mode="administrative").value == date(2014, 5, 13)


def test_court_warning_between_2004_and_2010():
    r = deadline(date(2008, 11, 13), 5)
    assert any("LO 19/2003" in w for w in r.warnings)


def test_administrative_counts_august():
    # Ley 39/2015 art. 30.2: August is working; 15 August 2025 is a holiday.
    assert deadline(date(2025, 8, 1), 10, mode="administrative").value == date(2025, 8, 18)


def test_months_date_to_date_and_month_end():
    assert deadline(date(2025, 1, 31), 1, "months", "civil").value == date(2025, 2, 28)
    # Court: one month from 2025-06-30 ends 2025-07-30 (Wednesday).
    assert deadline(date(2025, 6, 30), 1, "months", "court").value == date(2025, 7, 30)


def test_court_month_ending_in_august_moves_to_september():
    assert deadline(date(2025, 7, 15), 1, "months", "court").value == date(2025, 9, 1)


def test_civil_days_include_holidays_and_do_not_move():
    assert deadline(date(2025, 12, 20), 5, mode="civil").value == date(2025, 12, 25)


def test_extra_regional_holiday():
    # Administrative: 2025-03-19 given as a regional holiday (San José).
    base = deadline(date(2025, 3, 17), 2, mode="administrative").value
    with_holiday = deadline(date(2025, 3, 17), 2, mode="administrative", extra_holidays=[date(2025, 3, 19)]).value
    assert (base, with_holiday) == (date(2025, 3, 19), date(2025, 3, 20))


def test_cli_prints_formula_inputs_and_article(capsys):
    main(["deadline", "--notified", "2025-07-25", "--amount", "20"])
    out = capsys.readouterr().out
    assert "Deadline: 2025-09-22" in out and "Formula:" in out and "Inputs:" in out
    assert "[BOE-A-2000-323, Art. 133]" in out


def test_cli_json(capsys):
    main(["--json", "dismissal", "--type", "objective", "--start", "2022-01-01", "--end", "2023-12-31", "--salary", "36500"])
    import json
    data = json.loads(capsys.readouterr().out)
    assert data["result"] == 4000.0 and data["citations"][0]["article"] == "53"


def test_cli_bad_input(capsys):
    with pytest.raises(SystemExit):
        main(["deadline", "--notified", "2025-02-30", "--amount", "2"])
