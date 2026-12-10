from src.query.links import law_url


def test_boe_laws_link_to_the_consolidated_text():
    assert law_url("BOE-A-1994-26003", "https://www.boe.es/eli/es/l/1994/11/24/29") == (
        "https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003")


def test_regional_journal_laws_link_to_their_boe_consolidated_text():
    # Real ids from legalize-es; the BOE hosts these under the journal's own id.
    assert law_url("BOJA-b-2020-90061") == "https://www.boe.es/buscar/act.php?id=BOJA-b-2020-90061"
    assert law_url("DOGC-f-1993-90001") == "https://www.boe.es/buscar/act.php?id=DOGC-f-1993-90001"


def test_unknown_identifier_falls_back_to_the_source_url():
    assert law_url("custom-law-1", "https://example.org/law") == "https://example.org/law"
    assert law_url("custom-law-1") == ""
    assert law_url("", "") == ""
