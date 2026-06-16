"""Tests for Statistics class in token_plan_test.py."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from token_plan_test import Statistics  # noqa: E402


def test_initial_state():
    s = Statistics()
    assert s.total_requests == 0
    assert s.successful_requests == 0
    assert s.failed_requests == 0
    assert s.total_input_tokens == 0
    assert s.total_output_tokens == 0
    assert s.latencies == []
    assert s.error_codes == {}
    assert s.first_error_request_id is None
    assert s.first_error_details is None


def test_record_success_updates_counters():
    s = Statistics()
    s.record_success(input_tokens=100, output_tokens=50, cache_creation_tokens=0, cache_read_tokens=0, latency=1.5)
    assert s.total_requests == 1
    assert s.successful_requests == 1
    assert s.failed_requests == 0
    assert s.total_input_tokens == 100
    assert s.total_output_tokens == 50
    assert s.latencies == [1.5]


def test_record_error_sets_first_error_only_once():
    s = Statistics()
    s.record_error(request_id=3, status_code=429, message="rate limit")
    assert s.failed_requests == 1
    assert s.error_codes == {429: 1}
    assert s.first_error_request_id == 3
    assert s.first_error_details == {
        "request_id": 3,
        "status_code": 429,
        "message": "rate limit",
    }
    s.record_error(request_id=7, status_code=500, message="oops")
    assert s.failed_requests == 2
    assert s.error_codes == {429: 1, 500: 1}
    assert s.first_error_request_id == 3


def test_get_success_rate_zero_requests():
    assert Statistics().get_success_rate() == 0.0


def test_get_success_rate_normal():
    s = Statistics()
    for _ in range(7):
        s.record_success(10, 5, 0, 0, 0.1)
    for _ in range(3):
        s.record_error(99, 429, "x")
    assert s.get_success_rate() == 70.0


def test_get_total_tokens_and_avg():
    s = Statistics()
    s.record_success(100, 50, 0, 0, 1.0)
    s.record_success(200, 100, 0, 0, 1.0)
    assert s.get_total_tokens() == 450
    assert s.get_avg_tokens_per_request() == 225.0


def test_get_avg_latency_zero():
    assert Statistics().get_avg_latency() == 0.0


def test_percentile_latency_empty():
    assert Statistics().get_percentile_latency(95) == 0.0


def test_percentile_latency_single():
    s = Statistics()
    s.record_success(0, 0, 0, 0, latency=2.5)
    assert s.get_percentile_latency(95) == 2.5


def test_median_latency_even():
    s = Statistics()
    for v in [1.0, 2.0, 3.0, 4.0]:
        s.record_success(0, 0, 0, 0, latency=v)
    assert s.get_median_latency() == 2.5


def test_percentile_p95_linear_interp():
    s = Statistics()
    for v in range(1, 101):
        s.record_success(0, 0, 0, 0, latency=float(v))
    assert s.get_percentile_latency(95) == pytest.approx(95.05)
