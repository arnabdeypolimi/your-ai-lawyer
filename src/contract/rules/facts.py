"""Read the facts the rental rules need from a Spanish lease's passages.

Regular expressions for the plain cases only. A fact that is not found is left out of the result
(unknown); nothing is guessed. Every fact keeps the passage and the words it was read from.
"""

import re
from datetime import date

from src.contract.rules.base import Fact

NUMBER_WORDS = {
    "un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
    "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "quince": 15,
    "veinte": 20, "treinta": 30, "cuarenta": 40, "sesenta": 60, "noventa": 90, "media": 0.5,
    "medio": 0.5, "primer": 1, "primero": 1,
}
MONTHS = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
    "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}

_NUM = r"(?:\d+(?:[.,]\d+)?|" + "|".join(sorted(NUMBER_WORDS, key=len, reverse=True)) + r")"
_AMOUNT = re.compile(
    r"(?:(?:€|EUR|euros?)\s*(\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)"
    r"|(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)\s*(?:€|EUR\b|euros?\b))",
    re.IGNORECASE,
)
_MONTHS_OF_RENT = re.compile(
    rf"\b({_NUM})\s*\(?\d*\)?\s*(?:mensualidad(?:es)?|meses?|mes)\b", re.IGNORECASE
)
_YEARS_OR_MONTHS = re.compile(rf"\b({_NUM})\s*\(?\d*\)?\s*(años?|mes(?:es)?)\b", re.IGNORECASE)
_SENTENCE_SPLIT = re.compile(r"(?<=[.;:])\s+(?=[A-ZÁÉÍÓÚÑ¿¡\"«(]|\d+[.)]\s)")


def clean(text: str) -> str:
    """Join words broken across lines ("fian- za") and collapse whitespace."""
    text = re.sub(r"(\w)- (\w)", r"\1\2", text)
    return re.sub(r"\s+", " ", text).strip()


_ABBREV_END = re.compile(
    r"(?:^|[\s(])(?:D|Dª|Dña|Sr|Sra|Srta|Art|art|arts|núm|Núm|n\.º|nº|S\.L|S\.A|S\.L\.U|S\.A\.U|Avda|C|Excmo|Ilmo|Uds?)\.$"
)


def _is_heading(piece: str) -> bool:
    """A clause heading such as "Cuarta.- Fianza." that belongs with the sentence after it."""
    return len(piece.split()) <= 4 and len(piece) <= 40


def sentences(passages: list[dict]) -> list[tuple[int, str]]:
    out = []
    for p in passages:
        pieces: list[str] = []
        for piece in _SENTENCE_SPLIT.split(clean(p["text"])):
            if pieces and (_ABBREV_END.search(pieces[-1]) or _is_heading(pieces[-1])):
                pieces[-1] += " " + piece
            else:
                pieces.append(piece)
        out.extend((p["id"], s.strip()) for s in pieces if s.strip())
    return out


def parse_number(token: str) -> float | None:
    token = token.strip().lower()
    if token in NUMBER_WORDS:
        return float(NUMBER_WORDS[token])
    try:
        return float(token.replace(",", "."))
    except ValueError:
        return None


def parse_amount(token: str) -> float | None:
    token = token.replace(" ", "")
    if "," in token:
        token = token.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", token):
        token = token.replace(".", "")
    try:
        return float(token)
    except ValueError:
        return None


def first_amount(text: str) -> tuple[float, str] | None:
    m = _AMOUNT.search(text)
    if not m:
        return None
    value = parse_amount(m.group(1) or m.group(2))
    return (value, m.group(0)) if value else None


_PERIOD_BEFORE = re.compile(
    r"(?:plazo\s+(?:m[aá]ximo\s+)?de|dentro\s+de|antes\s+de|\ben|durante|tras|despu[eé]s\s+de|transcurrid[oa]s?"
    r"|impago\s+de|cada|preaviso\s+de|antelaci[oó]n\s+de|m[ií]nimo\s+de)\s*$",
    re.IGNORECASE,
)


def first_months(text: str) -> tuple[float, str] | None:
    """First "N mensualidades / meses" that is an amount of rent, not a period ("en el plazo de dos meses")."""
    for m in _MONTHS_OF_RENT.finditer(text):
        if _PERIOD_BEFORE.search(text[max(0, m.start() - 25):m.start()]):
            continue
        value = parse_number(m.group(1))
        return (value, m.group(0)) if value else None
    return None


def _window(sentence: str, start: int, size: int = 160) -> str:
    return sentence[start:start + size]


# --- use of the property -------------------------------------------------------------------------

_DWELLING = re.compile(
    r"arrendamiento de (?:la )?vivienda|vivienda habitual|vivienda permanente|uso de vivienda"
    r"|destin\w+ (?:exclusivamente )?(?:a|como) vivienda|alquiler de (?:la )?vivienda|residencia habitual"
    r"|cede\w* en (?:arrendamiento|alquiler)[^.;]{0,40}?\bla vivienda",
    re.IGNORECASE,
)
_OTHER_USE = re.compile(
    r"arrendamiento (?:para|de) uso distinto|arrendamiento de temporada|por temporada"
    r"|local (?:comercial|de negocio)|arrendamiento de(?:l)? local|uso tur[ií]stico|vacacional"
    r"|arrendamiento de (?:una )?habitaci[oó]n|alquiler de (?:una )?habitaci[oó]n",
    re.IGNORECASE,
)


_PROHIBITED = re.compile(
    r"prohib|no\s+podr[aá]|queda\s+excluid|en\s+ning[uú]n\s+caso|no\s+se\s+permit|se\s+obliga\s+a\s+no"
    r"|abstener|no\s+(?:\w+\s+){0,3}?destin|no\s+(?:est[aá]|ser[aá])\s+permitid|excluye|salvo\s+autorizaci[oó]n",
    re.IGNORECASE,
)


def _use(sents) -> Fact | None:
    dwelling = next(((p, m.group(0)) for p, s in sents if (m := _DWELLING.search(s))), None)
    other = next(((p, m.group(0)) for p, s in sents
                  if (m := _OTHER_USE.search(s)) and not _PROHIBITED.search(s)), None)
    if dwelling and not other:
        return Fact("dwelling", *dwelling)
    if other and not dwelling:
        return Fact("other", *other)
    return None


# --- money ---------------------------------------------------------------------------------------

_RENT = re.compile(r"\brenta\b|\balquiler\b|\bmerced\b", re.IGNORECASE)
_NOT_RENT = re.compile(r"fianza|garant[ií]a|\baval\b|dep[oó]sito|honorarios|gastos|actualiz|penaliz|indemniz", re.IGNORECASE)
_YEARLY_BEFORE = re.compile(r"(?:\banual|\bal\s+año|\bpor\s+año|\bcada\s+año)\b[^.;,]{0,25}$", re.IGNORECASE)
_YEARLY_AFTER = re.compile(r"^\s*(?:\([^)]*\)\s*)?(?:anuales|al\s+año|por\s+año|cada\s+año)\b", re.IGNORECASE)


def _monthly_rent(sents) -> Fact | None:
    for p, s in sents:
        if not _RENT.search(s) or _NOT_RENT.search(s):
            continue
        start = _RENT.search(s).start()
        m = _AMOUNT.search(s, start)
        if not m or not (value := parse_amount(m.group(1) or m.group(2))):
            continue
        quote = m.group(0)
        # Yearly only when the words next to the amount say so ("renta anual de 12.000 €",
        # "12.000 € anuales"), not because "anualmente" appears elsewhere in the sentence.
        if _YEARLY_BEFORE.search(s[start:m.start()]) or _YEARLY_AFTER.search(s[m.end():]):
            value = round(value / 12, 2)
        return Fact(value, p, quote)
    return None


_DEPOSIT = re.compile(r"\bfianza\b", re.IGNORECASE)
_PUBLIC_DEPOSIT = re.compile(
    r"organismo|instituto|incas[oò]l|ivima|agencia de vivienda|comunidad aut[oó]noma|administraci[oó]n|deposit(?:ar|ad)",
    re.IGNORECASE,
)


def _months(text: str, rent: float | None) -> tuple[float, str] | None:
    months = first_months(text)
    amount = first_amount(text)
    if months and (not amount or text.find(months[1]) <= text.find(amount[1])):
        return months
    if amount and rent:
        return round(amount[0] / rent, 2), amount[1]
    return None


def _deposit(sents, rent) -> tuple[Fact | None, bool]:
    """(deposit in months, whether a deposit clause was seen)."""
    seen = False
    for p, s in sents:
        m = _DEPOSIT.search(s)
        if not m:
            continue
        seen = True
        window = _window(s, m.start())
        if g := _GUARANTEE.search(window):
            window = window[:g.start()]
        hit = _months(window, rent)
        if not hit and not _GUARANTEE.search(s[:m.start()]):
            hit = _months(s[:m.start()], rent)
        if hit:
            return Fact(hit[0], p, hit[1]), True
    return None, seen


_GUARANTEE = re.compile(
    r"garant[ií]a\s+adicional|\baval(?:\s+bancario)?\b|dep[oó]sito(?:\s+(?:adicional|de\s+garant[ií]a|en\s+garant[ií]a))?",
    re.IGNORECASE,
)


def _guarantees(sents, rent) -> tuple[Fact | None, bool]:
    """Sum of extra guarantees in months, and whether a guarantee whose size is unknown was seen."""
    total, first, unknown = 0.0, None, False
    for p, s in sents:
        for m in _GUARANTEE.finditer(s):
            window = _window(s, m.start())
            if re.match(r"dep[oó]sito\s+de\s+la\s+fianza", window, re.IGNORECASE) or _PUBLIC_DEPOSIT.search(window[:80]):
                continue  # the lodging of the cash fianza with a public body
            rest = window[len(m.group(0)):]
            if d := _DEPOSIT.search(rest):
                rest = rest[:d.start()]
            hit = _months(rest, rent)
            if not hit:
                unknown = True
                continue
            total += hit[0]
            first = first or (p, hit[1])
            break  # one guarantee per sentence
    if first is None:
        return None, unknown
    return Fact(round(total, 2), first[0], first[1]), unknown


# --- term, advance payment, dates, landlord ------------------------------------------------------

_TERM = re.compile(
    r"duraci[oó]n|plazo\s+de\s+(?:duraci[oó]n|vigencia)|plazo\s+del\s+(?:contrato|arrendamiento)"
    r"|(?:por|durante)\s+un\s+(?:plazo|per[ií]odo)|vigencia\s+del\s+(?:contrato|arrendamiento)"
    r"|(?:celebra|concierta|pacta|suscribe|otorga|establece)\s+por|\bplazo\s*[.:-]",
    re.IGNORECASE,
)


def _term(sents) -> Fact | None:
    for p, s in sents:
        m = _TERM.search(s)
        if not m:
            continue
        hit = _YEARS_OR_MONTHS.search(_window(s, m.start(), 140))
        if not hit:
            continue
        n = parse_number(hit.group(1))
        if not n:
            continue
        months = n * 12 if hit.group(2).lower().startswith("a") else n
        return Fact(months, p, hit.group(0))
    return None


_ADVANCE = re.compile(r"por\s+adelantado|anticipad[oa]s?|adelantad[oa]s?|por\s+anticipado", re.IGNORECASE)
_PERIOD = {"trimestr": 3, "semestr": 6, "anual": 12, "año": 12, "bimestr": 2, "bimensual": 2}


def _advance(sents) -> Fact | None:
    for p, s in sents:
        if not _ADVANCE.search(s) or _DEPOSIT.search(s) or _GUARANTEE.search(s):
            continue
        if not _RENT.search(s) and not re.search(r"mensualidad|pago", s, re.IGNORECASE):
            continue
        for stem, months in _PERIOD.items():
            # The period must qualify the advance payment: "por trimestres anticipados",
            # "pagos semestrales por adelantado"; "se actualizará anualmente" does not.
            m = re.search(rf"\b(?:por\s+)?{stem}\w*\s+(?:y\s+)?(?:por\s+)?(?:anticipad|adelantad)\w*", s, re.IGNORECASE)
            if m:
                return Fact(float(months), p, m.group(0))
        # A count of months must sit next to the advance phrase ("abona por adelantado tres
        # mensualidades"), not anywhere in the sentence ("actualizada transcurridos doce meses").
        for a in _ADVANCE.finditer(s):
            hit = first_months(s[max(0, a.start() - 60):a.end() + 60])
            if hit and hit[0] >= 1:
                return Fact(hit[0], p, hit[1])
    return None


_SIGNED = re.compile(
    r"\ba\s+(\d{1,2})\s*[º°]?\s+de\s+(" + "|".join(MONTHS) + r")\s+del?\s+(\d{4})", re.IGNORECASE
)
_LONG_DATE = re.compile(r"\b(\d{1,2})\s*[º°]?\s+de\s+(" + "|".join(MONTHS) + r")\s+del?\s+(\d{4})", re.IGNORECASE)
_SHORT_DATE = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b")


def _make_date(day, month, year) -> date | None:
    try:
        month = MONTHS[month.lower()] if isinstance(month, str) and not month.isdigit() else int(month)
        return date(int(year), month, int(day))
    except (ValueError, KeyError):
        return None


_SIGNING_WORDS = re.compile(r"\bfirm|suscrib|en\s+prueba\s+de\s+conformidad|otorgan|reunidos", re.IGNORECASE)
_OTHER_DATE_WORDS = re.compile(r"escritura|inscri|adquiri|registro|notari|efectos|desde\s+el|hasta\s+el|a\s+partir", re.IGNORECASE)


def _signing_date(passages, sents) -> Fact | None:
    """The date of signature: a "a 15 de enero de 2024" next to a signing word, else one in the opening
    or closing passages, else any such date that is not about a deed, a registry or an effective date."""
    ids = [x["id"] for x in passages]
    edges = set(ids[:3] + ids[-3:])
    candidates = []
    for p, s in sents:
        for m in _SIGNED.finditer(s):
            d = _make_date(*m.groups())
            if not d:
                continue
            near = s[max(0, m.start() - 80):m.end() + 20]
            if _OTHER_DATE_WORDS.search(near):
                continue
            rank = 0 if _SIGNING_WORDS.search(near) else 1 if p in edges else 2
            candidates.append((rank, p, d, m.group(0)))
    if candidates:
        _, p, d, quote = min(candidates, key=lambda c: (c[0], c[1]))
        return Fact(d, p, quote)
    for p, s in sents:
        if p not in edges:
            continue
        for pattern in (_LONG_DATE, _SHORT_DATE):
            if m := pattern.search(s):
                if d := _make_date(*m.groups()):
                    return Fact(d, p, m.group(0))
    return None


_LANDLORD_LABEL = re.compile(
    r"(?:en\s+adelante|en\s+lo\s+sucesivo)[^.]{0,40}?(?:parte\s+)?(?:arrendador(?:a)?|propiedad)\b"
    r"|(?:\bcomo|en\s+calidad\s+de)\s+(?:la\s+|el\s+)?(?:parte\s+)?(?:arrendador(?:a)?|propiedad)\b",
    re.IGNORECASE,
)
_COMPANY = re.compile(
    r"\bS\.\s?L\.(?:U\.)?|\bS\.\s?A\.(?:U\.)?|\bS\.?L\.?U?\b(?=[\s,.)])|\bS\.?A\.?U?\b(?=[\s,.)])"
    r"|\bsociedad\s+(?:limitada|an[oó]nima|mercantil|cooperativa)\b|\bmercantil\b|\bCIF\b"
    r"|\bentidad\s+mercantil\b|\bcompañ[ií]a\s+mercantil\b|\bSOCIMI\b",
)
_TENANT_LABEL = re.compile(
    r"(?:en\s+adelante|en\s+lo\s+sucesivo|\bcomo|en\s+calidad\s+de)[^.]{0,40}?(?:parte\s+)?(?:arrendatari[oa]|inquilin[oa])\b",
    re.IGNORECASE,
)
_PERSON = re.compile(r"\bD\.ª?\s|\bD[ªa]\.\s|\bDon\b|\bDoña\b|\bDNI\b|\bNIE\b|mayor de edad", re.IGNORECASE)


def _landlord(sents) -> Fact | None:
    for p, s in sents:
        m = _LANDLORD_LABEL.search(s)
        if not m:
            continue
        # The landlord's party runs from the end of the previous party's label (a tenant named
        # first) up to the landlord's label.
        before = s[:m.start()]
        tenant = None
        for tenant in _TENANT_LABEL.finditer(before):
            pass
        party = before[tenant.end():] if tenant else before
        if c := _COMPANY.search(party):
            return Fact("company", p, c.group(0))
        if h := _PERSON.search(party):
            return Fact("person", p, h.group(0))
        return None
    return None


def extract_facts(passages: list[dict]) -> dict[str, Fact]:
    sents = sentences(passages)
    facts: dict[str, Fact] = {}

    def put(name, fact):
        if fact is not None:
            facts[name] = fact

    put("use", _use(sents))
    rent = _monthly_rent(sents)
    put("monthly_rent", rent)
    rent_value = rent.value if rent else None
    deposit, deposit_seen = _deposit(sents, rent_value)
    put("deposit_months", deposit)
    if deposit_seen and deposit is None:
        facts["deposit_unread"] = Fact(True, -1, "")
    guarantee, guarantee_unknown = _guarantees(sents, rent_value)
    put("guarantee_months", guarantee)
    if guarantee_unknown:
        facts["guarantee_unread"] = Fact(True, -1, "")
    put("term_months", _term(sents))
    put("advance_months", _advance(sents))
    put("signing_date", _signing_date(passages, sents))
    put("landlord_type", _landlord(sents))
    return facts
