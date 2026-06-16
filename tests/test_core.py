"""Tests for core.py configuration loading."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import (  # noqa: E402
    ConfigError,
    get_token_plan,
    load_config,
    validate_plan,
)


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


def test_get_token_plan_existing():
    """get_token_plan returns the plan dict when it exists."""
    config = {
        "token_plans": {
            "alpha": {"auth_token": "x", "base_url": "y", "model": "z"},
        }
    }
    plan = get_token_plan(config, "alpha")
    assert plan == {"auth_token": "x", "base_url": "y", "model": "z"}


def test_get_token_plan_missing_returns_none():
    """get_token_plan returns None if the plan name is unknown."""
    config = {"token_plans": {"alpha": {"auth_token": "x"}}}
    assert get_token_plan(config, "beta") is None


def test_validate_plan_complete():
    """validate_plan accepts a plan with all required fields."""
    plan = {"auth_token": "x", "base_url": "y", "model": "z"}
    validate_plan("alpha", plan)  # should not raise


def test_validate_plan_missing_auth_token():
    """validate_plan raises ConfigError when auth_token is missing."""
    plan = {"base_url": "y", "model": "z"}
    with pytest.raises(ConfigError, match="auth_token"):
        validate_plan("alpha", plan)


def test_validate_plan_missing_multiple_fields():
    """validate_plan reports all missing fields."""
    plan = {}
    with pytest.raises(ConfigError, match="auth_token") as exc:
        validate_plan("alpha", plan)
    msg = str(exc.value)
    assert "base_url" in msg
    assert "model" in msg
