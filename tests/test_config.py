import json
import sys

import pytest

from src import config


@pytest.fixture
def settings(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"env": {"OUTPUT_LANGUAGE": "es"}, "permissions": {"allow": []}}))
    monkeypatch.setattr(config, "SETTINGS_PATH", path)
    monkeypatch.delenv("AUDIENCE", raising=False)
    monkeypatch.delenv("OUTPUT_LANGUAGE", raising=False)
    return path


def test_audience_defaults_to_lawyer(settings):
    assert config.get_audience() == "lawyer"


def test_set_audience_keeps_other_settings(settings):
    config.set_audience("Client")
    data = json.loads(settings.read_text())
    assert data["env"] == {"OUTPUT_LANGUAGE": "es", "AUDIENCE": "client"}
    assert data["permissions"] == {"allow": []}
    assert config.get_audience() == "client"


def test_set_audience_rejects_unknown_value(settings):
    with pytest.raises(ValueError):
        config.set_audience("judge")


def test_env_overrides_file_and_bad_values_fall_back(settings, monkeypatch):
    config.set_audience("client")
    monkeypatch.setenv("AUDIENCE", "lawyer")
    assert config.get_audience() == "lawyer"
    monkeypatch.setenv("AUDIENCE", "nonsense")
    assert config.get_audience() == "lawyer"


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
