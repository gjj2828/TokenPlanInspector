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
