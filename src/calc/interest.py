"""Legal interest on a debt and on a deposit returned late."""

from datetime import date, timedelta

from src.calc.common import (
    CC, LAU, Citation, Result, add_months, load_table, money, parse_date, stale_warning,
)

DAY_BASIS = 365


def _periods() -> tuple[dict, list[tuple[date, float, str, str]]]:
    table = load_table("legal_interest.json")
    periods = [(parse_date(p["from"]), float(p["rate"]), p["source"], p["law"]) for p in table["periods"]]
    return table, sorted(periods)


def accrue(principal: float, start: date, end: date) -> tuple[float, list[str], list[Citation], list[str]]:
    """Simple interest at the legal rate in force on each day after `start` up to and including `end`.

    Returns (interest, steps, citations of the budget laws used, warnings).
    """
    table, periods = _periods()
    warnings = stale_warning(table, "legal interest rate", end)
    if end <= start:
        return 0.0, [], [], warnings
    first = periods[0][0]
    if start + timedelta(days=1) < first:
        warnings.append(f"The rate table starts on {first.isoformat()}; days before it are not counted.")
    total, steps, cites, seen = 0.0, [], [], set()
    for i, (p_from, rate, source, law) in enumerate(periods):
        p_to = periods[i + 1][0] - timedelta(days=1) if i + 1 < len(periods) else date.max
        a = max(start + timedelta(days=1), p_from)
        b = min(end, p_to)
        if a > b:
            continue
        days = (b - a).days + 1
        part = principal * rate / 100 * days / DAY_BASIS
        total += part
        steps.append(f"{a.isoformat()} to {b.isoformat()}: {days} days at {rate:.2f}% = {money(part):.2f}")
        if source not in seen:
            seen.add(source)
            cites.append(Citation(source, note=law))
    return money(total), steps, cites, warnings


def _check(amount: float, start: date, end: date, what: str) -> None:
    if amount < 0:
        raise ValueError(f"the {what} cannot be negative")
    if end < start:
        raise ValueError("the end date is before the start date")


def legal_interest(principal: float, start: date, end: date) -> Result:
    _check(principal, start, end, "principal")
    interest, steps, cites, warnings = accrue(principal, start, end)
    warnings.append("Uses the legal interest rate (CC art. 1108) unless the parties agreed another; "
                    "after a court judgment the rate is two points higher (LEC art. 576), not applied here.")
    return Result(
        name="Legal interest",
        value=interest,
        formula="principal × legal rate of each period × days in the period / 365, summed",
        inputs={"principal": principal, "interest runs from (day after)": start, "until (inclusive)": end},
        citations=[Citation(CC, "1108", "interest owed for late payment of money"), *cites],
        steps=steps + [f"Total interest: {interest:.2f}; principal plus interest: {money(principal + interest):.2f}"],
        warnings=warnings,
    )


def deposit_return(balance: float, keys_returned: date, paid_on: date) -> Result:
    """LAU art. 36.4: the deposit balance earns legal interest once a month has passed since the keys
    were handed back without it being returned."""
    _check(balance, keys_returned, paid_on, "deposit balance")
    starts = add_months(keys_returned, 1)
    interest, steps, cites, warnings = accrue(balance, starts, paid_on)
    if paid_on <= starts:
        steps.insert(0, f"Paid on {paid_on.isoformat()}, within a month of the keys ({starts.isoformat()}): no interest.")
    else:
        steps.insert(0, f"One month after the keys were returned: {starts.isoformat()}; interest runs from the next day.")
    warnings.append("The landlord may deduct unpaid rent and damage from the deposit; enter the balance actually owed.")
    return Result(
        name="Deposit return with interest",
        value=money(balance + interest),
        formula="balance + balance × legal rate × days from one month after the keys were returned / 365",
        inputs={"deposit balance": balance, "keys returned": keys_returned, "paid on": paid_on},
        citations=[Citation(LAU, "36", "apartado 4: legal interest one month after the keys are returned"), *cites],
        steps=steps + [f"Interest: {interest:.2f}; total due: {money(balance + interest):.2f}"],
        warnings=warnings,
    )
