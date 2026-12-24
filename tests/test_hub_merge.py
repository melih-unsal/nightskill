"""Two learned copies of the same app become one in the hub: every tool once, credit where it came from."""

from __future__ import annotations

import json
import py_compile
import shutil
from pathlib import Path

from typer.testing import CliRunner

from nightskill import hub, hub_merge
from nightskill.cli import app as cli
from nightskill.generation.specs import ToolSpec

ROOT = Path(__file__).resolve().parent.parent


def _copy(dest: Path, app: str = "todo") -> Path:
    shutil.copytree(ROOT / "outputs" / app, dest, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
                    dirs_exist_ok=True)
    return dest


def _another_run(folder: Path) -> Path:
    """The same app learned again: one tool under another name, one new tool, one tool changed."""
    path = folder / "mcp_server" / "tool_specs.json"
    specs = json.loads(path.read_text())
    renamed = specs.pop("todo_add")
    renamed["name"] = "todo_create_task"
    specs["todo_create_task"] = renamed
    for s in specs.values():  # its tests set up with the new name
        for case in s.get("tests", []):
            for call in case.get("setup", []):
                if call["tool"] == "todo_add":
                    call["tool"] = "todo_create_task"
    count = json.loads(json.dumps(specs["todo_list"]))
    count["name"] = "todo_items_left"
    count["description"] = "Read the items-left counter of the task list."
    count["steps"][-1]["source"] = "page"
    specs["todo_items_left"] = count
    specs["todo_show_completed"]["steps"][-1]["source"] = "page"  # the same name, other steps
    path.write_text(json.dumps(specs, indent=2))
    return folder


def test_combine_specs_keeps_every_tool_once() -> None:
    hub_specs = hub_merge.load_specs(ROOT / "outputs" / "todo")
    new = {n: ToolSpec.model_validate(s.model_dump()) for n, s in hub_specs.items()}
    res = hub_merge.combine_specs(hub_specs, new)
    assert set(res["tools"]) == set(hub_specs) and res["added"] == [] and res["replaced"] == []
    assert res["same"] == {n: n for n in hub_specs}
    assert all(len(t.tests) == len(hub_specs[n].tests) for n, t in res["tools"].items())  # no duplicated tests


def test_combine_renders_the_union_and_credits_the_new_copy(tmp_path: Path) -> None:
    mine = _copy(tmp_path / "hub" / "todo")
    other = _another_run(_copy(tmp_path / "other" / "todo"))
    res = hub_merge.combine(mine, other)
    assert res["added"] == ["todo_items_left"]
    assert res["same"]["todo_create_task"] == "todo_add"
    assert res["replaced"] == ["todo_show_completed"]
    assert "todo_add" in res["credit"] and "todo_create_task" not in res["credit"]
    specs = json.loads((mine / "mcp_server" / "tool_specs.json").read_text())
    assert "todo_create_task" not in specs and "todo_items_left" in specs and len(specs) == 7
    # setups that named the renamed tool call it by the hub's name
    setups = {c["tool"] for s in specs.values() for t in s["tests"] for c in t["setup"]}
    assert "todo_create_task" not in setups and "todo_add" in setups
    server = (mine / "mcp_server" / "server.py").read_text()
    assert "def todo_items_left(" in server and "def todo_create_task(" not in server
    py_compile.compile(str(mine / "mcp_server" / "server.py"), doraise=True)
    py_compile.compile(str(next((mine / "mcp_server" / "tests").glob("test_*.py"))), doraise=True)
    assert (mine / "skills" / "todo-items-left" / "SKILL.md").exists()
    assert len(list((mine / "skills").glob("*/SKILL.md"))) == 7
    assert "## Combined in the hub" in (mine / "report.md").read_text()
    assert hub.check(mine) == []


def test_publishing_an_app_the_hub_has_combines_it(tmp_path: Path) -> None:
    from tests.test_hub_publish import FakeGitHub

    upstream = tmp_path / "upstream"
    (upstream / "config").mkdir(parents=True)
    shutil.copy(ROOT / "config" / "apps.yaml", upstream / "config" / "apps.yaml")
    _copy(upstream / "outputs" / "todo")
    mine = _another_run(_copy(tmp_path / "mine" / "todo"))
    gh = FakeGitHub(upstream)
    res = hub.publish("todo", mine, run=gh, workdir=tmp_path / "work", combine=hub_merge.combine)
    assert res["updated"] and "1 new (todo_items_left)" in res["merged"]["summary"]
    assert res["tools"] == sorted(res["tools"]) and len(res["tools"]) == 7
    target = tmp_path / "work" / "hub" / "outputs" / "todo"
    people = {c["github"]: c["tools"] for c in hub.contributors(target)}
    assert "todo_add" in people["ada"] and "todo_create_task" not in people["ada"]
    index = json.loads((tmp_path / "work" / "hub" / "outputs" / hub.INDEX).read_text())
    [e] = [x for x in index["apps"] if x["name"] == "todo"]
    assert len(e["tools"]) == 7
    pr = next(c for c in gh.calls if c[:3] == ["gh", "api", "repos/melih-unsal/nightskill/pulls"])
    assert "Combined with the hub's copy: 1 new (todo_items_left)" in next(a for a in pr if a.startswith("body="))


def test_publishing_what_the_hub_already_has_opens_nothing(tmp_path: Path) -> None:
    """The same tools again gave a pull request with a line in the report and no tool in it."""
    from tests.test_hub_publish import FakeGitHub

    upstream = tmp_path / "upstream"
    _copy(upstream / "outputs" / "todo")
    mine = _copy(tmp_path / "mine" / "todo")
    names = sorted(hub_merge.load_specs(mine))
    hub.credit(upstream / "outputs" / "todo", "ada", names)
    gh = FakeGitHub(upstream)
    res = hub.publish("todo", mine, run=gh, workdir=tmp_path / "work", combine=hub_merge.combine)
    assert res["url"] == "" and res["tools"] == names and not res["updated"]
    assert not any(c[:2] == ["git", "push"] or "pulls" in " ".join(c) for c in gh.calls)
    # a person the hub does not name yet, or a tool that changed, is still a pull request
    other = FakeGitHub(upstream, login="grace")
    assert hub.publish("todo", mine, run=other, workdir=tmp_path / "work2", combine=hub_merge.combine)["url"]
    again = FakeGitHub(upstream)
    changed = _another_run(_copy(tmp_path / "changed" / "todo"))
    assert hub.publish("todo", changed, run=again, workdir=tmp_path / "work3", combine=hub_merge.combine)["url"]


def test_the_cli_combines_another_copy_into_yours(tmp_path: Path) -> None:
    from nightskill.config import get_settings

    _copy(get_settings().outputs_dir / "todo-combined")  # its own folder: other tests share the outputs dir
    other = _another_run(_copy(tmp_path / "other" / "todo"))
    res = CliRunner().invoke(cli, ["hub", "combine", "todo-combined", str(other)])
    assert res.exit_code == 0, res.output
    assert "1 new (todo_items_left)" in res.output and "7 tools now" in res.output
    res = CliRunner().invoke(cli, ["hub", "combine", "todo-combined", str(tmp_path)])
    assert res.exit_code == 1 and "not a learned app" in res.output
