"""What a run does when its budget is spent while it writes the tools."""

import asyncio

import pytest

from nightskill import control
from nightskill.config import _base_settings
from nightskill.generation import pipeline
from nightskill.models import llm
from nightskill.models.router import ModelRouter


@pytest.fixture
def spent(monkeypatch) -> dict:
    state = {"state": control.ControlState(wrap_up=True), "paused": 0}

    async def nothing() -> float:
        return 0.0

    async def budget(_run: str) -> tuple[float, float]:
        return 0.31, 0.30

    async def get_state(_run: str) -> control.ControlState:
        return state["state"]
    monkeypatch.setattr(llm, "total_spend", nothing)
    monkeypatch.setattr(llm, "run_budget", budget)
    monkeypatch.setattr(control, "get_state", get_state)
    return state


def test_a_run_that_wraps_up_does_not_wait_for_a_new_budget(spent) -> None:
    async def ask(role: str) -> None:
        await asyncio.wait_for(llm.ensure_budget(llm.CallContext(role=role, run_id="r")), 1)
    asyncio.run(ask("cataloger"))
    with pytest.raises(llm.BudgetExceeded):
        asyncio.run(ask("codegen"))


def test_the_model_that_writes_the_tools_fits_what_is_left(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(_base_settings(), "data_dir", tmp_path)  # without the models another test chose
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.delenv("NIGHTSKILL_ROLE_CODEGEN", raising=False)
    monkeypatch.setattr(pipeline, "get_router", lambda: ModelRouter())
    big, small = "word " * 25000, "word " * 2500
    assert pipeline.affordable_role(big, 0.23, 0.30) == "task_codegen"
    assert pipeline.affordable_role(big, 0.50, 1.00) == "codegen"
    assert pipeline.affordable_role(small, 0.05, 0.20) == "codegen"
    monkeypatch.setenv("NIGHTSKILL_ROLE_CODEGEN", "ANTHROPIC.SMALL")
    assert pipeline.affordable_role(big, 0.29, 0.30) == "codegen"
