import json
import sys

import pytest

from src import config


@pytest.fixture
def settings(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"env": {"OUTPUT_LANGUAGE": "es"}, "permissions": {"allow": []}}))
    monkeypatch.setattr(config, "SETTINGS_PATH", path)
    monkeypatch.delenv("YAL_AUDIENCE", raising=False)
    monkeypatch.delenv("OUTPUT_LANGUAGE", raising=False)
    return path


def test_audience_defaults_to_lawyer(settings):
    assert config.get_audience() == "lawyer"


def test_set_audience_keeps_other_settings(settings):
    config.set_audience("Client")
    data = json.loads(settings.read_text())
    assert data["env"] == {"OUTPUT_LANGUAGE": "es", "YAL_AUDIENCE": "client"}
    assert data["permissions"] == {"allow": []}
    assert config.get_audience() == "client"


def test_set_audience_rejects_unknown_value(settings):
    with pytest.raises(ValueError):
        config.set_audience("judge")


def test_settings_file_wins_over_stale_environment(settings, monkeypatch):
    monkeypatch.setenv("YAL_AUDIENCE", "lawyer")  # exported at session start, before /setup
    config.set_audience("client")
    assert config.get_audience() == "client"


def test_environment_used_when_file_has_no_value_and_bad_values_skipped(settings, monkeypatch):
    monkeypatch.setenv("YAL_AUDIENCE", "client")
    assert config.get_audience() == "client"
    monkeypatch.setenv("YAL_AUDIENCE", "https://api.example.com")
    assert config.get_audience() == "lawyer"
    monkeypatch.setenv("AUDIENCE", "client")  # an unrelated tool's variable is ignored
    assert config.get_audience() == "lawyer"


def test_cli_prints_the_value_written_even_with_stale_env(settings, monkeypatch, capsys):
    monkeypatch.setenv("YAL_AUDIENCE", "lawyer")
    monkeypatch.setattr(sys, "argv", ["config", "set_audience", "client"])
    config._cli()
    assert capsys.readouterr().out.strip() == "audience = client"


def test_cli_get_and_set_audience(settings, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["config", "set_audience", "client"])
    config._cli()
    monkeypatch.setattr(sys, "argv", ["config", "get_audience"])
    config._cli()
    assert capsys.readouterr().out.splitlines() == ["audience = client", "client"]


def test_cli_rejects_bad_audience(settings, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["config", "set_audience", "judge"])
    with pytest.raises(SystemExit):
        config._cli()
