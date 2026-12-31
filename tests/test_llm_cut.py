"""An answer that ended because its room was used up is asked for again with more room."""
from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel

from nightskill.models import llm


class Tools(BaseModel):
    names: list[str]


def ask(monkeypatch: pytest.MonkeyPatch, needs: int, room: int) -> tuple[Any, list[int]]:
    asked: list[int] = []

    def model(router: Any, resolved: Any, overrides: dict[str, Any]) -> Any:
        given = overrides.get("max_tokens", room)

        async def ainvoke(msgs: Any) -> dict[str, Any]:
            asked.append(given)
            cut = given < needs
            raw = AIMessage("", response_metadata={"stop_reason": "max_tokens" if cut else "end_turn"})
            return {"raw": raw, "parsed": None if cut else Tools(names=["a"]), "parsing_error": ValueError("no end") if cut else None}

        return SimpleNamespace(with_structured_output=lambda *a, **k: SimpleNamespace(ainvoke=ainvoke))

    async def nothing(*a: Any, **k: Any) -> None:
        return None

    resolved = SimpleNamespace(alias="S", model_id="m", kind="anthropic", params={"max_tokens": room}, fallback_from=None)
    router = SimpleNamespace(resolve=lambda role: resolved, pricing={})
    monkeypatch.setattr(llm, "_chat_model", model)
    monkeypatch.setattr(llm, "_record_cost", nothing)
    monkeypatch.setattr(llm, "ensure_budget", nothing)
    monkeypatch.setattr(llm, "compute_cost", lambda *a: SimpleNamespace(total=0.0, input_usd=0, output_usd=0, cache_read_usd=0, cache_write_usd=0))
    ctx = llm.CallContext(run_id="r", role="task_codegen")
    _, parsed = asyncio.run(llm.invoke(ctx, [HumanMessage("x")], schema=Tools, router=router))  # type: ignore[arg-type]
    return parsed, asked


def test_a_cut_answer_is_asked_for_again_with_twice_the_room(monkeypatch: pytest.MonkeyPatch) -> None:
    parsed, asked = ask(monkeypatch, needs=12000, room=8000)
    assert parsed.names == ["a"] and asked == [8000, 16000]


def test_a_whole_answer_is_asked_for_once(monkeypatch: pytest.MonkeyPatch) -> None:
    assert ask(monkeypatch, needs=100, room=8000)[1] == [8000]


def test_it_stops_at_the_most_an_answer_may_take(monkeypatch: pytest.MonkeyPatch) -> None:
    parsed, asked = ask(monkeypatch, needs=10**9, room=8000)
    assert parsed is None and asked == [8000, 16000, llm.MOST_TOKENS]
