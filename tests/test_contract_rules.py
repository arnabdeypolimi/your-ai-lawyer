"""Rental rules (LAU): facts, each rule's positive and negative case, merge and annotate wiring."""

import json
from datetime import date
from pathlib import Path

import pytest

from conftest import StubIndex, make_review
from eval.run_rules import CONTRACTS_DIR, evaluate, load_contract
from src.contract import annotate as annotate_mod
from src.contract.rules import merge, run_rules
from src.contract.rules.base import Context, Unchecked, finding
from src.contract.rules.facts import extract_facts, parse_amount, sentences

LAU = "BOE-A-1994-26003"
LAU_INDEX = StubIndex(laws=(LAU, "BOE-A-2013-3904"),
                      articles=tuple((LAU, a) for a in ("6", "9", "11", "17", "18", "20", "36")))

HEAD = [
    "CONTRATO DE ARRENDAMIENTO DE VIVIENDA",
    "En Madrid, a 15 de enero de 2024.",
    "De una parte, Don Luis García Pérez, mayor de edad, con DNI 12345678Z, en adelante el ARRENDADOR.",
    "De otra parte, Doña Ana López Ruiz, mayor de edad, con DNI 87654321X, en adelante el ARRENDATARIO.",
    "PRIMERA. Objeto. La vivienda se destinará a vivienda habitual del ARRENDATARIO.",
    "SEGUNDA. Duración. El contrato tendrá una duración de un año.",
    "TERCERA. Renta. La renta mensual se fija en 900 €, pagadera en los siete primeros días de cada mes.",
]


def passages(*extra, head=HEAD):
    return [{"id": i, "page": 1, "text": t} for i, t in enumerate([*head, *extra], 1)]


def rules_fired(*extra, head=HEAD):
    return {(f["rule"], f["passage"], f["confidence"]) for f in run_rules(passages(*extra, head=head))["findings"]}


def head_with(**swap):
    head = list(HEAD)
    for index, text in swap.items():
        head[int(index[1:])] = text
    return head


# --- facts --------------------------------------------------------------------------------------

def test_parse_amount_spanish_and_plain():
    assert parse_amount("1.200,50") == 1200.5
    assert parse_amount("1.800") == 1800
    assert parse_amount("900") == 900
    assert parse_amount("850,00") == 850


def test_sentences_do_not_split_after_abbreviations():
    text = "De una parte, D. Pedro Sanz, en representación de ACME, S.L. Con CIF B1, en adelante el ARRENDADOR."
    assert len(sentences([{"id": 1, "text": text}])) == 1


FACT_FIXTURES = sorted(p for p in CONTRACTS_DIR.iterdir() if (p / "expected.json").exists()
                       and json.loads((p / "expected.json").read_text()).get("facts"))


def test_at_least_ten_fact_fixtures():
    assert len(FACT_FIXTURES) >= 10


@pytest.mark.parametrize("path", FACT_FIXTURES, ids=lambda p: p.name)
def test_facts_on_contract_fixtures(path):
    expected = json.loads((path / "expected.json").read_text())["facts"]
    facts = run_rules(load_contract(path))["facts"]
    for name, value in expected.items():
        assert facts.get(name, {}).get("value") == value, name


def test_unknown_facts_are_left_out_not_guessed():
    facts = extract_facts(load_contract(CONTRACTS_DIR / "18-no-date"))
    assert "signing_date" not in facts
    facts = extract_facts(passages(head=["CONTRATO", "Texto sin datos."]))
    assert facts == {}


def test_company_and_person_landlord():
    company = "De una parte, D. Pedro Sanz, con DNI 1H, en nombre de INMUEBLES CENTRO, S.L., con CIF B1, en adelante la parte ARRENDADORA."
    assert extract_facts(passages(head=head_with(i2=company)))["landlord_type"].value == "company"
    assert extract_facts(passages())["landlord_type"].value == "person"


def test_signing_date_and_yearly_rent():
    head = head_with(i6="TERCERA. Renta. La renta anual es de 12.000 euros.")
    facts = extract_facts(passages(head=head))
    assert facts["signing_date"].value == date(2024, 1, 15)
    assert facts["monthly_rent"].value == 1000


# --- rules: positive and negative ---------------------------------------------------------------

def test_deposit():
    assert ("lau.deposit", 8, "medium") in rules_fired("CUARTA. Fianza. Se entrega una fianza de dos mensualidades.")
    assert not rules_fired("CUARTA. Fianza. Se entrega una fianza de una mensualidad de renta.")
    assert not rules_fired("CUARTA. Fianza. Se entrega en concepto de fianza la cantidad de 900 €.")


def test_deposit_in_euros_without_rent_is_unchecked():
    head = head_with(i6="TERCERA. Pago. Se pagará por transferencia.")
    result = run_rules(passages("CUARTA. Fianza. Se entrega una fianza de 1.800 €.", head=head))
    assert not result["findings"]
    assert any(n["rule"] == "lau.deposit" for n in result["unchecked"])


def test_guarantee():
    fired = rules_fired("CUARTA. Fianza. Una mensualidad de fianza.",
                        "QUINTA. Garantía. Además, un aval bancario por importe de seis mensualidades.")
    assert ("lau.guarantee", 9, "high") in fired
    assert not rules_fired("CUARTA. Fianza. Una mensualidad de fianza.",
                           "QUINTA. Garantía adicional de dos mensualidades de renta.")


def test_guarantee_lawful_for_long_company_lease():
    company = "De una parte, la mercantil ALFA, S.A., con CIF A1, en adelante el ARRENDADOR."
    head = head_with(i2=company, i5="SEGUNDA. Duración. El contrato tendrá una duración de ocho años.")
    assert not rules_fired("QUINTA. Garantía. Un aval bancario por importe de seis mensualidades.", head=head)


def test_guarantee_before_2019_does_not_fire():
    head = head_with(i1="En Madrid, a 15 de enero de 2017.")
    assert not rules_fired("QUINTA. Garantía. Un aval bancario por importe de seis mensualidades.", head=head)


def test_agency_fees():
    clause = "CUARTA. Honorarios. Los honorarios de la agencia serán a cargo del ARRENDATARIO."
    assert ("lau.agency_fees", 8, "high") in rules_fired(clause)
    assert not rules_fired("CUARTA. Honorarios. Los honorarios de la agencia serán a cargo del ARRENDADOR.")
    # 2021, person landlord: lawful under the 2019 wording.
    assert not rules_fired(clause, head=head_with(i1="En Madrid, a 15 de enero de 2021."))


def test_agency_fees_without_date_is_unchecked():
    head = head_with(i1="En Madrid, a ___ de ______ de 20__.")
    result = run_rules(passages("CUARTA. Los honorarios de la agencia serán a cargo del ARRENDATARIO.", head=head))
    assert not result["findings"]
    assert any(n["rule"] == "lau.agency_fees" for n in result["unchecked"])


def test_advance_rent():
    assert ("lau.advance_rent", 8, "high") in rules_fired(
        "CUARTA. El ARRENDATARIO abona por adelantado la renta de tres mensualidades.")
    assert ("lau.advance_rent", 8, "high") in rules_fired("CUARTA. La renta se pagará por trimestres anticipados.")
    assert not rules_fired("CUARTA. El pago de la renta se hará por meses anticipados.")


def test_extension_waiver():
    clause = "CUARTA. El ARRENDATARIO renuncia expresamente al derecho de prórroga del artículo 9."
    assert ("lau.extension_waiver", 8, "high") in rules_fired(clause)
    own_use = ("CUARTA. Se hace constar la necesidad del ARRENDADOR de ocupar la vivienda, por lo que no "
               "procederá la prórroga obligatoria.")
    assert not rules_fired(own_use)
    long_term = head_with(i5="SEGUNDA. Duración. El contrato tendrá una duración de cinco años.")
    assert not rules_fired(clause, head=long_term)


def test_withdrawal_penalty():
    remaining = ("CUARTA. Si el ARRENDATARIO abandona la vivienda antes del vencimiento, abonará la "
                 "totalidad de las rentas pendientes hasta la finalización del contrato.")
    assert ("lau.withdrawal_penalty", 8, "high") in rules_fired(remaining)
    lawful = ("CUARTA. El ARRENDATARIO podrá desistir transcurridos seis meses con treinta días de antelación, "
              "indemnizando con una mensualidad por cada año que reste.")
    assert not rules_fired(lawful)
    notice = "CUARTA. El ARRENDATARIO podrá desistir transcurridos seis meses con un preaviso de dos meses."
    assert ("lau.withdrawal_penalty", 8, "medium") in rules_fired(notice)


def test_rent_update():
    assert ("lau.rent_update", 8, "high") in rules_fired("CUARTA. La renta se actualizará con el IPC más 2 puntos.")
    assert ("lau.rent_update", 8, "low") in rules_fired("CUARTA. La renta se incrementará cada año en un 3 %.")
    assert not rules_fired("CUARTA. La renta se actualizará cada año según la variación del IPC.")


def test_rules_skip_other_uses():
    head = head_with(i0="CONTRATO DE ARRENDAMIENTO PARA USO DISTINTO DEL DE VIVIENDA",
                     i4="PRIMERA. Objeto. Se arrienda el local comercial para uso de oficina.")
    result = run_rules(passages("CUARTA. Fianza de tres mensualidades.", head=head))
    assert not result["findings"] and not result["unchecked"]


def test_non_lease_gets_no_note():
    result = run_rules([{"id": 1, "page": 1, "text": "CONTRATO DE TRABAJO. El trabajador prestará servicios."}])
    assert result == {"facts": {}, "findings": [], "unchecked": []}


def test_every_rule_finding_cites_an_lau_article():
    for path in CONTRACTS_DIR.iterdir():
        if (path / "contract.txt").exists():
            for f in run_rules(load_contract(path))["findings"]:
                assert f["source"] == "rule"
                assert {c["identifier"] for c in f["citations"]} == {LAU}
                assert f["citations"][0]["article"]


def test_rule_set_precision_on_contract_set():
    report = evaluate()
    assert report["precision"] >= 0.95, report
    assert not report["fact_errors"], report["fact_errors"]


# --- framework, merge, annotate -------------------------------------------------------------------

def test_dummy_rule_runs_through_framework():
    def dummy(ctx: Context):
        return [finding("dummy", 1, None, "low", "Issue", "Comment", "36"), Unchecked("dummy", "why")]

    result = run_rules(passages(), rules=[dummy])
    assert [f["rule"] for f in result["findings"]] == ["dummy"]
    assert {"rule": "dummy", "reason": "why"} in result["unchecked"]


def test_spanish_messages():
    result = run_rules(passages("CUARTA. Fianza de dos mensualidades."), language="es")
    assert result["findings"][0]["issue"] == "Fianza superior a una mensualidad"


def test_merge_drops_claude_duplicate_on_same_passage_and_article():
    review = make_review()  # finding on passage 3 citing LAU Art. 36
    rule = finding("lau.deposit", 3, "fianza de tres mensualidades", "medium", "Deposit", "c", "36")
    merged = merge(review, [rule])
    on_three = [f for f in merged["findings"] if f["passage"] == 3]
    assert on_three == [rule]
    assert len(merged["findings"]) == len(review["findings"])


def test_merge_keeps_claude_finding_on_other_article():
    review = make_review()
    rule = finding("lau.advance_rent", 3, None, "high", "Advance", "c", "17")
    assert len(merge(review, [rule])["findings"]) == len(review["findings"]) + 1


def _doc(*texts):
    return {"passages": [{"id": i, "page": 1, "text": t, "words": []} for i, t in enumerate(texts, 1)],
            "skipped_pages": []}


def test_add_rule_findings_marks_rule_source_in_note():
    doc = _doc(*HEAD, "CUARTA. Fianza de dos mensualidades.")
    review = {**make_review(), "findings": []}
    merged = annotate_mod.add_rule_findings(review, doc, LAU_INDEX)
    assert [f["rule"] for f in merged["findings"]] == ["lau.deposit"]
    assert "rule-based check" in annotate_mod.comment_text(merged["findings"][0])
    summary = annotate_mod.summary_text(merged, doc)
    assert "1 come from rule-based checks" in summary
    assert "Rule checks (limits and checks not run):" in summary  # the Art. 4.2 caveat


def test_add_rule_findings_drops_rules_when_law_not_indexed(capsys):
    doc = _doc(*HEAD, "CUARTA. Fianza de dos mensualidades.")
    review = {**make_review(), "findings": []}
    merged = annotate_mod.add_rule_findings(review, doc, StubIndex(laws=(), articles=()))
    assert merged["findings"] == []
    assert "Rule findings left out" in capsys.readouterr().out


# --- regressions from code review -------------------------------------------------------------------

def test_sociedad_de_gananciales_is_a_person():
    landlord = ("De una parte, D. Juan Pérez, mayor de edad, con DNI 1X, casado en régimen de sociedad de "
                "gananciales, en adelante el ARRENDADOR.")
    assert extract_facts(passages(head=head_with(i2=landlord)))["landlord_type"].value == "person"


def test_company_tenant_named_first_is_not_the_landlord():
    parties = "Reunidos ACME S.L., con CIF B1, como arrendataria, y D. Juan Pérez, con DNI 1X, como arrendador."
    head = head_with(i2=parties, i3="ESTIPULACIONES")
    assert extract_facts(passages(head=head))["landlord_type"].value == "person"


def test_yearly_update_word_is_not_advance_rent():
    assert not rules_fired("CUARTA. La renta se abonará por meses anticipados y se actualizará anualmente.")


def test_annual_rent_paid_monthly_is_divided():
    head = head_with(i6="TERCERA. Renta. La renta anual es de 12.000 euros, pagadera mensualmente.")
    facts = extract_facts(passages("CUARTA. Fianza: 2.000 euros.", head=head))
    assert facts["monthly_rent"].value == 1000
    assert facts["deposit_months"].value == 2


def test_prohibited_tourist_use_keeps_dwelling():
    fired = rules_fired("CUARTA. Queda prohibido el subarriendo y el uso turístico de la vivienda.",
                        "QUINTA. Fianza. Se entrega una fianza de dos mensualidades.")
    assert ("lau.deposit", 9, "medium") in fired


def test_refund_period_is_not_deposit_size():
    head = head_with(i6="TERCERA. Renta. La renta mensual se fija en 1.000 €.")
    clause = ("CUARTA. La fianza, que se devolverá en el plazo de dos meses desde la entrega de llaves, "
              "asciende a 1.000 euros.")
    assert extract_facts(passages(clause, head=head))["deposit_months"].value == 1


def test_notice_and_wait_in_words():
    assert ("lau.withdrawal_penalty", 8, "medium") in rules_fired(
        "CUARTA. El arrendatario podrá desistir del contrato con un preaviso de sesenta días.")
    assert ("lau.withdrawal_penalty", 8, "medium") in rules_fired(
        "CUARTA. El arrendatario solo podrá desistir del contrato una vez transcurrido el primer año.")


def test_signing_date_variants():
    for line, expected in (("En Madrid, a 10 de enero del 2024.", date(2024, 1, 10)),
                           ("En Madrid, a 1º de marzo de 2024.", date(2024, 3, 1))):
        assert extract_facts(passages(head=head_with(i1=line)))["signing_date"].value == expected


# --- regressions from PR #13 review ---------------------------------------------------------------

def test_property_deed_date_is_not_the_signing_date():
    head = head_with(i1="REUNIDOS",
                     i4="PRIMERA. Objeto. La vivienda, adquirida mediante escritura otorgada en Madrid a 12 de marzo "
                        "de 2010, se destinará a vivienda habitual del ARRENDATARIO.")
    facts = extract_facts(passages("CUARTA. Los honorarios de la agencia serán a cargo del ARRENDATARIO.",
                                   "Y en prueba de conformidad, firman en Madrid, a 15 de enero de 2024.", head=head))
    assert facts["signing_date"].value == date(2024, 1, 15)


def test_merge_keeps_claude_finding_on_a_different_issue():
    review = make_review()  # passage 3, LAU Art. 36, issue about deposit size
    review["findings"][0]["quote"] = "se devolverá a los seis meses"
    review["findings"][0]["issue"] = "Late refund of the deposit"
    rule = finding("lau.deposit", 3, "fianza de tres mensualidades", "medium", "Deposit", "c", "36")
    assert len([f for f in merge(review, [rule])["findings"] if f["passage"] == 3]) == 2


def test_advance_rent_ignores_other_month_counts_in_the_sentence():
    assert not rules_fired("CUARTA. La renta se pagará por meses anticipados, dentro de los siete primeros días "
                           "de cada mes, y será actualizada transcurridos doce meses.")
    assert not rules_fired("CUARTA. La renta mensual se abonará por adelantado; el impago de dos mensualidades "
                           "será causa de resolución.")


def test_lawyer_fees_are_not_agency_fees():
    assert not rules_fired("CUARTA. Los gastos judiciales, incluidos honorarios de abogado y procurador, serán "
                           "a cargo del ARRENDATARIO que incumpla.")


def test_no_waiver_is_not_a_waiver():
    assert not rules_fired("CUARTA. Las partes hacen constar que el ARRENDATARIO no renuncia a las prórrogas legales.")


def test_waiting_period_is_not_a_penalty_amount():
    head = head_with(i5="SEGUNDA. Duración. El contrato tendrá una duración de doce meses.")
    fired = rules_fired("CUARTA. El arrendatario deberá abonar una indemnización si desiste antes de transcurridos "
                        "doce meses.", head=head)
    assert not any(f[2] == "high" for f in fired)


def test_guarantee_of_unknown_size_is_reported_unchecked():
    result = run_rules(passages("CUARTA. Fianza. Se entrega una fianza de dos mensualidades.",
                                "QUINTA. Además, un aval bancario a primer requerimiento."))
    assert any(n["rule"] == "lau.guarantee" for n in result["unchecked"])


def test_extension_waiver_cites_articles_6_and_9():
    result = run_rules(passages("CUARTA. El ARRENDATARIO renuncia expresamente al derecho de prórroga."))
    f = next(x for x in result["findings"] if x["rule"] == "lau.extension_waiver")
    assert [c["article"] for c in f["citations"]] == ["9", "6"]


# --- regressions from PR #18 review ---------------------------------------------------------------

def test_tourist_use_restriction_keeps_dwelling():
    for clause in ("CUARTA. El arrendatario se obliga a no destinar la vivienda a uso turístico.",
                   "CUARTA. La vivienda no se destinará a uso turístico ni vacacional."):
        assert ("lau.deposit", 9, "medium") in rules_fired(clause, "QUINTA. Fianza de dos mensualidades.")


def test_rent_update_comment_uses_digits():
    f = run_rules(passages("CUARTA. La renta se actualizará anualmente conforme al IPC más dos puntos."))["findings"][0]
    assert "IPC plus 2 points" in f["comment"]


def test_merge_keeps_claudes_plain_line_on_rule_finding():
    review = make_review()
    review["findings"][0]["plain"] = "You pay two months too many."
    rule = finding("lau.deposit", 3, "fianza de tres mensualidades", "medium", "Deposit", "c", "36")
    merged = merge(review, [rule])
    assert merged["findings"][0]["plain"] == "You pay two months too many."
    assert "plain" not in rule  # the caller's rule finding is not mutated
