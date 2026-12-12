"""Open the local ChromaDB store with telemetry switched off.

ChromaDB has an anonymous usage telemetry setting that is on by default (in 1.5.x the hook itself sends
nothing, but older and future versions may). Every part of this project opens the store through
`open_chroma`, which turns it off explicitly, so nothing about the index or its use leaves the machine.
"""

from pathlib import Path

import chromadb
from chromadb.config import Settings

SETTINGS = Settings(anonymized_telemetry=False)


def open_chroma(path: Path | str) -> chromadb.ClientAPI:
    return chromadb.PersistentClient(path=str(path), settings=SETTINGS)


COLLECTIONS = ("compiled", "raw_chunks")
EMBEDDING_MODEL_KEY = "embedding_model"
# The model's pinned revision and token limit: vectors from another revision or truncation are in a
# different space. Collections made before this key existed (the v0.5.0 index) used the current ones.
EMBEDDING_CONFIG_KEY = "embedding_config"


def _embedding_config() -> str:
    from src.indexer.embedding import MAX_TOKENS, REVISION
    return f"{REVISION}/{MAX_TOKENS}"


def get_collections(client: chromadb.ClientAPI):
    """The compiled and raw_chunks collections.

    A new collection is created with the multilingual model and records its name under
    `embedding_model`. An existing one is opened with the model its metadata names, so queries are
    embedded in the same vector space as its documents (ChromaDB 1.5 does not restore a custom
    model on its own); collections built before that key existed use ChromaDB's default English model.
    """
    from chromadb.errors import NotFoundError

    from src.indexer.embedding import MODEL_NAME, E5Embedding  # also registers the model with ChromaDB

    out = []
    for name in COLLECTIONS:
        try:
            col = client.get_collection(name)
            # Attach E5 whenever its vectors are E5, even from another revision: a query must be embedded
            # by the same model family, never by ChromaDB's English default. Whether the collection may
            # be added to or weighted is decided by embedding_model(), which marks another revision.
            if recorded_model(col) == MODEL_NAME:
                col = client.get_collection(name, embedding_function=E5Embedding())
            out.append(col)
        except NotFoundError:
            out.append(client.create_collection(
                name, embedding_function=E5Embedding(),
                metadata={"hnsw:space": "cosine", EMBEDDING_MODEL_KEY: MODEL_NAME,
                          EMBEDDING_CONFIG_KEY: _embedding_config()}))
    return tuple(out)


CASE_COLLECTION = "case_law"


def get_case_collection(client: chromadb.ClientAPI):
    """(the `case_law` collection, whether it was just created or recreated).

    It holds the legal grounds of the judgments the user looked up (local only), always embedded
    with the multilingual model. An existing collection built with another model or revision is
    deleted and recreated empty; the caller rebuilds it from the saved judgments
    (`src.caselaw.cases.open_collection` does).

    Open it on its own store, `data/cases/chroma` (src.caselaw.cases.CASE_CHROMA_DIR), never on
    `data/chroma`: that folder is what `pack_index` publishes, and judgments must not be redistributed.
    """
    from src.indexer.embedding import MODEL_NAME, E5Embedding

    meta = {"hnsw:space": "cosine", EMBEDDING_MODEL_KEY: MODEL_NAME, EMBEDDING_CONFIG_KEY: _embedding_config()}
    if CASE_COLLECTION in {c.name for c in client.list_collections()}:
        col = client.get_collection(CASE_COLLECTION)
        if embedding_model(col) == MODEL_NAME:
            return client.get_collection(CASE_COLLECTION, embedding_function=E5Embedding()), False
        client.delete_collection(CASE_COLLECTION)
    return client.create_collection(CASE_COLLECTION, embedding_function=E5Embedding(), metadata=meta), True


def recorded_model(collection) -> str:
    """The model name in the collection's metadata, ignoring revision; "" for ChromaDB's default."""
    return (collection.metadata or {}).get(EMBEDDING_MODEL_KEY, "")


def embedding_model(collection) -> str:
    """The `embedding_model` a collection was created with; "" for one built with ChromaDB's default.

    A collection built with another revision or token limit of the model gets "<model>@<config>", so
    every check against MODEL_NAME treats it like a collection from another model.
    """
    model = recorded_model(collection)
    config = (collection.metadata or {}).get(EMBEDDING_CONFIG_KEY)
    if model and config is not None and config != _embedding_config():
        return f"{model}@{config}"
    return model
