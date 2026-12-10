from src.query.search import citation_suffix, status_text


def test_citation_suffix_shows_label_and_hidden_number():
    assert citation_suffix({"article_num": ""}) == ""
    assert citation_suffix({"article_num": "36", "article_label": "Artículo 36"}) == ", Artículo 36"
    assert citation_suffix({"article_num": "36"}) == ", Art. 36"
    assert citation_suffix({"article_num": "101", "article_label": "Artículo ciento uno"}) == ", Artículo ciento uno (101)"
    assert (citation_suffix({"article_num": "df1", "article_label": "Disposición final única"})
            == ", Disposición final única (df1)")


def test_status_text_flags_laws_not_in_force():
    assert status_text({"status": "in_force", "last_updated": "2023-05-25"}) == (
        "in force (consolidated text updated 2023-05-25)")
    assert status_text({"status": "repealed"}) == "[bold red]REPEALED[/bold red]"
    assert status_text({}) == "[bold red]unknown[/bold red]"


def test_print_results_shows_brackets_in_law_text_literally(capsys):
    from src.query.search import print_results
    result = {"identifier": "BOE-A-1", "title": "Ley [sic]", "rank": "ley", "jurisdiction": "es",
              "score": 0.9, "status": "in_force", "last_updated": "2024-01-01", "article_num": "",
              "text": "dijo [sic] y [a] conforme {carácter}[/{sector}] fin", "source_path": "x.md",
              "source_url": "https://www.boe.es/x"}
    print_results([result])
    out = capsys.readouterr().out
    for literal in ("Ley [sic]", "[sic]", "[a]", "[/{sector}]"):
        assert literal in out, literal
