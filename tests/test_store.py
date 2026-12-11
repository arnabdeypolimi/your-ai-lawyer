from src.store import open_chroma


def test_store_opens_with_telemetry_off(tmp_path):
    client = open_chroma(tmp_path / "chroma")
    assert client.get_settings().anonymized_telemetry is False


def test_no_module_opens_chroma_directly():
    """Every PersistentClient goes through open_chroma, so telemetry stays off everywhere."""
    from pathlib import Path
    root = Path(__file__).parents[1]
    allowed = root / "src" / "store.py"
    offenders = [str(p) for d in ("src", "scripts", "eval") for p in (root / d).rglob("*.py")
                 if "PersistentClient" in p.read_text() and p != allowed]
    assert offenders == []


def test_collections_record_the_model_revision_and_reject_another(tmp_path):
    from src.indexer.embedding import MODEL_NAME
    from src.store import EMBEDDING_CONFIG_KEY, embedding_model, get_collections
    client = open_chroma(tmp_path / "chroma")
    compiled, _ = get_collections(client)
    assert embedding_model(compiled) == MODEL_NAME
    # A collection from before the key existed (v0.5.0) counts as the current revision.
    v050 = client.create_collection("v050", metadata={"embedding_model": MODEL_NAME})
    assert embedding_model(v050) == MODEL_NAME
    other = client.create_collection("other", metadata={"embedding_model": MODEL_NAME,
                                                        EMBEDDING_CONFIG_KEY: "abc123/512"})
    assert embedding_model(other) == f"{MODEL_NAME}@abc123/512"


def test_another_revision_is_still_opened_with_the_multilingual_model(tmp_path):
    from src.indexer.embedding import MODEL_NAME, E5Embedding
    from src.store import EMBEDDING_CONFIG_KEY, get_collections
    client = open_chroma(tmp_path / "chroma")
    client.create_collection("raw_chunks", embedding_function=E5Embedding(),
                             metadata={"embedding_model": MODEL_NAME, EMBEDDING_CONFIG_KEY: "abc/512"})
    _, raw = get_collections(client)
    assert isinstance(raw._embedding_function, E5Embedding)
