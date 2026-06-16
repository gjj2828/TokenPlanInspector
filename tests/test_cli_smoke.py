"""End-to-end smoke test for token_plan_test.py CLI."""
import subprocess
import sys
from pathlib import Path

import pytest


def _write_minimal_config(path: Path) -> None:
    """Write a tokenplan.toml with one example plan."""
    path.write_text(
        '[token_plans.example]\n'
        'type = "anthropic-messages"\n'
        'api_key = "smoke-test-token-not-real"\n'
        'base_url = "https://api.minimaxi.com/anthropic"\n'
        'model = "MiniMax-M2.7"\n'
        '\n[pregen]\n'
        'plan = "example"\n',
        encoding="utf-8",
    )


def test_token_plan_test_exits_1_on_empty_inputs(tmp_path: Path):
    """token_plan_test.py exits 1 and prints 'No input files found' when --inputs is empty."""
    config_path = tmp_path / "tokenplan.toml"
    _write_minimal_config(config_path)

    empty_inputs = tmp_path / "empty_inputs"
    empty_inputs.mkdir()

    repo_root = Path(__file__).resolve().parents[1]
    script = repo_root / "token_plan_test.py"

    result = subprocess.run(
        [
            sys.executable,
            str(script),
            "--inputs", str(empty_inputs),
            "--plan", "example",
            "--config", str(config_path),
            "--max", "1",
        ],
        capture_output=True,
        text=True,
        cwd=str(repo_root),
    )

    assert result.returncode == 1, (
        f"Expected exit 1, got {result.returncode}\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )
    combined = result.stdout + result.stderr
    assert "No input files found" in combined, (
        f"Expected 'No input files found' in output, got:\n{combined}"
    )


def test_token_plan_test_exits_1_on_unknown_plan(tmp_path: Path):
    """token_plan_test.py exits 1 when --plan name doesn't exist in config."""
    config_path = tmp_path / "tokenplan.toml"
    _write_minimal_config(config_path)

    repo_root = Path(__file__).resolve().parents[1]
    script = repo_root / "token_plan_test.py"

    result = subprocess.run(
        [
            sys.executable,
            str(script),
            "--inputs", str(tmp_path),
            "--plan", "nonexistent",
            "--config", str(config_path),
        ],
        capture_output=True,
        text=True,
        cwd=str(repo_root),
    )

    assert result.returncode == 1
    combined = result.stdout + result.stderr
    assert "nonexistent" in combined
    assert "Available plans" in combined
