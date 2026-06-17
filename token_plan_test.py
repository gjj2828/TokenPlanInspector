#!/usr/bin/env python3
"""
Token Plan Limit Test Tool - Test token quota limits via continuous API calls.

Usage:
    python token_plan_test.py pregen --out ./inputs --count 1000 --tokens 100000
    python token_plan_test.py run --inputs ./inputs --max 100 --model MiniMax-M2.7

Requirements:
    - Python 3.8+
    - anthropic >= 0.9.0
    - MINIMAX_AUTH_TOKEN environment variable or --auth-token parameter

Examples:
    # Generate 1000 test files
    python token_plan_test.py pregen --out ./inputs --count 1000

    # Run 100 requests
    python token_plan_test.py run --inputs ./inputs --max 100

    # With custom model
    python token_plan_test.py run --inputs ./inputs --max 50 --model MiniMax-M3
"""

import sys

# Check Python version
if sys.version_info < (3, 8):
    print("Error: Python 3.8+ required")
    sys.exit(1)

import argparse
from datetime import datetime
from typing import Optional
import os
from pathlib import Path
import time

from core import ConfigError, get_token_plan, load_config, make_client, validate_plan  # noqa: E402


class Statistics:
    """Collects and aggregates statistics during load testing."""

    def __init__(self):
        self.total_requests = 0
        self.successful_requests = 0
        self.failed_requests = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_cache_creation_tokens = 0
        self.total_cache_read_tokens = 0
        self.latencies = []
        self.error_codes = {}
        self.first_error_request_id = None
        self.first_error_details = None

    def record_success(
        self,
        input_tokens: int,
        output_tokens: int,
        cache_creation_tokens: int,
        cache_read_tokens: int,
        latency: float
    ) -> None:
        """
        Record successful request.

        Per Anthropic API spec (and MiniMax follows the same pattern):
        - input_tokens: fresh tokens only (excludes cache)
        - cache_creation_input_tokens: tokens written to cache
        - cache_read_input_tokens: tokens read from cache
        - Total input = input_tokens + cache_read_tokens (+ cache_creation_tokens)
        """
        self.total_requests += 1
        self.successful_requests += 1

        # Calculate total input: fresh + cache read
        total_input = input_tokens + cache_read_tokens

        self.total_input_tokens += total_input
        self.total_output_tokens += output_tokens
        self.total_cache_creation_tokens += cache_creation_tokens
        self.total_cache_read_tokens += cache_read_tokens
        self.latencies.append(latency)

    def record_error(self, request_id: int, status_code: int, message: str) -> None:
        self.total_requests += 1
        self.failed_requests += 1
        self.error_codes[status_code] = self.error_codes.get(status_code, 0) + 1
        if self.first_error_request_id is None:
            self.first_error_request_id = request_id
            self.first_error_details = {
                "request_id": request_id,
                "status_code": status_code,
                "message": message,
            }

    def get_success_rate(self) -> float:
        if self.total_requests == 0:
            return 0.0
        return (self.successful_requests / self.total_requests) * 100

    def get_total_tokens(self) -> int:
        return self.total_input_tokens + self.total_output_tokens

    def get_fresh_input_tokens(self) -> int:
        """Calculate fresh input tokens (input - cache_read)."""
        return self.total_input_tokens - self.total_cache_read_tokens

    def get_avg_tokens_per_request(self) -> float:
        if self.total_requests == 0:
            return 0.0
        return self.get_total_tokens() / self.total_requests

    def get_avg_latency(self) -> float:
        if not self.latencies:
            return 0.0
        return sum(self.latencies) / len(self.latencies)

    def get_median_latency(self) -> float:
        return self.get_percentile_latency(50)

    def get_percentile_latency(self, p: int) -> float:
        if not self.latencies:
            return 0.0
        sorted_lat = sorted(self.latencies)
        n = len(sorted_lat)
        if n == 1:
            return sorted_lat[0]
        rank = (p / 100) * (n - 1)
        lower = int(rank)
        fraction = rank - lower
        if lower + 1 >= n:
            return sorted_lat[-1]
        return sorted_lat[lower] + fraction * (sorted_lat[lower + 1] - sorted_lat[lower])


class Reporter:
    """Generates final summary report."""

    def __init__(self, stats: Statistics, start_time: datetime, end_time: datetime):
        self.stats = stats
        self.start_time = start_time
        self.end_time = end_time

    def generate(self) -> str:
        """Generate report text."""
        duration = self.end_time - self.start_time
        duration_str = self._format_duration(duration)

        report = []
        report.append("========== Token Plan Test Report ==========\n")

        # Execution Summary
        report.append("Execution Summary:")
        report.append(f"  Start time: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        report.append(f"  Duration: {duration_str}")
        report.append("")

        # Request Statistics
        report.append("Request Statistics:")
        report.append(f"  Total requests: {self.stats.total_requests}")
        report.append(f"  Successful: {self.stats.successful_requests}")
        report.append(f"  Failed: {self.stats.failed_requests}")
        report.append(f"  Success rate: {self.stats.get_success_rate():.1f}%")
        report.append("")

        # Token Consumption
        report.append("Token Consumption:")
        fresh_input = self.stats.get_fresh_input_tokens()
        cache_hit = self.stats.total_cache_read_tokens
        report.append(f"  Total input tokens: {self.stats.total_input_tokens:,}")
        report.append(f"    - Fresh input: {fresh_input:,}")
        report.append(f"    - Cache hit: {cache_hit:,}")
        if self.stats.total_cache_creation_tokens > 0:
            report.append(f"    - Cache creation: {self.stats.total_cache_creation_tokens:,}")
        report.append(f"  Total output tokens: {self.stats.total_output_tokens:,}")
        report.append(f"  Total tokens: {self.stats.get_total_tokens():,}")
        report.append(f"  Avg tokens/request: {self.stats.get_avg_tokens_per_request():,.0f}")
        report.append("")

        # Latency
        report.append("Latency:")
        report.append(f"  Avg: {self.stats.get_avg_latency():.2f}s")
        report.append(f"  Median: {self.stats.get_median_latency():.2f}s")
        report.append(f"  P95: {self.stats.get_percentile_latency(95):.2f}s")
        if self.stats.latencies:
            report.append(f"  Min: {min(self.stats.latencies):.2f}s")
            report.append(f"  Max: {max(self.stats.latencies):.2f}s")
        report.append("")

        # Error Distribution
        if self.stats.error_codes:
            report.append("Error Distribution:")
            for code, count in sorted(self.stats.error_codes.items()):
                report.append(f"  {code}: {count} times")
            report.append("")

        # First Error
        if self.stats.first_error_request_id:
            report.append("First Error:")
            details = self.stats.first_error_details
            report.append(f"  Request #{details['request_id']}: {details['status_code']} - {details['message']}")
            report.append("")

        report.append("========== End of Report ==========")

        return "\n".join(report)

    def print(self):
        """Print report to console."""
        print(self.generate())

    @staticmethod
    def _format_duration(td) -> str:
        """Format timedelta as readable string."""
        total_seconds = int(td.total_seconds())
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60

        if hours > 0:
            return f"{hours}h {minutes}m {seconds}s"
        elif minutes > 0:
            return f"{minutes}m {seconds}s"
        else:
            return f"{seconds}s"


class LoadTester:
    """Main load testing loop."""

    def __init__(self, api_client, stats: Statistics, cache_mode: str = "fresh", token_info: bool = False):
        self.api_client = api_client
        self.stats = stats
        self.cache_mode = cache_mode
        self.token_info = token_info

    def run(self, input_dir: str, max_requests: int):
        """Execute load test."""
        input_path = Path(input_dir)

        # List all input files
        input_files = sorted(input_path.glob("input_*.txt"))

        if not input_files:
            print(f"Error: No input files found in {input_dir}")
            return False

        print(f"Found {len(input_files)} input files")
        print(f"Starting load test with max {max_requests} requests\n")

        # Print cache mode
        if self.cache_mode == "full-hit":
            print("Cache mode: full-hit (all requests will reuse the same input)\n")
        else:
            print("Cache mode: fresh\n")

        for request_id in range(1, max_requests + 1):
            # Select file based on cache mode
            if self.cache_mode == "full-hit":
                file_index = 0  # Always use the first file
            else:
                file_index = (request_id - 1) % len(input_files)
            input_file = input_files[file_index]

            # Read content
            content = input_file.read_text(encoding='utf-8')

            # Call API
            result = self.api_client.call(content, token_info=self.token_info)

            # Record result
            if result['status_code'] == 200:
                self.stats.record_success(
                    input_tokens=result['input_tokens'],
                    output_tokens=result['output_tokens'],
                    cache_creation_tokens=result.get('cache_creation_input_tokens', 0),
                    cache_read_tokens=result.get('cache_read_input_tokens', 0),
                    latency=result['latency']
                )
                # Print request info with cache mode indicator
                file_display = input_file.name
                if self.cache_mode == "full-hit" and request_id > 1:
                    file_display = f"{input_file.name} (reusing for cache test)"
                print(f"[{request_id}/{max_requests}] {file_display}")
                print(f"  Status: 200")
                print(f"  Input tokens: {result['input_tokens']}, Output tokens: {result['output_tokens']}")
                cache_read = result.get('cache_read_input_tokens', 0)
                if cache_read > 0:
                    # Standard API behavior: input_tokens = fresh only
                    fresh = result['input_tokens']
                    total_input = fresh + cache_read
                    print(f"    (Total input: {total_input}, Fresh: {fresh}, Cache hit: {cache_read})")
                print(f"  Latency: {result['latency']:.2f}s")
                print()

                # Print cumulative statistics after each request
                self._print_cumulative_stats(request_id, max_requests)
            else:
                self.stats.record_error(
                    request_id=request_id,
                    status_code=result['status_code'],
                    message=result.get('error_message', 'Unknown error')
                )
                # Print request info with cache mode indicator
                file_display = input_file.name
                if self.cache_mode == "full-hit" and request_id > 1:
                    file_display = f"{input_file.name} (reusing for cache test)"
                print(f"[{request_id}/{max_requests}] {file_display}")
                print(f"  Status: {result['status_code']} ({result.get('error_message', 'Unknown error')})")
                print(f"  Continuing...")
                print()

                # Print cumulative statistics after each request (including errors)
                self._print_cumulative_stats(request_id, max_requests)

        print(f"[{max_requests}/{max_requests}] Complete")
        return True

    def _print_cumulative_stats(self, current_request: int, max_requests: int):
        """Print cumulative statistics after each request."""
        print("--- Cumulative Statistics ---")

        # Request Statistics
        print(f"Requests: {self.stats.successful_requests} successful, "
              f"{self.stats.failed_requests} failed, "
              f"{self.stats.total_requests} total "
              f"({self.stats.get_success_rate():.1f}% success rate)")

        # Token Consumption
        fresh_input = self.stats.get_fresh_input_tokens()
        cache_hit = self.stats.total_cache_read_tokens
        print(f"Tokens: {self.stats.get_total_tokens():,} total "
              f"(In: {self.stats.total_input_tokens:,} "
              f"[Fresh: {fresh_input:,}, Cache: {cache_hit:,}], "
              f"Out: {self.stats.total_output_tokens:,})")

        print("-----------------------------\n")


def main():
    parser = argparse.ArgumentParser(
        description="Token Plan Load Tester — run sequential API calls against MiniMax to find quota limits.",
    )
    parser.add_argument("--inputs", required=True, help="Input files directory")
    parser.add_argument("--plan", required=True, help="Token plan name from tokenplan.toml")
    parser.add_argument("--max", type=int, default=100, help="Maximum number of requests")
    parser.add_argument("--max-tokens", type=int, default=2048, help="Output token limit")
    parser.add_argument(
        "--config",
        default="tokenplan.toml",
        help="Path to tokenplan.toml (default: ./tokenplan.toml)",
    )
    parser.add_argument(
        "--cache-mode",
        choices=["fresh", "full-hit"],
        default="fresh",
        help="Cache testing mode: 'fresh' rotates through all inputs (default), "
             "'full-hit' reuses the same input for all requests"
    )
    parser.add_argument(
        "--token-info",
        action="store_true",
        help="Print raw API token info (input_tokens, output_tokens, cache tokens) for debugging"
    )

    args = parser.parse_args()

    # Load config
    try:
        config = load_config(args.config)
    except ConfigError as e:
        print(f"Error: {e}")
        sys.exit(1)

    # Look up plan
    plan = get_token_plan(config, args.plan)
    if plan is None:
        available = sorted((config.get("token_plans") or {}).keys())
        print(f"Error: token plan '{args.plan}' not found in {args.config}.")
        print(f"Available plans: {available if available else '(none)'}")
        sys.exit(1)
    try:
        validate_plan(args.plan, plan)
    except ConfigError as e:
        print(f"Error: {e}")
        sys.exit(1)

    # Build client
    api_client = make_client(plan)
    stats = Statistics()
    tester = LoadTester(api_client=api_client, stats=stats, cache_mode=args.cache_mode, token_info=args.token_info)

    start_time = datetime.now()

    try:
        ok = tester.run(input_dir=args.inputs, max_requests=args.max)
        end_time = datetime.now()

        if not ok:
            sys.exit(1)
    except KeyboardInterrupt:
        end_time = datetime.now()
        print("\n\n[Interrupted by user]")
        print("Generating report based on completed requests...\n")

    Reporter(stats=stats, start_time=start_time, end_time=end_time).print()


if __name__ == "__main__":
    main()
