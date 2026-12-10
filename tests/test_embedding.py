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
    embed._replace_law_docs(raw, "L", [("raw:L:art36", "Artículo 36. Fianza", meta)], embed._vectors(raw))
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
