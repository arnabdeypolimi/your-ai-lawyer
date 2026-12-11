import pytest

from src.indexer import embed
from src.indexer.embedding import E5Embedding, FILES, MODEL_NAME, REPO, REVISION
from src.store import embedding_model, get_collections, open_chroma


def test_new_collections_use_the_multilingual_model_and_reopen_with_it(tmp_path):
    compiled, raw = get_collections(open_chroma(tmp_path / "chroma"))
    assert embedding_model(raw) == embedding_model(compiled) == MODEL_NAME
    raw.add(ids=["a"], documents=["fianza"], embeddings=[[0.0] * 384])
    _, reopened = get_collections(open_chroma(tmp_path / "chroma"))
    # ChromaDB 1.5 would reopen it with its default English model; queries must use the same model as the documents.
    assert isinstance(reopened._embedding_function, E5Embedding)


def test_legacy_collections_keep_their_model(tmp_path):
    client = open_chroma(tmp_path / "chroma")
    client.create_collection("raw_chunks", metadata={"hnsw:space": "cosine"})
    _, raw = get_collections(client)
    assert embedding_model(raw) == "" and not isinstance(raw._embedding_function, E5Embedding)


def test_raw_documents_are_embedded_with_their_law_title(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(E5Embedding, "__call__", lambda self, input: seen.extend(input) or [[0.0] * 384] * len(input))
    _, raw = get_collections(open_chroma(tmp_path / "chroma"))
    meta = {"identifier": "L", "title": "Ley de Arrendamientos Urbanos"}
    embed._replace_law_docs(raw, "L", [("raw:L:art36", "Artículo 36. Fianza", meta)])
    assert seen == ["Ley de Arrendamientos Urbanos\nArtículo 36. Fianza"]
    assert raw.get(ids=["raw:L:art36"])["documents"] == ["Artículo 36. Fianza"]  # stored text unchanged


def test_legacy_collection_is_not_given_vectors_from_another_model(tmp_path):
    client = open_chroma(tmp_path / "chroma")
    legacy = client.create_collection("raw_chunks", metadata={"hnsw:space": "cosine"})
    assert embed._vectors(legacy) is None


def _cached() -> bool:
    from huggingface_hub import try_to_load_from_cache
    return all(isinstance(try_to_load_from_cache(REPO, f, revision=REVISION), str) for f in FILES)


@pytest.mark.skipif(not _cached(), reason="multilingual-e5-small not downloaded")
def test_real_model_puts_a_lay_question_next_to_the_right_article():
    e5 = E5Embedding()
    import numpy as np
    docs = np.array(e5(["Ley de Arrendamientos Urbanos\nArtículo 36. Fianza. A la celebración del contrato será "
                        "obligatoria la exigencia y prestación de fianza en metálico.",
                        "Estatuto de los Trabajadores\nArtículo 14. Periodo de prueba."]))
    query = np.array(e5.embed_query(["¿Cuánta fianza hay que dar al alquilar un piso?"])[0])
    assert docs.shape == (2, 384)
    assert np.allclose(np.linalg.norm(docs, axis=1), 1.0, atol=1e-5)
    assert docs[0] @ query > docs[1] @ query


@pytest.fixture
def run_index(tmp_path, monkeypatch):
    """Run `embed.main` on a tmp store with indexing stubbed out; returns what each step was asked to do."""
    calls = []
    monkeypatch.setattr(embed, "CHROMA_DIR", tmp_path / "chroma")
    monkeypatch.setattr(E5Embedding, "_load", lambda self: calls.append("load"))
    monkeypatch.setattr(embed, "index_compiled", lambda col, country: calls.append("compiled") or 0)
    monkeypatch.setattr(embed, "index_raw_chunks", lambda col, country: calls.append("raw") or 0)
    monkeypatch.setattr(embed.keyword, "build", lambda col, compiled_col=None: calls.append("keyword") or 0)
    monkeypatch.setattr(embed.keyword, "clear", lambda: calls.append("clear"))

    def run(*args):
        monkeypatch.setattr("sys.argv", ["embed", *args])
        embed.main()
        return calls
    return run


@pytest.mark.parametrize("scope", ["--compiled-only", "--raw-only", "--keyword-only"])
def test_rebuild_refuses_a_partial_scope_and_deletes_nothing(tmp_path, run_index, scope):
    _, raw = get_collections(open_chroma(tmp_path / "chroma"))
    raw.add(ids=["a"], documents=["fianza"], embeddings=[[0.0] * 384])
    with pytest.raises(SystemExit) as exc:
        run_index("--rebuild", scope)
    assert exc.value.code == 1
    assert get_collections(open_chroma(tmp_path / "chroma"))[1].count() == 1


def test_empty_collection_from_older_code_is_recreated_with_the_multilingual_model(tmp_path, run_index):
    open_chroma(tmp_path / "chroma").create_collection("raw_chunks", metadata={"hnsw:space": "cosine"})
    assert run_index("--raw-only") == ["load", "raw", "keyword"]  # nothing deleted, keyword index kept
    _, raw = get_collections(open_chroma(tmp_path / "chroma"))
    assert embedding_model(raw) == MODEL_NAME


def test_model_load_failure_stops_the_run_before_indexing(tmp_path, run_index, monkeypatch):
    from src.indexer.embedding import ModelDownloadError

    def fail(self):
        raise ModelDownloadError("checksum mismatch")
    monkeypatch.setattr(E5Embedding, "_load", fail)
    with pytest.raises(SystemExit) as exc:
        run_index()
    assert exc.value.code == 1


def test_keyword_only_does_not_load_the_model(run_index):
    assert run_index("--keyword-only") == ["keyword"]


def test_compiled_only_rebuilds_the_keyword_index(run_index):
    assert run_index("--compiled-only") == ["load", "compiled", "keyword"]


def test_rebuild_removes_the_keyword_index_before_deleting_the_collections(tmp_path, run_index):
    _, raw = get_collections(open_chroma(tmp_path / "chroma"))
    raw.add(ids=["a"], documents=["fianza"], embeddings=[[0.0] * 384])
    assert run_index("--rebuild") == ["load", "clear", "compiled", "raw", "keyword"]


def test_legacy_refusal_deletes_nothing_and_keeps_the_keyword_index(tmp_path, run_index, capsys, monkeypatch):
    cleared = []
    monkeypatch.setattr(embed.keyword, "clear", lambda: cleared.append(1))
    client = open_chroma(tmp_path / "chroma")
    client.create_collection("compiled", metadata={"hnsw:space": "cosine"})  # empty, legacy
    client.create_collection("raw_chunks", metadata={"hnsw:space": "cosine"}).add(
        ids=["a"], documents=["fianza"], embeddings=[[0.0] * 384])  # filled, legacy
    with pytest.raises(SystemExit):
        run_index()
    assert not cleared
    names = {c.name for c in open_chroma(tmp_path / "chroma").list_collections()}
    assert names == {"compiled", "raw_chunks"}
    out = capsys.readouterr().out
    assert "ChromaDB default English model" in out


def test_refusal_names_another_revision_of_the_model(tmp_path, run_index, capsys):
    from src.store import EMBEDDING_CONFIG_KEY
    client = open_chroma(tmp_path / "chroma")
    get_collections(client)
    client.delete_collection("raw_chunks")
    client.create_collection("raw_chunks", embedding_function=E5Embedding(),
                             metadata={"embedding_model": MODEL_NAME, EMBEDDING_CONFIG_KEY: "abc/512"}).add(
        ids=["a"], documents=["fianza"], embeddings=[[0.0] * 384])
    with pytest.raises(SystemExit):
        run_index("--raw-only")
    assert f"{MODEL_NAME}@abc/512" in capsys.readouterr().out


def test_rebuild_keeps_the_index_when_the_model_cannot_load(tmp_path, run_index, monkeypatch):
    from src.indexer.embedding import ModelDownloadError
    _, raw = get_collections(open_chroma(tmp_path / "chroma"))
    raw.add(ids=["a"], documents=["fianza"], embeddings=[[0.0] * 384])

    def offline(self):
        raise ModelDownloadError("offline")
    monkeypatch.setattr(E5Embedding, "_load", offline)
    with pytest.raises(SystemExit):
        run_index("--rebuild")
    assert get_collections(open_chroma(tmp_path / "chroma"))[1].count() == 1


def test_model_is_loaded_and_checked_once_per_process(monkeypatch):
    from src.indexer import embedding
    loads = []
    monkeypatch.setattr(embedding, "_model", None)
    monkeypatch.setattr(embedding, "_fetch", lambda name: loads.append(name) or name)
    monkeypatch.setattr("tokenizers.Tokenizer.from_file", lambda path: type("T", (), {
        "enable_truncation": lambda self, n: None, "enable_padding": lambda self: None})())
    session = type("S", (), {"get_inputs": lambda self: []})()
    monkeypatch.setattr("onnxruntime.InferenceSession", lambda *a, **k: session)
    for _ in range(3):
        E5Embedding()._load()
    assert sorted(loads) == sorted(FILES)
