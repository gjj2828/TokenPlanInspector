"""Tests for core.py configuration loading."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import (  # noqa: E402
    AnthropicMessagesClient,
    ConfigError,
    OpenAICompletionsClient,
    get_token_plan,
    load_config,
    make_client,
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
    plan = {"type": "anthropic-messages", "api_key": "x", "base_url": "y", "model": "z"}
    validate_plan("alpha", plan)  # should not raise


def test_validate_plan_missing_api_key():
    """validate_plan raises ConfigError when api_key is missing."""
    plan = {"type": "anthropic-messages", "base_url": "y", "model": "z"}
    with pytest.raises(ConfigError, match="api_key"):
        validate_plan("alpha", plan)


def test_validate_plan_missing_multiple_fields():
    """validate_plan reports all missing fields (excluding type which is checked separately)."""
    plan = {"type": "anthropic-messages"}
    with pytest.raises(ConfigError, match="api_key") as exc:
        validate_plan("alpha", plan)
    msg = str(exc.value)
    assert "base_url" in msg
    assert "model" in msg


def test_validate_plan_missing_type():
    """validate_plan raises ConfigError when 'type' is missing."""
    plan = {"api_key": "x", "base_url": "y", "model": "z"}
    with pytest.raises(ConfigError, match="type"):
        validate_plan("alpha", plan)


def test_validate_plan_invalid_type():
    """validate_plan raises ConfigError when 'type' has an unknown value."""
    plan = {"type": "bogus-endpoint", "api_key": "x", "base_url": "y", "model": "z"}
    with pytest.raises(ConfigError, match="type"):
        validate_plan("alpha", plan)


def test_validate_plan_no_token_plans_section():
    """validate_plan raises ConfigError when given an empty plan dict (no fields at all)."""
    with pytest.raises(ConfigError, match="type"):
        validate_plan("alpha", {})


def test_make_client_anthropic_messages():
    """make_client returns AnthropicMessagesClient for type=anthropic-messages."""
    plan = {
        "type": "anthropic-messages",
        "api_key": "x",
        "base_url": "https://example.com",
        "model": "m",
    }
    from core import make_client
    client = make_client(plan)
    assert isinstance(client, AnthropicMessagesClient)


def test_make_client_openai_completions():
    """make_client returns OpenAICompletionsClient for type=openai-completions."""
    plan = {
        "type": "openai-completions",
        "api_key": "x",
        "base_url": "https://example.com",
        "model": "m",
    }
    from core import make_client
    client = make_client(plan)
    assert isinstance(client, OpenAICompletionsClient)


def test_make_client_unknown_type_raises_config_error():
    """make_client raises ConfigError for unknown type values."""
    from core import make_client
    plan = {
        "type": "bogus",
        "api_key": "x",
        "base_url": "https://example.com",
        "model": "m",
    }
    with pytest.raises(ConfigError, match="Unknown token plan type"):
        make_client(plan)


def test_make_client_missing_type_raises_config_error():
    """make_client raises ConfigError when type is missing (defensive — validate_plan should catch first)."""
    from core import make_client
    plan = {"api_key": "x", "base_url": "https://example.com", "model": "m"}
    with pytest.raises(ConfigError, match="Unknown token plan type"):
        make_client(plan)
