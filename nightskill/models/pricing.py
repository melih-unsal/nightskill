"""Token usage to USD, using the pricing table in config/models.yaml."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class Usage:
    input_tokens: int = 0  # uncached input tokens
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0

    @property
    def total_input(self) -> int:
        return self.input_tokens + self.cache_read_tokens + self.cache_write_tokens

    @classmethod
    def from_usage_metadata(cls, meta: dict[str, Any] | None) -> "Usage":
        """LangChain usage_metadata: input_tokens already includes cached tokens."""
        if not meta:
            return cls()
        details = meta.get("input_token_details") or {}
        cache_read = int(details.get("cache_read") or 0)
        cache_write = int(details.get("cache_creation") or 0)
        total_in = int(meta.get("input_tokens") or 0)
        return cls(
            input_tokens=max(total_in - cache_read - cache_write, 0),
            output_tokens=int(meta.get("output_tokens") or 0),
            cache_read_tokens=cache_read,
            cache_write_tokens=cache_write,
        )


@dataclass
class Cost:
    input_usd: float
    output_usd: float
    cache_read_usd: float
    cache_write_usd: float

    @property
    def total(self) -> float:
        return self.input_usd + self.output_usd + self.cache_read_usd + self.cache_write_usd


def price_for(pricing: dict[str, dict[str, float]], model_id: str, kind: str) -> dict[str, float]:
    if model_id in pricing:
        p = dict(pricing[model_id])
    elif kind == "openai_compatible":
        p = dict(pricing.get("default_local", {"input": 0.0, "output": 0.0}))
    else:
        # Unknown cloud model: count tokens, cost 0, and make it visible in the UI.
        p = {"input": 0.0, "output": 0.0, "unknown": 1.0}
    p.setdefault("cache_read", p["input"] * 0.1)
    p.setdefault("cache_write", p["input"] * 1.25)
    return p


def compute_cost(pricing: dict[str, dict[str, float]], model_id: str, kind: str, usage: Usage) -> Cost:
    p = price_for(pricing, model_id, kind)
    m = 1_000_000
    return Cost(
        input_usd=usage.input_tokens * p["input"] / m,
        output_usd=usage.output_tokens * p["output"] / m,
        cache_read_usd=usage.cache_read_tokens * p["cache_read"] / m,
        cache_write_usd=usage.cache_write_tokens * p["cache_write"] / m,
    )
