from src.query.links import law_url


def test_boe_laws_link_to_the_consolidated_text():
    assert law_url("BOE-A-1994-26003", "https://www.boe.es/eli/es/l/1994/11/24/29") == (
        "https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003")


def test_other_journals_fall_back_to_the_source_url():
    assert law_url("BOA-d-2005-90006", "https://www.boa.aragon.es/x") == "https://www.boa.aragon.es/x"
    assert law_url("DOGC-f-2006-1", "") == ""
    assert law_url("", "") == ""
