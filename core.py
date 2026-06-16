"""Shared utilities: APIClient + token plan configuration loading."""
from __future__ import annotations

try:
    import tomllib
    _TOMLDecodeError = tomllib.TOMLDecodeError
except ImportError:  # Python < 3.11
    import tomli as tomllib
    _TOMLDecodeError = tomllib.TOMLDecodeError

from pathlib import Path
from typing import Any


class ConfigError(Exception):
    """Raised when token plan configuration cannot be loaded or is invalid."""


def load_config(path: str = "tokenplan.toml") -> dict[str, Any]:
    """Load and parse a TOML configuration file.

    Raises ConfigError if the file is missing or contains invalid TOML.
    """
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"Config file not found: {path}")
    try:
        with p.open("rb") as f:
            return tomllib.load(f)
    except _TOMLDecodeError as e:
        raise ConfigError(f"Invalid TOML in {path}: {e}") from e


REQUIRED_PLAN_FIELDS = ("auth_token", "base_url", "model")


def get_token_plan(config: dict[str, Any], name: str) -> dict[str, Any] | None:
    """Look up a token plan by name. Returns None if not found."""
    plans = config.get("token_plans", {})
    if not isinstance(plans, dict):
        return None
    plan = plans.get(name)
    if isinstance(plan, dict):
        return plan
    return None


def validate_plan(plan_name: str, plan: dict[str, Any]) -> None:
    """Raise ConfigError if the plan is missing any required field."""
    missing = [f for f in REQUIRED_PLAN_FIELDS if not plan.get(f)]
    if missing:
        raise ConfigError(
            f"Token plan '{plan_name}' missing required fields: {', '.join(missing)}"
        )
