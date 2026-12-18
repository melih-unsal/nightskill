"""The live progress line with the cost: on by default in a terminal, quiet in a pipe."""

from __future__ import annotations

import io
from typing import Any

import pytest
from rich.console import Console
from typer.testing import CliRunner

from nightskill import progress


def _console(terminal: bool = False) -> tuple[Console, io.StringIO]:
    buf = io.StringIO()
    return Console(file=buf, width=200, color_system=None, force_terminal=terminal), buf


def test_the_cost_bar_fills_with_the_budget() -> None:
    assert progress.cost_bar(0.0, 0.5, 10) == ("----------", 0)
    assert progress.cost_bar(0.25, 0.5, 10) == ("#####-----", 50)
    assert progress.cost_bar(9.0, 0.5, 10) == ("##########", 100)  # over the budget: full, never more
    assert progress.cost_bar(0.1, 0.0, 10)[1] == 0
    assert progress.clock(65) == "1:05" and progress.clock(3725) == "1:02:05"


def test_the_line_follows_the_run_events() -> None:
    console, _ = _console()
    bar = progress.RunBar(console, 0.5, enabled=False, started=0)
    bar.on_event({"type": "plan", "payload": {"groups": [{"id": "g1", "status": "pending"},
                                                          {"id": "g2", "status": "pending"}]}})
    bar.on_event({"type": "action", "payload": {"step": 1}})
    bar.on_event({"type": "action", "payload": {"step": 2}})
    bar.on_event({"type": "group_status", "payload": {"status": "done"}})
    bar.update(cost=0.1)
    text = bar.text()
    assert text.startswith("exploring") and "groups 1/2" in text and "steps 2" in text
    assert "$0.10 of $0.50 [####----------------] 20%" in text
    bar.on_event({"type": "generation", "payload": {"phase": "testing"}})
    assert bar.phase == "testing tools"
    bar.on_event({"type": "generation", "payload": {"phase": "done", "verified": 4}})
    assert "4 tools verified" in bar.text()


def test_without_a_terminal_the_cost_prints_once_per_tenth_of_the_budget() -> None:
    console, buf = _console(terminal=False)
    bar = progress.RunBar(console, 1.0)
    assert not bar.enabled
    for cost in (0.01, 0.02, 0.11, 0.12, 0.55):
        bar.update(cost=cost)
    lines = buf.getvalue().splitlines()
    assert lines == ["cost   $0.01 of $1.00 (0%)", "cost   $0.11 of $1.00 (10%)", "cost   $0.55 of $1.00 (50%)"]


def test_in_a_terminal_it_is_on_unless_turned_off(monkeypatch: pytest.MonkeyPatch) -> None:
    console, buf = _console(terminal=True)
    monkeypatch.delenv("NIGHTSKILL_NO_PROGRESS", raising=False)
    assert progress.enabled_for(console)
    with progress.RunBar(console, 0.5) as bar:
        bar.update(cost=0.2, phase="exploring")
        assert bar._live is not None
    assert bar._live is None and "$0.20 of $0.50" in buf.getvalue()
    monkeypatch.setenv("NIGHTSKILL_NO_PROGRESS", "1")
    assert not progress.enabled_for(console)


def test_learn_follows_the_run_with_its_cost_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill import cli

    states = iter(["running", "running", "done"])
    calls: list[str] = []

    def fake_req(method: str, path: str, **kw: Any) -> Any:
        calls.append(f"{method} {path}")
        if method == "POST":
            return {"id": "todo-1", "budget_usd": 0.5}
        status = next(states)
        return {"run": {"id": "todo-1", "status": status, "cost_usd": 0.3 if status == "done" else 0.1,
                        "budget_usd": 0.5},
                "groups": [{"id": "g1", "title": "Add tasks", "status": "done" if status == "done" else "running",
                            "steps": 3}]}

    monkeypatch.setattr(cli, "_req", fake_req)
    monkeypatch.setattr(cli.time, "sleep", lambda s: None)
    res = CliRunner().invoke(cli.app, ["learn", "todo", "--no-browser"])
    assert res.exit_code == 0, res.output
    assert calls.count("GET /api/runs/todo-1") == 3
    assert "group  Add tasks: running" in res.output and "group  Add tasks: done" in res.output
    assert "cost $0.3000 of $0.50" in res.output
    assert "cost   $0.10 of $0.50 (20%)" in res.output  # no terminal here: the cost as lines
