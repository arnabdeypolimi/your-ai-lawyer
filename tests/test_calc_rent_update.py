"""Rent update: LAU art. 18 and RDL 6/2022 art. 46 caps."""

from datetime import date

from src.calc.rent_update import rent_update


def test_agreed_index_applied_without_caps():
    r = rent_update(800, date(2018, 6, 1), 2.0, signed=date(2017, 6, 1))
    assert r.value == 816.0


def test_ipc_cap_for_leases_after_2019():
    # Agreed IPC + 2 points (4.5%) but art. 18.1 caps at the IPC change (2.5%).
    r = rent_update(1000, date(2021, 3, 1), 4.5, signed=date(2020, 3, 1), ipc_change_pct=2.5)
    assert r.value == 1025.0


def test_2024_three_percent_cap():
    # IPC 3.5% in an update due in 2024: capped at 3% (RDL 6/2022 art. 46.2).
    r = rent_update(1000, date(2024, 5, 1), 3.5, signed=date(2021, 5, 1), ipc_change_pct=3.5)
    assert r.value == 1030.0
    assert any(c.article == "46.2" for c in r.citations)


def test_2024_cap_does_not_bind_small_landlord_with_new_agreement():
    r = rent_update(1000, date(2024, 5, 1), 3.5, signed=date(2021, 5, 1), ipc_change_pct=3.5, new_agreement=True)
    assert r.value == 1035.0


def test_2023_igc_cap_needs_igc():
    r = rent_update(1000, date(2023, 2, 1), 5.7, signed=date(2020, 2, 1), ipc_change_pct=5.7)
    assert r.value == 1057.0 and any("Índice de Garantía de Competitividad" in w for w in r.warnings)
    r = rent_update(1000, date(2023, 2, 1), 5.7, signed=date(2020, 2, 1), ipc_change_pct=5.7, igc_change_pct=2.0)
    assert r.value == 1020.0


def test_reference_index_from_2025():
    r = rent_update(1000, date(2025, 6, 1), 2.8, signed=date(2023, 6, 1), ipc_change_pct=2.8, reference_index_pct=2.2)
    assert r.value == 1022.0
    assert any(c.article == "da11" for c in r.citations)


def test_disputed_reference_cap_is_flagged():
    r = rent_update(1000, date(2025, 6, 1), 2.8, signed=date(2020, 6, 1), ipc_change_pct=2.8, reference_index_pct=2.2)
    assert any("disputed" in w for w in r.warnings)


def test_ipc_cap_without_signing_date_is_flagged():
    r = rent_update(1000, date(2021, 3, 1), 4.5, ipc_change_pct=2.5)
    assert r.value == 1025.0 and any("assumes a lease signed" in w for w in r.warnings)
