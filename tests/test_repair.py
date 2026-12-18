"""A shipped tool that stops working on the app is noted, and `nightskill repair` relearns only it."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from nightskill.generation import render as R
from nightskill.runtime import ns_runtime as rt

APP = {"name": "crm", "kind": "web", "url": "http://crm.test/"}
SPEC = {"name": "crm_filter_orders", "steps": [{"op": "click", "role": "link", "name": "{status}"}]}


def test_a_tool_that_fails_on_the_app_is_noted_with_how_to_repair_it(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setattr(rt, "FAILURES", tmp_path / "failures.jsonl")
    monkeypatch.setattr(rt, "HERE", tmp_path)  # the policy and the audit log of this test stay in tmp_path
    monkeypatch.setattr(rt, "launch", lambda app: None)

    def gone(steps: Any, params: Any) -> str:
        raise rt.ToolError("element link 'Shipped' not found")

    monkeypatch.setattr(rt, "run_steps", gone)
    with pytest.raises(rt.ToolError, match="nightskill repair crm"):
        rt.run_tool(APP, SPEC, {"status": "Shipped"})
    noted = [json.loads(x) for x in (tmp_path / "failures.jsonl").read_text().splitlines()]
    assert noted[0]["tool"] == "crm_filter_orders" and noted[0]["params"] == {"status": "Shipped"}
    assert "not found" in noted[0]["error"]


def test_a_failing_generated_test_is_not_noted(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("PYTEST_CURRENT_TEST", "test_x")
    monkeypatch.setattr(rt, "FAILURES", tmp_path / "failures.jsonl")
    rt.record_failure(APP, SPEC, {}, "x")
    assert not (tmp_path / "failures.jsonl").exists()


def test_failures_are_read_per_tool_and_forgotten_once_repaired(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(R, "out_dir", lambda name: tmp_path)
    (tmp_path / "mcp_server").mkdir()
    lines = [{"tool": "a", "error": "old"}, {"tool": "b", "error": "b gone"}, {"tool": "a", "error": "new"}]
    (tmp_path / "mcp_server" / "failures.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines) + "garbage\n")
    found = R.failures("crm")
    assert list(found) == ["a", "b"] and found["a"]["error"] == "new"  # the latest failure of each
    R.forget_failures("crm", ["a"])
    assert list(R.failures("crm")) == ["b"]


def test_a_repair_run_starts_with_the_failing_tools_and_explores_nothing_else() -> None:
    from nightskill.agents.runs import initial_state

    run = {"id": "r1", "app": "crm", "goal": "g", "settings": {"repair": {"crm_filter_orders": "link 'Shipped' not found"}}}
    st = initial_state(run)
    assert st["repair_only"] and st["repairs"] == 1
    assert st["failed_tools"][0]["name"] == "crm_filter_orders" and "not found" in st["failed_tools"][0]["reason"]
    plain = initial_state({**run, "settings": {}})
    assert "failed_tools" not in plain and "repair_only" not in plain


async def test_after_its_repair_round_a_repair_run_goes_to_generation() -> None:
    from nightskill.agents.orchestrator import plan

    out = await plan({"run_id": "r1", "app": "calculator", "goal": "g", "iteration": 1, "repairs": 0,
                      "failed_tools": [], "repair_only": True}, {})  # type: ignore[typeddict-item]
    assert out["plan_done"] is True and out["pending_groups"] == []


def test_repair_command_sends_the_noted_failures(tmp_path: Path, monkeypatch) -> None:
    from nightskill import cli

    monkeypatch.setattr(R, "out_dir", lambda name: tmp_path)
    sent: list[dict[str, Any]] = []
    monkeypatch.setattr(cli, "_req", lambda method, path, **kw: sent.append(kw["json"]) or {"id": "crm-r"})
    monkeypatch.setattr(cli, "_open", lambda url, no_browser: None)
    res = CliRunner().invoke(cli.app, ["repair", "crm"])
    assert res.exit_code == 0 and "has failed since it shipped" in res.output and not sent
    (tmp_path / "mcp_server").mkdir()
    (tmp_path / "mcp_server" / "failures.jsonl").write_text(json.dumps({"tool": "crm_filter_orders", "error": "gone"}) + "\n")
    res = CliRunner().invoke(cli.app, ["repair", "crm", "--budget", "0.2"])
    assert res.exit_code == 0, res.output
    assert sent == [{"app": "crm", "budget_usd": 0.2, "repair": {"crm_filter_orders": "gone"}}]
    CliRunner().invoke(cli.app, ["repair", "crm", "--tool", "crm_read_order"])
    assert sent[-1]["repair"] == {"crm_read_order": "it no longer works on the app"}


def test_a_control_a_page_draws_late_is_looked_for_again(monkeypatch) -> None:
    answers = iter([{"ok": False, "error": "element not found in the current page: button 'All'"}, {"ok": True}])

    class Resp:
        def __init__(self, body: dict) -> None:
            self.body = body

        def raise_for_status(self) -> None: ...

        def json(self) -> dict:
            return self.body

    class C:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def post(self, path, json): return Resp(next(answers))

    monkeypatch.setattr(rt, "_client", lambda: C())
    monkeypatch.setattr(rt.time, "sleep", lambda s: None)
    assert rt._act({"kind": "click", "selector": {"role": "button", "name": "All"}})["ok"]
    monkeypatch.setenv("NIGHTSKILL_FIND_WAIT", "0")
    answers = iter([{"ok": False, "error": "element not found"}])
    with pytest.raises(rt.ToolError, match="not found"):
        rt._act({"kind": "click", "selector": {"role": "button", "name": "Gone"}})


def test_a_detail_page_that_shows_its_values_as_text_reads_as_its_text(monkeypatch) -> None:
    snap = {"window_title": "Lucas Silva", "texts": ["Home", "Contacts", "Name Lucas Silva Accounts Woodgrove Bank",
                                                      "Ops lead"],
            "elements": [{"role": "link", "name": "Home"}, {"role": "link", "name": "Contacts"},
                         {"role": "textbox", "name": "Write your comment here", "value": ""}]}
    monkeypatch.setattr(rt, "snapshot", lambda: snap)
    monkeypatch.setenv("NIGHTSKILL_READ_SETTLE", "0")
    out = json.loads(rt._read({"op": "read", "source": "fields"}, {}))
    assert out["text"] == ["Name Lucas Silva Accounts Woodgrove Bank", "Ops lead"]  # without the menu
    snap["elements"][2]["value"] = "hello"
    assert json.loads(rt._read({"op": "read", "source": "fields"}, {})) == {"Write your comment here": "hello"}


def test_a_read_waits_for_a_page_that_is_still_loading(monkeypatch) -> None:
    pages = iter([{"window_title": "", "elements": [], "texts": []},
                  {"window_title": "Ticket", "elements": [], "texts": ["Cannot log in to the portal"]}])
    monkeypatch.setattr(rt, "snapshot", lambda: next(pages))
    monkeypatch.setattr(rt.time, "sleep", lambda s: None)
    assert rt._read({"op": "read", "source": "texts"}, {}) == "Cannot log in to the portal"
