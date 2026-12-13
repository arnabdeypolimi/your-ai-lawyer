"""Judgment parser tests on synthetic text shaped like CENDOJ PDFs (no real judgment is committed)."""

import pytest

from src.caselaw.judgment import LawResolver, clean_lines, extract_citations, parse_text, to_markdown

NUMBERED = {"ley 29/1994": "BOE-A-1994-26003", "real decreto-ley 11/2020": "BOE-A-2020-4208",
            "real decreto-ley 15/2020": "BOE-A-2020-4554", "ley 1/2000": "BOE-A-2000-323"}
RESOLVER = LawResolver(numbered=NUMBERED)

SUPREME = """JURISPRUDENCIA
Roj: STS 1234/2025 - ECLI:ES:TS:2025:1234
Id Cendoj: 28079110012025100001
Órgano: Tribunal Supremo. Sala de lo Civil
Sede: Madrid
Sección: 1
Fecha: 03/02/2025
Nº de Recurso: 100/2024
Nº de Resolución: 50/2025
Procedimiento: Recurso de casación
Ponente: NOMBRE APELLIDO
Tipo de Resolución: Sentencia
Resoluciones del caso: SJPI, Madrid, núm. 3, 01-02-2023 (proc. 9/2022),
SAP M 77/2024,
STS 1234/2025
T R I B U N A L S U P R E M O
Sala de lo Civil
1
JURISPRUDENCIA
En Madrid, a 3 de febrero de 2025.
ANTECEDENTES DE HECHO
PRIMERO.- Tramitación en primera instancia
1.La arrendataria pidió la devolución de la ﬁanza.
FUNDAMENTOS DE DERECHO
PRIMERO.- Resumen de antecedentes
La demandante reclama la fianza conforme al art. 36.4 LAU y a los arts. 1091 y 1258 CC.
Primero, conviene recordar el contexto.
SEGUNDO. Recurso de casación. Planteamiento
El recurso denuncia la infracción del artículo 18 de la Ley 29/1994 y del RD-Ley 15/2020.
2
JURISPRUDENCIA
CUARTO.- Este encabezado salta un número y no es un fundamento.
TERCERO.- Costas
Se imponen las costas conforme al art. 398 de la Ley de Enjuiciamiento Civil.
F A L L O
Por todo lo expuesto, esta sala ha decidido
1.º-Desestimar el recurso de casación.
VOTO PARTICULAR
Discrepo de la mayoría.
"""

LABOUR = """Roj: STSJ PV 10/2026 - ECLI:ES:TSJPV:2026:10
Órgano: Tribunal Superior de Justicia. Sala de lo Social
Fecha: 05/01/2026
Tipo de Resolución: Sentencia
ANTECEDENTES DE HECHO
Primero.Se presentó demanda por despido.
HECHOS PROBADOS
Primero.La trabajadora prestó servicios desde 2019.
FUNDAMENTOS DE DERECHO
PRIMERO.- Sobre el despido
Se aplica el art. 56 ET y el artículo 55.4 del Estatuto de los Trabajadores.
FALLAMOS
Que estimando parcialmente el recurso de suplicación, revocamos en parte la sentencia.
"""


def test_header_fields():
    j = parse_text(SUPREME, RESOLVER)
    assert (j.roj, j.ecli) == ("STS 1234/2025", "ECLI:ES:TS:2025:1234")
    assert j.cendoj_id == "28079110012025100001"
    assert j.court == "Tribunal Supremo. Sala de lo Civil"
    assert (j.seat, j.section, j.date) == ("Madrid", "1", "2025-02-03")
    assert (j.appeal, j.resolution) == ("100/2024", "50/2025")
    assert (j.procedure, j.ponente, j.kind) == ("Recurso de casación", "NOMBRE APELLIDO", "Sentencia")
    assert j.related == ["SJPI, Madrid, núm. 3, 01-02-2023 (proc. 9/2022)", "SAP M 77/2024", "STS 1234/2025"]


def test_sections_and_grounds():
    j = parse_text(SUPREME, RESOLVER)
    assert "fianza" in j.background  # ligature fixed
    assert [(g.number, g.label, g.title) for g in j.grounds] == [
        (1, "PRIMERO", "Resumen de antecedentes"),
        (2, "SEGUNDO", "Recurso de casación. Planteamiento"),
        (3, "TERCERO", "Costas"),
    ]
    # an ordinal starting a sentence, a skipped number and page banners are not headings
    assert "Primero, conviene" in j.grounds[0].text
    assert "CUARTO.- Este encabezado" in j.grounds[1].text
    assert "JURISPRUDENCIA" not in j.grounds[1].text
    assert j.ruling.startswith("Por todo lo expuesto") and "Desestimar" in j.ruling
    assert j.dissent == "Discrepo de la mayoría."
    assert j.outcome == "dismissed"
    assert j.ground(3).title == "Costas" and j.ground(4) is None


def test_citations_mapped_to_identifiers():
    j = parse_text(SUPREME, RESOLVER)
    got = [(c.law, c.identifier, c.article) for c in j.citations]
    assert ("LAU", "BOE-A-1994-26003", "36") in got
    assert ("CC", "BOE-A-1889-4763", "1091") in got and ("CC", "BOE-A-1889-4763", "1258") in got
    assert ("Ley 29/1994", "BOE-A-1994-26003", "18") in got
    assert ("RD-Ley 15/2020", "BOE-A-2020-4554", "") in got
    assert ("Ley de Enjuiciamiento Civil", "BOE-A-2000-323", "398") in got
    assert not any(c.law.lower().startswith("ley 15/2020") for c in j.citations)  # not inside "RD-Ley 15/2020"


def test_labour_judgment_with_proven_facts():
    j = parse_text(LABOUR, RESOLVER)
    assert j.facts.startswith("Primero.La trabajadora")
    assert [g.number for g in j.grounds] == [1]
    assert j.outcome == "partially upheld"
    got = {(c.identifier, c.article) for c in j.citations}
    assert {("BOE-A-2015-11430", "56"), ("BOE-A-2015-11430", "55")} <= got


@pytest.mark.parametrize("text, expected", [
    ("art. 439.6 y 7 de la Ley de Enjuiciamiento Civil", [("BOE-A-2000-323", "439")]),
    ("arts. 9 y 10 de la Ley 29/1994", [("BOE-A-1994-26003", "9"), ("BOE-A-1994-26003", "10")]),
    ("artículo 655 bis de la Ley 1/2000", [("BOE-A-2000-323", "655 bis")]),
    ("art. 721 y ss. LEC", [("BOE-A-2000-323", "721")]),
    ("el Real Decreto-ley 11/2020, de 31 de marzo", [("BOE-A-2020-4208", "")]),
    ("la Ley 99/2099 de algo", [("", "")]),
    ("artículo 1196 del Código Civil", [("BOE-A-1889-4763", "1196")]),
    ("art. 24 de la Constitución Española", [("BOE-A-1978-31229", "24")]),
    ("artículos 1195 y siguientes del Código\nCivil", [("BOE-A-1889-4763", "1195")]),
    ("arts. 36.4 y 18 LAU", [("BOE-A-1994-26003", "36"), ("BOE-A-1994-26003", "18")]),
    ("artículos 1.902.2 y 1903 CC", [("BOE-A-1889-4763", "1902"), ("BOE-A-1889-4763", "1903")]),
])
def test_citation_patterns(text, expected):
    assert [(c.identifier, c.article) for c in extract_citations(text, RESOLVER)] == expected


def test_resolver_reads_titles_and_drops_ambiguous(tmp_path):
    (tmp_path / "BOE-A-1994-26003.md").write_text('---\ntitle: "Ley 29/1994, de 24 de noviembre, de Arrendamientos Urbanos"\n---\n')
    (tmp_path / "BOE-A-1-1.md").write_text('---\ntitle: "Ley 5/2000, de algo"\n---\n')
    (tmp_path / "BOE-A-1-2.md").write_text('---\ntitle: "Ley 5/2000, de otra cosa"\n---\n')
    r = LawResolver(laws_dir=tmp_path)
    assert r.resolve("Ley 29/1994") == "BOE-A-1994-26003"
    assert r.resolve("Ley 5/2000") == ""
    assert r.resolve("LAU") == "BOE-A-1994-26003"


def test_clean_lines_keeps_ordinal_sign():
    assert clean_lines("Nº de Recurso: 1/2024\n12\nJURISPRUDENCIA\n") == ["Nº de Recurso: 1/2024"]


def test_markdown_note():
    md = to_markdown(parse_text(SUPREME, RESOLVER), {"pdf": "data/cases/STS_1234_2025.pdf"})
    assert md.startswith("---\nroj: STS 1234/2025\n")
    assert "- BOE-A-1994-26003 art. 36" in md
    assert "grounds: 3" in md and "pdf: data/cases/STS_1234_2025.pdf" in md
    assert "### FJ 2. SEGUNDO. Recurso de casación. Planteamiento" in md
    assert "## Fallo" in md and "## Voto particular" in md


# Patterns found testing real judgments (TSJ social, TS contencioso, AP civil, TS auto).
TITLES = """Roj: STSJ PV 1/2026 - ECLI:ES:TSJPV:2026:1
FUNDAMENTOS DE DERECHO
PRIMERO.-La demandante, Dª Nombre, interpuso demanda frente al Departamento de Trabajo y Justicia del
Gobierno Vasco, en la que solicitaba el reconocimiento de la relación laboral indefinida.
SEGUNDO.- La doctrina jurisprudencial sobre las omisiones reglamentarias y los límites del control
jurisdiccional de la potestad normativa.
La controversia exige recordar la doctrina consolidada.
TERCERO.- Requisito de procedibilidad del art. 439.6 y 7 de la Ley de Enjuiciamiento Civil
Apela el demandado la sentencia de primera instancia.
CUARTO.- La parcial estimación del recurso impide la condena en costas.
FALLAMOS
Se estima parcialmenteel recurso de suplicación interpuesto.
"""


def test_ground_titles_versus_wrapped_text():
    j = parse_text(TITLES, RESOLVER)
    g1, g2, g3, g4 = j.grounds
    assert g1.title == "" and g1.text.startswith("La demandante") and "Gobierno Vasco" in g1.text
    assert g2.title.endswith("control jurisdiccional de la potestad normativa.")
    assert g2.text.startswith("La controversia")
    assert g3.title == "Requisito de procedibilidad del art. 439.6 y 7 de la Ley de Enjuiciamiento Civil"
    assert g4.title == "" and g4.text == "La parcial estimación del recurso impide la condena en costas."


@pytest.mark.parametrize("ruling, outcome", [
    ("Se estima parcialmenteel recurso de suplicación.", "partially upheld"),
    ("LA SALA ACUERDA: 1º) Admitir el recurso de casación.", "admitted"),
    ("No ha lugar a admitir el recurso.", "not admitted"),
    ("Declarar no haber lugar al recurso de casación y confirmar la sentencia.", "dismissed"),
    ("NO HA LUGAR al recurso de casación.", "dismissed"),
    ("Primero.-Rechazar la causa de inadmisibilidad. Segundo.-Desestimar el recurso.", "dismissed"),
    ("Que estimando el recurso, revocamos la sentencia.", "upheld"),
    ("Se aprueba la transacción.", ""),
])
def test_outcomes(ruling, outcome):
    j = parse_text(f"Roj: STS 1/2026 - ECLI:ES:TS:2026:1\nFALLO\n{ruling}\n", RESOLVER)
    assert j.outcome == outcome


# --- review fixes (PR #31) ---

def test_thousands_dot_article_numbers():
    got = [(c.identifier, c.article) for c in extract_citations(
        "conforme al art. 1.902 del Código Civil y los arts. 1.091 y 1.258 CC; art. 1.124.2 CC; art. 24.1 CE",
        RESOLVER)]
    assert got == [("BOE-A-1889-4763", "1902"), ("BOE-A-1889-4763", "1091"), ("BOE-A-1889-4763", "1258"),
                   ("BOE-A-1889-4763", "1124"), ("BOE-A-1978-31229", "24")]


def test_lowercase_word_on_its_own_line_is_not_a_heading():
    text = ("Roj: STS 2/2026 - ECLI:ES:TS:2026:2\nANTECEDENTES DE HECHO\nPRIMERO.- Las partes no alcanzaron ningún\n"
            "acuerdo.\nfallo.\nvoto particular de nadie\nFUNDAMENTOS DE DERECHO\nPRIMERO.- Costas\nSe imponen.\n"
            "FALLO\nDesestimar el recurso.\n")
    j = parse_text(text, RESOLVER)
    assert j.ruling == "Desestimar el recurso." and j.outcome == "dismissed"
    assert "acuerdo." in j.background and j.dissent == ""
    assert j.grounds[0].text == "Se imponen."


def test_quoted_lower_court_ruling_is_not_this_ruling():
    text = ("Roj: SAP M 3/2026 - ECLI:ES:APM:2026:3\nANTECEDENTES DE HECHO\nPrimero.La sentencia apelada dice:\n"
            "FALLO\nQue debo estimar y estimo la demanda.\nFUNDAMENTOS DE DERECHO\nPRIMERO.- Fondo\nNo procede.\n"
            "FALLAMOS\nDesestimamos el recurso.\n")
    j = parse_text(text, RESOLVER)
    assert j.ruling == "Desestimamos el recurso." and j.outcome == "dismissed"
    assert "estimo la demanda" in j.background
    assert j.grounds[0].text == "No procede."


def test_outcome_is_the_first_decision():
    j = parse_text("Roj: STS 4/2026 - ECLI:ES:TS:2026:4\nFALLO\n1.º Estimar el recurso de casación. "
                   "2.º Casar la sentencia. 3.º Desestimar el recurso de apelación.\n", RESOLVER)
    assert j.outcome == "upheld"


def test_mixed_case_list_inside_an_upper_case_ground_is_not_a_ground():
    text = ("Roj: STS 5/2026 - ECLI:ES:TS:2026:5\nFUNDAMENTOS DE DERECHO\nPRIMERO.- Motivos del recurso\n"
            "El recurrente alega:\nPrimero.- Infracción del art. 36 LAU.\nSegundo.- Infracción del art. 1258 CC.\n"
            "SEGUNDO.- Decisión de la Sala\nSe desestiman ambos motivos.\nFALLO\nDesestimar el recurso.\n")
    j = parse_text(text, RESOLVER)
    assert [g.number for g in j.grounds] == [1, 2]
    assert "Segundo.- Infracción" in j.ground(1).text
    assert j.ground(2).title == "Decisión de la Sala" and j.ground(2).text == "Se desestiman ambos motivos."


def test_mixed_case_grounds_still_parse():
    text = ("Roj: STSJ X 6/2026 - ECLI:ES:TSJ:2026:6\nFUNDAMENTOS DE DERECHO\nPrimero.- Objeto\nTexto uno.\n"
            "Segundo.- Fondo\nTexto dos.\nFALLO\nDesestimar.\n")
    assert [g.title for g in parse_text(text, RESOLVER).grounds] == ["Objeto", "Fondo"]


# --- PR #33 review --------------------------------------------------------------------------------

@pytest.mark.parametrize("ruling, outcome", [
    ("Ha lugar al recurso de casación interpuesto contra la sentencia que desestima la apelación.", "upheld"),
    ("Declarar haber lugar al recurso.", "upheld"),
    ("Que desestimo la demanda y no procede estimar la petición de costas.", "dismissed"),
    ("Que estimo la demanda.", "upheld"),
    ("Estimo en parte la demanda.", "partially upheld"),
])
def test_first_person_and_ha_lugar_outcomes(ruling, outcome):
    j = parse_text(f"Roj: SJPI 1/2026 - ECLI:ES:JPI:2026:1\nFALLO\n{ruling}\n", RESOLVER)
    assert j.outcome == outcome


def test_rdl_maps_only_when_unambiguous():
    both = LawResolver(numbered={"real decreto-ley 1/2020": "BOE-A-2020-501",
                                 "real decreto legislativo 1/2020": "BOE-A-2020-4859"})
    assert both.resolve("RDL 1/2020") == ""
    assert both.resolve("Real Decreto Legislativo 1/2020") == "BOE-A-2020-4859"
    one = LawResolver(numbered={"real decreto legislativo 5/2015": "BOE-A-2015-11719"})
    assert one.resolve("RDL 5/2015") == "BOE-A-2015-11719"


def test_sentence_wrapped_inside_a_name_is_not_a_title():
    text = """Roj: STS 2/2026 - ECLI:ES:TS:2026:2
FUNDAMENTOS DE DERECHO
PRIMERO.- La demandante interpuso recurso contra la sentencia dictada por la Audiencia
Provincial de Madrid, que aplicó el art. 36.4 LAU.
FALLO
Desestimar.
"""
    j = parse_text(text, RESOLVER)
    assert j.grounds[0].title == ""
    assert j.grounds[0].text.startswith("La demandante") and "Provincial de Madrid" in j.grounds[0].text


def test_citations_in_a_ground_title_are_kept():
    j = parse_text("""Roj: STS 3/2026 - ECLI:ES:TS:2026:3
FUNDAMENTOS DE DERECHO
PRIMERO.- Aplicación del art. 36 LAU.
La fianza debe devolverse.
FALLO
Estimar.
""", RESOLVER)
    assert j.grounds[0].title == "Aplicación del art. 36 LAU."
    assert any(c.identifier == "BOE-A-1994-26003" and c.article == "36" for c in j.citations)


def test_catalan_citations():
    found = extract_citations("l'article 36 de la Constitució i els articles 18 i 19 de la Llei 29/1994", RESOLVER)
    assert {(c.identifier, c.article) for c in found} == {
        ("BOE-A-1978-31229", "36"), ("BOE-A-1994-26003", "18"), ("BOE-A-1994-26003", "19")}


def test_wrapped_header_value():
    j = parse_text("""Roj: STS 4/2026 - ECLI:ES:TS:2026:4
Procedimiento: Recurso de casación para la unificación de
doctrina
Ponente: NOMBRE APELLIDO
Tipo de Resolución: Sentencia
FUNDAMENTOS DE DERECHO
""", RESOLVER)
    assert j.procedure == "Recurso de casación para la unificación de doctrina"
    assert j.ponente == "NOMBRE APELLIDO" and j.kind == "Sentencia"


@pytest.mark.parametrize("catalan, spanish", [
    ("Reial Decret-llei 7/2019", "real decreto-ley 7/2019"),
    ("Reial Decret Legislatiu 1/2020", "real decreto legislativo 1/2020"),
    ("Llei Orgànica 1/2025", "ley organica 1/2025"),
])
def test_catalan_law_names_map_to_spanish_keys(catalan, spanish):
    from src.caselaw.judgment import _law_key
    assert _law_key(catalan) == spanish
