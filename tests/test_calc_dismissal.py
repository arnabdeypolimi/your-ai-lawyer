"""Dismissal compensation: ET arts. 53.1.b, 56.1 and DT 11ª. Worked by hand from the article text."""

from datetime import date

import pytest

from src.calc.dismissal import service_months, severance


def test_service_months_counts_started_month_as_whole():
    assert service_months(date(2020, 1, 15), date(2021, 1, 14)) == 12
    assert service_months(date(2020, 1, 15), date(2021, 1, 15)) == 13
    assert service_months(date(2020, 1, 1), date(2020, 1, 1)) == 1


def test_unfair_after_2012():
    # 3 years exactly, 36,500 €/year: 99 days × 100 €/day.
    r = severance("unfair", date(2015, 1, 1), date(2017, 12, 31), 36500)
    assert r.value == 9900.0


def test_unfair_capped_at_24_months():
    # 30 years at 33 days = 990 days > 24 months' pay (2 × 36,500 = 73,000 €).
    r = severance("unfair", date(2013, 1, 1), date(2042, 12, 31), 36500)
    assert r.value == 73000.0


def test_unfair_mixed_pre_2012():
    # Whole span 2008-03-01 to 2024-06-30: 196 months. Before 2012-02-12: 48 months (the started
    # February counts) × 45/12 = 180 days; after: 148 months × 33/12 = 407 days; 587 days × 30,000/365.
    r = severance("unfair", date(2008, 3, 1), date(2024, 6, 30), 30000)
    assert r.value == round(587 * 30000 / 365, 2)


def test_unfair_pre_2012_part_above_720_days_sets_the_cap():
    # 1980-01-01 to 2012-02-11: 386 months × 45/12 = 1447.5 days > 720, capped by 42 months' pay (1277.5 days).
    r = severance("unfair", date(1980, 1, 1), date(2020, 1, 1), 36500)
    assert r.value == round(42 * 36500 / 12, 2)


def test_objective():
    # 2 years, 36,500 €/year: 40 days × 100.
    r = severance("objective", date(2022, 1, 1), date(2023, 12, 31), 36500)
    assert r.value == 4000.0


def test_bad_kind():
    with pytest.raises(ValueError):
        severance("disciplinary", date(2022, 1, 1), date(2023, 1, 1), 1)


def test_impossible_inputs_are_rejected():
    with pytest.raises(ValueError):
        severance("unfair", date(2020, 1, 1), date(2019, 1, 1), 36500)
    with pytest.raises(ValueError):
        severance("objective", date(2020, 1, 1), date(2021, 1, 1), -1)
