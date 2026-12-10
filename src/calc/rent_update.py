"""Yearly rent update of a dwelling lease (LAU art. 18) with the temporary caps of RDL 6/2022 art. 46."""

from datetime import date

from src.calc.common import LAU, RDL_6_2022, Citation, Result, load_table, money, parse_date, stale_warning

RDL_7_2019 = date(2019, 3, 6)       # Art. 18.1: update capped by the IPC
REFERENCE_INDEX_FROM = date(2025, 1, 1)  # LAU DA 11: INE reference index defined before 31 Dec 2024
LEY_12_2023 = date(2023, 5, 26)


def rent_update(rent: float, update_date: date, agreed_change_pct: float, signed: date | None = None,
                ipc_change_pct: float | None = None, igc_change_pct: float | None = None,
                reference_index_pct: float | None = None, large_landlord: bool = False,
                new_agreement: bool = False) -> Result:
    table = load_table("rent_caps.json")
    citations = [Citation(LAU, "18", "yearly update on the terms agreed; capped by the IPC change")]
    warnings = stale_warning(table, "rent cap", update_date)
    steps = [f"Agreed index change: {agreed_change_pct:g}%"]
    caps: list[tuple[float, str]] = []

    if signed is None or signed >= RDL_7_2019:
        if ipc_change_pct is not None:
            caps.append((ipc_change_pct, "IPC change (LAU art. 18.1)"))
            if signed is None:
                warnings.append("Signing date not given: the IPC cap was applied, which assumes a lease signed on "
                                "or after 2019-03-06 (art. 18.1). For an older lease the agreed update applies.")
        elif signed is not None:
            warnings.append("Signed on or after 2019-03-06: the update may not exceed the IPC change "
                            "(art. 18.1). Give --ipc to apply that cap.")
        else:
            warnings.append("Signing date not given. For leases signed on or after 2019-03-06 the update "
                            "may not exceed the IPC change (art. 18.1).")

    for period in table["periods"]:
        start, end = parse_date(period["from"]), parse_date(period["to"])
        if not start <= update_date <= end:
            continue
        binding = large_landlord or not new_agreement
        citations.append(Citation(RDL_6_2022, period["article"], period["law"]))
        if not binding:
            warnings.append("The landlord is not a large landlord and a new agreement was made: the temporary "
                            "cap does not bind; the agreed update applies.")
            break
        if period["cap"] != "IGC":
            caps.append((float(period["cap"]), f"{period['cap']:g}% temporary cap (RDL 6/2022 art. {period['article']})"))
        elif igc_change_pct is not None:
            caps.append((igc_change_pct, "IGC change, temporary cap (RDL 6/2022 art. 46.1)"))
        else:
            warnings.append("The update falls due between 2022-03-31 and 2023-12-31: it is limited to the "
                            "change in the Índice de Garantía de Competitividad. Give --igc to apply that cap.")
        break

    if update_date >= REFERENCE_INDEX_FROM:
        citations.append(Citation(LAU, "da11", "INE reference index as the limit for the yearly update"))
        if reference_index_pct is not None:
            caps.append((reference_index_pct, "INE reference index (LAU DA 11)"))
            if signed is None or signed < LEY_12_2023:
                warnings.append("The INE reference index cap was applied. Whether it binds leases signed before "
                                "26 May 2023 is disputed; for such a lease the result may be lower than what is due.")
        else:
            warnings.append("From 2025 the INE publishes a reference index that LAU DA 11 sets as the limit for "
                            "the yearly update; give --reference to apply it. Whether it binds leases signed "
                            "before 26 May 2023 is disputed.")

    applied, reason = agreed_change_pct, "agreed index"
    for cap, why in caps:
        steps.append(f"Cap: {why} = {cap:g}%")
        if cap < applied:
            applied, reason = cap, why
    new_rent = money(rent * (1 + applied / 100))
    steps.append(f"Applied: {applied:g}% ({reason}); {rent:.2f} × (1 + {applied:g}/100) = {new_rent:.2f}")
    warnings.append("The update is due from the month after the written notice (art. 18.2), not before.")
    return Result(
        name="Updated rent",
        value=new_rent,
        formula="rent × (1 + lowest of: agreed change, IPC change, temporary cap, reference index / 100)",
        inputs={"rent": rent, "update date": update_date, "agreed change %": agreed_change_pct,
                "signed": signed or "not given", "IPC change %": ipc_change_pct, "IGC change %": igc_change_pct,
                "reference index %": reference_index_pct, "large landlord": large_landlord,
                "new agreement": new_agreement},
        citations=citations,
        steps=steps,
        warnings=warnings,
    )
