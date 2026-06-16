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


SUPPORTED_PLAN_TYPES = ("anthropic-messages", "openai-completions")
REQUIRED_PLAN_FIELDS = ("type", "api_key", "base_url", "model")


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
    """Raise ConfigError if the plan is missing any required field or has an unknown type."""
    if not isinstance(plan, dict):
        raise ConfigError(
            f"Token plan '{plan_name}' must be a TOML table, got {type(plan).__name__}"
        )
    if not plan.get("type"):
        raise ConfigError(
            f"Token plan '{plan_name}': 'type' is required and must be one of: "
            f"{', '.join(SUPPORTED_PLAN_TYPES)}"
        )
    if plan["type"] not in SUPPORTED_PLAN_TYPES:
        raise ConfigError(
            f"Token plan '{plan_name}': 'type' is required and must be one of: "
            f"{', '.join(SUPPORTED_PLAN_TYPES)}"
        )
    missing = [f for f in REQUIRED_PLAN_FIELDS if f != "type" and not plan.get(f)]
    if missing:
        raise ConfigError(
            f"Token plan '{plan_name}' missing required fields: {', '.join(missing)}"
        )


import sys


class APIClient:
    """Encapsulates MiniMax API calls via Anthropic SDK."""

    def __init__(self, base_url: str, auth_token: str, model: str):
        try:
            from anthropic import Anthropic
        except ImportError:
            print("Error: anthropic package not found. Install with: pip install anthropic")
            sys.exit(1)

        self.base_url = base_url
        self.auth_token = auth_token
        self.model = model
        self.client = Anthropic(
            api_key=auth_token,
            base_url=base_url,
        )

    def call(self, prompt: str, max_tokens: int = 2048) -> dict:
        """Call the LLM API.

        Returns a dict with keys status_code, content, input_tokens, output_tokens,
        latency on success; or status_code, error_message, latency on failure.
        """
        import time
        from anthropic import APIStatusError

        start_time = time.time()
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
            )
            latency = time.time() - start_time
            return {
                "status_code": 200,
                "content": response.content[0].text if response.content else "",
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
                "latency": latency,
            }
        except APIStatusError as e:
            latency = time.time() - start_time
            return {
                "status_code": e.status_code,
                "error_message": str(e.message) if hasattr(e, "message") else str(e),
                "latency": latency,
            }
        except Exception as e:  # network / parse / unknown
            latency = time.time() - start_time
            return {
                "status_code": 0,
                "error_message": str(e),
                "latency": latency,
            }


class AnthropicMessagesClient:
    """调用 Anthropic Messages API(Anthropic 官方 + 兼容服务)。"""

    def __init__(self, base_url: str, api_key: str, model: str):
        try:
            from anthropic import Anthropic
        except ImportError:
            print("Error: anthropic package not found. Install with: pip install anthropic")
            sys.exit(1)
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self._client = Anthropic(api_key=api_key, base_url=base_url)

    def call(self, prompt: str, max_tokens: int = 2048) -> dict:
        import time
        from anthropic import APIStatusError
        start = time.time()
        try:
            resp = self._client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
            )
            return {
                "status_code": 200,
                "content": resp.content[0].text if resp.content else "",
                "input_tokens": resp.usage.input_tokens,
                "output_tokens": resp.usage.output_tokens,
                "latency": time.time() - start,
            }
        except APIStatusError as e:
            return {
                "status_code": e.status_code,
                "error_message": str(e.message) if hasattr(e, "message") else str(e),
                "latency": time.time() - start,
            }
        except Exception as e:
            return {"status_code": 0, "error_message": str(e), "latency": time.time() - start}


class OpenAICompletionsClient:
    """调用 OpenAI Chat Completions API(OpenAI 官方 + 兼容服务)。

    注:类名沿用项目约定的 'openai-completions' 字面,
    实际调用的是 /v1/chat/completions(非 legacy /v1/completions)。
    """

    def __init__(self, base_url: str, api_key: str, model: str):
        try:
            from openai import OpenAI
        except ImportError:
            print("Error: openai package not found. Install with: pip install openai")
            sys.exit(1)
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self._client = OpenAI(api_key=api_key, base_url=base_url)

    def call(self, prompt: str, max_tokens: int = 2048) -> dict:
        import time
        from openai import APIStatusError
        start = time.time()
        try:
            resp = self._client.chat.completions.create(
                model=self.model,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
            )
            return {
                "status_code": 200,
                "content": resp.choices[0].message.content or "",
                "input_tokens": resp.usage.prompt_tokens,
                "output_tokens": resp.usage.completion_tokens,
                "latency": time.time() - start,
            }
        except APIStatusError as e:
            return {
                "status_code": e.status_code,
                "error_message": str(e.message) if hasattr(e, "message") else str(e),
                "latency": time.time() - start,
            }
        except Exception as e:
            return {"status_code": 0, "error_message": str(e), "latency": time.time() - start}


def make_client(plan: dict[str, Any]):
    """按 plan["type"] 构造对应 client 实例(鸭子类型,无共同基类)。

    Raises ConfigError if type is unknown or missing.
    """
    t = plan.get("type") if isinstance(plan, dict) else None
    if t == "anthropic-messages":
        return AnthropicMessagesClient(plan["base_url"], plan["api_key"], plan["model"])
    if t == "openai-completions":
        return OpenAICompletionsClient(plan["base_url"], plan["api_key"], plan["model"])
    raise ConfigError(
        f"Unknown token plan type: {t!r}. "
        f"Expected one of: {', '.join(SUPPORTED_PLAN_TYPES)}"
    )
