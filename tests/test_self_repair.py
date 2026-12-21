"""A shipped tool that breaks in use is counted in nightskill's data folder, and relearned in the background only
when the user turned that on (a repair spends model money), never twice at once and a few times a day at most."""

from __future__ import annotations

import io
import json
import os
import time
from pathlib import Path
from typing import Any

import pytest
from rich.console import Console
from typer.testing import CliRunner

from nightskill import heal as H
from nightskill.generation import render as R
from nightskill.runtime import ns_runtime as rt

APP = {"name": "crm", "kind": "web", "url": "http://crm.test/", "version": "4.2"}
SPEC = {"name": "crm_filter_orders", "steps": [{"op": "click", "role": "link", "name": "{status}"}]}


class FakeRepair:
    """A repair process that runs until the test says it finished."""

    started: list[dict[str, Any]] = []

    def __init__(self, cmd: list[str], **kw: Any) -> None:
        self.cmd, self.kw, self.pid, self.done = cmd, kw, os.getpid(), False  # a pid that is alive
        FakeRepair.started.append({"cmd": cmd, **kw})

    def poll(self) -> int | None:
        return 0 if self.done else None


@pytest.fixture
def server(tmp_path: Path, monkeypatch) -> Path:
    """A shipped server of crm whose data folder is tmp_path/data."""
    for name in ("NIGHTSKILL_AUTO_REPAIR", "NIGHTSKILL_AUTO_REPAIR_PER_DAY", "NIGHTSKILL_NO_FAILURE_LOG"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(rt, "HERE", tmp_path / "outputs" / "crm" / "mcp_server")
    monkeypatch.setattr(rt, "FAILURES", tmp_path / "failures.jsonl")
    monkeypatch.setattr(rt, "launch", lambda app: None)
    monkeypatch.setattr(rt, "_windows", lambda: None)
    monkeypatch.setattr(rt, "_off", lambda: True)  # no policy, no audit log here
    monkeypatch.setattr(rt.subprocess, "Popen", FakeRepair)
    monkeypatch.setattr(rt, "_repairs", {})
    monkeypatch.setattr(H, "self_repair_dirs", lambda: [tmp_path / "data" / "self-repair"])
    FakeRepair.started = []
    return tmp_path


def fail_with(monkeypatch, error: str) -> None:
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)  # pytest sets it again for the test's own body

    def broken(steps: Any, params: Any) -> str:
        raise rt.ToolError(error)

    monkeypatch.setattr(rt, "run_steps", broken)


def call() -> str:
    with pytest.raises(rt.ToolError) as err:
        rt.run_tool(APP, SPEC, {"status": "Shipped"})
    return str(err.value)


def test_a_tool_broken_by_the_app_is_counted_and_its_error_says_the_one_command_to_fix_it(server: Path, monkeypatch) -> None:
    fail_with(monkeypatch, "click failed: element link 'Shipped' not found")
    first = call()
    assert "first time in the last 7 days" in first
    assert "nightskill repair crm --tool crm_filter_orders" in first and "--auto-repair on" in first
    second = call()
    assert "It failed 2 times in the last 7 days" in second
    noted = [json.loads(x) for x in (server / "data" / "self-repair" / "failures.jsonl").read_text().splitlines()]
    assert noted[0]["tool"] == "crm_filter_orders" and noted[0]["version"] == "4.2" and "not found" in noted[0]["error"]
    assert FakeRepair.started == []  # off by default: a repair spends model money


def test_a_failure_that_is_not_the_app_changing_is_not_counted(server: Path, monkeypatch) -> None:
    fail_with(monkeypatch, "no points in 'abc': give them in the image's pixels")
    assert "If the app changed, `nightskill repair crm` relearns this tool" in call()
    assert not (server / "data" / "self-repair" / "failures.jsonl").exists()


def test_with_self_repair_on_only_the_broken_tool_is_relearned_in_the_background(server: Path, monkeypatch) -> None:
    monkeypatch.setenv("NIGHTSKILL_AUTO_REPAIR", "1")
    fail_with(monkeypatch, "every step ran, but the window 'Export' is still open: the app did not finish")
    assert "started relearning this tool in the background" in call()
    (run,) = FakeRepair.started
    assert run["cmd"][-8:] == ["repair", "crm", "--tool", "crm_filter_orders", "--budget", "0.3", "--no-browser", "--lite"]
    # Its output goes to a log, never to this server's stdout, which is the MCP connection to the agent.
    assert run["stdout"] is not None and run["stdin"] is rt.subprocess.DEVNULL
    assert run["env"]["NIGHTSKILL_OUTPUTS_DIR"] == str(server / "outputs")
    # A second failure while it runs starts no second repair.
    assert "relearning this tool in the background already" in call() and len(FakeRepair.started) == 1


def test_a_second_server_sees_the_repair_another_one_started(server: Path, monkeypatch) -> None:
    monkeypatch.setenv("NIGHTSKILL_AUTO_REPAIR", "on")
    fail_with(monkeypatch, "element link 'Shipped' not found")
    call()
    monkeypatch.setattr(rt, "_repairs", {})  # another process: it knows only the lock file
    assert "already" in call() and len(FakeRepair.started) == 1


def test_a_finished_or_dead_repair_frees_its_tool_and_a_day_allows_only_so_many(server: Path, monkeypatch) -> None:
    monkeypatch.setenv("NIGHTSKILL_AUTO_REPAIR", "1")
    fail_with(monkeypatch, "element link 'Shipped' not found")
    call()
    next(iter(rt._repairs.values())).done = True  # it finished, and the tool broke again
    assert "started relearning" in call() and len(FakeRepair.started) == 2
    rt._repairs.clear()
    lock = server / "data" / "self-repair" / "crm--crm_filter_orders.lock"
    lock.write_text(json.dumps({"pid": 2 ** 22 + 7, "ts": time.time()}))  # a repair that died without a word
    said = call()
    assert "relearned it 2 times today already" in said and "nightskill repair crm --tool crm_filter_orders" in said
    assert len(FakeRepair.started) == 2


def test_the_setting_saved_by_nightskill_failures_turns_self_repair_on_for_the_servers(server: Path, monkeypatch) -> None:
    from nightskill import cli

    assert rt.repair_settings()["auto"] is False
    res = CliRunner().invoke(cli.app, ["failures", "--auto-repair", "on", "--per-day", "1"])
    assert res.exit_code == 0, res.output
    assert rt.repair_settings()["auto"] is True and rt.repair_settings()["per_day"] == 1
    monkeypatch.setenv("NIGHTSKILL_AUTO_REPAIR", "0")  # the environment wins
    assert rt.repair_settings()["auto"] is False


def test_noting_a_failure_never_hides_the_error(server: Path, monkeypatch) -> None:
    fail_with(monkeypatch, "element link 'Shipped' not found")

    def full_disk(*a: Any) -> int:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(rt, "note_failure", full_disk)
    said = call()
    assert said.startswith("element link 'Shipped' not found") and "nightskill repair crm" in said


def test_nightskill_failures_lists_the_broken_tools_with_their_fix(server: Path, monkeypatch) -> None:
    from nightskill import cli

    fail_with(monkeypatch, "element link 'Shipped' not found")
    call()
    call()
    res = CliRunner().invoke(cli.app, ["failures"], env={"COLUMNS": "250"})
    assert res.exit_code == 0, res.output
    assert "crm_filter_orders" in res.output and "2x" in res.output and "v4.2" in res.output
    assert "nightskill repair crm --tool crm_filter_orders" in res.output and "Self-repair: off" in res.output
    assert "No tool of todo failed" in CliRunner().invoke(cli.app, ["failures", "todo"]).output
    # doctor says so too, as a note
    out = io.StringIO()
    monkeypatch.setattr(cli, "console", Console(file=out, width=250))
    cli._failures_line()
    assert "1 tool broke in use in the last 7 days" in out.getvalue() and "nightskill failures" in out.getvalue()


def test_a_repaired_tool_counts_its_failures_from_none_again(server: Path, monkeypatch) -> None:
    fail_with(monkeypatch, "element link 'Shipped' not found")
    call()
    assert [f["tool"] for f in H.recent_failures("crm")] == ["crm_filter_orders"]
    monkeypatch.setattr(R, "out_dir", lambda name: server)
    R.forget_failures("crm", ["crm_filter_orders"])
    assert H.recent_failures("crm") == []
