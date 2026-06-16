"""Tests for OpenAICompletionsClient in core.py."""
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import OpenAICompletionsClient  # noqa: E402


def _make_response_mock(*, prompt_tokens: int = 100, completion_tokens: int = 50, content: str = "hi"):
    """Build a mock OpenAI chat completion response with the .choices/.usage shape we need."""
    message = MagicMock()
    message.content = content
    choice = MagicMock()
    choice.message = message
    response = MagicMock()
    response.choices = [choice]
    response.usage.prompt_tokens = prompt_tokens
    response.usage.completion_tokens = completion_tokens
    return response


def test_call_success_translates_token_field_names():
    """OpenAI uses prompt_tokens/completion_tokens; we normalize to input_tokens/output_tokens."""
    client = OpenAICompletionsClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    with patch.object(client._client.chat.completions, "create", return_value=_make_response_mock()):
        result = client.call("hello", max_tokens=10)
    assert result["status_code"] == 200
    assert result["input_tokens"] == 100
    assert result["output_tokens"] == 50
    assert isinstance(result["latency"], float)
    assert result["latency"] >= 0


def test_call_success_extracts_message_content():
    client = OpenAICompletionsClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    with patch.object(
        client._client.chat.completions, "create",
        return_value=_make_response_mock(content="pong"),
    ):
        result = client.call("ping", max_tokens=10)
    assert result["content"] == "pong"


def test_call_api_status_error_returns_error_dict():
    from openai import APIStatusError
    client = OpenAICompletionsClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    fake_response = MagicMock()
    fake_response.status_code = 429
    fake_err = APIStatusError(
        message="rate limit", response=fake_response, body=None
    )
    with patch.object(client._client.chat.completions, "create", side_effect=fake_err):
        result = client.call("hello", max_tokens=10)
    assert result["status_code"] == 429
    assert "rate limit" in result["error_message"]
    assert isinstance(result["latency"], float)


def test_call_network_error_returns_status_zero():
    client = OpenAICompletionsClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    with patch.object(
        client._client.chat.completions, "create",
        side_effect=RuntimeError("dns failed"),
    ):
        result = client.call("hello", max_tokens=10)
    assert result["status_code"] == 0
    assert "dns failed" in result["error_message"]
    assert isinstance(result["latency"], float)
