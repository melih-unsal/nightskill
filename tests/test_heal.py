"""Self-healing: `nightskill heal` tests the tools and repairs the broken ones, `schedule` runs it every day, and
`diff` shows what a repair changed."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from nightskill import heal as H
from nightskill.cli import app as cli

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ["todo_add", "todo_mark_done", "todo_delete", "todo_list"]


@pytest.fixture
def todo(tmp_path, monkeypatch) -> Path:
    from nightskill import safety

    shutil.copytree(ROOT / "outputs" / "todo", tmp_path / "todo", ignore=shutil.ignore_patterns("__pycache__"))
    d = tmp_path / "todo" / "mcp_server"
    monkeypatch.setattr(safety, "server_dir", lambda app: d if app == "todo" else (_ for _ in ()).throw(
        FileNotFoundError(f"no learned app {app!r} on this machine")))
    return d


# health ------------------------------------------------------------------------------------------------------


def test_a_test_name_names_its_tool() -> None:
    assert H.tool_of("test_todo_add_1", TOOLS) == "todo_add"
    assert H.tool_of("test_todo_mark_done_2", TOOLS) == "todo_mark_done"
    assert H.tool_of("test_other_1", TOOLS) is None


def test_a_tool_broken_in_a_setup_call_is_blamed_not_the_tool_tested() -> None:
    results = {
        "test_todo_add_1": {"passed": True, "message": ""},
        "test_todo_mark_done_1": {"passed": False, "message": "fastmcp.exceptions.ToolError: Error calling tool "
                                  "'todo_mark_done': click failed: element not found"},
        "test_todo_list_1": {"passed": False, "message": "fastmcp.exceptions.ToolError: Error calling tool "
                             "'todo_mark_done': click failed: element not found"},
        "test_todo_delete_1": {"passed": False, "message": "AssertionError: 'Buy milk' still in the list\nmore"},
    }
    h = H.summarize(results, TOOLS)
    assert h["ok"] is False and h["working"] == ["todo_add"]
    assert h["failing"] == {"todo_mark_done": "click failed: element not found",
                            "todo_delete": "AssertionError: 'Buy milk' still in the list"}
    assert h["untested"] == ["todo_list"] and h["blocked"] == ["todo_list"]


def test_tests_that_did_not_run_are_an_error_not_a_pass() -> None:
    h = H.summarize({"__error__": {"passed": False, "message": "ModuleNotFoundError: fastmcp"}}, TOOLS)
    assert h["ok"] is False and h["error"].startswith("ModuleNotFoundError") and h["untested"] == sorted(TOOLS)


def test_check_writes_health_json(todo, monkeypatch) -> None:
    async def fake(server_dir, url, **kw):
        assert url == "http://slot:7001"
        return {"test_todo_add_1": {"passed": True, "message": ""}}

    monkeypatch.setattr("nightskill.generation.testing.run_pytest", fake)
    h = H.check(todo, "http://slot:7001")
    saved = json.loads((todo / "health.json").read_text())
    assert saved == h and h["app"] == "todo" and h["working"] == ["todo_add"] and H.last_health(todo) == h


# the command ---------------------------------------------------------------------------------------------------


def _health(working, failing):
    return {"at": "2026-12-18T03:00:00", "app": "todo", "ok": not failing, "working": working, "failing": failing,
            "untested": [], "blocked": [], "tests": len(working) + len(failing), "error": "", "seconds": 1.0}


def test_heal_says_all_is_well(todo, monkeypatch) -> None:
    monkeypatch.setattr(H, "check", lambda d, url: _health(TOOLS, {}))
    monkeypatch.setattr("nightskill.generation.render.failures", lambda app: {})
    res = CliRunner().invoke(cli, ["heal", "todo"])
    assert res.exit_code == 0 and "All 4 tested tools of todo work" in res.output


def test_the_report_says_when_the_tools_were_last_verified(tmp_path) -> None:
    from nightskill.hub import _report_numbers

    report = tmp_path / "report.md"
    H.note_verified(tmp_path, "2026-12-20", 3, 3)  # an app without a report gets none
    assert not report.exists()
    report.write_text("# nightskill report: Todo\n\n- Run: `r1`  \n- Generated: 2026-12-01T10:00:00+00:00  \n\n## Verified tools\n")
    assert _report_numbers(report.read_text())["verified_at"] == "2026-12-01"
    H.note_verified(tmp_path, "2026-12-20", 3, 3)
    H.note_verified(tmp_path, "2026-12-24", 2, 3)
    text = report.read_text()
    assert text.count("- Last verified: ") == 1 and "2026-12-24 (2 of 3 tools passed their tests)" in text
    assert text.index("Generated") < text.index("Last verified") < text.index("## Verified tools")
    numbers = _report_numbers(text)
    assert (numbers["learned_at"], numbers["verified_at"]) == ("2026-12-01", "2026-12-24")


def test_heal_check_only_lists_the_broken_tools_and_repairs_nothing(todo, monkeypatch) -> None:
    import nightskill.cli as C

    monkeypatch.setattr(H, "check", lambda d, url: _health(["todo_add"], {"todo_delete": "click failed"}))
    monkeypatch.setattr("nightskill.generation.render.failures",
                        lambda app: {"todo_list": {"error": "element not found"}})
    monkeypatch.setattr(C, "_repair", lambda *a, **kw: pytest.fail("check-only repaired"))
    res = CliRunner().invoke(cli, ["heal", "todo", "--check-only"])
    assert res.exit_code == 1, res.output
    assert "2 broken: todo_list, todo_delete" in res.output and "nightskill heal todo" in res.output


def test_heal_repairs_what_failed_in_tests_and_for_agents(todo, monkeypatch) -> None:
    import nightskill.cli as C

    monkeypatch.setattr(H, "check", lambda d, url: _health(["todo_add"], {"todo_delete": "click failed"}))
    monkeypatch.setattr("nightskill.generation.render.failures",
                        lambda app: {"todo_list": {"error": "element not found"}})
    asked = {}
    monkeypatch.setattr(C, "_repair", lambda app_name, reasons, budget, *a, **kw: asked.update(app=app_name, reasons=reasons,
                                                                                         budget=budget))
    res = CliRunner().invoke(cli, ["heal", "todo", "--budget", "0.2"])
    assert res.exit_code == 0, res.output
    assert asked == {"app": "todo", "budget": 0.2,
                     "reasons": {"todo_list": "element not found", "todo_delete": "click failed"}}


def test_heal_without_a_sandbox_says_how_to_start_one(todo, monkeypatch) -> None:
    bad = _health([], {})
    bad["error"] = "ConnectError: connection refused"
    monkeypatch.setattr(H, "check", lambda d, url: bad)
    res = CliRunner().invoke(cli, ["heal", "todo"])
    assert res.exit_code != 0 and "did not run" in res.output and "--lite" in res.output


def test_heal_an_unknown_app(todo) -> None:
    res = CliRunner().invoke(cli, ["heal", "photoshop"])
    assert res.exit_code != 0 and "nightskill learn photoshop" in res.output


# history and diff -----------------------------------------------------------------------------------------------


def test_a_new_version_keeps_the_old_one_and_diff_shows_the_change(todo) -> None:
    old = json.loads((todo / "tool_specs.json").read_text())
    new = json.loads(json.dumps(old))
    new["todo_mark_done"]["steps"][0]["name"] = "Done {title}"
    new["todo_delete"]["description"] = "Remove one task."
    del new["todo_list"]
    new["todo_rename"] = {**old["todo_add"], "name": "todo_rename"}
    assert H.snapshot(todo, json.dumps(old)) is None  # the same tools: nothing kept
    kept = H.snapshot(todo, json.dumps(new))
    assert kept is not None and json.loads(kept.read_text()) == old and H.versions(todo) == [kept]
    (todo / "tool_specs.json").write_text(json.dumps(new))

    d = H.diff(old, new)
    assert d["added"] == ["todo_rename"] and d["removed"] == ["todo_list"]
    assert d["changed"]["todo_delete"] == ["description"]
    assert d["changed"]["todo_mark_done"][0].startswith("steps") and "Done {title}" in d["changed"]["todo_mark_done"][0]

    res = CliRunner().invoke(cli, ["diff", "todo"])
    assert res.exit_code == 0, res.output
    assert "+ todo_rename" in res.output and "- todo_list" in res.output and "~ todo_delete" in res.output


def test_render_keeps_the_earlier_tools(tmp_path) -> None:
    from nightskill.generation import render as R
    from nightskill.generation.specs import ToolSpec

    specs = json.loads((ROOT / "outputs" / "todo" / "mcp_server" / "tool_specs.json").read_text())
    tools = [ToolSpec(**s) for s in specs.values()]
    app = {"name": "todo", "title": "Tasks", "kind": "web", "url": "http://127.0.0.1:8090/"}
    R.render_server(app, tools, "run1", root=tmp_path)
    assert H.versions(tmp_path / "mcp_server") == []
    tools[0].description = "Add a task."
    R.render_server(app, tools, "run2", root=tmp_path)
    assert len(H.versions(tmp_path / "mcp_server")) == 1


def test_only_the_last_versions_are_kept(todo) -> None:
    for i in range(H.KEEP + 3):
        H.snapshot(todo, json.dumps({"v": i}))
        (todo / "tool_specs.json").write_text(json.dumps({"v": i}))
    assert len(H.versions(todo)) == H.KEEP


def test_diff_without_history(todo) -> None:
    res = CliRunner().invoke(cli, ["diff", "todo"])
    assert res.exit_code == 0 and "one version" in res.output


# schedule --------------------------------------------------------------------------------------------------------


def test_a_time_of_day() -> None:
    assert H.parse_time("03:00") == (3, 0) and H.parse_time("23:59") == (23, 59)
    for bad in ("3am", "24:00", "12:60"):
        with pytest.raises(ValueError):
            H.parse_time(bad)


def test_the_cron_line_and_the_windows_task(tmp_path) -> None:
    line = H.cron_line("todo", 3, 5, True, 0.3, tmp_path, tmp_path / "heal.log")
    assert line.startswith("5 3 * * * cd ") and "heal todo --lite --budget 0.3 --no-browser" in line
    assert line.endswith("# nightskill heal todo") and "NIGHTSKILL_NO_BROWSER=1" in line
    args = H.schtasks_args("todo", 3, 5, False, 0.3, tmp_path, tmp_path / "heal.log")
    assert args[:3] == ["schtasks", "/Create", "/F"] and "03:05" in args and "nightskill-heal-todo" in args


def test_installing_twice_keeps_one_line_and_remove_takes_it_away(monkeypatch) -> None:
    tab = {"text": "0 1 * * * backup.sh\n"}
    monkeypatch.setattr(H, "_crontab", lambda: tab["text"])
    monkeypatch.setattr(H, "_write_crontab", lambda text: tab.update(text=text))
    monkeypatch.setattr(H.os, "name", "posix")
    H.install_schedule("todo", "0 3 * * * heal # nightskill heal todo")
    H.install_schedule("todo", "5 4 * * * heal # nightskill heal todo")
    assert tab["text"] == "0 1 * * * backup.sh\n5 4 * * * heal # nightskill heal todo\n"
    assert H.remove_schedule("todo") and tab["text"] == "0 1 * * * backup.sh\n"
    assert not H.remove_schedule("todo")


def test_schedule_command(todo, monkeypatch) -> None:
    import nightskill.cli as C

    added = []
    monkeypatch.setattr(H, "install_schedule", lambda app, entry: added.append(entry) or "your crontab")
    monkeypatch.setattr(C.shutil, "which", lambda name: "/usr/bin/" + name)
    res = CliRunner().invoke(cli, ["schedule", "todo", "--at", "02:30", "--print"])
    assert res.exit_code == 0 and "30 2 * * *" in res.output and added == []
    res = CliRunner().invoke(cli, ["schedule", "todo", "--at", "02:30", "--lite", "--yes"])
    assert res.exit_code == 0, res.output
    assert "Added to your crontab" in res.output and "--lite" in added[0]
    res = CliRunner().invoke(cli, ["schedule", "todo", "--at", "2pm"])
    assert res.exit_code == 2 and "HH:MM" in res.output
    res = CliRunner().invoke(cli, ["schedule", "todo"], input="n\n")
    assert res.exit_code == 1 and len(added) == 1


def test_history_and_health_never_go_to_the_hub() -> None:
    from nightskill.hub import _SKIP, RUNTIME_FILES

    assert "history" in _SKIP and "health.json" in RUNTIME_FILES


def test_a_repair_marks_the_tools_working(todo) -> None:
    (todo / "health.json").write_text(json.dumps(_health(["todo_add"], {"todo_delete": "click failed"})))
    H.mark_repaired(todo, ["todo_delete"])
    h = H.last_health(todo)
    assert h["working"] == ["todo_add", "todo_delete"] and h["failing"] == {} and h["ok"] and h["repaired"] == ["todo_delete"]
    H.mark_repaired(tmp := todo / "nothing-here", ["x"])  # no health.json: nothing to do
    assert not tmp.exists()
