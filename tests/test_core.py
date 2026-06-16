"""Tests for core.py configuration loading."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import ConfigError, load_config  # noqa: E402


def test_load_config_valid(tmp_path: Path):
    """load_config parses a valid TOML file."""
    cfg_file = tmp_path / "tokenplan.toml"
    cfg_file.write_text(
        '[token_plans.example]\n'
        'auth_token = "sk-xxx"\n'
        'base_url = "https://example.com"\n'
        'model = "MiniMax-M2.7"\n'
        '\n[pregen]\n'
        'plan = "example"\n',
        encoding="utf-8",
    )
    config = load_config(str(cfg_file))
    assert config["token_plans"]["example"]["auth_token"] == "sk-xxx"
    assert config["pregen"]["plan"] == "example"


def test_load_config_missing_file(tmp_path: Path):
    """load_config raises ConfigError if file does not exist."""
    missing = tmp_path / "nope.toml"
    with pytest.raises(ConfigError, match="not found"):
        load_config(str(missing))


def test_load_config_invalid_toml(tmp_path: Path):
    """load_config raises ConfigError if TOML syntax is invalid."""
    bad = tmp_path / "bad.toml"
    bad.write_text("this is = not valid toml [[[", encoding="utf-8")
    with pytest.raises(ConfigError, match="Invalid TOML"):
        load_config(str(bad))
