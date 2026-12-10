"""Rental clause rules for residential leases under the LAU (BOE-A-1994-26003).

Each rule cites the article it checks; thresholds and reform dates are documented with their BOE
sources in docs/rules/lau.md (text version checked 2026-12-10).
"""

import re
from datetime import date

from src.contract.rules.base import (
    LEY_4_2013, LEY_12_2023, RDL_7_2019, Context, Unchecked, finding, in_rdl_21_2018_window,
)
from src.contract.rules.facts import first_months, parse_number

_TENANT = r"(?:arrendatari[oa]s?|inquilin[oa]s?|parte\s+arrendataria)"
_LANDLORD = r"(?:arrendador(?:a|es)?|propietari[oa]s?|parte\s+arrendadora)"

UNCHECKED_MESSAGES = {
    "no_use": {
        "en": "Rental rules not run: the contract does not say clearly that it leases a dwelling.",
        "es": "Reglas de arrendamiento no aplicadas: el contrato no indica con claridad que se arriende una vivienda.",
    },
    "rent": {
        "en": "{rule}: could not check, the monthly rent was not found.",
        "es": "{rule}: no se pudo comprobar, no se encontró la renta mensual.",
    },
    "date": {
        "en": "{rule}: could not check, the signing date was not found.",
        "es": "{rule}: no se pudo comprobar, no se encontró la fecha de firma.",
    },
    "date_window": {
        "en": "{rule}: not checked, the contract was signed while RDL 21/2018 was in force or right after it lapsed (2018-12-19 to 2019-03-05).",
        "es": "{rule}: no comprobado, el contrato se firmó durante la vigencia del RDL 21/2018 o justo después de su derogación (19-12-2018 a 05-03-2019).",
    },
    "term": {
        "en": "{rule}: could not check, the agreed term was not found.",
        "es": "{rule}: no se pudo comprobar, no se encontró la duración pactada.",
    },
    "landlord": {
        "en": "{rule}: could not check, it depends on whether the landlord is a company, which was not found.",
        "es": "{rule}: no se pudo comprobar, depende de si el arrendador es persona jurídica y no se encontró.",
    },
    "amount": {
        "en": "{rule}: could not check, the amount of a guarantee or deposit was not found.",
        "es": "{rule}: no se pudo comprobar, no se encontró el importe de una garantía o de la fianza.",
    },
}

RULE_NAMES = {
    "lau.deposit": {"en": "Deposit (Art. 36.1 LAU)", "es": "Fianza (art. 36.1 LAU)"},
    "lau.guarantee": {"en": "Extra guarantee (Art. 36.5 LAU)", "es": "Garantía adicional (art. 36.5 LAU)"},
    "lau.agency_fees": {"en": "Agency fees (Art. 20.1 LAU)", "es": "Gastos de gestión (art. 20.1 LAU)"},
    "lau.advance_rent": {"en": "Advance rent (Art. 17.2 LAU)", "es": "Renta anticipada (art. 17.2 LAU)"},
    "lau.extension_waiver": {"en": "Extension waiver (Art. 9.1 LAU)", "es": "Renuncia a la prórroga (art. 9.1 LAU)"},
    "lau.withdrawal_penalty": {"en": "Early termination (Art. 11 LAU)", "es": "Desistimiento (art. 11 LAU)"},
    "lau.rent_update": {"en": "Rent update (Art. 18.1 LAU)", "es": "Actualización de renta (art. 18.1 LAU)"},
}


def unchecked(ctx: Context, rule_id: str, reason: str) -> Unchecked:
    name = ctx.msg(RULE_NAMES[rule_id])
    return Unchecked(rule_id, ctx.msg(UNCHECKED_MESSAGES[reason], rule=name))


def _fmt(n: float) -> str:
    return f"{n:g}"


# --- Art. 36.1 and 36.5: deposit and extra guarantees ------------------------------------------

def _extra_guarantee(ctx: Context) -> float | None:
    """Months of rent held as guarantee beyond the one-month deposit."""
    deposit = ctx.fact("deposit_months")
    guarantee = ctx.fact("guarantee_months") or 0.0
    excess = max(0.0, deposit - 1) if deposit is not None else 0.0
    return round(guarantee + excess, 2)


def _guarantee_cap_applies(ctx: Context) -> bool | str:
    """True / False, or the reason it cannot be told."""
    signed = ctx.fact("signing_date")
    if signed is None:
        return "date"
    if in_rdl_21_2018_window(signed):
        return "date_window"
    if signed < RDL_7_2019:
        return False
    term = ctx.fact("term_months")
    if term is None:
        return "term"
    if term <= 60:
        return True
    if term > 84:
        return False
    landlord = ctx.fact("landlord_type")
    if landlord is None:
        return "landlord"
    return landlord == "company"


def deposit(ctx: Context) -> list:
    rule = "lau.deposit"
    fact = ctx.facts.get("deposit_months")
    if fact is None:
        if "deposit_unread" not in ctx.facts:
            return []
        return [unchecked(ctx, rule, "amount" if ctx.fact("monthly_rent") else "rent")]
    if fact.value <= 1.001:
        return []
    if _guarantee_cap_applies(ctx) is True and _extra_guarantee(ctx) > 2.001:
        return []  # lau.guarantee reports this deposit as part of an excessive guarantee
    return [finding(
        rule, fact.passage, fact.quote, "medium",
        ctx.msg({"en": "Deposit above one month's rent", "es": "Fianza superior a una mensualidad"}),
        ctx.msg({
            "en": "The contract sets a cash deposit of {n} months' rent. For a dwelling the LAU fixes the "
                  "deposit at one month's rent (Art. 36.1). The excess is usually treated as an extra "
                  "guarantee, which Art. 36.5 caps at two months for leases of up to five years (seven "
                  "with a company landlord).",
            "es": "El contrato fija una fianza en metálico de {n} mensualidades. Para vivienda la LAU fija la "
                  "fianza en una mensualidad de renta (art. 36.1). El exceso suele tratarse como garantía "
                  "adicional, limitada a dos mensualidades en contratos de hasta cinco años (siete si el "
                  "arrendador es persona jurídica) por el art. 36.5.",
        }, n=_fmt(fact.value)),
        "36",
    )]


def guarantee(ctx: Context) -> list:
    rule = "lau.guarantee"
    g = ctx.facts.get("guarantee_months")
    d = ctx.facts.get("deposit_months")
    if g is None and (d is None or d.value <= 1.001):
        if "guarantee_unread" in ctx.facts or "deposit_unread" in ctx.facts:
            return [unchecked(ctx, rule, "amount")]
        return []
    applies = _guarantee_cap_applies(ctx)
    if isinstance(applies, str):
        return [unchecked(ctx, rule, applies)]
    extra = _extra_guarantee(ctx)
    if not applies or extra <= 2.001:
        # A guarantee whose size was not read may still push the total over the cap.
        unread = applies and ("guarantee_unread" in ctx.facts or "deposit_unread" in ctx.facts)
        return [unchecked(ctx, rule, "amount")] if unread else []
    where = g or d
    return [finding(
        rule, where.passage, where.quote, "high",
        ctx.msg({"en": "Extra guarantee above two months' rent", "es": "Garantía adicional superior a dos mensualidades"}),
        ctx.msg({
            "en": "Beyond the one-month deposit, the contract requires guarantees worth {n} months' rent. "
                  "For a dwelling lease of up to five years (seven with a company landlord), an extra "
                  "guarantee may not exceed two months' rent (Art. 36.5 LAU).",
            "es": "Además de la fianza de una mensualidad, el contrato exige garantías por valor de {n} "
                  "mensualidades. En el arrendamiento de vivienda de hasta cinco años (siete si el arrendador "
                  "es persona jurídica), la garantía adicional no puede exceder de dos mensualidades (art. 36.5 LAU).",
        }, n=_fmt(extra)),
        "36",
    )]


# --- Art. 20.1: agency and formalisation fees ----------------------------------------------------

_FEES = re.compile(
    r"honorarios\s+(?:\w+\s+){0,2}?(?:de\s+(?:la\s+)?)?(?:agencia|inmobiliari|intermediaci|gesti[oó]n|API\b)"
    r"|gastos\s+de\s+(?:gesti[oó]n|agencia|intermediaci[oó]n|formalizaci[oó]n)"
    r"|comisi[oó]n\s+de\s+(?:la\s+)?agencia|gesti[oó]n\s+inmobiliaria|comisi[oó]n\s+(?:de\s+)?intermediaci[oó]n",
    re.IGNORECASE,
)
_TENANT_PAYS = re.compile(
    rf"(?:a\s+cargo|por\s+cuenta|de\s+cuenta|cargo)\s+de(?:l|\s+la|\s+los|\s+las)?\s+{_TENANT}"
    rf"|{_TENANT}\s+(?:\w+\s+){{0,4}}?(?:abonar[aá]|pagar[aá]|satisfar[aá]|asumir[aá]|abona|paga|asume|satisface)\b"
    rf"|(?:abonad|pagad|satisfech|asumid)[oa]s?\s+(?:\w+\s+){{0,2}}?por\s+(?:el|la|los|las)\s+{_TENANT}",
    re.IGNORECASE,
)
_LANDLORD_PAYS = re.compile(
    rf"(?:a\s+cargo|por\s+cuenta|de\s+cuenta)\s+de(?:l|\s+la)?\s+{_LANDLORD}", re.IGNORECASE
)


def agency_fees(ctx: Context) -> list:
    rule = "lau.agency_fees"
    hits = [
        (p, s, m) for p, s in ctx.sentences
        if (m := _FEES.search(s)) and _TENANT_PAYS.search(s) and not _LANDLORD_PAYS.search(s)
        and not re.search(r"abogad|procurador|costas|judicial", s, re.IGNORECASE)
    ]
    if not hits:
        return []
    signed = ctx.fact("signing_date")
    if signed is None:
        return [unchecked(ctx, rule, "date")]
    if signed < RDL_7_2019:
        return [unchecked(ctx, rule, "date_window")] if in_rdl_21_2018_window(signed) else []
    if signed < LEY_12_2023:
        landlord = ctx.fact("landlord_type")
        if landlord is None:
            return [unchecked(ctx, rule, "landlord")]
        if landlord != "company":
            return []
        law = {"en": "Since 6 March 2019 a company landlord pays them (Art. 20.1 LAU as worded by RDL 7/2019).",
               "es": "Desde el 6 de marzo de 2019 corren a cargo del arrendador persona jurídica (art. 20.1 LAU, redacción del RDL 7/2019)."}
    else:
        law = {"en": "Since 26 May 2023 they are always paid by the landlord (Art. 20.1 LAU as worded by Ley 12/2023).",
               "es": "Desde el 26 de mayo de 2023 corren siempre a cargo del arrendador (art. 20.1 LAU, redacción de la Ley 12/2023)."}
    p, s, m = hits[0]
    return [finding(
        rule, p, m.group(0), "high",
        ctx.msg({"en": "Agency fees charged to the tenant", "es": "Gastos de gestión inmobiliaria a cargo del inquilino"}),
        ctx.msg({
            "en": "The contract makes the tenant pay property-management or contract-formalisation costs. ",
            "es": "El contrato hace pagar al arrendatario los gastos de gestión inmobiliaria o de formalización. ",
        }) + ctx.msg(law),
        "20",
    )]


# --- Art. 17.2: advance rent ---------------------------------------------------------------------

def advance_rent(ctx: Context) -> list:
    fact = ctx.facts.get("advance_months")
    if fact is None or fact.value <= 1.001:
        return []
    return [finding(
        "lau.advance_rent", fact.passage, fact.quote, "high",
        ctx.msg({"en": "More than one month's rent in advance", "es": "Pago anticipado de más de una mensualidad"}),
        ctx.msg({
            "en": "The contract requires {n} months' rent paid in advance. The landlord may never require "
                  "more than one month's rent in advance (Art. 17.2 LAU).",
            "es": "El contrato exige el pago anticipado de {n} mensualidades. En ningún caso puede el arrendador "
                  "exigir el pago anticipado de más de una mensualidad de renta (art. 17.2 LAU).",
        }, n=_fmt(fact.value)),
        "17",
    )]


# --- Art. 9.1 + Art. 6: waiver of the mandatory extension ----------------------------------------

_WAIVER = re.compile(
    r"renunci\w+(?:\s+[^\s.;]+){0,6}?\s+pr[oó]rrogas?"
    r"|sin\s+(?:derecho\s+a\s+|posibilidad\s+de\s+)?(?:ning[uú]n\s+tipo\s+de\s+|ninguna\s+)?pr[oó]rrogas?"
    r"|no\s+(?:se\s+)?(?:podr[aá]\s+)?prorrog(?:ar[aá]|arse|able)|\bimprorrogable\b|no\s+ser[aá]\s+prorrogable",
    re.IGNORECASE,
)


def _minimum_term_bounds(ctx: Context) -> tuple[int, int]:
    """(lowest, highest) months the mandatory extension may reach, given what is known."""
    signed = ctx.fact("signing_date")
    landlord = ctx.fact("landlord_type")
    if signed is not None and signed < LEY_4_2013:
        return 60, 60
    if signed is not None and signed < RDL_7_2019:
        if in_rdl_21_2018_window(signed):
            return 36, 84
        return 36, 36
    current = (84, 84) if landlord == "company" else (60, 60) if landlord == "person" else (60, 84)
    if signed is None:
        return 36, max(current[1], 60)
    return current


def extension_waiver(ctx: Context) -> list:
    rule = "lau.extension_waiver"
    hits = [
        (p, s, m) for p, s in ctx.sentences
        if (m := _WAIVER.search(s))
        and not re.search(r"\b(?:no|ni|sin\s+que)\s+(?:\w+\s+){0,2}$", s[max(0, m.start() - 30):m.start()], re.IGNORECASE)
        and not re.search(r"necesidad\s+(?:del?\s+(?:la\s+)?(?:arrendador|propiedad)|de\s+ocupar)|ocupar\s+la\s+vivienda", s, re.IGNORECASE)
        and not re.search(rf"{_TENANT}\s+(?:\w+\s+){{0,3}}?(?:podr[aá]|tendr[aá] derecho|manifieste)", s[:m.start()], re.IGNORECASE)
    ]
    if not hits:
        return []
    term = ctx.fact("term_months")
    if term is None:
        return [unchecked(ctx, rule, "term")]
    low, high = _minimum_term_bounds(ctx)
    if term >= high:
        return []
    if term >= low:
        signed = ctx.fact("signing_date")
        if signed is None:
            return [unchecked(ctx, rule, "date")]
        return [unchecked(ctx, rule, "date_window" if in_rdl_21_2018_window(signed) else "landlord")]
    p, s, m = hits[0]
    return [finding(
        rule, p, m.group(0), "high",
        ctx.msg({"en": "Waiver of the mandatory extension", "es": "Renuncia a la prórroga obligatoria"}),
        ctx.msg({
            "en": "The contract excludes the extension of a {n}-month lease. When the agreed term is shorter "
                  "than the legal minimum, the lease is extended year by year at the tenant's option (Art. 9.1 "
                  "LAU), and a clause that removes that right to the tenant's detriment is void (Art. 6 LAU).",
            "es": "El contrato excluye la prórroga de un arrendamiento de {n} meses. Si la duración pactada es "
                  "inferior al mínimo legal, el contrato se prorroga por plazos anuales a voluntad del "
                  "arrendatario (art. 9.1 LAU), y la estipulación que lo impida en su perjuicio es nula (art. 6 LAU).",
        }, n=_fmt(term)),
        "9", "6",
    )]


# --- Art. 11: withdrawal by the tenant ------------------------------------------------------------

_WITHDRAWAL = re.compile(
    r"desist\w*|resoluci[oó]n\s+anticipada|resolver\s+anticipadamente|rescind\w+|abandon\w+"
    r"|antes\s+(?:del\s+vencimiento|de\s+la\s+(?:finalizaci[oó]n|terminaci[oó]n|fecha))|extinci[oó]n\s+anticipada",
    re.IGNORECASE,
)
_ALL_REMAINING = re.compile(
    r"(?:totalidad|todas?)\s+(?:de\s+)?(?:las\s+)?rentas?\s+(?:\w+\s+){0,2}?(?:pendientes|restantes)"
    r"|rentas?\s+(?:pendientes|restantes|que\s+(?:resten|queden))(?:\s+\w+){0,4}\s+hasta\s+(?:el\s+|la\s+)?(?:final|vencimiento|t[eé]rmino|finalizaci[oó]n)"
    r"|(?:importe|rentas?)\s+(?:\w+\s+){0,3}(?:del?\s+)?resto\s+del?\s+(?:contrato|plazo|per[ií]odo)",
    re.IGNORECASE,
)
_PER_YEAR = re.compile(r"por\s+cada\s+año|por\s+año|proporcional|parte\s+proporcional", re.IGNORECASE)
_NOTICE = re.compile(
    r"(?:preaviso|antelaci[oó]n|aviso\s+previo)\s+(?:m[ií]nim[oa]\s+)?(?:de\s+)?(?:al\s+menos\s+)?"
    r"(\w+)\s*(?:\(\d+\)\s*)?(d[ií]as|mes(?:es)?)"
    r"|(\w+)\s*(?:\(\d+\)\s*)?(d[ií]as|mes(?:es)?)\s+de\s+(?:preaviso|antelaci[oó]n)",
    re.IGNORECASE,
)
_WAIT = re.compile(
    r"(?:transcurrid[oa]s?|cumplid[oa]s?|a\s+partir\s+de|despu[eé]s\s+de|tras|m[ií]nimo\s+de|permanencia\s+(?:m[ií]nima\s+)?de)\s+(?:al\s+menos\s+)?"
    r"(?:(?:el|los)\s+)?(?:primer(?:os)?\s+)?(\w+)\s*(?:\(\d+\)\s*)?(años?|mes(?:es)?)",
    re.IGNORECASE,
)


def _months_from(number: str, unit: str) -> float | None:
    n = parse_number(number)
    if n is None:
        return None
    unit = unit.lower()
    if unit.startswith("d"):
        return n / 30
    return n * 12 if unit.startswith("a") else n


def withdrawal_penalty(ctx: Context) -> list:
    rule = "lau.withdrawal_penalty"
    hits = [
        (p, s) for p, s in ctx.sentences
        if _WITHDRAWAL.search(s) and re.search(_TENANT, s, re.IGNORECASE)
        and not re.search(r"renov|necesidad\s+(?:del?\s+(?:la\s+)?(?:arrendador|propiedad)|de\s+ocupar)", s, re.IGNORECASE)
    ]
    if not hits:
        return []
    signed = ctx.fact("signing_date")
    if signed is None:
        return [unchecked(ctx, rule, "date")]
    if signed < LEY_4_2013:
        return []
    out, term = [], ctx.fact("term_months")
    title = {"en": "Early-termination penalty above the legal limit", "es": "Penalización por desistimiento superior al límite legal"}
    law = {
        "en": " The tenant may withdraw after six months with 30 days' notice; the parties may agree a "
              "penalty of at most one month's rent per remaining year, pro rata (Art. 11 LAU).",
        "es": " El arrendatario puede desistir transcurridos seis meses con treinta días de preaviso; solo "
              "cabe pactar una indemnización de una mensualidad por cada año que reste, en proporción (art. 11 LAU).",
    }
    for p, s in hits:
        if m := _ALL_REMAINING.search(s):
            out.append(finding(rule, p, m.group(0), "high", ctx.msg(title), ctx.msg({
                "en": "If the tenant leaves early, the contract charges all the rent left until the end of the term.",
                "es": "Si el arrendatario se va antes, el contrato le cobra todas las rentas hasta el final del plazo.",
            }) + ctx.msg(law), "11"))
            break
        pay = re.search(r"indemniz|penaliz|abonar|pagar", s, re.IGNORECASE)
        if pay and (months := first_months(s[pay.start():pay.start() + 90])):
            per_year = _PER_YEAR.search(s)
            if per_year and months[0] > 1.001:
                out.append(finding(rule, p, months[1], "high", ctx.msg(title), ctx.msg({
                    "en": "The contract sets a penalty of {n} months' rent per remaining year.",
                    "es": "El contrato fija una indemnización de {n} mensualidades por cada año que reste.",
                }, n=_fmt(months[0])) + ctx.msg(law), "11"))
                break
            if not per_year and term is not None and months[0] > (term - 6) / 12 + 0.001:
                out.append(finding(rule, p, months[1], "high", ctx.msg(title), ctx.msg({
                    "en": "The contract sets a flat penalty of {n} months' rent; in a {t}-month lease no more "
                          "than {cap} can be due.",
                    "es": "El contrato fija una indemnización fija de {n} mensualidades; en un contrato de {t} "
                          "meses no pueden deberse más de {cap}.",
                }, n=_fmt(months[0]), t=_fmt(term), cap=_fmt(round((term - 6) / 12, 2))) + ctx.msg(law), "11"))
                break
    for p, s in hits:
        if out:
            break
        notice = _NOTICE.search(s)
        if notice:
            number, unit = (notice.group(1), notice.group(2)) if notice.group(1) else (notice.group(3), notice.group(4))
            months = _months_from(number, unit)
            if months is not None and months > 1.05:
                out.append(finding(rule, p, notice.group(0), "medium",
                    ctx.msg({"en": "Notice for early termination longer than 30 days", "es": "Preaviso de desistimiento superior a treinta días"}),
                    ctx.msg({
                        "en": "The contract requires more than 30 days' notice to withdraw.",
                        "es": "El contrato exige un preaviso superior a treinta días para desistir.",
                    }) + ctx.msg(law), "11"))
                break
        wait = _WAIT.search(s)
        if wait and (months := _months_from(wait.group(1), wait.group(2))) is not None and months > 6.001:
            out.append(finding(rule, p, wait.group(0), "medium",
                ctx.msg({"en": "Early termination barred beyond six months", "es": "Desistimiento vedado más allá de seis meses"}),
                ctx.msg({
                    "en": "The contract lets the tenant withdraw only after {n} months.",
                    "es": "El contrato solo permite desistir tras {n} meses.",
                }, n=_fmt(months)) + ctx.msg(law), "11"))
            break
    return out


# --- Art. 18.1: rent update capped by the IPC -----------------------------------------------------

_UPDATE = re.compile(r"actualiz|revis(?:i[oó]n|ar[aá])|incrementar[aá]|aumentar[aá]|se\s+increment|se\s+aument", re.IGNORECASE)
_IPC_PLUS = re.compile(
    r"(?:\bIPC\b|[ií]ndice\s+(?:general\s+)?(?:nacional\s+)?de\s+precios\s+(?:al|de)\s+consumo)[^;]{0,200}?"
    r"(?:\bm[aá]s\b|\+|incrementad[oa]\s+en|adicional(?:mente)?|sumando|a\s+lo\s+que\s+se\s+sumar[aá])\s*(?:un|el)?\s*"
    r"(\d+(?:[.,]\d+)?|uno|dos|tres|cuatro|cinco)\s*(?:\(\d+(?:[.,]\d+)?\)\s*)?(?:%|por\s+ciento|puntos?)",
    re.IGNORECASE,
)
_GREATER_OF = re.compile(r"(?:el\s+)?mayor\s+(?:de|entre)[^.;]{0,80}(?:\bIPC\b|precios\s+(?:al|de)\s+consumo)", re.IGNORECASE)
_FIXED = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:%|por\s+ciento)", re.IGNORECASE)


def rent_update(ctx: Context) -> list:
    rule = "lau.rent_update"
    hits = [(p, s) for p, s in ctx.sentences if _UPDATE.search(s) and re.search(r"renta|alquiler", s, re.IGNORECASE)]
    if not hits:
        return []
    candidates = []
    for p, s in hits:
        if m := _IPC_PLUS.search(s):
            candidates.append(("plus", p, m))
        elif m := _GREATER_OF.search(s):
            candidates.append(("greater", p, m))
        elif not re.search(r"\bIPC\b|precios\s+(?:al|de)\s+consumo|[ií]ndice", s, re.IGNORECASE) and (m := _FIXED.search(s)):
            candidates.append(("fixed", p, m))
    if not candidates:
        return []
    signed = ctx.fact("signing_date")
    if signed is None:
        return [unchecked(ctx, rule, "date")]
    if signed < RDL_7_2019:
        return [unchecked(ctx, rule, "date_window")] if in_rdl_21_2018_window(signed) else []
    kind, p, m = candidates[0]
    law = {
        "en": " During the lease the yearly update may not exceed the change in the Consumer Price Index "
              "(IPC) (Art. 18.1 LAU).",
        "es": " La actualización anual no puede exceder de la variación porcentual del Índice de Precios "
              "al Consumo (art. 18.1 LAU).",
    }
    if kind == "plus":
        return [finding(rule, p, m.group(0), "high",
            ctx.msg({"en": "Rent update above the IPC", "es": "Actualización de renta superior al IPC"}),
            ctx.msg({"en": "The contract updates the rent by the IPC plus {n} points.",
                     "es": "El contrato actualiza la renta con el IPC más {n} puntos."}, n=_fmt(parse_number(m.group(1)) or 0)) + ctx.msg(law),
            "18")]
    if kind == "greater":
        return [finding(rule, p, m.group(0), "medium",
            ctx.msg({"en": "Rent update can exceed the IPC", "es": "La actualización puede superar el IPC"}),
            ctx.msg({"en": "The contract applies the greater of the IPC and another figure, which exceeds the IPC whenever the IPC is lower.",
                     "es": "El contrato aplica el mayor entre el IPC y otra cifra, lo que supera el IPC cuando este sea menor."}) + ctx.msg(law),
            "18")]
    return [finding(rule, p, m.group(0), "low",
        ctx.msg({"en": "Fixed rent increase may exceed the IPC", "es": "Incremento fijo que puede superar el IPC"}),
        ctx.msg({"en": "The contract raises the rent by a fixed {n}% a year; in a year when the IPC rises less, the excess is not due.",
                 "es": "El contrato sube la renta un {n} % fijo al año; en un año en que el IPC suba menos, el exceso no es exigible."},
                n=m.group(1)) + ctx.msg(law),
        "18")]


RULES = [deposit, guarantee, agency_fees, advance_rent, extension_waiver, withdrawal_penalty, rent_update]
