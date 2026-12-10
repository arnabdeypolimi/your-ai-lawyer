from pathlib import Path
from src.store import open_chroma

import pytest

from eval.check_gold import check_item, load_gold
from eval.run_retrieval import IndexNotReady, check_index, rank_of, score

LAW_DIR = Path(__file__).parents[1] / "legalize-es" / "es"


def test_gold_items_are_well_formed():
    items = load_gold()
    assert len(items) >= 70
    assert len({i["id"] for i in items}) == len(items)
    for item in items:
        assert item["question"].strip() and item["area"]
        assert item["expected"], item["id"]
        for exp in item["expected"]:
            assert exp["identifier"] and exp["article"] and exp["evidence"], item["id"]


@pytest.mark.skipif(not LAW_DIR.exists(), reason="legalize-es submodule not checked out")
def test_every_gold_answer_is_in_the_law_text():
    failures = {i["id"]: p for i in load_gold() if (p := check_item(i))}
    assert not failures


def test_rank_of_matches_law_and_canonical_article():
    results = [{"identifier": "L1", "article_num": "5"}, {"identifier": "L2", "article_num": "54 bis"}]
    assert rank_of(results, [{"identifier": "L2", "article": "54bis"}], with_article=True) == 2
    assert rank_of(results, [{"identifier": "L2", "article": "9"}], with_article=True) is None
    assert rank_of(results, [{"identifier": "L2", "article": "9"}], with_article=False) == 2


def test_score_reports_hit_rates_per_area():
    rows = [{"area": "rental", "law_rank": 1, "article_rank": 3},
            {"area": "labour", "law_rank": None, "article_rank": None}]
    s = score(rows)
    assert s["all"]["law@1"] == 0.5 and s["all"]["article@5"] == 0.5 and s["all"]["article@1"] == 0.0
    assert s["rental"]["article@5"] == 1.0 and s["labour"]["n"] == 1


def test_check_item_rejects_empty_expected_and_evidence():
    assert check_item({"id": "x", "expected": []}) == ["no expected answer"]
    assert check_item({"id": "x", "expected": [{"identifier": "L", "article": "1", "evidence": " "}]}) == [
        "L art. 1: empty evidence"]


@pytest.mark.skipif(not LAW_DIR.exists(), reason="legalize-es submodule not checked out")
def test_check_item_rejects_evidence_shared_with_other_articles():
    item = {"id": "x", "expected": [{"identifier": "BOE-A-1994-26003", "article": "36", "evidence": "fianza"}]}
    (problem,) = check_item(item)
    assert "also appears in art." in problem


def test_check_index_fails_on_missing_or_empty_index(tmp_path, monkeypatch):
    import chromadb

    from eval import run_retrieval
    monkeypatch.setattr(run_retrieval, "CHROMA_DIR", tmp_path / "chroma")
    with pytest.raises(IndexNotReady, match="Index not found"):
        check_index([])
    open_chroma(tmp_path / "chroma").get_or_create_collection("raw_chunks")
    with pytest.raises(IndexNotReady, match="empty"):
        check_index([])
