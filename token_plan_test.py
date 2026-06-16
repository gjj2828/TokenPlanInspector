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

from core import APIClient  # noqa: E402  (used in InputPregen/LoadTester type hints)


class PromptGenerator:
    """Manages prompt templates and rotation for cache avoidance."""

    PROMPTS = [
        "Write a comprehensive technical article about machine learning algorithms.",
        "Create a detailed tutorial for building a REST API with Python.",
        "Compose a creative story set in a futuristic cyberpunk city.",
        "Generate API documentation for a real-time data streaming service.",
        "Explain a complex scientific concept like quantum entanglement.",
        "Write a business case study about digital transformation in retail.",
        "Produce a philosophical essay on the ethics of artificial intelligence.",
        "Design a complete system architecture for a social media platform.",
        "Translate and localize content for a global software application.",
        "Write comprehensive user guides for enterprise software products.",
        "Compose lyrics for original songs in various genres and styles.",
        "Create detailed travel guides for exotic destinations worldwide.",
        "Develop marketing strategies for emerging technology startups.",
        "Write technical specifications for distributed database systems.",
        "Compose poetry and prose exploring themes of identity and belonging.",
        "Generate financial analysis reports for investment portfolios.",
        "Write scripts for educational videos on computer science topics.",
        "Create detailed game design documents for video game development.",
        "Compose medical research papers on various healthcare topics.",
        "Write investigative journalism articles on contemporary issues.",
        "Generate sports commentary and analysis for various sporting events.",
        "Create children's educational stories with learning objectives.",
        "Write historical narratives exploring significant world events.",
        "Compose technical blog posts on software engineering best practices.",
        "Generate recipes with detailed instructions and nutritional information.",
        "Write product reviews and comparison analyses for consumer goods.",
        "Create dialogue and character development for dramatic scripts.",
        "Compose scholarly articles on philosophy and ethics topics.",
        "Write detailed product specification documents for hardware devices.",
        "Generate social media content strategies for brand engagement.",
        "Write memoir excerpts exploring personal growth and transformation.",
        "Compose legal briefs and contracts with detailed explanations.",
        "Create educational curriculum outlines for academic institutions.",
        "Write environmental impact assessments for development projects.",
        "Generate technology trend analysis and future predictions.",
        "Write detailed biographies of influential historical figures.",
        "Compose user experience design recommendations for applications.",
        "Generate marketing copy and advertising campaigns for brands.",
        "Write detailed architectural design patterns for large systems.",
        "Compose career guidance and professional development resources.",
        "Write comprehensive cybersecurity threat analysis reports.",
        "Create detailed blockchain architecture documentation.",
        "Compose original poetry collections on modern themes.",
        "Generate comparative analysis of cloud computing platforms.",
        "Write detailed DevOps implementation strategies.",
        "Create comprehensive API testing frameworks and documentation.",
        "Compose critical analysis of emerging programming languages.",
        "Generate detailed machine learning model evaluation reports.",
        "Write comprehensive database optimization guidelines.",
        "Create detailed microservices architecture case studies.",
    ]

    def select(self, index: int) -> str:
        """Select a prompt by index, rotating through the list."""
        return self.PROMPTS[index % len(self.PROMPTS)]

    def select_with_length_hint(self, index: int, target_tokens: int) -> str:
        """Select a prompt and append length hint."""
        prompt = self.select(index)
        return f"{prompt} The output should be approximately {target_tokens} tokens long."


class InputPregen:
    """Generates test input files via LLM."""

    def __init__(self, prompt_gen: PromptGenerator, api_client: APIClient):
        self.prompt_gen = prompt_gen
        self.api_client = api_client
        self.generated_count = 0
        self.error_count = 0

    def generate_inputs(self, output_dir: str, count: int, target_tokens: int, overwrite: bool = False):
        """Generate test input files."""
        output_path = Path(output_dir)

        # Check if directory exists
        if output_path.exists() and not overwrite:
            print(f"Error: {output_dir} already exists. Use --overwrite to replace.")
            return False

        # Create or clear directory
        if output_path.exists():
            import shutil
            shutil.rmtree(output_path)
        output_path.mkdir(parents=True, exist_ok=True)

        total_chars = 0
        total_est_tokens = 0

        for i in range(1, count + 1):
            # Get prompt with length hint
            prompt = self.prompt_gen.select_with_length_hint(i - 1, target_tokens)

            # Call API
            result = self.api_client.call(prompt, max_tokens=target_tokens // 2)

            if result['status_code'] == 200:
                text = result['content']
                est_tokens = len(text) // 4  # Rough estimate

                # Save file
                filename = f"input_{i:05d}.txt"
                filepath = output_path / filename
                filepath.write_text(text, encoding='utf-8')

                total_chars += len(text)
                total_est_tokens += est_tokens
                self.generated_count += 1

                print(f"[{i}/{count}] Generated {filename} ({len(text)} chars ≈ {est_tokens} tokens)")
            else:
                self.error_count += 1
                error_msg = result.get('error_message', 'Unknown error')
                print(f"[{i}/{count}] Error: {result['status_code']} - {error_msg}")

        print(f"\nCompleted: {self.generated_count} files, {self.error_count} errors")
        print(f"  Total chars: {total_chars:,}")
        print(f"  Est. total tokens: {total_est_tokens:,}")
        print(f"  Avg tokens/file: {total_est_tokens // max(self.generated_count, 1):,}")

        return True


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
        description="Token Plan Limit Test Tool"
    )
    subparsers = parser.add_subparsers(dest="command", help="Subcommands")

    # pregen subcommand
    pregen_parser = subparsers.add_parser("pregen", help="Generate test input files")
    pregen_parser.add_argument("--out", required=True, help="Output directory for input files")
    pregen_parser.add_argument("--count", type=int, default=1000, help="Number of files to generate")
    pregen_parser.add_argument("--tokens", type=int, default=100000, help="Target tokens per file")
    pregen_parser.add_argument("--overwrite", action="store_true", help="Overwrite existing output directory")
    pregen_parser.add_argument("--model", default="MiniMax-M2.7", help="Model to use")

    # run subcommand
    run_parser = subparsers.add_parser("run", help="Execute load test")
    run_parser.add_argument("--inputs", required=True, help="Input files directory")
    run_parser.add_argument("--max", type=int, default=100, help="Maximum number of requests")
    run_parser.add_argument("--model", default="MiniMax-M2.7", help="Model to use")
    run_parser.add_argument("--max-tokens", type=int, default=2048, help="Output token limit")
    run_parser.add_argument("--base-url", default="https://api.minimaxi.com/anthropic", help="API base URL")
    run_parser.add_argument("--auth-token", help="Auth token (or use MINIMAX_AUTH_TOKEN env var)")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    if args.command == "pregen":
        # TODO: Call pregen_command
        pass
    elif args.command == "run":
        # TODO: Call run_command
        pass


if __name__ == "__main__":
    main()
