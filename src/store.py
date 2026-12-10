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
