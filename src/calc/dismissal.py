"""Dismissal compensation under the Estatuto de los Trabajadores (arts. 53.1.b, 56.1, DT 11ª)."""

from datetime import date, timedelta

from src.calc.common import ET, Citation, Result, add_months, money

REFORM_2012 = date(2012, 2, 12)  # RDL 3/2012: 33 days per year for service from this date (ET DT 11ª)


def service_months(start: date, end: date) -> int:
    """Months of service from `start` to `end`, both included, a started month counting as a whole one.

    "Prorrateándose por meses los periodos de tiempo inferiores a un año": the Tribunal Supremo counts
    an incomplete month as a full month.
    """
    if end < start:
        return 0
    stop = end + timedelta(days=1)
    full = (stop.year - start.year) * 12 + (stop.month - start.month)
    while full > 0 and add_months(start, full) > stop:
        full -= 1
    return full + (1 if add_months(start, full) < stop else 0)


def severance(kind: str, start: date, end: date, annual_salary: float) -> Result:
    """kind: 'unfair' (despido improcedente, art. 56.1) or 'objective' (causas objetivas, art. 53.1.b)."""
    if kind not in ("unfair", "objective"):
        raise ValueError("kind must be 'unfair' or 'objective'")
    if end < start:
        raise ValueError("the end of service is before its start")
    if annual_salary <= 0:
        raise ValueError("the annual salary must be positive")
    daily = annual_salary / 365
    monthly = annual_salary / 12
    steps = [f"Daily salary: {annual_salary:.2f} / 365 = {daily:.4f}"]
    warnings = [
        "The salary is the gross annual pay including the pro-rated extra payments and pay in kind, "
        "at the date of dismissal.",
        "Months of service: a started month counts as a whole month (Tribunal Supremo case law).",
    ]
    citations = []
    if kind == "objective":
        months = service_months(start, end)
        days = 20 * months / 12
        cap_days = 12 * monthly / daily
        steps.append(f"Service: {months} months × 20 days / 12 = {days:.2f} days")
        citations.append(Citation(ET, "53", "apartado 1.b: 20 days per year, at most 12 months' pay"))
        if days > cap_days:
            steps.append(f"Capped at 12 months' pay = {cap_days:.2f} days")
            days = cap_days
        formula = "20 days' pay per year of service, pro-rated by months, at most 12 months' pay"
        if start < REFORM_2012:
            warnings.append("Contracts 'de fomento de la contratación indefinida' signed before 2012-02-12 "
                            "keep their own rules (ET DT 11ª.3).")
    else:
        citations.append(Citation(ET, "56", "apartado 1: 33 days per year, at most 24 months' pay"))
        if start < REFORM_2012:
            # Round the whole span once, so the month holding 12 February 2012 is not counted on both
            # sides; the pre-2012 part keeps its started month (at 45 days) and the rest is after.
            total = service_months(start, end)
            before = min(total, service_months(start, min(end, REFORM_2012 - timedelta(days=1))))
            after = total - before
            days_before = 45 * before / 12
            days_after = 33 * after / 12
            days = days_before + days_after
            steps.append(f"Before 2012-02-12: {before} months × 45 / 12 = {days_before:.2f} days")
            steps.append(f"From 2012-02-12: {after} months × 33 / 12 = {days_after:.2f} days")
            cap = max(720.0, days_before)
            cap = min(cap, 42 * monthly / daily)
            if days > cap:
                steps.append(f"Capped at {cap:.2f} days (720 days, or the pre-2012 days if more, never above 42 months' pay)")
                days = cap
            citations.append(Citation(ET, "dt11", "45 days per year for service before 2012-02-12"))
            warnings.append("The started month that spans 12 February 2012 is counted once, at 45 days. Some "
                            "calculations round each period separately; check against the court's method.")
            formula = ("45 days' pay per year before 2012-02-12 + 33 days per year after, pro-rated by months; "
                       "at most 720 days unless the pre-2012 part is larger, never above 42 months' pay")
        else:
            months = service_months(start, end)
            days = 33 * months / 12
            cap_days = 24 * monthly / daily
            steps.append(f"Service: {months} months × 33 / 12 = {days:.2f} days")
            if days > cap_days:
                steps.append(f"Capped at 24 months' pay = {cap_days:.2f} days")
                days = cap_days
            formula = "33 days' pay per year of service, pro-rated by months, at most 24 months' pay"
    amount = money(days * daily)
    steps.append(f"Compensation: {days:.2f} days × {daily:.4f} = {amount:.2f}")
    return Result(
        name="Unfair dismissal compensation" if kind == "unfair" else "Objective dismissal compensation",
        value=amount,
        formula=formula,
        inputs={"type": kind, "start of service": start, "end of service": end, "annual salary": annual_salary},
        citations=citations,
        steps=steps,
        warnings=warnings,
    )
