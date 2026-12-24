"""The hub honours the people who teach it: credit in the index, a thank you on install, a leaderboard."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from nightskill import hub
from nightskill.cli import app as cli

ROOT = Path(__file__).resolve().parent.parent


def _app(tmp_path: Path, name: str = "todo") -> Path:
    dest = tmp_path / "outputs" / name
    shutil.copytree(ROOT / "outputs" / name, dest, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    return dest


def test_credit_adds_a_person_once_and_grows_their_tools(tmp_path: Path) -> None:
    d = _app(tmp_path)
    (d / hub.CONTRIBUTORS).unlink()
    hub.credit(d, "ada", ["todo_add"])
    hub.credit(d, "grace", ["todo_list"], note="TodoMVC 1.2")
    people = hub.credit(d, "Ada", ["todo_delete", "todo_add"])
    assert [p["github"] for p in people] == ["ada", "grace"]
    assert people[0]["tools"] == ["todo_add", "todo_delete"] and people[1]["note"] == "TodoMVC 1.2"
    assert hub.contributors(d) == people


def test_the_index_credits_each_tool_and_thanks_by_name(tmp_path: Path) -> None:
    d = _app(tmp_path)
    (d / hub.CONTRIBUTORS).unlink()
    hub.credit(d, "ada", ["todo_add", "todo_delete", "todo_list", "todo_mark_done"])
    hub.credit(d, "grace", ["todo_show_active"])
    [e] = hub.build_index(tmp_path / "outputs")["apps"]
    by = {t["name"]: t.get("by") for t in e["tools"]}
    assert by["todo_add"] == ["ada"] and by["todo_show_active"] == ["grace"] and by["todo_show_completed"] is None
    assert e["contributors"] == [{"github": "ada", "tools": 4}, {"github": "grace", "tools": 1}]
    assert hub.thanks(e) == ["@ada: 4 tools (todo_add, todo_mark_done, todo_delete, ...)",
                             "@grace: 1 tool (todo_show_active)"]


def test_every_hub_app_names_who_taught_it() -> None:
    index = json.loads((ROOT / "outputs" / hub.INDEX).read_text())
    for e in index["apps"]:
        assert e["contributors"], e["name"]
        assert all(t.get("by") for t in e["tools"]), e["name"]
    board = hub.leaderboard(index)
    assert board[0]["tools"] == sum(len(e["tools"]) for e in index["apps"] if board[0]["github"] in
                                    [c["github"] for c in e["contributors"]])


def test_publish_credits_the_person_and_keeps_earlier_contributors(tmp_path: Path) -> None:
    from tests.test_hub_publish import FakeGitHub

    upstream = tmp_path / "upstream"
    (upstream / "config").mkdir(parents=True)
    shutil.copy(ROOT / "config" / "apps.yaml", upstream / "config" / "apps.yaml")
    shutil.copytree(ROOT / "outputs" / "todo", upstream / "outputs" / "todo")
    mine = _app(tmp_path / "mine")
    (mine / hub.CONTRIBUTORS).unlink()
    gh = FakeGitHub(upstream)
    res = hub.publish("todo", mine, run=gh, workdir=tmp_path / "work")
    assert res["updated"]
    target = tmp_path / "work" / "hub" / "outputs" / "todo"
    names = [c["github"] for c in hub.contributors(target)]
    assert names == ["melih-unsal", "ada"]  # the hub's earlier contributor stays, the new one is added
    index = json.loads((tmp_path / "work" / "hub" / "outputs" / hub.INDEX).read_text())
    [e] = [x for x in index["apps"] if x["name"] == "todo"]
    assert {c["github"] for c in e["contributors"]} == {"melih-unsal", "ada"}
    pr = next(c for c in gh.calls if c[:3] == ["gh", "api", "repos/melih-unsal/nightskill/pulls"])
    assert "Contributed by @ada" in next(a for a in pr if a.startswith("body="))


def test_install_thanks_the_people_behind_the_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    d = _app(tmp_path)
    (d / hub.CONTRIBUTORS).unlink()
    hub.credit(d, "ada", ["todo_add", "todo_list"])
    (tmp_path / "outputs" / hub.INDEX).write_text(json.dumps(hub.build_index(tmp_path / "outputs")))
    monkeypatch.setattr(hub, "repo_outputs", lambda: tmp_path / "outputs")
    monkeypatch.setenv("NIGHTSKILL_CLAUDE_SKILLS_DIR", str(tmp_path / "skills"))
    monkeypatch.setenv("PATH", str(tmp_path))
    res = CliRunner().invoke(cli, ["install", "todo", "--agent", "claude", "--yes"])
    assert res.exit_code == 0, res.output
    assert "Thank you to the people who taught nightskill" in res.output
    assert "@ada: 2 tools (todo_add, todo_list)" in res.output
    res = CliRunner().invoke(cli, ["hub", "contributors"])
    assert res.exit_code == 0 and "@ada" in res.output


def test_the_hub_list_shows_whole_dates_in_a_narrow_terminal_and_no_cost_it_does_not_know(monkeypatch) -> None:
    monkeypatch.setenv("COLUMNS", "80")
    out = CliRunner().invoke(cli, ["hub"]).output
    apps = json.loads((ROOT / "outputs" / hub.INDEX).read_text())["apps"]
    assert all((a.get("verified_at") or a["learned_at"]) in out for a in apps)
    assert "$0.00" not in out  # an app that was only taught has no cost of a learning run
