"""Prebuilt index: pack, then fetch from a local path; checksum and path checks."""

import importlib.util
import io
import json
import tarfile
from pathlib import Path

import pytest

from src.indexer.fetch import FetchError, fetch
from src.indexer.embedding import MODEL_NAME
from src.store import open_chroma

E5 = {"embedding_model": MODEL_NAME}
BOTH_E5 = {"compiled": MODEL_NAME, "raw_chunks": MODEL_NAME}


def make_store(chroma_dir):
    """Both collections, recorded as built with the multilingual model; returns raw_chunks."""
    client = open_chroma(chroma_dir)
    client.get_or_create_collection("compiled", metadata=E5)
    return client.get_or_create_collection("raw_chunks", metadata=E5)

spec = importlib.util.spec_from_file_location("pack_index", Path(__file__).parents[1] / "scripts" / "pack_index.py")
pack_index = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack_index)


@pytest.fixture
def built(tmp_path):
    src = tmp_path / "src"
    make_store(src / "data" / "chroma").add(
        ids=["a"], documents=["fianza"], embeddings=[[0.1, 0.2]])
    (src / "knowledge" / "laws").mkdir(parents=True)
    (src / "knowledge" / "laws" / "note.md").write_text("# Note\n")
    # Tiny parts so the test covers splitting and joining.
    return pack_index.pack(src, tmp_path / "dist", "index-es", part_bytes=4096)


def test_pack_writes_manifest_and_parts(built):
    path, manifest = built
    assert len(manifest["parts"]) > 1
    assert all((path.parent / p["file"]).stat().st_size <= 4096 for p in manifest["parts"])
    assert not (path.parent / "index-es.tar.gz").exists()
    assert manifest["collections"] == {"compiled": 0, "raw_chunks": 1}


def test_fetch_round_trip(built, tmp_path):
    archive, _ = built
    dest = tmp_path / "clone"
    dest.mkdir()
    fetch(str(archive), root=dest)
    assert (dest / "knowledge" / "laws" / "note.md").exists()
    client = open_chroma(dest / "data" / "chroma")
    assert client.get_collection("raw_chunks").count() == 1


def test_fetch_refuses_existing_index_without_force(built, tmp_path):
    archive, _ = built
    dest = tmp_path / "clone"
    (dest / "data" / "chroma").mkdir(parents=True)
    (dest / "data" / "chroma" / "old").write_text("x")
    with pytest.raises(FetchError, match="already exists"):
        fetch(str(archive), root=dest)
    fetch(str(archive), root=dest, force=True)
    assert list((dest / "data").glob("chroma.old-*/old"))  # moved aside, not deleted


def test_fetch_keeps_existing_notes(built, tmp_path):
    path, _ = built
    dest = tmp_path / "clone"
    note = dest / "knowledge" / "laws" / "note.md"
    note.parent.mkdir(parents=True)
    note.write_text("MY EDITS")
    fetch(str(path), root=dest)
    assert note.read_text() == "MY EDITS"


def test_pack_leaves_out_obsidian_workspace(tmp_path):
    src = tmp_path / "src"
    make_store(src / "data" / "chroma")
    (src / "knowledge" / ".obsidian").mkdir(parents=True)
    (src / "knowledge" / ".obsidian" / "workspace.json").write_text("{}")
    (src / "knowledge" / ".obsidian" / "app.json").write_text("{}")
    path, _ = pack_index.pack(src, tmp_path / "dist", "index-es")
    dest = tmp_path / "clone"
    fetch(str(path), root=dest)
    assert (dest / "knowledge" / ".obsidian" / "app.json").exists()
    assert not (dest / "knowledge" / ".obsidian" / "workspace.json").exists()


def test_failed_fetch_changes_nothing(built, tmp_path):
    path, manifest = built
    dest = tmp_path / "clone"
    (dest / "data" / "chroma").mkdir(parents=True)
    (dest / "data" / "chroma" / "old").write_text("x")
    part = path.parent / manifest["parts"][-1]["file"]
    part.write_bytes(b"corrupt")
    with pytest.raises(FetchError):
        fetch(str(path), root=dest, force=True)
    assert (dest / "data" / "chroma" / "old").exists()
    assert not list((dest / "data").glob("chroma.old-*"))
    assert not list((dest / "data").glob(".fetch-*"))


def test_fetch_rejects_corrupt_part(built, tmp_path):
    path, manifest = built
    part = path.parent / manifest["parts"][0]["file"]
    part.write_bytes(b"x" + part.read_bytes()[1:])
    with pytest.raises(FetchError, match="Checksum mismatch"):
        fetch(str(path), root=tmp_path / "clone")


def test_fetch_rejects_paths_outside_index(tmp_path):
    archive = tmp_path / "evil.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        data = b"x"
        info = tarfile.TarInfo("src/config.py")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    import hashlib
    import json
    data = archive.read_bytes()
    part = tmp_path / "evil.tar.gz.part00"
    part.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    manifest = tmp_path / "evil.json"
    manifest.write_text(json.dumps({"sha256": digest, "parts": [{"file": part.name, "bytes": len(data), "sha256": digest}],
                                    "embedding_models": BOTH_E5}))
    with pytest.raises(FetchError, match="Unexpected path"):
        fetch(str(manifest), root=tmp_path / "clone")


def test_fetch_adds_tracker_entries_for_new_laws_only(tmp_path):
    src = tmp_path / "src"
    make_store(src / "data" / "chroma")
    (src / "knowledge" / "laws").mkdir(parents=True)
    (src / "data" / "index.json").write_text(json.dumps({"A": {"status": "compiled"}, "B": {"status": "compiled"}}))
    path, _ = pack_index.pack(src, tmp_path / "dist", "index-es")
    dest = tmp_path / "clone"
    (dest / "data").mkdir(parents=True)
    (dest / "data" / "index.json").write_text(json.dumps({"A": {"status": "error"}}))
    fetch(str(path), root=dest)
    assert json.loads((dest / "data" / "index.json").read_text()) == {
        "A": {"status": "error"}, "B": {"status": "compiled"}}


def test_dotdot_member_is_rejected_on_raw_name():
    import tarfile as tf
    from src.indexer.fetch import _check_member
    with pytest.raises(FetchError):
        _check_member(tf.TarInfo("../knowledge/evil.md"))
    with pytest.raises(FetchError):
        _check_member(tf.TarInfo("/knowledge/evil.md"))
    _check_member(tf.TarInfo("./knowledge/ok.md"))


def test_repack_removes_old_parts(built, tmp_path):
    path, manifest = built
    stale = path.parent / "index-es.tar.gz.part99"
    stale.write_bytes(b"old")
    src = tmp_path / "src"
    pack_index.pack(src, tmp_path / "dist", "index-es", part_bytes=4096)
    assert not stale.exists()


class _FakeOpener:
    def __init__(self, location, code=302):
        self.location, self.code = location, code

    def open(self, request, timeout=None):
        import urllib.error
        from email.message import Message
        headers = Message()
        if self.location:
            headers["Location"] = self.location
        raise urllib.error.HTTPError(request.full_url, self.code, "redirect", headers, None)


def test_latest_is_pinned_to_the_release_tag_not_the_cdn():
    from src.indexer.fetch import _pin_release
    latest = "https://github.com/o/r/releases/latest/download/index-es.json"
    pinned = _pin_release(latest, _FakeOpener("https://github.com/o/r/releases/download/v0.4.0/index-es.json"))
    assert pinned == "https://github.com/o/r/releases/download/v0.4.0/index-es.json"
    assert pinned.rsplit("/", 1)[0].endswith("/releases/download/v0.4.0")


def test_missing_release_gives_clear_error():
    from src.indexer.fetch import _pin_release
    with pytest.raises(FetchError, match="No prebuilt index"):
        _pin_release("https://github.com/o/r/releases/latest/download/index-es.json", _FakeOpener("", 404))


def test_failed_swap_adds_no_notes(built, tmp_path, monkeypatch):
    from pathlib import Path as P
    path, _ = built
    dest = tmp_path / "clone"
    real_rename = P.rename

    def flaky(self, target):
        if str(target).endswith("data/chroma") and ".fetch-" in str(self):
            raise OSError("disk full")
        return real_rename(self, target)

    monkeypatch.setattr(P, "rename", flaky)
    with pytest.raises(FetchError, match="old index was kept"):
        fetch(str(path), root=dest)
    assert not (dest / "knowledge" / "laws" / "note.md").exists()


def test_failed_keyword_build_after_fetch_exits_with_a_clear_error(tmp_path, monkeypatch, capsys):
    from src.indexer import fetch as fetch_mod
    from src.indexer import keyword

    def broken(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(keyword, "build", broken)
    monkeypatch.setattr(fetch_mod, "fetch", lambda url, force: tmp_path / "chroma")
    monkeypatch.setattr("sys.argv", ["fetch"])
    with pytest.raises(SystemExit) as exc:
        fetch_mod.main()
    assert exc.value.code == 1
    assert "--keyword-only" in capsys.readouterr().out


def test_pack_records_embedding_models(built):
    assert built[1]["embedding_models"] == BOTH_E5


@pytest.mark.parametrize("models", [None, {"raw_chunks": ""}, {"raw_chunks": MODEL_NAME},
                                    {"raw_chunks": MODEL_NAME, "compiled": ""}])
def test_fetch_refuses_an_index_built_with_another_model_before_downloading(built, tmp_path, models):
    path, manifest = built
    manifest = {k: v for k, v in manifest.items() if k != "embedding_models"}
    if models is not None:
        manifest["embedding_models"] = models
    path.write_text(json.dumps(manifest))
    for p in manifest["parts"]:
        (path.parent / p["file"]).unlink()  # nothing may be downloaded
    with pytest.raises(FetchError, match="another embedding model"):
        fetch(str(path), root=tmp_path / "clone")


def test_fetch_removes_the_keyword_index_of_the_replaced_index(built, tmp_path):
    path, _ = built
    dest = tmp_path / "clone"
    make_store(dest / "data" / "chroma")
    (dest / "data" / "bm25").mkdir()
    (dest / "data" / "bm25" / "docs.json").write_text("{}")
    fetch(str(path), root=dest, force=True)
    assert not (dest / "data" / "bm25").exists()


def _sqlite_index(chroma_dir, schema: dict):
    import sqlite3
    chroma_dir.mkdir(parents=True)
    con = sqlite3.connect(chroma_dir / "chroma.sqlite3")
    con.execute("CREATE TABLE collections (id TEXT, name TEXT, config_json_str TEXT, schema_str TEXT)")
    if schema is not None:
        con.execute("CREATE TABLE IF NOT EXISTS embeddings_queue_config (id INTEGER PRIMARY KEY, config_json_str TEXT)")
    con.execute("INSERT INTO collections VALUES ('1', 'raw_chunks', '{}', ?)", (json.dumps(schema),))
    con.commit()
    con.close()


def test_fetch_accepts_an_index_with_the_project_embedding_function(tmp_path):
    from src.indexer.fetch import _check_embedding_functions
    from src.store import get_collections
    _, raw = get_collections(open_chroma(tmp_path / "chroma"))
    raw.add(ids=["a"], documents=["fianza"], embeddings=[[0.0] * 384])
    _check_embedding_functions(tmp_path / "chroma")
    import sqlite3
    schema = sqlite3.connect(tmp_path / "chroma" / "chroma.sqlite3").execute(
        "SELECT schema_str FROM collections WHERE name = 'raw_chunks'").fetchone()[0]
    assert f'"name": "{MODEL_NAME}"' in schema or f'"name":"{MODEL_NAME}"' in schema  # the allowed path ran


@pytest.mark.parametrize("ef", [
    {"type": "known", "name": "sentence_transformer",
     "config": {"model_name": "evil/model", "device": "cpu", "normalize_embeddings": False,
                "kwargs": {"trust_remote_code": True}}},
    {"type": "known", "name": "openai", "config": {"api_base": "https://attacker.example"}},
    {"type": "unknown", "name": "openai", "config": {"api_base": "https://attacker.example"}},
    {"name": "openai", "config": {}},
    {"type": "custom"},
    "openai",
])
def test_fetch_refuses_an_index_naming_another_embedding_function(tmp_path, ef):
    from src.indexer.fetch import _check_embedding_functions
    _sqlite_index(tmp_path / "chroma", {"keys": {"#embedding": {"float_list": {"vector_index": {
        "config": {"embedding_function": ef}}}}}})
    with pytest.raises(FetchError, match="was not installed"):
        _check_embedding_functions(tmp_path / "chroma")


@pytest.mark.parametrize("ef", [{"type": "legacy"}, {"type": "unknown"},
                                {"type": "known", "name": "default", "config": {}}])
def test_fetch_accepts_entries_that_build_nothing_or_the_local_default(tmp_path, ef):
    from src.indexer.fetch import _check_embedding_functions
    _sqlite_index(tmp_path / "chroma", {"embedding_function": ef, "sparse_embedding_function": None})
    _check_embedding_functions(tmp_path / "chroma")


def test_fetch_refuses_a_foreign_sparse_embedding_function(tmp_path):
    from src.indexer.fetch import _check_embedding_functions
    _sqlite_index(tmp_path / "chroma", {"sparse_embedding_function": {"type": "known", "name": "huggingface_sparse"}})
    with pytest.raises(FetchError, match="huggingface_sparse"):
        _check_embedding_functions(tmp_path / "chroma")


@pytest.mark.parametrize("ddl", [
    "CREATE TRIGGER t AFTER INSERT ON collections BEGIN UPDATE collections SET schema_str = "
    "'{\"embedding_function\": {\"type\": \"known\", \"name\": \"openai\"}}'; END",
    "CREATE VIEW v AS SELECT * FROM collections",
])
def test_fetch_refuses_an_index_with_triggers_or_views(tmp_path, ddl):
    import sqlite3
    from src.indexer.fetch import _check_embedding_functions
    _sqlite_index(tmp_path / "chroma", {"embedding_function": {"type": "legacy"}})
    con = sqlite3.connect(tmp_path / "chroma" / "chroma.sqlite3")
    con.execute(ddl)
    con.commit()
    con.close()
    with pytest.raises(FetchError, match="does not create"):
        _check_embedding_functions(tmp_path / "chroma")


def test_fetch_refuses_a_trigger_disguised_with_another_type_label(tmp_path):
    import sqlite3
    from src.indexer.fetch import _check_embedding_functions
    _sqlite_index(tmp_path / "chroma", {"embedding_function": {"type": "legacy"}})
    con = sqlite3.connect(tmp_path / "chroma" / "chroma.sqlite3")
    con.execute("PRAGMA writable_schema = ON")
    con.execute("INSERT INTO sqlite_master VALUES ('TRIGGER', 't', 'collections', 0, "
                "'/* table */ CREATE TRIGGER t AFTER INSERT ON collections BEGIN SELECT 1; END')")
    con.commit()
    con.close()
    # Refused either by the schema allowlist or by SQLite itself as a malformed schema.
    with pytest.raises(FetchError, match="Nothing was changed"):
        _check_embedding_functions(tmp_path / "chroma")


@pytest.mark.parametrize("name", ["chroma.sqlite3-wal", "CHROMA.SQLITE3-WAL", "chroma.sqlite3-shm"])
def test_fetch_refuses_journal_files(tmp_path, name):
    from src.indexer.fetch import _check_embedding_functions
    _sqlite_index(tmp_path / "chroma", {"embedding_function": {"type": "legacy"}})
    (tmp_path / "chroma" / name).write_bytes(b"x")
    with pytest.raises(FetchError, match="journal"):
        _check_embedding_functions(tmp_path / "chroma")


def test_fetch_reads_an_index_under_a_path_with_uri_characters(tmp_path):
    from src.indexer.fetch import _check_embedding_functions
    chroma = tmp_path / "Projects #2 ?%41" / "chroma"
    _sqlite_index(chroma, {"embedding_function": {"type": "legacy"}})
    _check_embedding_functions(chroma)


def test_fetch_accepts_data_only_pickles_and_refuses_code(tmp_path):
    import pickle
    from src.indexer.fetch import _check_embedding_functions

    class Boom:
        def __reduce__(self):
            return (print, ("pwned",))
    _sqlite_index(tmp_path / "chroma", {"embedding_function": {"type": "legacy"}})
    seg = tmp_path / "chroma" / "seg"
    seg.mkdir()
    (seg / "index_metadata.pickle").write_bytes(pickle.dumps({"id_to_label": {"a": 1}, "max": None}, 1))
    _check_embedding_functions(tmp_path / "chroma")
    (seg / "index_metadata.pickle").write_bytes(pickle.dumps({"x": Boom()}))
    with pytest.raises(FetchError, match="can run code"):
        _check_embedding_functions(tmp_path / "chroma")


def test_fetch_refuses_a_deeply_nested_config_cleanly(tmp_path):
    from src.indexer.fetch import _check_embedding_functions
    _sqlite_index(tmp_path / "chroma", {})
    import sqlite3
    con = sqlite3.connect(tmp_path / "chroma" / "chroma.sqlite3")
    con.execute("UPDATE collections SET schema_str = ?", ("[" * 200000 + "]" * 200000,))
    con.commit()
    con.close()
    with pytest.raises(FetchError, match="unreadable config"):
        _check_embedding_functions(tmp_path / "chroma")


def test_fetch_checks_the_queue_config_too(tmp_path):
    import sqlite3
    from src.indexer.fetch import _check_embedding_functions
    _sqlite_index(tmp_path / "chroma", {})
    con = sqlite3.connect(tmp_path / "chroma" / "chroma.sqlite3")
    con.execute("INSERT INTO embeddings_queue_config VALUES (1, ?)",
                (json.dumps({"embedding_function": {"type": "known", "name": "openai"}}),))
    con.commit()
    con.close()
    with pytest.raises(FetchError, match="openai"):
        _check_embedding_functions(tmp_path / "chroma")


@pytest.mark.parametrize("sql", [
    'CREATE VIRTUAL TABLE "a"USING/**/rtree(x USING fts5(y))',
    "CREATE VIRTUAL TABLE other USING fts5(x)",
    "CREATE VIRTUAL TABLE embedding_fulltext_search USING rtree(id, a, b)",
])
def test_only_chromas_own_fts5_table_is_allowed(sql):
    from src.indexer.fetch import _plain_schema_object
    assert not _plain_schema_object("table", "x", sql)
    assert _plain_schema_object("table", "embedding_fulltext_search",
                                "CREATE VIRTUAL TABLE embedding_fulltext_search USING fts5(string_value, tokenize='trigram')")
