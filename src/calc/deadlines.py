"""Deadline helper: civil (CC art. 5), court (LEC arts. 130-133, LOPJ arts. 182-185) and administrative
(Ley 39/2015 art. 30) time limits counted from a notification.

A helper that needs checking: only the national holidays no community can replace are known
(see holidays.py). Regional and local holidays must be given with `extra_holidays`. Leaving one out
makes the computed date earlier than the real one, never later. Labour-court time limits (LRJS
art. 43, where August counts for dismissal claims) are not covered.
"""

from datetime import date, timedelta

from src.calc.common import CC, LEC, LOPJ, LPAC, RD_2001_1983, Citation, Result, add_months
from src.calc.holidays import national_holidays

MODES = ("civil", "court", "administrative")
UNITS = ("days", "months", "years")
# LO 14/2022 (BOE-A-2022-21800), in force 2023-01-12: 24 Dec to 6 Jan non-working for courts.
# Before it, only 24 and 31 December.
CHRISTMAS_REFORM = date(2023, 1, 12)
# Ley 13/2009 (BOE-A-2009-17493), in force 2010-05-04: Saturdays and 24 and 31 December became
# non-working for courts. Before it, LEC art. 130.2 excluded only Sundays, holidays and August.
LEY_13_2009 = date(2010, 5, 4)
# LO 19/2003 (BOE-A-2003-23644) already made Saturdays and 24/31 December non-working in LOPJ art. 182
# from January 2004, while LEC art. 130.2 still counted them until Ley 13/2009. For those dates the
# helper follows the LEC (the earlier date) and warns.
LO_19_2003 = date(2004, 1, 15)  # in-force day not in the corpus text; LO published 2003-12-26
# Ley 39/2015 (BOE-A-2015-10565), in force 2016-10-02: Saturdays non-working for administrative time
# limits. Before it, Ley 30/1992 art. 48.1 excluded only Sundays and holidays.
LEY_39_2015 = date(2016, 10, 2)


def non_working_reason(day: date, mode: str, extra: set[date]) -> str | None:
    if mode == "civil":
        return None
    if day.weekday() == 5 and (
        (mode == "court" and day >= LEY_13_2009) or (mode == "administrative" and day >= LEY_39_2015)
    ):
        return "Saturday"
    if day.weekday() == 6:
        return "Sunday"
    national = national_holidays(day.year)
    if day in national:
        return f"national holiday ({national[day]})"
    if day in extra:
        return "holiday given as input"
    if mode == "court":
        if day.month == 8:
            return "August (LEC art. 130.2)"
        if day >= CHRISTMAS_REFORM:
            if (day.month == 12 and day.day >= 24) or (day.month == 1 and day.day <= 6):
                return "24 December to 6 January (LEC art. 130.2)"
        elif day >= LEY_13_2009 and day.month == 12 and day.day in (24, 31):
            return f"{day.day} December (LEC art. 130.2, before LO 14/2022)"
    return None


def deadline(notified: date, amount: int, unit: str = "days", mode: str = "court",
             extra_holidays: list[date] | None = None) -> Result:
    if mode not in MODES:
        raise ValueError(f"mode must be one of {', '.join(MODES)}")
    if unit not in UNITS:
        raise ValueError(f"unit must be one of {', '.join(UNITS)}")
    if amount < 1:
        raise ValueError("amount must be at least 1")
    extra = set(extra_holidays or [])
    steps, skipped = [f"Counting starts the day after {notified.isoformat()}."], []

    if unit == "days" and mode != "civil":
        day, counted = notified, 0
        while counted < amount:
            day += timedelta(days=1)
            reason = non_working_reason(day, mode, extra)
            if reason:
                skipped.append(f"{day.isoformat()}: {reason}")
            else:
                counted += 1
        end = day
        steps.append(f"{amount} working days end on {end.isoformat()}; {len(skipped)} non-working days skipped.")
    else:
        if unit == "days":
            end = notified + timedelta(days=amount)
        else:
            end = add_months(notified, amount * (12 if unit == "years" else 1))
        steps.append(f"{amount} {unit} counted {'calendar day by day' if unit == 'days' else 'date to date'}: "
                     f"{end.isoformat()}.")
        while (reason := non_working_reason(end, mode, extra)):
            skipped.append(f"{end.isoformat()}: {reason}")
            end += timedelta(days=1)
        if skipped:
            steps.append(f"The last day is non-working, so it moves to the next working day: {end.isoformat()}.")
    steps += [f"Skipped {s}" for s in skipped]

    if mode == "civil":
        citations = [Citation(CC, "5", "days from the day after; months and years date to date; non-working days count")]
        formula = "calendar count from the day after the start; months and years date to date"
    elif mode == "court":
        citations = [
            Citation(LEC, "133", "start the day after; non-working days excluded; months date to date; a last day that is non-working moves to the next working day"),
            Citation(LEC, "130", "non-working days: weekends, 24 Dec to 6 Jan, national and regional holidays, August"),
            Citation(LOPJ, "182"), Citation(LOPJ, "183"), Citation(LOPJ, "185"),
            Citation(RD_2001_1983, "45", "national holidays"),
        ]
        formula = "working days from the day after notification, excluding weekends, holidays, August and 24 Dec to 6 Jan"
    else:
        citations = [
            Citation(LPAC, "30", "working days exclude weekends and holidays; August counts; months end on the same day number"),
            Citation(RD_2001_1983, "45", "national holidays"),
        ]
        formula = "working days from the day after notification, excluding weekends and holidays"

    warnings = [
        "Deadline helper: check it. Regional and local holidays, 6 January and Holy Thursday where the region "
        "keeps them, and the Monday after a national holiday on a Sunday are not known unless given with "
        "--holiday. A missing holiday can only make this date too early, never too late.",
    ]
    if mode == "court" and LO_19_2003 <= notified < LEY_13_2009:
        warnings.append("Between January 2004 and 2010-05-03 LOPJ art. 182 (LO 19/2003) made Saturdays and 24/31 "
                        "December non-working while LEC art. 130.2 still counted them. This date follows the LEC "
                        "and may be earlier than the one a court applied.")
    if mode == "administrative" and notified < LEY_39_2015:
        warnings.append("Before 2016-10-02 administrative time limits followed Ley 30/1992 art. 48: Saturdays were "
                        "working days. Applied here.")
    if mode == "court":
        warnings.append("Urgent proceedings count August (LEC art. 131.3, 133.2). Labour-court limits (LRJS art. 43) "
                        "are not covered: August counts for dismissal claims.")
        warnings.append("A filing on the last day can be made until 15:00 of the next working day (LEC art. 135.5).")
    if mode == "administrative":
        warnings.append("If the interested party's municipality and the authority's seat have different holidays, "
                        "a day non-working in either is non-working (Ley 39/2015 art. 30.6).")
    return Result(
        name="Deadline",
        value=end,
        formula=formula,
        inputs={"notified on": notified, "amount": amount, "unit": unit, "mode": mode,
                "extra holidays": ", ".join(d.isoformat() for d in sorted(extra)) or "none"},
        citations=citations,
        steps=steps,
        warnings=warnings,
    )
