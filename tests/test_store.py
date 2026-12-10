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
