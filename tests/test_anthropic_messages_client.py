"""Tests for AnthropicMessagesClient in core.py."""
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import AnthropicMessagesClient  # noqa: E402


def _make_response_mock(*, input_tokens: int = 100, output_tokens: int = 50, content_text: str = "hi"):
    """Build a mock Anthropic response with the .content/.usage shape we need."""
    content_block = MagicMock()
    content_block.text = content_text
    response = MagicMock()
    response.content = [content_block]
    response.usage.input_tokens = input_tokens
    response.usage.output_tokens = output_tokens
    return response


def test_call_success_returns_normalized_dict():
    client = AnthropicMessagesClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    with patch.object(client._client.messages, "create", return_value=_make_response_mock()):
        result = client.call("hello", max_tokens=10)
    assert result["status_code"] == 200
    assert result["content"] == "hi"
    assert result["input_tokens"] == 100
    assert result["output_tokens"] == 50
    assert isinstance(result["latency"], float)
    assert result["latency"] >= 0


def test_call_api_status_error_returns_error_dict():
    from anthropic import APIStatusError
    client = AnthropicMessagesClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    fake_response = MagicMock()
    fake_response.status_code = 429
    fake_response.headers = {}
    fake_response.request = MagicMock()
    fake_err = APIStatusError(
        message="rate limit", response=fake_response, body=None
    )
    with patch.object(client._client.messages, "create", side_effect=fake_err):
        result = client.call("hello", max_tokens=10)
    assert result["status_code"] == 429
    assert "rate limit" in result["error_message"]
    assert isinstance(result["latency"], float)


def test_call_network_error_returns_status_zero():
    client = AnthropicMessagesClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    with patch.object(client._client.messages, "create", side_effect=RuntimeError("connection reset")):
        result = client.call("hello", max_tokens=10)
    assert result["status_code"] == 0
    assert "connection reset" in result["error_message"]
    assert isinstance(result["latency"], float)


def test_call_empty_content_doesnt_crash():
    client = AnthropicMessagesClient(
        base_url="https://example.com", api_key="sk-test", model="test-model"
    )
    response = MagicMock()
    response.content = []
    response.usage.input_tokens = 0
    response.usage.output_tokens = 0
    with patch.object(client._client.messages, "create", return_value=response):
        result = client.call("hello", max_tokens=10)
    assert result["status_code"] == 200
    assert result["content"] == ""
    assert result["input_tokens"] == 0
    assert result["output_tokens"] == 0
