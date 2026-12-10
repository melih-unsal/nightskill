import pytest

from nightskill.models.pricing import Usage, compute_cost

PRICING = {"claude-haiku-5-5": {"input": 0.10, "output": 0.50, "cache_read": 0.01, "cache_write": 0.125}}


def test_usage_from_langchain_metadata_subtracts_cache():
    u = Usage.from_usage_metadata({"input_tokens": 1000, "output_tokens": 50, "input_token_details": {"cache_read": 600, "cache_creation": 100}})
    assert (u.input_tokens, u.cache_read_tokens, u.cache_write_tokens, u.output_tokens) == (300, 600, 100, 50)
    assert u.total_input == 1000


def test_cost_per_million_tokens():
    c = compute_cost(PRICING, "claude-haiku-5-5", "anthropic", Usage(1_000_000, 1_000_000, 1_000_000, 1_000_000))
    assert c.total == pytest.approx(0.10 + 0.50 + 0.01 + 0.125)


def test_local_models_are_free_and_unknown_cloud_models_cost_zero():
    assert compute_cost({"default_local": {"input": 0, "output": 0}}, "qwen3:4b", "openai_compatible", Usage(10, 10)).total == 0
    assert compute_cost({}, "mystery", "anthropic", Usage(10, 10)).total == 0
