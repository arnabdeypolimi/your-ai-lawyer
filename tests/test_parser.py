from pathlib import Path

import pytest

from src.compiler.parser import normalize_article_ref, parse_law, spanish_number

FIXTURES = Path(__file__).parent / "fixtures" / "laws"


def parse(name: str):
    return parse_law(FIXTURES / name)


def numbers(doc) -> list[str]:
    return [a.number for a in doc.articles]


def article(doc, number: str):
    return next(a for a in doc.articles if a.number == number)


# --- real heading styles -----------------------------------------------------------

def test_markdown_heading_with_title_on_same_line():
    doc = parse("lau_excerpt.md")
    assert numbers(doc) == ["35", "36", "37"]
    fianza = article(doc, "36")
    assert fianza.title == "Fianza"
    assert fianza.label == "Artículo 36"
    assert fianza.text.startswith("1. A la celebración del contrato")
    assert "6. Quedan exceptuadas" in fianza.text


def test_structural_heading_ends_the_article_before_it():
    doc = parse("lau_excerpt.md")
    assert "TÍTULO IV" not in article(doc, "35").text
    assert any("TÍTULO IV" in block for block in doc.unattached)


def test_markdown_heading_with_trailing_period_and_no_title():
    doc = parse("codigo_civil_excerpt.md")
    assert numbers(doc) == ["1", "2", "3"]
    assert article(doc, "1").title == ""
    assert article(doc, "1").text.startswith("1. Las fuentes del ordenamiento")
    assert "CAPÍTULO II" not in article(doc, "2").text


def test_abbreviated_art_headings_and_dispositions():
    doc = parse("art_abbrev_full.md")
    assert numbers(doc) == ["1", "2", "3", "da1", "da2", "df1"]
    assert article(doc, "da2").label == "Disposición adicional segunda"
    assert article(doc, "da2").kind == "disposition"
    assert article(doc, "1").kind == "article"
    final = article(doc, "df1")
    assert final.text.startswith("El presente Real Decreto entrará en vigor")
    assert "Dado en Madrid" not in final.text


def test_plain_line_headings_and_quoted_articles_are_not_headings():
    doc = parse("navarra_quoted_full.md")
    assert numbers(doc) == ["1", "2", "3", "df1"]
    assert "«Artículo 12." in article(doc, "1").text
    assert "«Artículo 13." in article(doc, "1").text


def test_bold_headings_with_unico_and_title_after_emphasis():
    doc = parse("navarra_bold_unico_full.md")
    assert numbers(doc) == ["1", "df1"]
    assert article(doc, "1").label == "Artículo único"
    assert article(doc, "df1").label == "Disposición final única"
    assert article(doc, "df1").title == "Entrada en vigor"


def test_spelled_ordinal_headings():
    doc = parse("cataluna_ordinals_full.md")
    assert numbers(doc) == ["1", "2"]
    assert article(doc, "2").label == "Artículo segundo"


def test_dashed_regional_code_numbers():
    doc = parse("aragon_dash_excerpt.md")
    assert numbers(doc) == ["213-1"]
    assert article(doc, "213-1").title == "Requisitos para la acreditación de la presentación y el pago"


def test_dotted_dashed_numbers_with_title_after_a_space():
    doc = parse("valencia_dotted_excerpt.md")
    assert numbers(doc) == ["1.1-1", "1.1-2"]
    assert article(doc, "1.1-1").title == "Objeto de la ley"


def test_spelled_cardinal_headings():
    doc = parse("spelled_cardinals_excerpt.md")
    assert numbers(doc) == ["99", "100", "101", "102"]
    assert article(doc, "101").label == "Artículo ciento uno"


def test_law_without_articles_keeps_all_text_unattached():
    doc = parse("no_articles_full.md")
    assert doc.articles == []
    text = "\n\n".join(doc.unattached)
    assert "Primero." in text and "tarifa de último recurso" in text


def test_preamble_is_kept_unattached_and_title_line_dropped():
    doc = parse("navarra_quoted_full.md")
    text = "\n\n".join(doc.unattached)
    assert "EL PRESIDENTE DEL GOBIERNO DE NAVARRA" in text
    assert not text.startswith("# ")


# --- edge cases --------------------------------------------------------------------

SYNTHETIC = """---
identifier: BOE-A-TEST-9
title: Synthetic
country: es
---
# Synthetic law

Artículo 99, apartado o).

Artículo 5 de la Ley 1/2000 establece lo siguiente.

«Artículo 4. Texto citado.»

##### «Artículo 23. Respeto del hogar.»

Artículo 15 bis. Empresas de ecoturismo.

Uno.

##### Artículo 4 ter

Cuatro ter.

Art. 2.º Alcance y competencia.

Dos.

##### Art. 10º. Justificación de la inscripción.

Diez.

##### Articulo 11. Información general.

Once.

**Artículo 12.**

Doce.

Artículo 621-1.

Seiscientos.

Disposición transitoria trigésima octava.

Treinta y ocho.

Disposición adicional decimotercera. Plazo.

Trece.

##### Disposición adicional vigésima primera. Otra.

Veintiuno.

Disposición derogatoria única.

Derogación.

Artículo 1.

Annex article one.
"""


@pytest.fixture
def synthetic(tmp_path):
    path = tmp_path / "es" / "BOE-A-TEST-9.md"
    path.parent.mkdir()
    path.write_text(SYNTHETIC)
    return parse_law(path)


def test_prose_and_quotes_are_not_headings(synthetic):
    assert numbers(synthetic)[:1] == ["15 bis"]
    text = "\n\n".join(synthetic.unattached)
    assert "Artículo 99, apartado o)." in text
    assert "Artículo 5 de la Ley 1/2000" in text
    assert "«Artículo 4. Texto citado.»" in text


def test_all_heading_variants(synthetic):
    assert numbers(synthetic) == [
        "15 bis", "4 ter", "2", "10", "11", "12", "621-1", "dt38", "da13", "da21", "dd1", "1",
    ]
    assert article(synthetic, "15 bis").title == "Empresas de ecoturismo"
    assert article(synthetic, "2").title == "Alcance y competencia"
    assert article(synthetic, "12").text == "Doce."
    assert article(synthetic, "da21").title == "Otra"


def test_long_heading_rest_is_text_not_title(tmp_path):
    rest = "Se modifica " + "x" * 300
    path = tmp_path / "es" / "L.md"
    path.parent.mkdir()
    path.write_text(f"---\nidentifier: L\n---\nArtículo 7. {rest}\n\nMás.\n")
    art = parse_law(path).articles[0]
    assert art.title == ""
    assert art.text.startswith(rest)


# --- number helpers ----------------------------------------------------------------

@pytest.mark.parametrize("words, value", [
    ("primero", 1), ("único", 1), ("única", 1), ("segunda", 2), ("décimo", 10),
    ("undécima", 11), ("decimotercera", 13), ("vigésima primera", 21), ("vigesimoprimera", 21),
    ("trigésima octava", 38), ("noventa y nueve", 99), ("ciento", 100), ("ciento uno", 101),
    ("doscientos treinta y cuatro", 234), ("veintidós", 22), ("mil", 1000), ("hola", None),
])
def test_spanish_number(words, value):
    assert spanish_number(words) == value


@pytest.mark.parametrize("ref, canonical", [
    ("36", "36"), ("Art. 36", "36"), ("artículo 36", "36"), ("Artículo 36.", "36"),
    ("54 bis", "54 bis"), ("54bis", "54 bis"), ("54-bis", "54 bis"), ("3.º", "3"), ("10º", "10"),
    ("ciento uno", "101"), ("Artículo único", "1"), ("621-1", "621-1"), ("1.1-1", "1.1-1"),
    ("36.1", "36.1"), ("disposición transitoria cuarta", "dt4"),
    ("Disposición adicional vigésima primera", "da21"), ("disposición derogatoria única", "dd1"),
    ("DF1", "df1"), ("da 2", "da2"),
    ("art 36", "36"), ("DA 1ª", "da1"), ("36 quáter", "36 quater"), ("48.bis", "48 bis"),
])
def test_normalize_article_ref(ref, canonical):
    assert normalize_article_ref(ref) == canonical


AMENDING = """---
identifier: BOE-A-TEST-Q
---
Artículo 10. Modificación de la Ley de tasas.

Se añade una sección con la siguiente redacción:

«Sección 3.ª Tasa por la expedición de títulos

Artículo 424. Hecho imponible.

Constituye el hecho imponible la expedición de títulos.

Artículo 425. Cuota.

La cuota es de 10 euros.»

Artículo 11. Entrada en vigor.

Esta ley entra en vigor mañana.
"""


def _write(tmp_path, text, name="L.md"):
    path = tmp_path / "es" / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(text)
    return parse_law(path)


def test_headings_inside_quoted_amendments_stay_in_the_amending_article(tmp_path):
    doc = _write(tmp_path, AMENDING)
    assert numbers(doc) == ["10", "11"]
    assert "Artículo 424. Hecho imponible." in article(doc, "10").text
    assert "La cuota es de 10 euros.»" in article(doc, "10").text


def test_an_unclosed_quote_stops_hiding_headings(tmp_path, monkeypatch):
    from src.compiler import parser
    monkeypatch.setattr(parser, "QUOTE_SPAN", 3)
    filler = "\n\n".join(f"Párrafo {i}." for i in range(5))
    doc = _write(tmp_path, f"---\nidentifier: Q\n---\nArtículo 1. Uno.\n\n«Texto sin cerrar\n\n{filler}\n\nArtículo 2. Dos.\n\nFin.\n")
    assert numbers(doc) == ["1", "2"]


def test_a_markdown_heading_ends_an_unclosed_quote(tmp_path):
    doc = _write(tmp_path, "---\nidentifier: Q\n---\n##### «Artículo 156.\n\nComentario sin cerrar.\n\n##### Artículo 1. Objeto.\n\nTexto.\n")
    assert numbers(doc) == ["1"]


@pytest.mark.parametrize("heading, number", [
    ("Disposición adicional decimoctava.", "da18"),
    ("##### Artículo decimoctavo. Definición.", "18"),
    ("##### Disposición adicional vigesimoctava.", "da28"),
    ("Artículo 9 quáter. Deducción por arrendamiento.", "9 quater"),
    ("Artículo 48.bis. Consejeros Generales.", "48 bis"),
    ("Artículo 48 sexvicies. Otra.", "48 sexvicies"),
    ("Artículo IV. Objeto del convenio.", "4"),
    ("Artículo XIV.", "14"),
])
def test_more_heading_variants(tmp_path, heading, number):
    doc = _write(tmp_path, f"---\nidentifier: V\n---\n{heading}\n\nTexto.\n")
    assert numbers(doc) == [number]


def test_normalize_article_ref_without_space_after_dot():
    from src.compiler.parser import normalize_article_ref
    assert normalize_article_ref("Art.36") == "36"
    assert normalize_article_ref("art36") == "36"
    assert normalize_article_ref("Artículo 36") == "36"
