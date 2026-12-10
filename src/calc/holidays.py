"""National holidays that no autonomous community can replace (RD 2001/1983 art. 45.1 a, b and c).

Computed from the rule, so the list never goes stale. Not included: the holidays a community may
replace (6 January, Holy Thursday, 19 March or 25 July: art. 45.1.d), the Monday after a national
holiday that falls on a Sunday (art. 45.2, which communities may also replace), and regional and
local holidays. Leaving a holiday out can only make a computed deadline earlier, never later.
"""

from datetime import date, timedelta

FIXED = {
    (1, 1): "Año Nuevo",
    (5, 1): "Fiesta del Trabajo",
    (8, 15): "Asunción de la Virgen",
    (10, 12): "Fiesta Nacional de España",
    (11, 1): "Todos los Santos",
    (12, 6): "Día de la Constitución Española",
    (12, 8): "Inmaculada Concepción",
    (12, 25): "Natividad del Señor",
}


def easter_sunday(year: int) -> date:
    """Gregorian Easter Sunday (anonymous Gregorian algorithm)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def national_holidays(year: int) -> dict[date, str]:
    days = {date(year, m, d): name for (m, d), name in FIXED.items()}
    days[easter_sunday(year) - timedelta(days=2)] = "Viernes Santo"
    return days
