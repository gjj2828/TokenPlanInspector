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

from core import APIClient, ConfigError, get_token_plan, load_config, validate_plan  # noqa: E402  (used in LoadTester type hints)


class Statistics:
    """Collects and aggregates statistics during load testing."""

    def __init__(self):
        self.total_requests = 0
        self.successful_requests = 0
        self.failed_requests = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.latencies = []
        self.error_codes = {}
        self.first_error_request_id = None
        self.first_error_details = None

    def record_success(self, input_tokens: int, output_tokens: int, latency: float) -> None:
        self.total_requests += 1
        self.successful_requests += 1
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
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
        report.append(f"  Total input tokens: {self.stats.total_input_tokens:,}")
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

    def __init__(self, api_client: APIClient, stats: Statistics):
        self.api_client = api_client
        self.stats = stats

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

        for request_id in range(1, max_requests + 1):
            # Rotate through input files
            file_index = (request_id - 1) % len(input_files)
            input_file = input_files[file_index]

            # Read content
            content = input_file.read_text(encoding='utf-8')

            # Call API
            result = self.api_client.call(content)

            # Record result
            if result['status_code'] == 200:
                self.stats.record_success(
                    input_tokens=result['input_tokens'],
                    output_tokens=result['output_tokens'],
                    latency=result['latency']
                )
                print(f"[{request_id}/{max_requests}] {input_file.name}")
                print(f"  Status: 200")
                print(f"  Input tokens: {result['input_tokens']}, Output tokens: {result['output_tokens']}")
                print(f"  Latency: {result['latency']:.2f}s")
            else:
                self.stats.record_error(
                    request_id=request_id,
                    status_code=result['status_code'],
                    message=result.get('error_message', 'Unknown error')
                )
                print(f"[{request_id}/{max_requests}] {input_file.name}")
                print(f"  Status: {result['status_code']} ({result.get('error_message', 'Unknown error')})")
                print(f"  Continuing...")

            print()

        print(f"[{max_requests}/{max_requests}] Complete")
        return True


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

    # Build clients
    api_client = APIClient(
        base_url=plan["base_url"],
        auth_token=plan["auth_token"],
        model=plan["model"],
    )
    stats = Statistics()
    tester = LoadTester(api_client=api_client, stats=stats)

    start_time = datetime.now()
    ok = tester.run(input_dir=args.inputs, max_requests=args.max)
    end_time = datetime.now()

    if not ok:
        sys.exit(1)

    Reporter(stats=stats, start_time=start_time, end_time=end_time).print()


if __name__ == "__main__":
    main()
