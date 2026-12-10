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
            if embedding_model(col) == MODEL_NAME:
                col = client.get_collection(name, embedding_function=E5Embedding())
            out.append(col)
        except NotFoundError:
            out.append(client.create_collection(
                name, embedding_function=E5Embedding(),
                metadata={"hnsw:space": "cosine", EMBEDDING_MODEL_KEY: MODEL_NAME}))
    return tuple(out)


def embedding_model(collection) -> str:
    """The `embedding_model` a collection was created with; "" for one built with ChromaDB's default."""
    return (collection.metadata or {}).get(EMBEDDING_MODEL_KEY, "")
