import json

import pytest

from src.indexer import keyword
from src.indexer.keyword import KeywordIndex
from src.query import search as search_mod
from src.store import open_chroma

LAU = {"identifier": "BOE-A-1994-26003", "title": "Ley 29/1994, de 24 de noviembre, de Arrendamientos Urbanos",
       "country": "es", "jurisdiction": "es", "rank": "ley", "status": "in_force"}
ET = {"identifier": "BOE-A-2015-11430", "title": "Real Decreto Legislativo 2/2015, Estatuto de los Trabajadores",
      "country": "es", "jurisdiction": "es", "rank": "real_decreto_legislativo", "status": "in_force"}
OLD = {"identifier": "BOE-A-1964-1", "title": "Decreto 4104/1964, texto refundido de la Ley de Arrendamientos Urbanos",
       "country": "es", "jurisdiction": "es", "rank": "decreto", "status": "repealed"}
CAT = {"identifier": "BOE-A-1996-19382", "title": "Ley 13/1996, del Registro y el Depósito de Fianzas",
       "country": "es", "jurisdiction": "es-ct", "rank": "ley", "status": "in_force"}

DOCS = [
    ("raw:BOE-A-1994-26003:art36", "Artículo 36. Fianza\nA la celebración del contrato será obligatoria la exigencia y prestación de fianza en metálico.",
     {**LAU, "article_num": "36", "article_label": "Artículo 36"}),
    ("raw:BOE-A-1994-26003:art9", "Artículo 9. Plazo mínimo\nLa duración será libremente pactada por las partes.",
     {**LAU, "article_num": "9", "article_label": "Artículo 9"}),
    ("raw:BOE-A-2015-11430:art14", "Artículo 14. Periodo de prueba\nPodrá concertarse por escrito un periodo de prueba.",
     {**ET, "article_num": "14", "article_label": "Artículo 14"}),
    ("raw:BOE-A-1964-1:art105", "Artículo 105. Fianza\nEl arrendatario prestará fianza en metálico al celebrar el contrato.",
     {**OLD, "article_num": "105", "article_label": "Artículo 105"}),
    ("raw:BOE-A-1996-19382:art1", "Artículo 1. Depósito\nLas fianzas de los contratos se depositarán en el Institut.",
     {**CAT, "article_num": "1", "article_label": "Artículo 1"}),
]


@pytest.fixture
def index(tmp_path, monkeypatch):
    client = open_chroma(tmp_path / "chroma")
    _, raw = search_mod._get_collections(client)
    raw.upsert(ids=[d[0] for d in DOCS], documents=[d[1] for d in DOCS], metadatas=[d[2] for d in DOCS],
               embeddings=[[1.0, 0.0, 0.0]] * len(DOCS))
    assert keyword.build(raw, tmp_path / "bm25") == len(DOCS)
    monkeypatch.setattr(search_mod, "CHROMA_DIR", tmp_path / "chroma")
    monkeypatch.setattr(search_mod, "BM25_DIR", tmp_path / "bm25")
    monkeypatch.setattr(search_mod, "_keyword_index", None)
    monkeypatch.setattr(search_mod, "DENSE_WEIGHTS", {})  # keyword ranking only: no model download in tests
    return tmp_path


def ids(hits):
    return [h[0] for h in hits]


def test_stemming_matches_plural_and_singular(index):
    kw = KeywordIndex.load(index / "bm25")
    assert ids(kw.query("fianzas", 5))[:1] != []
    assert set(ids(kw.query("fianzas", 5))) >= {"raw:BOE-A-1994-26003:art36", "raw:BOE-A-1964-1:art105"}


def test_law_title_is_searchable_from_its_articles(index):
    # Article 9 never says "arrendamientos"; the law title does.
    hits = ids(KeywordIndex.load(index / "bm25").query("duración arrendamientos urbanos", 5))
    assert hits[0] == "raw:BOE-A-1994-26003:art9"


def test_filters_by_metadata(index):
    kw = KeywordIndex.load(index / "bm25")
    with pytest.raises(KeyError):
        kw.query("fianza", 5, {"jurisdiction": "es-ct"})  # not stored, so not filterable
    assert ids(kw.query("fianza", 5, {"country": "fr"})) == []
    assert all(h[2]["rank"] == "ley" for h in kw.query("fianza", 5, {"rank": "ley"}))


def test_stopwords_or_unknown_words_return_nothing(index):
    kw = KeywordIndex.load(index / "bm25")
    assert kw.query("de la el", 5) == []
    assert kw.query("zzzqqq", 5) == []


def test_load_returns_none_when_missing_or_outdated(tmp_path, index):
    assert KeywordIndex.load(tmp_path / "nothing") is None
    docs = index / "bm25" / keyword.DOCS_FILE
    data = json.loads(docs.read_text())
    docs.write_text(json.dumps({**data, "version": keyword.FORMAT_VERSION + 1}))
    assert KeywordIndex.load(index / "bm25") is None


def test_build_on_empty_collection_writes_nothing(tmp_path):
    _, raw = search_mod._get_collections(open_chroma(tmp_path / "chroma"))
    assert keyword.build(raw, tmp_path / "bm25") == 0
    assert KeywordIndex.load(tmp_path / "bm25") is None


def test_fuse_adds_weighted_reciprocal_ranks():
    scores = search_mod.fuse([(["a", "b"], 1.0), (["b", "c"], 0.5), (["z"], 0.0)])
    k = search_mod.RRF_K
    assert scores == pytest.approx({"a": 1 / (k + 1), "b": 1 / (k + 2) + 0.5 / (k + 1), "c": 0.5 / (k + 2)})


def test_prior_prefers_primary_law_in_force():
    assert search_mod.prior({"rank": "ley", "status": "in_force"}) == 1.0
    assert search_mod.prior({"rank": "orden", "status": "in_force"}) == search_mod.OTHER_RANK_WEIGHT
    assert search_mod.prior({"rank": "ley", "status": "repealed"}) == search_mod.NOT_IN_FORCE_WEIGHT


def test_dense_weight_counts_only_the_multilingual_model(tmp_path):
    client = open_chroma(tmp_path / "chroma")
    legacy = client.get_or_create_collection("raw_chunks", metadata={"hnsw:space": "cosine"})
    assert search_mod.dense_weight(legacy) == 0.0
    client.delete_collection("raw_chunks")
    _, new = search_mod._get_collections(client)
    assert new.metadata["embedding_model"] == "multilingual-e5-small"
    assert search_mod.dense_weight(new) == 1.0


def test_search_uses_keyword_index_and_prefers_law_in_force(index):
    results = search_mod.search("fianza en metálico del arrendatario", n_results=5, raw=True)
    keys = [f"{r['identifier']}:{r['article_num']}" for r in results]
    assert keys[0] == "BOE-A-1994-26003:36"
    assert "BOE-A-1964-1:105" in keys  # repealed text is still found, just ranked lower
    assert results[0]["title"].startswith("Ley 29/1994") and results[0]["text"].startswith("Artículo 36")


def test_search_applies_country_filter(index):
    assert search_mod.search("fianza", country="fr", raw=True) == []


def test_build_replaces_the_index_and_leaves_no_staging_folder(index):
    _, raw = search_mod._get_collections(open_chroma(index / "chroma"))
    raw.delete(ids=["raw:BOE-A-2015-11430:art14"])
    assert keyword.build(raw, index / "bm25") == len(DOCS) - 1
    assert len(KeywordIndex.load(index / "bm25")) == len(DOCS) - 1
    assert sorted(p.name for p in index.iterdir()) == ["bm25", "chroma"]


def test_build_on_emptied_collection_removes_the_old_index(index):
    _, raw = search_mod._get_collections(open_chroma(index / "chroma"))
    raw.delete(ids=[d[0] for d in DOCS])
    assert keyword.build(raw, index / "bm25") == 0
    assert not (index / "bm25").exists()


def test_keyword_index_is_reloaded_after_a_rebuild(index):
    assert len(search_mod.keyword_index()) == len(DOCS)
    _, raw = search_mod._get_collections(open_chroma(index / "chroma"))
    raw.delete(ids=["raw:BOE-A-2015-11430:art14"])
    keyword.build(raw, index / "bm25")
    assert len(search_mod.keyword_index()) == len(DOCS) - 1
    raw.delete(ids=[d[0] for d in DOCS])
    keyword.build(raw, index / "bm25")
    assert search_mod.keyword_index() is None
    raw.upsert(ids=[DOCS[0][0]], documents=[DOCS[0][1]], metadatas=[DOCS[0][2]], embeddings=[[1.0, 0.0, 0.0]])
    keyword.build(raw, index / "bm25")
    assert len(search_mod.keyword_index()) == 1  # a missing index is not cached


def test_compiled_vectors_from_an_unweighted_model_are_left_out(index):
    compiled, _ = search_mod._get_collections(open_chroma(index / "chroma"))
    compiled.upsert(ids=["compiled:BOE-A-1994-26003"], documents=["Fianza en arrendamientos."],
                    metadatas=[{**LAU, "type": "compiled"}], embeddings=[[1.0, 0.0, 0.0]])
    # DENSE_WEIGHTS is empty in this fixture, as for a collection built with the English model.
    assert all(r["type"] == "raw" for r in search_mod.search("fianza", n_results=10))


def test_results_are_ordered_by_unrounded_score(index, monkeypatch):
    # 0.014754 and 0.014749 both round to 0.0148; the higher one must come first.
    monkeypatch.setattr(search_mod, "fuse", lambda rankings: {
        "raw:BOE-A-1994-26003:art9": 0.014749, "raw:BOE-A-1994-26003:art36": 0.014754})
    results = search_mod.search("arrendamientos urbanos", n_results=2, raw=True)
    assert [r["article_num"] for r in results] == ["36", "9"]


def test_load_retries_when_the_index_is_swapped_while_loading(index, monkeypatch):
    _, raw = search_mod._get_collections(open_chroma(index / "chroma"))
    real_load, swapped = keyword.bm25s.BM25.load, []

    def load_during_rebuild(path, **kw):
        if not swapped:  # a rebuild with one document fewer lands between reading ids and matrix
            swapped.append(1)
            raw.delete(ids=["raw:BOE-A-2015-11430:art14"])
            keyword.build(raw, index / "bm25")
        return real_load(path, **kw)
    monkeypatch.setattr(keyword.bm25s.BM25, "load", staticmethod(load_during_rebuild))
    monkeypatch.setattr(keyword, "LOAD_WAIT", 0)
    kw = KeywordIndex.load(index / "bm25")
    assert len(kw) == len(DOCS) - 1 == kw.retriever.scores["num_docs"]


def test_load_waits_out_the_gap_between_renames(index, monkeypatch):
    (index / "bm25").rename(index / "bm25.new")
    monkeypatch.setattr(keyword, "LOAD_WAIT", 0)
    monkeypatch.setattr(keyword.time, "sleep", lambda s: (index / "bm25.new").rename(index / "bm25"))
    assert len(KeywordIndex.load(index / "bm25")) == len(DOCS)


def test_compiled_notes_are_found_by_keyword_search(index):
    compiled, raw = search_mod._get_collections(open_chroma(index / "chroma"))
    compiled.upsert(ids=["compiled:BOE-A-1994-26003"], documents=["Resumen: fianza obligatoria en los arrendamientos."],
                    metadatas=[{**LAU, "type": "compiled"}], embeddings=[[1.0, 0.0, 0.0]])
    assert keyword.build(raw, index / "bm25", compiled_col=compiled) == len(DOCS) + 1
    # Found even though DENSE_WEIGHTS gives the compiled vectors no weight in this fixture.
    results = search_mod.search("fianza arrendamientos", n_results=10)
    assert any(r["type"] == "compiled" and r["identifier"] == LAU["identifier"] for r in results)
    assert all(r["type"] == "raw" for r in search_mod.search("fianza arrendamientos", n_results=10, raw=True))


def test_damaged_index_falls_back_to_vector_search_with_a_hint(index, monkeypatch, capsys):
    monkeypatch.setattr(keyword, "LOAD_WAIT", 0)
    for f in (index / "bm25").iterdir():
        if f.name != keyword.DOCS_FILE:
            f.unlink()
    with pytest.raises(keyword.CorruptIndexError):
        KeywordIndex.load(index / "bm25")
    assert search_mod.keyword_index() is None
    assert "--keyword-only" in capsys.readouterr().out


def test_clear_removes_the_index(index):
    keyword.clear(index / "bm25")
    assert KeywordIndex.load(index / "bm25") is None


def test_raw_only_query_gives_compiled_notes_no_places(index):
    compiled, raw = search_mod._get_collections(open_chroma(index / "chroma"))
    compiled.upsert(ids=["compiled:BOE-A-1994-26003"], documents=["Fianza fianza fianza arrendamientos."],
                    metadatas=[{**LAU, "type": "compiled"}], embeddings=[[1.0, 0.0, 0.0]])
    keyword.build(raw, index / "bm25", compiled_col=compiled)
    kw = KeywordIndex.load(index / "bm25")
    assert ids(kw.query("fianza", 1))[0] == "compiled:BOE-A-1994-26003"
    top = kw.query("fianza", 1, raw_only=True)
    assert len(top) == 1 and top[0][0].startswith("raw:")


def test_compiled_note_and_unattached_text_of_one_law_are_both_kept(index):
    compiled, raw = search_mod._get_collections(open_chroma(index / "chroma"))
    compiled.upsert(ids=["compiled:BOE-A-1994-26003"], documents=["Resumen: fianza en arrendamientos."],
                    metadatas=[{**LAU, "type": "compiled"}], embeddings=[[1.0, 0.0, 0.0]])
    raw.upsert(ids=["raw:BOE-A-1994-26003:chunk0"], documents=["Preámbulo sobre la fianza en arrendamientos."],
               metadatas=[{**LAU, "article_num": "", "article_label": ""}], embeddings=[[1.0, 0.0, 0.0]])
    keyword.build(raw, index / "bm25", compiled_col=compiled)
    kinds = {(r["type"], r["article_num"]) for r in search_mod.search("fianza arrendamientos", n_results=20)
             if r["identifier"] == LAU["identifier"]}
    assert {("compiled", ""), ("raw", "")} <= kinds


def test_leftover_staging_folder_does_not_hide_a_damaged_index(index, monkeypatch, capsys):
    import os
    monkeypatch.setattr(keyword, "LOAD_WAIT", 0)
    stale = index / "bm25.new"
    stale.mkdir()
    old = keyword.time.time() - 2 * keyword.STALE_BUILD
    os.utime(stale, (old, old))
    for f in (index / "bm25").iterdir():
        if f.name != keyword.DOCS_FILE:
            f.unlink()
    with pytest.raises(keyword.CorruptIndexError):
        KeywordIndex.load(index / "bm25")
    assert search_mod.keyword_index() is None
