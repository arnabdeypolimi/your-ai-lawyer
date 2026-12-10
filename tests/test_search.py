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
