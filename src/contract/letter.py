"""Draft a tenant's letter to the landlord from a reviewed contract.

Claude writes `<stem>.review/letter.json`; this module validates it against the review and renders
`<stem>.letter.md` in Spanish or Catalan. The fixed parts (structure, formulas, the invitation to
negotiate) follow `docs/rules/letter.md`. The letter can only assert what the review supports:

- every claim points at a finding of the review (by its number in `--list`) or at an omission;
- a `low` finding cannot be claimed: it is a point to look at, not one to assert;
- the clause text and the legal citations are copied from the finding, never typed again;
- an article or judgment named in the free text must be one the claim's finding cites;
- names, ids and addresses that are missing become visible blanks, never guesses.
"""

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

from rich.console import Console

from src.contract.findings import (
    ChromaCitationIndex, CitationIndex, FindingsError, load_review, validate,
)
from src.contract.letter_pdf import is_our_pdf, unprintable, write_pdf
from src.contract.paths import (
    LETTER_MARKER, file_md5, is_our_letter, letter_md, letter_pdf, resolve_pdf, review_dir,
)
from src.compiler.parser import normalize_article_ref

LANGUAGES = ("es", "ca")
MIN_DAYS, MAX_DAYS, DEFAULT_DAYS = 30, 90, 30  # LO 1/2025 art. 10.4.a: 30 natural days without a reply
MASC_LAW = "BOE-A-2025-76"      # Ley Orgánica 1/2025 (pre-claim negotiation requirement)
CIVIL_CODE = "BOE-A-1889-4763"
BLANK = "[__________]"

console = Console()

_MONTHS = {
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
           "octubre", "noviembre", "diciembre"],
    "ca": ["gener", "febrer", "març", "abril", "maig", "juny", "juliol", "agost", "setembre",
           "octubre", "novembre", "desembre"],
}

_TEXT = {
    "es": {
        "id": "DNI/NIE", "place_date": "En {place}, a {date}",
        "subject_label": "Asunto",
        "subject": "Requerimiento y propuesta de negociación sobre el contrato de arrendamiento de {property}",
        "greeting": {"company": "Estimados señores:", "person": "Estimado/a Sr./Sra.:"},
        "intro": ("Me dirijo a ustedes como parte arrendataria de {property}, en virtud del contrato "
                  "de arrendamiento firmado el {signed}, para exponerles lo siguiente."),
        "facts": "HECHOS", "claims": "CLÁUSULAS Y EXTREMOS QUE SE CUESTIONAN", "clause": "Cláusula",
        "missing": "El contrato no recoge", "basis": "Fundamento", "request": "Lo que solicito",
        "proposal": "PROPUESTA DE ACUERDO", "invitation": "INVITACIÓN A NEGOCIAR",
        "invite": ("Les invito a negociar una solución sobre los extremos anteriores y a responder por "
                   "escrito a esta propuesta en el plazo de {days} días naturales desde su recepción{channel}. "
                   "Quedo a su disposición para mantener una reunión o conversación con ese fin."),
        "channel": ", en {channel}",
        "masc": ("Esta comunicación constituye una solicitud de negociación previa a la vía judicial, "
                 "a los efectos de los artículos 5, 7 y 10 de la {law}. Si transcurre el plazo indicado "
                 "sin respuesta por escrito, entenderé terminada la negociación sin acuerdo y ejercitaré "
                 "las acciones que me correspondan."),
        "no_masc": ("Si transcurre el plazo indicado sin respuesta por escrito, entenderé que no hay "
                    "voluntad de acuerdo y ejercitaré las acciones que me correspondan."),
        "civil": "Esta comunicación se realiza también a los efectos de los artículos 1100 y 1973 del Código Civil.",
        "lawyer": "Les comunico que en esta negociación actuaré con asistencia letrada.",
        "closing": "Sin otro particular, les saluda atentamente,", "signed": "Fdo.:",
        "attachments": "Documentos que se acompañan",
        "article": "artículo", "articles": "artículos", "and": "y",
        "disposition": {"da": "disposición adicional", "dt": "disposición transitoria",
                        "df": "disposición final", "dd": "disposición derogatoria"},
        "judgment": "{roj}, fundamento jurídico {fj}",
        "of_the": {"Ley": "la ", "Real": "el ", "Decreto": "el ", "Decreto-ley": "el ", "Código": "el ",
                   "Constitución": "la ", "Orden": "la ", "Resolución": "la ", "Instrumento": "el "},
    },
    "ca": {
        "id": "DNI/NIE", "place_date": "{place}, {date}",
        "subject_label": "Assumpte",
        "subject": "Requeriment i proposta de negociació sobre el contracte d'arrendament de {property}",
        "greeting": {"company": "Benvolguts senyors:", "person": "Benvolgut/da senyor/a:"},
        "intro": ("M'adreço a vostès com a part arrendatària de {property}, en virtut del contracte "
                  "d'arrendament signat el {signed}, per exposar-los el següent."),
        "facts": "FETS", "claims": "CLÀUSULES I EXTREMS QUE ES QÜESTIONEN", "clause": "Clàusula",
        "missing": "El contracte no recull", "basis": "Fonament", "request": "El que sol·licito",
        "proposal": "PROPOSTA D'ACORD", "invitation": "INVITACIÓ A NEGOCIAR",
        "invite": ("Els convido a negociar una solució sobre els extrems anteriors i a respondre per "
                   "escrit a aquesta proposta en el termini de {days} dies naturals des de la seva recepció{channel}. "
                   "Resto a la seva disposició per mantenir una reunió o conversa amb aquesta finalitat."),
        "channel": ", a {channel}",
        "masc": ("Aquesta comunicació constitueix una sol·licitud de negociació prèvia a la via judicial, "
                 "als efectes dels articles 5, 7 i 10 de la {law}. Si transcorre el termini indicat sense "
                 "resposta per escrit, entendré acabada la negociació sense acord i exerciré les accions "
                 "que em corresponguin."),
        "no_masc": ("Si transcorre el termini indicat sense resposta per escrit, entendré que no hi ha "
                    "voluntat d'acord i exerciré les accions que em corresponguin."),
        "civil": "Aquesta comunicació es fa també als efectes dels articles 1100 i 1973 del Codi civil espanyol.",
        "lawyer": "Els comunico que en aquesta negociació actuaré amb assistència lletrada.",
        "closing": "Atentament,", "signed": "Signat:",
        "attachments": "Documents que s'adjunten",
        "article": "article", "articles": "articles", "and": "i",
        "disposition": {"da": "disposició addicional", "dt": "disposició transitòria",
                        "df": "disposició final", "dd": "disposició derogatòria"},
        "judgment": "{roj}, fonament jurídic {fj}",
        # titles are indexed in Spanish, so they keep the Spanish article
        "of_the": {"Ley": "la ", "Real": "el ", "Decreto": "el ", "Decreto-ley": "el ", "Código": "el ",
                   "Constitución": "la ", "Orden": "la ", "Resolución": "la ", "Instrumento": "el "},
    },
}

# An article, a disposition or a judgment named in free text must be backed by the claim's citations.
_NUM = r"\d+(?:\.\d{3}(?!\d))?(?:[.-]\d+)*(?:\s*(?:bis|ter|qu[áa]ter|quinquies|sexies)\b)?"
_ART_ONE = re.compile(rf"\b(?:art\.?|art[íi]culo|article)\s*({_NUM})", re.I)
# Only the plural takes a list: "art. 36 y 3 meses" names article 36 alone.
_ART_MANY = re.compile(rf"\b(?:arts\.?|art[íi]culos|articles)\s*({_NUM}(?:\s*(?:,|y|e|i|o)\s*{_NUM})*)", re.I)
_DISPOSITION = re.compile(
    r"\b(?:disposici[óo]n?\s+(ad{1,2}icional|transit[oò]ria|final|derogat[oò]ria)\s+([\wáéíóúàèòç]+)"
    r"|(D[ATFD])\s*(\d+))", re.I)
_DISPOSITION_CODE = {"ad": "da", "tr": "dt", "fi": "df", "de": "dd"}
_ROJ_MENTION = re.compile(
    r"\b((?:S|A)(?:TS|AP|TSJ|AN|TC|JPI|JPII|JM|JS|JSO|JCA|JP|JI|JVM))\s+((?:[A-Z]{1,3}\s+)?\d+/\d{4})\b", re.I)


class LetterError(Exception):
    pass


# --- reading the review --------------------------------------------------------------------------

def usable_findings(review: dict) -> list[dict]:
    """The review's findings in the order `--list` numbers them (1-based)."""
    return list(review.get("findings", []))


def _passage_text(passages_doc: dict, passage_id: int) -> str:
    for p in passages_doc.get("passages", []):
        if p.get("id") == passage_id:
            return " ".join(str(p.get("text", "")).split())
    return ""


def _article_key(ref) -> str:
    """One comparable form for an article as cited and as written in prose.

    "Art. 36.1" -> "36", "54 bis" -> "54bis", "1.902" -> "1902", "211-1" -> "211-1", "DA 11" -> "da11".
    """
    text = normalize_article_ref(str(ref)) or str(ref)
    text = re.sub(r"\s+", "", text.lower())
    text = re.sub(r"^(\d{1,2})\.(\d{3})(?!\d)", r"\1\2", text)  # thousands dot (Código Civil style)
    if "-" in text or not text[:1].isdigit():
        return text
    main, _, rest = text.partition(".")
    suffix = re.search(r"[a-záé]+$", rest)
    return main + (suffix.group(0) if suffix else "")


def _roj_key(roj) -> str:
    return re.sub(r"\s+", "", str(roj)).upper()


def _article_numbers(citations: list[dict]) -> set[str]:
    return {_article_key(c["article"]) for c in citations if c.get("article") is not None}


def _mentions(text: str) -> tuple[set[str], set[str]]:
    """Articles (and dispositions) and ROJs named in a piece of free text, as comparable keys."""
    articles = {_article_key(m.group(1)) for m in _ART_ONE.finditer(text)}
    for m in _ART_MANY.finditer(text):
        articles |= {_article_key(n) for n in re.findall(_NUM, m.group(1), re.I)}
    for m in _DISPOSITION.finditer(text):
        if m.group(3):
            articles.add(_article_key(m.group(3) + m.group(4)))
        else:
            kind = {"ad": "adicional", "tr": "transitoria", "fi": "final", "de": "derogatoria"}[m.group(1)[:2].lower()]
            key = _article_key(f"disposición {kind} {m.group(2)}")
            # a word the parser cannot read as a number (Catalan ordinals) stays as written, and fails
            articles.add(key if re.fullmatch(r"d[atfd]\d+\w*", key)
                         else f"{_DISPOSITION_CODE[m.group(1)[:2].lower()]}:{m.group(2).lower()}")
    rojs = {" ".join(f"{m.group(1)} {m.group(2)}".upper().split()) for m in _ROJ_MENTION.finditer(text)}
    return articles, rojs


def clause_text(finding: dict, passages_doc: dict) -> str:
    """The words to print as the contract's clause: the finding's quote only if the passage has it."""
    passage = _passage_text(passages_doc, finding.get("passage"))
    quote = " ".join(str(finding.get("quote") or "").split())

    def squash(text: str) -> str:
        return "".join(ch for ch in text.casefold() if ch.isalnum())

    if quote and squash(quote) and squash(quote) in squash(passage):
        return quote
    return passage or quote


# --- validation ----------------------------------------------------------------------------------

def _non_blank(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _check_party(letter: dict, key: str, problems: list[str]) -> None:
    party = letter.get(key)
    if party is None:
        return
    if not isinstance(party, dict):
        problems.append(f"{key}: must be an object with name, id and address (any may be left out)")
        return
    for field in ("name", "id", "address", "email"):
        if party.get(field) is not None and not _non_blank(party[field]):
            problems.append(f"{key}.{field}: must be a non-empty string or left out")
    if key == "recipient" and party.get("kind", "company") not in ("company", "person"):
        problems.append('recipient.kind: must be "company" or "person"')


def _check_free_text(text: str, loc: str, allowed_articles: set[str], allowed_rojs: set[str],
                     problems: list[str]) -> None:
    articles, rojs = _mentions(text)
    for a in sorted(articles - allowed_articles):
        problems.append(f"{loc}: names article {a}, which the finding it relies on does not cite. "
                        "Cite it in the review first, or take it out.")
    for r in sorted(r for r in rojs if _roj_key(r) not in allowed_rojs):
        problems.append(f"{loc}: names judgment {r}, which the finding it relies on does not cite.")


def validate_letter(letter: dict, review: dict, index: CitationIndex) -> list[str]:
    """Problems that stop the letter from being written; an empty list means it can be."""
    if not isinstance(letter, dict):
        return ["top-level: letter.json must be a JSON object"]
    problems: list[str] = []
    if letter.get("language") not in LANGUAGES:
        problems.append(f"language: must be one of {', '.join(LANGUAGES)} (the language of the contract "
                        "and of the recipient, not the user's output language)")
    for key in ("sender", "recipient"):
        _check_party(letter, key, problems)
    for key in ("place", "date", "property", "signed", "reply_to"):
        if letter.get(key) is not None and not _non_blank(letter[key]):
            problems.append(f"{key}: must be a non-empty string or left out")
        elif _non_blank(letter.get(key)):
            _check_free_text(letter[key], key, set(), set(), problems)
    if letter.get("date") is not None and _non_blank(letter.get("date")):
        try:
            date.fromisoformat(letter["date"])
        except ValueError:
            problems.append("date: must be YYYY-MM-DD")
    days = letter.get("days", DEFAULT_DAYS)
    if isinstance(days, bool) or not isinstance(days, int) or not MIN_DAYS <= days <= MAX_DAYS:
        problems.append(f"days: must be a whole number from {MIN_DAYS} to {MAX_DAYS} (the law counts "
                        f"{MIN_DAYS} natural days without a written reply before the negotiation ends)")
    if not _non_blank(letter.get("proposal")):
        problems.append("proposal: required. A bare demand with a threat to sue does not count as an "
                        "attempt to negotiate; say concretely what agreement is offered.")
    else:
        _check_free_text(letter["proposal"], "proposal", set(), set(), problems)

    facts = letter.get("facts", [])
    if not isinstance(facts, list) or not all(_non_blank(f) for f in facts):
        problems.append("facts: must be a list of non-empty strings")
        facts = []
    for i, fact in enumerate(facts, 1):
        _check_free_text(fact, f"facts[{i}]", set(), set(), problems)
    attachments = letter.get("attachments", [])
    if not isinstance(attachments, list) or not all(_non_blank(a) for a in attachments):
        problems.append("attachments: must be a list of non-empty strings")
        attachments = []
    for i, item in enumerate(attachments, 1):
        _check_free_text(item, f"attachments[{i}]", set(), set(), problems)

    findings, omissions = usable_findings(review), list(review.get("omissions", []))
    claims = letter.get("claims")
    if not isinstance(claims, list) or not claims:
        problems.append("claims: at least one claim is required")
        return problems
    seen = set()
    for i, claim in enumerate(claims, 1):
        loc = f"claims[{i}]"
        if not isinstance(claim, dict):
            problems.append(f"{loc}: must be an object")
            continue
        has_f, has_o = "finding" in claim, "omission" in claim
        if has_f == has_o:
            problems.append(f"{loc}: give exactly one of finding or omission (its number in --list)")
            continue
        kind, pool = ("finding", findings) if has_f else ("omission", omissions)
        n = claim[kind]
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= len(pool):
            problems.append(f"{loc}: {kind} {n!r} is not a number from --list (1 to {len(pool)})")
            continue
        if (kind, n) in seen:
            problems.append(f"{loc}: {kind} {n} is already claimed")
        seen.add((kind, n))
        source = pool[n - 1]
        if kind == "finding" and source.get("confidence") == "low":
            problems.append(f"{loc}: finding {n} has low confidence; a letter asserts, so only medium "
                            "and high findings can be claimed. Leave it out.")
        citations = [c for c in source.get("citations", []) if isinstance(c, dict)]
        if not any(c.get("identifier") for c in citations):
            problems.append(f"{loc}: {kind} {n} cites no law, so the letter has nothing to rest it on")
        allowed_rojs = {_roj_key(c["judgment"]) for c in citations if c.get("judgment")}
        for field in ("ground", "request"):
            if not _non_blank(claim.get(field)):
                problems.append(f"{loc}.{field}: required, in the letter's language")
            else:
                _check_free_text(claim[field], f"{loc}.{field}", _article_numbers(citations),
                                 allowed_rojs, problems)
    return problems


# --- rendering -----------------------------------------------------------------------------------

def _long_date(iso: str | None, lang: str) -> str:
    if not iso:
        return BLANK
    d = date.fromisoformat(iso)
    month = _MONTHS[lang][d.month - 1]
    if lang == "ca":
        return f"{d.day} {'d’' if month[0] in 'aeiou' else 'de '}{month} de {d.year}"
    return f"{d.day} de {month} de {d.year}"


def _law_title(identifier: str, index: CitationIndex) -> str:
    """The law's official title as the index holds it, or its identifier when it has none."""
    title = (index.law_title(identifier) or "").strip().rstrip(".") if hasattr(index, "law_title") else ""
    return title or identifier


def _law_name(identifier: str, index: CitationIndex, lang: str) -> str:
    """The law's official title with its article ("la Ley 29/1994, ...")."""
    title = _law_title(identifier, index)
    if title == identifier:
        return identifier
    if identifier == CIVIL_CODE:
        return "el Código Civil" if lang == "es" else "el Codi civil espanyol"
    first = title.split()[0]
    return _TEXT[lang]["of_the"].get(first, "") + title


def _basis(citations: list[dict], index: CitationIndex, lang: str) -> str:
    """The claim's citations in words, one entry per law: "artículos 82 y 85 de la Ley ...; ..."."""
    t = _TEXT[lang]
    by_law: dict[str, list[str]] = {}
    judgments = []
    for c in citations:
        if c.get("judgment"):
            judgments.append(t["judgment"].format(roj=c["judgment"], fj=c["fj"]))
        elif c.get("identifier"):
            articles = by_law.setdefault(c["identifier"], [])
            if c.get("article") is not None:
                number = normalize_article_ref(str(c["article"])) or str(c["article"]).strip()
                if number not in articles:
                    articles.append(number)
    parts = []
    for identifier, numbers in by_law.items():
        law = _law_name(identifier, index, lang)
        dispositions = [n for n in numbers if re.match(r"d[atfd]\d", n)]
        articles = [n for n in numbers if n not in dispositions]
        named = []
        if articles:
            named.append(f"{t['article'] if len(articles) == 1 else t['articles']} {_listed(articles, t['and'])}")
        named += [f"{t['disposition'][n[:2]]} {n[2:]}" for n in dispositions]
        if not named:
            parts.append(law)
            continue
        text = f"{_listed(named, t['and'])} de {law}"
        parts.append(text.replace(" de el ", " del "))  # "de el Código Civil" -> "del Código Civil"
    return "; ".join(dict.fromkeys(parts + judgments))


def _listed(items: list[str], conjunction: str) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} {conjunction} {items[-1]}"


def _party_block(party: dict | None, lang: str, with_id: bool) -> list[str]:
    party = party or {}
    lines = [party.get("name") or BLANK]
    if with_id:
        lines.append(f"{_TEXT[lang]['id']}: {party.get('id') or BLANK}")
    lines.append(party.get("address") or BLANK)
    if party.get("email"):
        lines.append(party["email"])
    return lines


def render(letter: dict, review: dict, passages_doc: dict, index: CitationIndex) -> str:
    """The letter as Markdown. Call only after `validate_letter` returned no problems."""
    lang = letter["language"]
    t = _TEXT[lang]
    findings, omissions = usable_findings(review), list(review.get("omissions", []))
    prop = letter.get("property") or BLANK
    recipient = letter.get("recipient") or {}
    out = [LETTER_MARKER, ""]
    out += [line + "  " for line in _party_block(letter.get("sender"), lang, with_id=True)]
    out += [""]
    out += [line + "  " for line in _party_block(recipient, lang, with_id=False)]
    out += ["", t["place_date"].format(place=letter.get("place") or BLANK,
                                        date=_long_date(letter.get("date"), lang)), ""]
    out += [f"**{t['subject_label']}:** {t['subject'].format(property=prop)}", ""]
    out += [t["greeting"][recipient.get("kind", "company")], ""]
    signed = letter.get("signed")
    out += [t["intro"].format(property=prop, signed=_long_date(signed, lang) if _is_iso(signed)
                              else (signed or BLANK)), ""]

    facts = letter.get("facts", [])
    if facts:
        out += [f"**{t['facts']}**", ""]
        out += [f"{i}. {' '.join(f.split())}" for i, f in enumerate(facts, 1)]
        out += [""]

    out += [f"**{t['claims']}**", ""]
    for i, claim in enumerate(letter["claims"], 1):
        if "finding" in claim:
            source = findings[claim["finding"] - 1]
            out += [f"{i}. **{t['clause']}:** «{clause_text(source, passages_doc)}»", ""]
        else:
            source = omissions[claim["omission"] - 1]
            out += [f"{i}. **{t['missing']}:**", ""]
        out += [f"   {' '.join(claim['ground'].split())}", ""]
        cites = [c for c in source.get("citations", []) if isinstance(c, dict)]
        out += [f"   *{t['basis']}:* {_basis(cites, index, lang)}.", ""]
        out += [f"   *{t['request']}:* {' '.join(claim['request'].split())}", ""]

    out += [f"**{t['proposal']}**", "", " ".join(letter["proposal"].split()), ""]
    out += [f"**{t['invitation']}**", ""]
    channel = t["channel"].format(channel=letter["reply_to"]) if letter.get("reply_to") else ""
    out += [t["invite"].format(days=letter.get("days", DEFAULT_DAYS), channel=channel), ""]
    if all(index.has_article(MASC_LAW, a) for a in ("5", "7", "10")):
        out += [t["masc"].format(law=_law_title(MASC_LAW, index)), ""]
    else:
        out += [t["no_masc"], ""]
    if all(index.has_article(CIVIL_CODE, a) for a in ("1100", "1973")):
        out += [t["civil"], ""]
    if letter.get("lawyer"):
        out += [t["lawyer"], ""]
    out += [t["closing"], "", "", f"{t['signed']} {(letter.get('sender') or {}).get('name') or BLANK}", ""]
    attachments = letter.get("attachments", [])
    if attachments:
        out += [f"**{t['attachments']}:**", ""]
        out += [f"- {a.strip()}" for a in attachments]
        out += [""]
    return "\n".join(out)


def _is_iso(value) -> bool:
    try:
        date.fromisoformat(value)
        return True
    except (TypeError, ValueError):
        return False


def blanks(text: str) -> int:
    return text.count(BLANK)


SENDING_NOTES = """Before sending (not part of the letter):
- This is a draft. Have a lawyer read it; it is not legal advice.
- Fill every blank {blank} and check names, ids and addresses against the contract.
- Send it by a means that proves content, date and receipt: burofax with certified text and
  acknowledgement of receipt, a notary, or certified e-mail (LO 1/2025 art. 10.2). Send it to the
  address in the contract, one copy to each landlord who signed. Keep the receipt.
- A burofax the recipient does not collect still counts when that is their own doing
  (Tribunal Supremo, STS 2462/2022 of 22 June 2022, FJ 3).
- The letter gives {days} natural days to answer. By law, 30 natural days from receipt without a
  written reply end the negotiation (art. 10.4.a). A court claim on the same points must then be
  filed within one year of receipt (art. 7.3).
- A bare demand with a threat to sue is not enough to open the way to court: keep the proposal
  and the invitation to negotiate in the letter.""".replace("{blank}", BLANK)


# --- CLI -----------------------------------------------------------------------------------------

def _fail(message: str) -> None:
    console.print(message, style="red", markup=False, highlight=False, soft_wrap=True)
    sys.exit(1)


def _load(pdf: Path) -> tuple[dict, dict, CitationIndex]:
    """The validated review with rule findings merged in (as the annotated PDF shows it)."""
    from src.contract.annotate import add_rule_findings
    if not pdf.exists():
        _fail(f"File not found: {pdf}")
    rdir = review_dir(pdf)
    try:
        doc = json.loads((rdir / "passages.json").read_text())
    except (OSError, ValueError):
        _fail(f"No review data for {pdf}. Run /review-contract first.")
    if doc.get("source_md5") != file_md5(pdf):
        _fail("The contract changed since it was reviewed; re-run /review-contract.")
    try:
        review = load_review(rdir / "findings.json")
        index = ChromaCitationIndex()
    except FindingsError as exc:
        _fail(str(exc))
    problems = validate(review, {p["id"] for p in doc["passages"]}, index)
    if problems:
        _fail(f"findings.json has {len(problems)} problem(s); fix the review first: {problems[0]}")
    return add_rule_findings(review, doc, index), doc, index


def _remove_ours(pdf: Path) -> None:
    """Delete the letter files this tool wrote for the contract (never a user's own file)."""
    if letter_md(pdf).exists() and is_our_letter(letter_md(pdf)):
        letter_md(pdf).unlink()
    if letter_pdf(pdf).exists() and is_our_pdf(letter_pdf(pdf)):
        letter_pdf(pdf).unlink()


def _print_list(review: dict) -> None:
    out = Console(markup=False, highlight=False, soft_wrap=True)
    out.print("Findings (claim medium and high ones by number):")
    for i, f in enumerate(usable_findings(review), 1):
        cites = ", ".join(_plain_cite(c) for c in f.get("citations", []))
        out.print(f"  finding {i} [{f.get('confidence')}] passage {f.get('passage')}: {f.get('issue')} ({cites})")
    out.print("Omissions:")
    for i, o in enumerate(review.get("omissions", []), 1):
        cites = ", ".join(_plain_cite(c) for c in o.get("citations", []))
        out.print(f"  omission {i}: {o.get('issue')} ({cites})")


def _plain_cite(c: dict) -> str:
    from src.contract.findings import format_citation
    return format_citation(c)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="letter", description="Draft a tenant's letter from a reviewed contract")
    parser.add_argument("pdf")
    parser.add_argument("--list", action="store_true", help="number the findings and omissions a claim can use")
    parser.add_argument("--check", action="store_true", help="validate letter.json without writing the letter")
    args = parser.parse_args(argv)

    pdf = resolve_pdf(args.pdf)
    review, doc, index = _load(pdf)
    if args.list:
        _print_list(review)
        return 0
    path = review_dir(pdf) / "letter.json"
    if not path.exists():
        _fail(f"No letter.json at {path}. Run /draft-letter first.")
    if path.stat().st_mtime < (review_dir(pdf) / "findings.json").stat().st_mtime:
        _remove_ours(pdf)  # the letter on disk was drafted from the old findings
        _fail("findings.json changed after letter.json was written, so its finding numbers may point "
              "at other findings. Run /draft-letter again.")
    try:
        letter = json.loads(path.read_text())
    except (ValueError, UnicodeDecodeError) as exc:
        _fail(f"{path} is not valid JSON: {exc}")
    problems = validate_letter(letter, review, index)
    if problems:
        console.print(f"letter.json has {len(problems)} problem(s):", style="red")
        for p in problems:
            console.print(f"- {p}", style="red", markup=False, highlight=False, soft_wrap=True)
        return 1
    text = render(letter, review, doc, index)
    plain = Console(markup=False, highlight=False, soft_wrap=True)
    if args.check:
        plain.print(f"letter.json is valid: {len(letter['claims'])} claim(s), {blanks(text)} blank(s) to fill")
        return 0
    out_path = letter_md(pdf)
    if out_path.exists() and not is_our_letter(out_path):
        _fail(f"{out_path} exists and was not written by this tool; move it away first.")
    pdf_path = letter_pdf(pdf)
    if pdf_path.exists() and not is_our_pdf(pdf_path):
        _fail(f"{pdf_path} exists and was not written by this tool; move it away first.")
    out_path.write_text(text, encoding="utf-8")
    pages = write_pdf(text, pdf_path)
    plain.print(f"Wrote {out_path}")
    plain.print(f"Wrote {pdf_path} ({pages} page{'s' if pages != 1 else ''})")
    odd = unprintable(text)
    if odd:
        console.print(
            f"The PDF's font cannot print {' '.join(sorted(odd))}: the nearest plain letter (or ?) was "
            "used there. Check names in the PDF, or send the Markdown text instead.",
            style="yellow", markup=False, highlight=False, soft_wrap=True)
    plain.print(f"Claims: {len(letter['claims'])} | blanks to fill: {blanks(text)}")
    plain.print(SENDING_NOTES.replace("{days}", str(letter.get("days", DEFAULT_DAYS))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
