#!/usr/bin/env python3
"""Token Plan Input Generator — generate test input files via MiniMax API."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from core import APIClient, ConfigError, get_token_plan, load_config, validate_plan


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
        return self.PROMPTS[index % len(self.PROMPTS)]

    def select_with_length_hint(self, index: int, target_tokens: int) -> str:
        prompt = self.select(index)
        return f"{prompt} The output should be approximately {target_tokens} tokens long."


class InputPregen:
    """Generates test input files via LLM."""

    def __init__(self, prompt_gen: PromptGenerator, api_client: APIClient):
        self.prompt_gen = prompt_gen
        self.api_client = api_client
        self.generated_count = 0
        self.error_count = 0

    def generate_inputs(
        self,
        output_dir: str,
        count: int,
        target_tokens: int,
        overwrite: bool = False,
    ) -> bool:
        output_path = Path(output_dir)
        if output_path.exists() and not overwrite:
            print(f"Error: {output_dir} already exists. Use --overwrite to replace.")
            return False

        if output_path.exists():
            shutil.rmtree(output_path)
        output_path.mkdir(parents=True, exist_ok=True)

        total_chars = 0
        total_est_tokens = 0

        for i in range(1, count + 1):
            prompt = self.prompt_gen.select_with_length_hint(i - 1, target_tokens)
            result = self.api_client.call(prompt, max_tokens=target_tokens // 2)

            if result["status_code"] == 200:
                text = result["content"]
                est_tokens = len(text) // 4

                filename = f"input_{i:05d}.txt"
                filepath = output_path / filename
                filepath.write_text(text, encoding="utf-8")

                total_chars += len(text)
                total_est_tokens += est_tokens
                self.generated_count += 1

                print(f"[{i}/{count}] Generated {filename} ({len(text)} chars ≈ {est_tokens} tokens)")
            else:
                self.error_count += 1
                error_msg = result.get("error_message", "Unknown error")
                print(f"[{i}/{count}] Error: {result['status_code']} - {error_msg}")

        print(f"\nCompleted: {self.generated_count} files, {self.error_count} errors")
        print(f"  Total chars: {total_chars:,}")
        print(f"  Est. total tokens: {total_est_tokens:,}")
        print(f"  Avg tokens/file: {total_est_tokens // max(self.generated_count, 1):,}")
        return True


def main():
    parser = argparse.ArgumentParser(
        description="Token Plan Input Generator — pre-generate test input files via MiniMax.",
    )
    parser.add_argument("--out", required=True, help="Output directory for input files")
    parser.add_argument("--count", type=int, default=1000, help="Number of files to generate")
    parser.add_argument("--tokens", type=int, default=100000, help="Target tokens per file")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing output directory")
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

    # Resolve pregen plan
    pregen_section = config.get("pregen") or {}
    if not isinstance(pregen_section, dict) or "plan" not in pregen_section:
        print(f"Error: [pregen].plan missing in {args.config}")
        sys.exit(1)
    plan_name = pregen_section["plan"]

    plan = get_token_plan(config, plan_name)
    if plan is None:
        available = sorted((config.get("token_plans") or {}).keys())
        print(f"Error: pregen plan '{plan_name}' not found in {args.config}.")
        print(f"Available plans: {available if available else '(none)'}")
        sys.exit(1)
    try:
        validate_plan(plan_name, plan)
    except ConfigError as e:
        print(f"Error: {e}")
        sys.exit(1)

    api_client = APIClient(
        base_url=plan["base_url"],
        auth_token=plan["auth_token"],
        model=plan["model"],
    )
    prompt_gen = PromptGenerator()
    pregen = InputPregen(prompt_gen=prompt_gen, api_client=api_client)

    ok = pregen.generate_inputs(
        output_dir=args.out,
        count=args.count,
        target_tokens=args.tokens,
        overwrite=args.overwrite,
    )
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
