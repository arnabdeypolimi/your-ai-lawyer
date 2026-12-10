"""Project-level configuration backed by .claude/settings.json.

The output language lives under `env.OUTPUT_LANGUAGE` so it is surfaced as
an environment variable to subprocesses Claude Code spawns, and can be
read uniformly from Python, shell, or Claude prompts.
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
SETTINGS_PATH = ROOT / ".claude" / "settings.json"

SUPPORTED_LANGUAGES = {
    "en": "English",
    "es": "Spanish",
    "ca": "Catalan",
    "fr": "French",
    "it": "Italian",
    "de": "German",
    "pt": "Portuguese",
}

DEFAULT_LANGUAGE = "en"

# Who reads the answers: `lawyer` (legal register, the default) or `client` (plain language:
# what it means, what to do next, when to see a lawyer).
SUPPORTED_AUDIENCES = ("lawyer", "client")
DEFAULT_AUDIENCE = "lawyer"


def _load() -> dict:
    if SETTINGS_PATH.exists():
        return json.loads(SETTINGS_PATH.read_text())
    return {}


def _save(data: dict) -> None:
    SETTINGS_PATH.write_text(json.dumps(data, indent=2) + "\n")


def get_language() -> str:
    """Return the configured output language code.

    Precedence: process env `OUTPUT_LANGUAGE` → settings.json `env.OUTPUT_LANGUAGE` → default `en`.
    """
    env_override = os.environ.get("OUTPUT_LANGUAGE")
    if env_override:
        return env_override
    data = _load()
    return data.get("env", {}).get("OUTPUT_LANGUAGE", DEFAULT_LANGUAGE)


def language_name(code: str | None = None) -> str:
    """Human-readable name for a language code, falling back to the code itself."""
    code = code or get_language()
    return SUPPORTED_LANGUAGES.get(code, code)


def set_language(code: str) -> None:
    """Write output language to settings.json, preserving other keys."""
    data = _load()
    env = data.setdefault("env", {})
    env["OUTPUT_LANGUAGE"] = code
    _save(data)


def get_audience() -> str:
    """Return the configured audience.

    Precedence: process env `AUDIENCE` → settings.json `env.AUDIENCE` → default `lawyer`.
    An unknown value falls back to the default.
    """
    value = os.environ.get("AUDIENCE") or _load().get("env", {}).get("AUDIENCE", DEFAULT_AUDIENCE)
    value = str(value).strip().lower()
    return value if value in SUPPORTED_AUDIENCES else DEFAULT_AUDIENCE


def set_audience(value: str) -> None:
    """Write the audience to settings.json, preserving other keys."""
    value = value.strip().lower()
    if value not in SUPPORTED_AUDIENCES:
        raise ValueError(f"audience must be one of {', '.join(SUPPORTED_AUDIENCES)}")
    data = _load()
    data.setdefault("env", {})["AUDIENCE"] = value
    _save(data)


def _cli() -> None:
    if len(sys.argv) < 2:
        print(
            "usage: python -m src.config {get_language|set_language <code>|get_audience|set_audience <lawyer|client>}",
            file=sys.stderr,
        )
        sys.exit(2)

    cmd = sys.argv[1]
    if cmd == "get_language":
        print(get_language())
    elif cmd == "set_language":
        if len(sys.argv) < 3:
            print("error: set_language requires a language code", file=sys.stderr)
            sys.exit(2)
        code = sys.argv[2].strip().lower()
        set_language(code)
        print(f"output_language = {code} ({language_name(code)})")
    elif cmd == "get_audience":
        print(get_audience())
    elif cmd == "set_audience":
        if len(sys.argv) < 3:
            print("error: set_audience requires lawyer or client", file=sys.stderr)
            sys.exit(2)
        try:
            set_audience(sys.argv[2])
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            sys.exit(2)
        print(f"audience = {get_audience()}")
    else:
        print(f"unknown command: {cmd}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    _cli()
