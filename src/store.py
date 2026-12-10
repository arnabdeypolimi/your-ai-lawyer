"""Open the local ChromaDB store with telemetry switched off.

ChromaDB sends anonymous usage telemetry unless told not to. Every part of this project opens the
store through `open_chroma`, so nothing about the index or its use leaves the machine.
"""

from pathlib import Path

import chromadb
from chromadb.config import Settings

SETTINGS = Settings(anonymized_telemetry=False)


def open_chroma(path: Path | str) -> chromadb.ClientAPI:
    return chromadb.PersistentClient(path=str(path), settings=SETTINGS)
