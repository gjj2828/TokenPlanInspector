import sys
sys.path.insert(0, '.')
from token_plan_test import PromptGenerator


def test_prompt_selection():
    gen = PromptGenerator()
    prompts = [gen.select(i) for i in range(50)]
    assert len(prompts) == 50


def test_prompt_diversity():
    gen = PromptGenerator()
    prompts = [gen.select(i) for i in range(50)]
    unique = set(prompts)
    assert len(unique) == len(prompts)


def test_prompt_with_length():
    gen = PromptGenerator()
    prompt = gen.select_with_length_hint(0, 100000)
    assert "100000" in prompt or "100k" in prompt.lower() or "token" in prompt.lower()
