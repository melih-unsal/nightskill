"""Tests against real services. Skipped unless explicitly enabled or the service is up."""

import os

import httpx
import pytest


@pytest.mark.llm
async def test_real_small_model_call_is_cheap():
    from langchain_core.messages import HumanMessage

    from nightskill.models.llm import CallContext, invoke

    raw, _ = await invoke(CallContext(role="state_labeler", persist=False), [HumanMessage("Reply with the word ok.")], max_tokens=10)
    meta = raw.response_metadata["nightskill"]
    assert "ok" in str(raw.content).lower()
    assert meta["model"].endswith(".SMALL") and meta["cost_usd"] < 0.001


def _sandbox() -> str | None:
    url = os.environ.get("NIGHTSKILL_SANDBOX_URL", "http://localhost:7001")
    try:
        return url if httpx.get(f"{url}/health", timeout=2).status_code == 200 else None
    except httpx.HTTPError:
        return None


@pytest.mark.sandbox
async def test_calculator_through_the_accessibility_tree():
    url = _sandbox()
    if not url:
        pytest.skip("sandbox desktop not running (docker compose up desktop)")
    from nightskill.config import get_app
    from nightskill.drivers.base import Action
    from nightskill.drivers.remote import RemoteDriver

    d = RemoteDriver(url)
    await d.launch(get_app("calculator"))
    snap = await d.snapshot()
    names = {e.name for e in snap.actionable()}
    assert {"7", "3", "=", "+"} <= names
    for key in ("7", "*", "6", "="):
        el = next(e for e in snap.actionable() if e.name == key and e.role in ("push button", "toggle button"))
        assert (await d.act(Action(kind="click", selector=el.selector()))).ok
    after = await d.snapshot()
    assert any("42" in t for t in after.texts) or any("42" in (e.value or "") for e in after.elements)
    await d.close()
