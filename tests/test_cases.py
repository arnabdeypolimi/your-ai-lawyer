import hashlib

import chromadb
import pytest
from chromadb.api.types import EmbeddingFunction

from src.caselaw import cases
from src.caselaw.judgment import LawResolver, parse_text
from src.contract.findings import format_citation, validate
from tests.conftest import StubIndex, make_review
from tests.test_judgment import RESOLVER, SUPREME


class WordEmbedding(EmbeddingFunction):
    """Deterministic bag-of-words vectors: enough to rank a matching ground first."""

    def __init__(self):
        pass

    def __call__(self, input):
        out = []
        for text in input:
            v = [0.0] * 64
            for word in text.lower().split():
                v[int(hashlib.md5(word.encode()).hexdigest(), 16) % 64] += 1.0
            out.append(v)
        return out

    @staticmethod
    def name():
        return "test-words"

    def get_config(self):
        return {}

    @staticmethod
    def build_from_config(config):
        return WordEmbedding()


@pytest.fixture
def col():
    client = chromadb.EphemeralClient()
    name = f"case_law_{id(client)}"
    yield client.create_collection(name, embedding_function=WordEmbedding(), metadata={"hnsw:space": "cosine"})
    client.delete_collection(name)


def test_records_split_long_grounds_and_keep_metadata():
    j = parse_text(SUPREME, RESOLVER)
    j.grounds[0].text = "palabra " * 600  # longer than one document
    records = cases.case_records(j, "data/cases/STS_1234_2025.md")
    ids = [r[0] for r in records]
    assert ids[0] == "case:STS_1234_2025:fj1" and "case:STS_1234_2025:fj1#2" in ids
    assert "case:STS_1234_2025:fallo" in ids
    assert all(len(r[1]) <= cases.MAX_DOC_CHARS for r in records)
    meta = dict(records[0][2])
    assert meta["fj"] == 1 and meta["roj"] == "STS 1234/2025" and meta["type"] == "case_law"
    assert "BOE-A-1994-26003" in meta["cited"]


def test_index_replaces_old_documents(col):
    j = parse_text(SUPREME, RESOLVER)
    n = cases.index_case(col, j, "x.md")
    assert col.count() == n
    j.grounds = j.grounds[:1]
    cases.index_case(col, j, "x.md")
    assert not col.get(ids=["case:STS_1234_2025:fj3"])["ids"]


def test_search_returns_grounds_once(col):
    cases.index_case(col, parse_text(SUPREME, RESOLVER), "x.md")
    hits = cases.search("costas Ley de Enjuiciamiento Civil", n=2, collection=col)
    assert hits[0]["roj"] == "STS 1234/2025"
    assert len({(h["roj"], h["section"]) for h in hits}) == len(hits)
    assert cases.search("x", collection=chromadb.EphemeralClient().create_collection(
        "empty_cases", embedding_function=WordEmbedding())) == []


def test_add_local_pdf_then_check_show(tmp_path, col, monkeypatch):
    monkeypatch.setattr(cases, "parse_pdf", lambda path, resolver=None: parse_text(SUPREME, RESOLVER))
    src = tmp_path / "download.pdf"
    src.write_bytes(b"%PDF-1.4 fake")
    cases_dir = tmp_path / "cases"
    j, note = cases.add(str(src), cases_dir=cases_dir, collection=col)
    assert note == cases_dir / "STS_1234_2025.md" and (cases_dir / "STS_1234_2025.pdf").exists()
    assert cases.check("STS 1234/2025", 2, cases_dir) is None
    assert "no FJ 7" in cases.check("STS 1234/2025", 7, cases_dir)
    assert "not in the case library" in cases.check("STS 9/2020", None, cases_dir)
    assert [x.roj for x in cases.list_cases(cases_dir)] == ["STS 1234/2025"]
    loaded = cases.load("STS 1234/2025", cases_dir)
    assert loaded.ground(2).title == "Recurso de casación. Planteamiento"
    assert loaded.citations[0].identifier


def test_add_by_roj_uses_client(tmp_path, col, monkeypatch):
    monkeypatch.setattr(cases, "parse_pdf", lambda path, resolver=None: parse_text(SUPREME, RESOLVER))
    cases_dir = tmp_path / "cases"
    cases_dir.mkdir()
    (cases_dir / "STS_1234_2025.json").write_text('{"url": "https://www.poderjudicial.es/x", "summary": "Resumen"}')

    class FakeClient:
        def fetch_roj(self, roj):
            pdf = cases_dir / "STS_1234_2025.pdf"
            pdf.write_bytes(b"%PDF-")
            return pdf

    _, note = cases.add("STS 1234/2025", cases_dir=cases_dir, collection=col, client=FakeClient())
    text = note.read_text()
    assert "source_url: https://www.poderjudicial.es/x" in text and "summary: Resumen" in text


def test_add_rejects_pdf_without_cendoj_header(tmp_path, col, monkeypatch):
    monkeypatch.setattr(cases, "parse_pdf", lambda path, resolver=None: parse_text("Un texto cualquiera", RESOLVER))
    src = tmp_path / "other.pdf"
    src.write_bytes(b"%PDF-")
    with pytest.raises(cases.CaseError, match="no CENDOJ header"):
        cases.add(str(src), cases_dir=tmp_path / "cases", collection=col)


def test_case_library_is_never_packed():
    """pack_index publishes CONTENTS; judgments (and their index) must stay outside every entry."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("pack_index", cases.ROOT / "scripts" / "pack_index.py")
    pack = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pack)
    for path in (cases.CASES_DIR, cases.CASE_CHROMA_DIR):
        rel = path.relative_to(cases.ROOT).as_posix()
        assert not any(rel == c or rel.startswith(c + "/") for c in pack.CONTENTS), rel


# --- judgment citations in findings.json -------------------------------------------------------

def _review_with(citation):
    review = make_review()
    review["findings"][0]["citations"].append(citation)
    return review


def test_judgment_citation_accepted_when_in_library():
    problems = validate(_review_with({"judgment": "STS 6063/2025", "fj": 3}), set(range(1, 8)), StubIndex())
    assert problems == []


@pytest.mark.parametrize("citation, message", [
    ({"judgment": "STS 6063/2025", "fj": 9}, "not in the case library"),
    ({"judgment": "STS 6063/2025"}, "fj must be"),
    ({"judgment": "STS 6063/2025", "fj": True}, "fj must be"),
    ({"judgment": "", "fj": 1}, "judgment must be a ROJ"),
    ({"judgment": "STS 6063/2025", "fj": 3, "identifier": "BOE-A-1994-26003"}, "separate citations"),
])
def test_judgment_citation_rejected(citation, message):
    problems = validate(_review_with(citation), set(range(1, 8)), StubIndex())
    assert any(message in p for p in problems), problems


def test_format_judgment_citation():
    assert format_citation({"judgment": "STS 6063/2025", "fj": 3}) == "[STS 6063/2025, FJ 3]"


def test_high_finding_still_needs_a_law_article():
    review = make_review()
    f = review["findings"][0]
    f["confidence"] = "high"
    f["citations"] = [{"judgment": "STS 6063/2025", "fj": 3}]
    assert any("needs a citation with an article" in p for p in validate(review, set(range(1, 8)), StubIndex()))


def test_resolver_is_lazy(tmp_path):
    r = LawResolver(laws_dir=tmp_path / "missing")
    assert r.resolve("Ley 1/1999") == "" and r.resolve("CC") == "BOE-A-1889-4763"


# --- review fixes (PR #31) ---

def test_check_rejects_fj_zero(tmp_path, col, monkeypatch):
    monkeypatch.setattr(cases, "parse_pdf", lambda path, resolver=None: parse_text(
        "Roj: STS 5/2026 - ECLI:ES:TS:2026:5\nFUNDAMENTOS DE DERECHO\nTexto sin fundamentos numerados.\n", RESOLVER))
    src = tmp_path / "x.pdf"
    src.write_bytes(b"%PDF-")
    cases.add(str(src), cases_dir=tmp_path / "cases", collection=col)
    assert "1 or more" in cases.check("STS 5/2026", 0, tmp_path / "cases")
    assert cases.check("sts 5/2026", None, tmp_path / "cases") is None  # ROJ case does not matter


def test_index_writes_before_deleting(col):
    j = parse_text(SUPREME, RESOLVER)
    cases.index_case(col, j, "x.md")
    before = set(col.get(where={"roj": j.roj}, include=[])["ids"])

    def failing_upsert(**kwargs):
        raise RuntimeError("embedding failed")

    real = col.upsert
    col.upsert = failing_upsert
    with pytest.raises(RuntimeError):
        cases.index_case(col, j, "x.md")
    col.upsert = real
    assert set(col.get(where={"roj": j.roj}, include=[])["ids"]) == before


def test_recreated_collection_is_rebuilt(tmp_path, monkeypatch):
    import src.store as store
    cases_dir = tmp_path / "cases"
    cases_dir.mkdir()
    (cases_dir / "STS_1234_2025.parsed.json").write_text(
        __import__("json").dumps(parse_text(SUPREME, RESOLVER).to_dict()))
    client = chromadb.EphemeralClient()
    fresh = client.create_collection(f"rebuilt_{id(tmp_path)}", embedding_function=WordEmbedding())
    monkeypatch.setattr(store, "get_case_collection", lambda c: (fresh, True))
    monkeypatch.setattr(store, "open_chroma", lambda path: client)
    col = cases.open_collection(cases_dir / "chroma")
    assert col.get(where={"roj": "STS 1234/2025"}, include=[])["ids"]


def test_first_add_reports_no_rebuild_and_indexes_once(tmp_path, monkeypatch, capsys):
    import src.store as store
    monkeypatch.setattr(cases, "parse_pdf", lambda path, resolver=None: parse_text(SUPREME, RESOLVER))
    client = chromadb.EphemeralClient()
    fresh = client.create_collection(f"first_{id(tmp_path)}", embedding_function=WordEmbedding())
    monkeypatch.setattr(store, "get_case_collection", lambda c: (fresh, True))
    monkeypatch.setattr(store, "open_chroma", lambda path: client)
    calls = []
    real = cases.reindex
    monkeypatch.setattr(cases, "reindex", lambda *a, **k: calls.append(1) or real(*a, **k))
    src = tmp_path / "download.pdf"
    src.write_bytes(b"%PDF-1.4 fake")
    cases.add(str(src), cases_dir=tmp_path / "cases")
    assert calls == [] and "rebuilding" not in capsys.readouterr().err
    assert fresh.get(where={"roj": "STS 1234/2025"}, include=[])["ids"]
