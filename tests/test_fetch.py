"""Prebuilt index: pack, then fetch from a local path; checksum and path checks."""

import importlib.util
import io
import tarfile
from pathlib import Path

import chromadb
import pytest

from src.indexer.fetch import FetchError, fetch

spec = importlib.util.spec_from_file_location("pack_index", Path(__file__).parents[1] / "scripts" / "pack_index.py")
pack_index = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack_index)


@pytest.fixture
def built(tmp_path):
    src = tmp_path / "src"
    client = chromadb.PersistentClient(path=str(src / "data" / "chroma"))
    client.get_or_create_collection("raw_chunks").add(ids=["a"], documents=["fianza"], embeddings=[[0.1, 0.2]])
    (src / "knowledge" / "laws").mkdir(parents=True)
    (src / "knowledge" / "laws" / "note.md").write_text("# Note\n")
    archive, manifest = pack_index.pack(src, tmp_path / "dist", "index-es")
    return archive, manifest


def test_pack_writes_archive_checksum_and_manifest(built):
    archive, manifest = built
    assert archive.exists()
    assert (archive.parent / "index-es.tar.gz.sha256").read_text().startswith(manifest["sha256"])
    assert manifest["collections"] == {"raw_chunks": 1}


def test_fetch_round_trip(built, tmp_path):
    archive, _ = built
    dest = tmp_path / "clone"
    dest.mkdir()
    fetch(str(archive), root=dest)
    assert (dest / "knowledge" / "laws" / "note.md").exists()
    client = chromadb.PersistentClient(path=str(dest / "data" / "chroma"))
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


def test_fetch_rejects_bad_checksum(built, tmp_path):
    archive, _ = built
    (archive.parent / (archive.name + ".sha256")).write_text("0" * 64 + "  x\n")
    with pytest.raises(FetchError, match="Checksum mismatch"):
        fetch(str(archive), root=tmp_path / "clone")


def test_fetch_rejects_paths_outside_index(tmp_path):
    archive = tmp_path / "evil.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        data = b"x"
        info = tarfile.TarInfo("src/config.py")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    import hashlib
    (tmp_path / "evil.tar.gz.sha256").write_text(hashlib.sha256(archive.read_bytes()).hexdigest() + "\n")
    with pytest.raises(FetchError, match="Unexpected path"):
        fetch(str(archive), root=tmp_path / "clone")
