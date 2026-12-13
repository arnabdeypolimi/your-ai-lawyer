import json

import pytest

from src.contract import extract, letter
from src.contract.paths import LETTER_MARKER, letter_md, review_dir
from tests.conftest import StubIndex, make_review

TITLES = {"BOE-A-1994-26003": "Ley 29/1994, de 24 de noviembre, de Arrendamientos Urbanos.",
          "BOE-A-2025-76": "Ley Orgánica 1/2025, de 2 de enero, de medidas de eficiencia",
          "BOE-A-1889-4763": "Real Decreto de 24 de julio de 1889 por el que se publica el Código Civil"}
PASSAGES = {"passages": [{"id": 2, "text": "PRIMERA. Objeto.  El arrendador cede la vivienda."},
                         {"id": 3, "text": "SEGUNDA. Fianza de tres mensualidades de renta."}]}


class Index(StubIndex):
    def __init__(self, masc=True):
        articles = {("BOE-A-1994-26003", "36")}
        if masc:
            articles |= {("BOE-A-2025-76", a) for a in ("5", "7", "10")}
            articles |= {("BOE-A-1889-4763", a) for a in ("1100", "1973")}
        super().__init__(laws=TITLES, articles=articles)

    def law_title(self, identifier):
        return TITLES.get(identifier, "")


def make_letter(**changes):
    base = {
        "language": "es", "place": "Barcelona", "date": "2026-04-01",
        "sender": {"name": "Ana Pérez", "id": "X1234567A", "address": "C/ Mayor 1, Barcelona"},
        "recipient": {"name": "Fincas SL", "address": "C/ Menor 2, Barcelona", "kind": "company"},
        "property": "la vivienda de C/ Mayor 1", "signed": "2025-10-01",
        "facts": ["Firmé el contrato el 1 de octubre de 2025."],
        "claims": [{"finding": 1, "ground": "La fianza supera una mensualidad (art. 36).",
                    "request": "Que devuelvan las dos mensualidades de exceso."}],
        "proposal": "Propongo la devolución del exceso en quince días.",
        "attachments": ["Copia del contrato"],
    }
    base.update(changes)
    return base


def problems(**changes):
    return letter.validate_letter(make_letter(**changes), make_review(), Index())


def test_valid_letter_renders_every_part():
    review = make_review()
    assert letter.validate_letter(make_letter(), review, Index()) == []
    text = letter.render(make_letter(), review, PASSAGES, Index())
    assert text.splitlines()[0] == LETTER_MARKER
    assert "En Barcelona, a 1 de abril de 2026" in text
    assert "firmado el 1 de octubre de 2025" in text
    assert "«fianza de tres mensualidades»" in text                      # the quote comes from the finding
    assert "artículo 36 de la Ley 29/1994, de 24 de noviembre, de Arrendamientos Urbanos." in text
    assert "PROPUESTA DE ACUERDO" in text and "INVITACIÓN A NEGOCIAR" in text
    assert "30 días naturales" in text and "artículos 5, 7 y 10 de la Ley Orgánica 1/2025" in text
    assert "artículos 1100 y 1973 del Código Civil" in text
    assert "Fdo.: Ana Pérez" in text and "- Copia del contrato" in text
    assert letter.blanks(text) == 0 and "BOE-A-" not in text


def test_missing_party_data_becomes_blanks_not_guesses():
    data = make_letter(sender=None, recipient={"kind": "person"}, property=None, signed=None, place=None, date=None)
    assert letter.validate_letter(data, make_review(), Index()) == []
    text = letter.render(data, make_review(), PASSAGES, Index())
    assert letter.blanks(text) == 11 and "Estimado/a Sr./Sra.:" in text


def test_whole_passage_is_quoted_when_the_finding_has_no_quote():
    review = make_review()
    review["findings"][1]["citations"] = [{"identifier": "BOE-A-1994-26003", "article": "36"}]
    data = make_letter(claims=[{"finding": 2, "ground": "No identifica la vivienda.", "request": "Que la identifiquen."}])
    assert letter.validate_letter(data, review, Index()) == []
    assert "«PRIMERA. Objeto. El arrendador cede la vivienda.»" in letter.render(data, review, PASSAGES, Index())


def test_omission_claim_and_catalan():
    review = make_review()
    review["omissions"][0]["citations"] = [{"identifier": "BOE-A-1994-26003", "article": "36"}]
    data = make_letter(language="ca", date="2026-04-01", claims=[
        {"omission": 1, "ground": "No s'adjunta el certificat.", "request": "Que el lliurin."}])
    assert letter.validate_letter(data, review, Index()) == []
    text = letter.render(data, review, PASSAGES, Index())
    assert "Barcelona, 1 d’abril de 2026" in text and "El contracte no recull" in text
    assert "INVITACIÓ A NEGOCIAR" in text and "30 dies naturals" in text and "Atentament," in text


def test_static_law_references_left_out_when_not_indexed():
    text = letter.render(make_letter(), make_review(), PASSAGES, Index(masc=False))
    assert "Ley Orgánica 1/2025" not in text and "1973" not in text
    assert "entenderé que no hay voluntad de acuerdo" in text


@pytest.mark.parametrize("changes, message", [
    ({"language": "en"}, "language"),
    ({"proposal": " "}, "bare demand"),
    ({"days": 10}, "natural days"),
    ({"days": True}, "natural days"),
    ({"date": "1 de abril"}, "YYYY-MM-DD"),
    ({"claims": []}, "at least one claim"),
    ({"claims": [{"finding": 9, "ground": "x", "request": "y"}]}, "not a number from --list"),
    ({"claims": [{"finding": 1, "omission": 1, "ground": "x", "request": "y"}]}, "exactly one"),
    ({"claims": [{"finding": 3, "ground": "x", "request": "y"}]}, "low confidence"),
    ({"claims": [{"finding": 1, "ground": "x", "request": ""}]}, "request: required"),
    ({"claims": [{"finding": 1, "ground": "x", "request": "y"}, {"finding": 1, "ground": "x", "request": "y"}]},
     "already claimed"),
    ({"claims": [{"finding": 1, "ground": "Vulnera el artículo 1124 del Código Civil.", "request": "y"}]},
     "names article 1124"),
    ({"claims": [{"finding": 1, "ground": "Según los arts. 36 y 37 LAU.", "request": "y"}]}, "names article 37"),
    ({"claims": [{"finding": 1, "ground": "Así lo dice la STS 123/2020.", "request": "y"}]}, "names judgment STS 123/2020"),
    ({"facts": ["Infringe el art. 6."]}, "facts[1]: names article 6"),
    ({"proposal": "Conforme al artículo 36, propongo un acuerdo."}, "proposal: names article 36"),
    ({"sender": {"name": ""}}, "sender.name"),
    ({"recipient": {"kind": "bank"}}, "recipient.kind"),
])
def test_rejected(changes, message):
    found = problems(**changes)
    assert any(message in p for p in found), found


def test_cited_article_and_judgment_may_be_named():
    review = make_review()
    review["findings"][0]["citations"].append({"judgment": "STS 6063/2025", "fj": 3})
    data = make_letter(claims=[{"finding": 1, "ground": "Art. 36.1 y STS 6063/2025.", "request": "y"}])
    assert letter.validate_letter(data, review, Index()) == []
    assert "STS 6063/2025, fundamento jurídico 3" in letter.render(data, review, PASSAGES, Index())


def test_finding_without_a_law_cannot_be_claimed():
    review = make_review()
    review["findings"][1]["citations"] = []
    found = letter.validate_letter(make_letter(claims=[{"finding": 2, "ground": "x", "request": "y"}]), review, Index())
    assert any("cites no law" in p for p in found)


def test_extract_removes_a_stale_letter_but_not_a_users_file(contract_pdf):
    doc = extract.extract(contract_pdf)
    extract.write_outputs(contract_pdf, doc)
    rdir = review_dir(contract_pdf)
    (rdir / "letter.json").write_text(json.dumps(make_letter()))
    out = letter_md(contract_pdf)
    out.write_text(LETTER_MARKER + "\ncarta\n")
    doc["passages"][0]["text"] += " cambiado"
    extract.write_outputs(contract_pdf, doc)
    assert not (rdir / "letter.json").exists() and not out.exists()
    out.write_text("my own notes\n")
    doc["passages"][0]["text"] += " otra vez"
    extract.write_outputs(contract_pdf, doc)
    assert out.read_text() == "my own notes\n"


def test_letter_pdf_has_the_text_and_is_recognised_as_ours(tmp_path, contract_pdf):
    from pypdf import PdfReader

    from src.contract.letter_pdf import is_our_pdf, write_pdf
    data = make_letter(facts=["Hecho largo. " * 400])        # long enough to need a second page
    text = letter.render(data, make_review(), PASSAGES, Index())
    out = tmp_path / "lease.letter.pdf"
    pages = write_pdf(text, out)
    reader = PdfReader(str(out))
    assert pages == len(reader.pages) >= 2
    body = " ".join(" ".join((p.extract_text() or "").split()) for p in reader.pages)
    assert "Asunto: Requerimiento" in body and "«fianza de tres mensualidades»" in body
    assert "INVITACIÓN A NEGOCIAR" in body and "Fdo.: Ana Pérez" in body
    assert "**" not in body and "your-ai-lawyer" not in body   # no Markdown marks, no marker comment
    assert is_our_pdf(out) and not is_our_pdf(contract_pdf)


def test_pdf_lines_stay_inside_the_margins():
    from src.contract import letter_pdf
    for line in letter_pdf._wrap("palabra **negrita** *cursiva* " * 60, 400):
        assert sum(letter_pdf._width(w, s) for s, w in line) <= 400


# --- review fixes (PR #32) ---

@pytest.mark.parametrize("text, articles", [
    ("El artículo 9 termina a los cinco años", {"9"}),                 # "ter" inside a word is no suffix
    ("según el artículo 36, 2 mensualidades", {"36"}),                 # singular: one article
    ("art. 36 y 3 meses", {"36"}),
    ("arts. 82 y 85 del texto refundido", {"82", "85"}),
    ("Segons l'article 211-1 del Codi civil de Catalunya", {"211-1"}),
    ("el art. 1.902 del Código Civil", {"1902"}),
    ("Vulnera el Art 1124 del Código Civil", {"1124"}),                # no dot
    ("el artículo 54 bis.2", {"54bis"}),
    ("la disposición adicional tercera y la DT 4", {"da3", "dt4"}),
])
def test_article_mentions(text, articles):
    assert letter._mentions(text)[0] == articles


def test_cited_forms_match_their_mentions():
    cited = letter._article_numbers([{"article": "211-1"}, {"article": "Art. 36"}, {"article": 1902},
                                     {"article": "DA 11"}, {"article": "54 bis"}])
    assert cited == {"211-1", "36", "1902", "da11", "54bis"}
    named, _ = letter._mentions("arts. 36.1 y 54 bis, art. 1.902, article 211-1 i disposición adicional undécima")
    assert named <= cited | {"da11"} and {"36", "54bis", "1902", "211-1"} <= named


@pytest.mark.parametrize("text", ["la SJPI 12/2020", "la sts 6063/2025", "el AAP B 450/2025"])
def test_judgment_mentions_any_court_any_case(text):
    assert letter._mentions(text)[1]


def test_cited_judgment_matches_whatever_its_case():
    review = make_review()
    review["findings"][0]["citations"].append({"judgment": "sts 6063/2025", "fj": 3})
    data = make_letter(claims=[{"finding": 1, "ground": "Lo dice la STS 6063/2025.", "request": "y"}])
    assert letter.validate_letter(data, review, Index()) == []


@pytest.mark.parametrize("changes, message", [
    ({"property": "la vivienda del art. 5"}, "property: names article 5"),
    ({"attachments": ["Copia de la STS 1/2020"]}, "attachments[1]: names judgment STS 1/2020"),
    ({"claims": [{"finding": 1, "ground": "Según la disposición adicional tercera.", "request": "y"}]},
     "names article da3"),
])
def test_every_free_text_field_is_checked(changes, message):
    found = problems(**changes)
    assert any(message in p for p in found), found


def test_quote_that_is_not_in_the_passage_is_never_printed_as_the_clause():
    review = make_review()
    review["findings"][0]["quote"] = "fianza de cuatro meses"
    text = letter.render(make_letter(), review, PASSAGES, Index())
    assert "cuatro meses" not in text
    assert "«SEGUNDA. Fianza de tres mensualidades de renta.»" in text


def test_basis_names_dispositions_and_does_not_repeat_an_article():
    cites = [{"identifier": "BOE-A-1994-26003", "article": "DA 11"}, {"identifier": "BOE-A-1994-26003", "article": "Art. 36"},
             {"identifier": "BOE-A-1994-26003", "article": 36}, {"identifier": "BOE-A-1994-26003", "article": "18"}]
    assert letter._basis(cites, Index(), "es") == (
        "artículos 36 y 18 y disposición adicional 11 de la Ley 29/1994, de 24 de noviembre, de Arrendamientos Urbanos")
    assert letter._basis(cites[:1], Index(), "ca").startswith("disposició addicional 11 de la Ley 29/1994")


def test_sending_notes_keep_the_legal_thirty_days():
    notes = letter.SENDING_NOTES.replace("{days}", "90")
    assert "gives 90 natural days" in notes and "30 natural days from receipt" in notes


def test_pdf_transliterates_and_reports_characters_the_font_lacks(tmp_path):
    from pypdf import PdfReader

    from src.contract.letter_pdf import unprintable, write_pdf
    text = "Fdo.: Ștefan Kowalczyk-Łoś, Nuñez «ok» 中"
    assert unprintable(text) == {"Ș", "Ł", "ś", "中"}
    out = tmp_path / "x.pdf"
    write_pdf(text, out)
    assert "Stefan Kowalczyk-Los, Nuñez «ok» ?" in PdfReader(str(out)).pages[0].extract_text()


def test_stale_letter_json_is_refused_and_its_letter_removed(tmp_path, monkeypatch):
    import os
    pdf = tmp_path / "lease.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    rdir = review_dir(pdf)
    rdir.mkdir()
    (rdir / "letter.json").write_text(json.dumps(make_letter()))
    (rdir / "findings.json").write_text("{}")
    os.utime(rdir / "letter.json", (1, 1))
    letter_md(pdf).write_text(LETTER_MARKER + "\nold\n")
    monkeypatch.setattr(letter, "_load", lambda p: (make_review(), PASSAGES, Index()))
    with pytest.raises(SystemExit):
        letter.main([str(pdf)])
    assert not letter_md(pdf).exists()


# --- second review (PR #32) ---

@pytest.mark.parametrize("text", [
    "El contrato da 30 días al arrendatario para pagar",       # the verb, not a disposition
    "conforme a la disposición final de la ley",
    "el 15 de marzo de 2026 y el 20 de abril de 2026",
])
def test_prose_that_names_no_article(text):
    assert letter._mentions(text)[0] == set()


@pytest.mark.parametrize("text, articles", [
    ("el art. 20.1 LAU y el 36", {"20", "36"}),
    ("el art. 36 y el 15 de marzo de 2026", {"36"}),
    ("el art. 36 y los 3 meses de fianza", {"36"}),
    ("vulnera el artículo treinta y seis", {"36"}),
    ("la DA 3 y la disposición transitoria cuarta", {"da3", "dt4"}),
])
def test_more_article_mentions(text, articles):
    assert letter._mentions(text)[0] == articles


@pytest.mark.parametrize("text", [
    "la sentencia del Tribunal Supremo 493/2022", "la SAP de Barcelona 450/2025", "STS núm. 493/2022",
])
def test_judgment_told_in_words_is_rejected(text):
    found = problems(claims=[{"finding": 1, "ground": f"Así lo dice {text}.", "request": "y"}])
    assert any("names a court decision" in p for p in found), found


def test_law_numbers_and_dates_are_not_judgments():
    assert letter._worded_judgments("La Ley 29/1994 y el Real Decreto-ley 7/2019. Renta de 03/2025.") == set()


def test_article_given_to_another_law_is_rejected():
    for law in ("de la Constitución", "del Código Civil", "CC"):
        found = problems(claims=[{"finding": 1, "ground": f"Vulnera el artículo 36 {law}.", "request": "y"}])
        assert any("gives article 36 as of" in p for p in found), (law, found)
    ok = problems(claims=[{"finding": 1, "ground": "Vulnera el artículo 36 de la Ley de Arrendamientos Urbanos "
                                                   "(art. 36.1 LAU).", "request": "y"}])
    assert ok == []


def test_addresses_may_hold_the_word_art_but_not_a_citation():
    assert problems(property="la vivienda situada en Carrer de l'Art 5, Barcelona",
                    sender={"name": "Ana", "address": "Plaça de l'Art 12"}) == []
    found = problems(recipient={"name": "Fincas SL (obligada por el art. 1124 CC y la STS 1/2020)"})
    assert any("recipient.name: names article 1124" in p for p in found)
    assert any("recipient.name: names judgment STS 1/2020" in p for p in found)


@pytest.mark.parametrize("value", ["false", "no", 1, None])
def test_lawyer_must_be_a_boolean(value):
    assert any(p.startswith("lawyer:") for p in problems(lawyer=value))
    assert "asistencia letrada" in letter.render(make_letter(lawyer=True), make_review(), PASSAGES, Index())


@pytest.mark.parametrize("content", ["[]", '{"source_md5": "x"}', '{"source_md5": "x", "passages": [1]}'])
def test_damaged_passages_file_is_one_line_not_a_traceback(tmp_path, content):
    pdf = tmp_path / "lease.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    review_dir(pdf).mkdir()
    (review_dir(pdf) / "passages.json").write_text(content)
    with pytest.raises(SystemExit):
        letter._load(pdf)


def test_pdf_keeps_the_space_before_bold_and_splits_a_long_token():
    from src.contract import letter_pdf
    line = letter_pdf._wrap("devolver **dos mensualidades** antes, *ya*.", 400)[0]
    assert "".join(w for _, w in line) == "devolver dos mensualidades antes, ya."
    lines = letter_pdf._wrap("ver https://example.org/" + "a" * 200 + " fin", 300)
    assert len(lines) > 2 and all(sum(letter_pdf._width(w, s) for s, w in ln) <= 300 for ln in lines)
    assert "".join(w for ln in lines for _, w in ln).replace(" ", "") == "verhttps://example.org/" + "a" * 200 + "fin"


# --- PR #33 review --------------------------------------------------------------------------------

@pytest.mark.parametrize("text, articles", [
    ("Según la DT 11ª de la LAU", {"dt11"}),
    ("la DA 3º y la DF 2.ª", {"da3", "df2"}),
    ("las disposiciones adicionales primera y segunda", {"da1", "da2"}),
    ("disposiciones transitorias 3, 4 y 5", {"dt3", "dt4", "dt5"}),
])
def test_dispositions_with_ordinal_marks_and_plurals(text, articles):
    assert letter._mentions(text)[0] == articles


def test_ordinal_disposition_not_cited_is_rejected():
    found = problems(claims=[{"finding": 1, "ground": "Según la DT 11ª de la LAU.", "request": "y"}])
    assert any("names article dt11" in p for p in found), found


@pytest.mark.parametrize("text", [
    "El Tribunal Supremo ha interpretado el artículo 36 de la Ley 29/1994 en ese sentido",
    "La Sala aplicó la LO 1/2025 a la negociación",
    "La sentencia se dictó el 15/03/2024",
])
def test_law_numbers_after_a_court_word_are_not_judgments(text):
    assert letter._worded_judgments(text) == set()


@pytest.mark.parametrize("text, articles", [
    ("Conforme al artículo 18 de la LAU la renta se actualiza, y el 1 de enero siguiente subió", {"18"}),
    ("el artículo 18 permite, y el 2 por ciento pactado", {"18"}),
    ("l'article 18 de la LAU, i l'1 d'abril", {"18"}),
])
def test_dates_and_percentages_after_an_article_are_not_articles(text, articles):
    assert letter._mentions(text)[0] == articles


def test_catalan_article_given_to_another_law_is_rejected():
    found = problems(language="ca", claims=[{"finding": 1, "ground": "Segons l'article 36 de la Constitució.",
                                             "request": "y"}])
    assert any("gives article 36 as of" in p for p in found), found


def test_literal_asterisks_survive_markdown_and_pdf():
    from src.contract.letter_pdf import _runs
    assert letter._md("La cláusula 5* dice 3*2") == "La cláusula 5\\* dice 3\\*2"
    runs = _runs(letter._md("La cláusula 5* dice 3*2") + " y **negrita**")
    assert runs == [("regular", "La cláusula 5* dice 3*2 y "), ("bold", "negrita")]
