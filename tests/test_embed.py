from pathlib import Path

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

from src.compiler.parser import parse_law
from src.indexer.embed import MAX_DOC_CHARS, _chunk_text, _replace_law_docs, law_records

FIXTURES = Path(__file__).parent / "fixtures" / "laws"


class FakeEmbedding(EmbeddingFunction):
    """Fixed-size vectors so tests never download the ONNX model."""

    def __init__(self) -> None:
        pass

    def __call__(self, input: Documents) -> Embeddings:
        return [[float(len(text) % 7), 1.0, 0.5] for text in input]

    @staticmethod
    def name() -> str:
        return "fake"

    def get_config(self) -> dict:
        return {}

    @staticmethod
    def build_from_config(config: dict) -> "FakeEmbedding":
        return FakeEmbedding()


def write_law(tmp_path: Path, body: str, identifier: str = "BOE-A-TEST-1") -> Path:
    path = tmp_path / "es" / f"{identifier}.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text(f"---\nidentifier: {identifier}\ntitle: Test\ncountry: es\nrank: ley\n---\n{body}")
    return path


def test_records_have_article_ids_labels_and_preamble_chunks():
    records = law_records(parse_law(FIXTURES / "art_abbrev_full.md"), "legalize-es/es/x.md")
    ids = [r[0] for r in records]
    assert ids[:6] == [
        "raw:BOE-A-1990-3018:art1", "raw:BOE-A-1990-3018:art2", "raw:BOE-A-1990-3018:art3",
        "raw:BOE-A-1990-3018:artda1", "raw:BOE-A-1990-3018:artda2", "raw:BOE-A-1990-3018:artdf1",
    ]
    assert all(i.startswith("raw:BOE-A-1990-3018:chunk") for i in ids[6:]) and ids[6:]
    da2 = dict((r[0], r) for r in records)["raw:BOE-A-1990-3018:artda2"]
    assert da2[1].startswith("Disposición adicional segunda\nEl Ministro")
    assert da2[2]["article_num"] == "da2"
    assert da2[2]["article_label"] == "Disposición adicional segunda"
    assert da2[2]["source_path"] == "legalize-es/es/x.md"


def test_titles_are_in_the_document_text():
    records = law_records(parse_law(FIXTURES / "lau_excerpt.md"), "x")
    fianza = next(r for r in records if r[0].endswith(":art36"))
    assert fianza[1].startswith("Artículo 36. Fianza\n1. A la celebración")
    assert fianza[2]["article_title"] == "Fianza"


def test_repeated_numbers_get_occurrence_suffixes(tmp_path):
    law = write_law(tmp_path, "Artículo 1.\n\nDecreto.\n\nANEXO\n\nArtículo 1.\n\nCódigo.\n\nArtículo 2.\n\nDos.\n")
    records = law_records(parse_law(law), "x")
    ids = [r[0] for r in records if ":art" in r[0]]
    assert ids == ["raw:BOE-A-TEST-1:art1", "raw:BOE-A-TEST-1:art1@2", "raw:BOE-A-TEST-1:art2"]


def test_long_articles_are_split_not_truncated(tmp_path):
    paragraphs = "\n\n".join(f"{i}. " + "palabra " * 120 for i in range(1, 9))
    law = write_law(tmp_path, f"Artículo 7 bis. Largo.\n\n{paragraphs}\n")
    records = law_records(parse_law(law), "x")
    ids = [r[0] for r in records]
    assert ids[0] == "raw:BOE-A-TEST-1:art7bis"
    assert ids[1] == "raw:BOE-A-TEST-1:art7bis#2"
    assert all(len(r[1]) <= MAX_DOC_CHARS for r in records)
    assert all(r[1].startswith("Artículo 7 bis. Largo\n") for r in records)
    assert all(r[2]["article_num"] == "7 bis" for r in records)
    joined = " ".join(r[1] for r in records)
    assert joined.count("palabra") == 8 * 120


def test_chunk_text_splits_a_single_huge_paragraph():
    chunks = _chunk_text("a " * 3000, max_chars=500)
    assert all(len(c) <= 500 for c in chunks)
    assert sum(c.count("a") for c in chunks) == 3000


def test_replace_law_docs_drops_stale_docs_of_that_law_only(tmp_path):
    client = chromadb.PersistentClient(path=str(tmp_path / "chroma"))
    col = client.get_or_create_collection("raw_chunks", embedding_function=FakeEmbedding())
    col.add(ids=["raw:L1:chunk0", "raw:L2:chunk0"], documents=["old", "other"],
            metadatas=[{"identifier": "L1"}, {"identifier": "L2"}])
    _replace_law_docs(col, "L1", [("raw:L1:art1", "new", {"identifier": "L1", "article_num": "1"})])
    assert sorted(col.get()["ids"]) == ["raw:L1:art1", "raw:L2:chunk0"]


def test_replace_law_docs_keeps_the_old_docs_when_the_write_fails(tmp_path):
    client = chromadb.PersistentClient(path=str(tmp_path / "chroma"))
    col = client.get_or_create_collection("raw_chunks", embedding_function=FakeEmbedding())
    col.add(ids=["raw:L1:chunk0"], documents=["old"], metadatas=[{"identifier": "L1"}])

    class Failing:
        def upsert(self, **kwargs):
            raise RuntimeError("disk full")

        def __getattr__(self, name):
            return getattr(col, name)

    import pytest
    with pytest.raises(RuntimeError):
        _replace_law_docs(Failing(), "L1", [("raw:L1:art1", "new", {"identifier": "L1"})])
    assert col.get()["ids"] == ["raw:L1:chunk0"]


def test_records_carry_status_date_and_official_link():
    meta = law_records(parse_law(FIXTURES / "lau_excerpt.md"), "x")[0][2]
    assert meta["status"] == "in_force"
    assert meta["last_updated"] == "2023-05-25"
    assert meta["source_url"] == "https://www.boe.es/eli/es/l/1994/11/24/29"
