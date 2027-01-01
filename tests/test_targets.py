"""Learning what the user asks for: `learn -t TASK`, research before the first click, the first look."""

from __future__ import annotations

import io
from typing import Any

import pytest
from sqlalchemy import select

from nightskill.agents import orchestrator as orch
from nightskill.agents import research as rs
from nightskill.agents import runs as R
from nightskill.db.engine import get_engine
from nightskill.db.tables import events, runs, task_groups
from tests.test_explorer_todo import FakeEditor, Pool, narrow_explorer


def test_words_and_relevance_ignore_filler() -> None:
    assert rs.words("Send a message to the channel") == {"send", "message", "channel"}
    assert rs.relevant("menu item 'Copy'", ["copy text"])
    assert not rs.relevant("menu 'View'", ["copy text", "send messages"])
    assert rs.relevant("push button 'Messages'", ["send a message"])  # plural matches
    target = ["multiply two numbers and read the result"]
    assert not rs.relevant("Show the result of the entered calculation", target, strong=True)
    assert rs.relevant("Multiply two numbers", target, strong=True)
    assert rs.relevant("Recall a stored number from memory", ["store a number in memory and recall it"], strong=True)


@pytest.mark.parametrize("target,reached,ok", [
    ("crop an image", ["Crop an image"], True),
    ("resize an image to 800 pixels wide", ["resize the image to 800 pixels wide with Image > Scale"], True),
    ("add text on an image", ["crop an image"], False),
    ("set my status to lunch", ["set status"], False),
    ("set my status to lunch", ["status set to lunch"], True),
])
def test_a_target_is_reached_when_the_planner_says_so_in_its_words(target: str, reached: list[str], ok: bool) -> None:
    assert rs.is_reached(target, reached) is ok


def test_focus_builds_only_the_user_targets_else_adds_the_research_tasks() -> None:
    app = {"name": "gimp", "title": "GIMP", "goal": "Learn GIMP", "tool_hint": "open an image"}
    f = rs.focus(app, {"targets": ["crop an image", "add text"]})
    assert f["focused"] and f["tool_hint"] == "crop an image; add text"
    assert f["goal"].startswith("Learn to do exactly these tasks in GIMP")
    research = {"brief": {"targets": [{"name": "crop an image"}, {"name": "export a PNG"}]}}
    f = rs.focus(app, {"research": research})
    assert not f["focused"] and f["tool_hint"] == "open an image; crop an image; export a PNG"
    assert rs.focus(app, {})["tool_hint"] == "open an image"


def test_focus_lists_the_tasks_that_act_for_real_so_codegen_builds_them_untested() -> None:
    app = {"name": "chat", "title": "Chat"}
    research = {"brief": {"targets": [{"name": "delete a chat", "how": "Chat menu > Delete", "risky": True},
                                      {"name": "read a chat"}]}}
    f = rs.focus(app, {"targets": ["send a message to Ada", "read a chat", "delete a chat"], "research": research})
    assert f["outward"] == [{"name": "send a message to Ada", "how": ""},
                            {"name": "delete a chat", "how": "Chat menu > Delete"}]
    assert rs.focus(app, {"research": research})["outward"] == [{"name": "delete a chat", "how": "Chat menu > Delete"}]
    assert rs.focus(app, {})["outward"] == []


def test_the_planner_prompt_lists_targets_brief_and_first_look() -> None:
    from nightskill.prompts import render

    text = render("orchestrator", app="gimp", goal="g", tool_hint="t", l0="", l1="", graph="", history="", repair="",
                  remaining_usd=0.1, max_groups=3, tools="", iteration=2, todo_count=0, todo_open="", caps_count=0,
                  caps_open="", brief="GIMP: raster image editor.", home="The empty image window.",
                  targets=["crop an image", "add text"], unreached=["add text"], reached=["crop an image"], account=False)
    assert "GIMP: raster image editor." in text and "The empty image window." in text
    assert "- crop an image (reached)" in text and "- add text\n" in text
    assert "The user asked for these tasks ONLY" in text and "Reached so far: crop an image." in text
    plain = render("orchestrator", app="x", goal="g", tool_hint="t", l0="", l1="", graph="", history="", repair="",
                   remaining_usd=0.1, max_groups=3, tools="", iteration=1, todo_count=0, todo_open="", caps_count=0,
                   caps_open="", brief="", home="", targets=[], unreached=[], reached=[], account=False)
    assert "ONLY" not in plain and "research on the web" not in plain and "Exploring goes on by itself" in plain


def test_the_status_line_counts_targets_and_shows_research() -> None:
    from rich.console import Console

    from nightskill.progress import RunBar

    bar = RunBar(Console(file=io.StringIO()), 0.5, enabled=False)
    bar.on_event({"type": "research", "payload": {"phase": "step", "message": "search"}})
    assert bar.phase == "researching"
    bar.on_event({"type": "plan", "payload": {"groups": [], "targets": [{"name": "a", "reached": True},
                                                                         {"name": "b", "reached": False}]}})
    assert "targets 1/2" in bar.text()


def test_lite_prints_the_research_and_the_first_look() -> None:
    from rich.console import Console

    from nightskill.lite import Progress

    p = Progress(Console(file=io.StringIO()), "r1", 0.5, bar=False)
    line = p.line({"type": "research", "payload": {"phase": "done", "category": "team messenger", "searched": True,
                                                   "targets": [{"name": "send a message"}, {"name": "set [status]"}]}})
    assert "team messenger: 2 tasks from the web: send a message; set \\[status]" in line
    assert "first look" in p.line({"type": "home", "payload": {"screen": "A channel list"}})
    assert p.line({"type": "survey", "payload": {"phase": "step", "message": "menu Filters: 17 entries"}}) \
        == "[cyan]survey[/] menu Filters: 17 entries"
    line = p.line({"type": "survey", "payload": {"phase": "done", "opened": 63, "menus": 590, "greyed": 411,
                                                 "seconds": 243.0, "tasks": 55, "new_tasks": 17}})
    assert "63 menus opened, 590 entries (411 greyed out without a document) in 243.0 s; 55 tasks, 17" in line
    line = p.line({"type": "survey", "payload": {"phase": "done", "opened": 63, "menus": 590, "dialogs": 205,
                                                 "dialog_failed": 11, "dialog_seconds": 1176.9, "tasks": 63}})
    assert "; 205 dialogs opened and closed (11 would not open) in 1176.9 s; 63 tasks" in line
    line = p.line({"type": "plan", "payload": {"done": True, "groups": [], "targets": [{"name": "a", "reached": True}]}})
    assert "every target reached (targets reached 1/1)" in line


def test_learn_passes_targets_and_no_research_to_lite(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    from typer.testing import CliRunner

    from nightskill import cli, lite

    seen: dict[str, Any] = {}
    monkeypatch.setattr(cli, "_resolve_app", lambda name, **k: name)
    monkeypatch.setattr(cli, "_host_ready", lambda *a, **k: None)
    monkeypatch.setattr(cli, "_ok_to_use_screen", lambda *a, **k: False)

    def fake_run(app_name, opts, console):  # noqa: ANN001, ARG001
        seen.update(app=app_name, targets=opts.targets, research=opts.research)
        return {"status": "done", "app": app_name, "outputs": str(tmp_path)}

    monkeypatch.setattr(lite, "run_lite", fake_run)
    f = tmp_path / "tasks.txt"
    f.write_text("crop an image\n")
    res = CliRunner().invoke(cli.app, ["learn", "gimp", "--lite", "-t", "add text", "--targets-file", str(f),
                                       "--no-research", "--no-browser"])
    assert res.exit_code == 0, res.output
    assert seen == {"app": "gimp", "targets": ["add text", "crop an image"], "research": False}


# A whole focused run on the fake editor ---------------------------------------------------------------


def _png() -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (64, 40), "white").save(buf, format="PNG")
    return buf.getvalue()


class PngEditor(FakeEditor):
    async def screenshot(self) -> bytes:
        return _png()


class PngPool(Pool):
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def acquire(self, *, run_id, agent_id, group_id=None, platform="linux"):  # noqa: ANN001, ARG002
        from nightskill.sandbox.pool import Slot

        d = PngEditor()
        self.drivers.append(d)
        yield Slot(name="slot1", index=1, api_url="http://fake", vnc_url="http://fake/vnc"), d


@pytest.mark.db
async def test_a_focused_run_researches_looks_plans_its_targets_and_ends_when_they_are_reached(db, fake_llm, monkeypatch):
    pool = PngPool()
    monkeypatch.setattr(orch, "get_pool", lambda: pool)
    import nightskill.config as config
    import nightskill.generation.pipeline as pipeline

    generated: list[str] = []

    async def no_generation(run_id, app_name, only=None, e2e=None):  # noqa: ANN001, ARG001
        generated.append(app_name)
        return {"verified": 0, "failed": 0, "tools": []}

    monkeypatch.setattr(pipeline, "generate_for_run", no_generation)
    settings = config.get_settings()
    monkeypatch.setattr(type(settings), "action_delay_s", 0.0, raising=False)
    real_settings = config.get_settings
    monkeypatch.setattr(orch, "get_settings", lambda: real_settings().model_copy(update={"research": True}))
    real_get_app = config.get_app
    editor = {"name": "editor", "title": "Editor", "kind": "desktop", "goal": "Learn typing", "launch": "true"}
    monkeypatch.setattr(orch, "get_app", lambda name: editor if name == "editor" else real_get_app(name))
    monkeypatch.setattr(R, "get_app", lambda name: editor if name == "editor" else real_get_app(name))

    fake_llm.answers["researcher"] = rs.AppBrief(
        summary="A text editor.", category="text editor", features=["editing"],
        targets=[rs.Target(name="copy text", how="Edit > Copy"), rs.Target(name="share online", risky=True)],
        avoid=["Share Online"], start="type a line of sample text")
    fake_llm.answers["home_reader"] = orch.HomeLook(screen="An editor with File, Edit and View menus.",
                                                    starts=["copy text: the Edit menu"], order=["copy text"])
    prompts: list[str] = []

    def planner(messages, schema):  # noqa: ANN001, ARG001
        prompts.append(str(messages[-1].content))
        if len(prompts) == 1:
            return orch.Plan(rationale="the target", groups=[
                orch.GroupPlan(key="A", title="Copy text", objective="Copy text with Edit > Copy", tools=["click", "key"],
                               max_steps=10)])
        # The group "Copy text" reached its objective: that target is reached without the planner saying so. The
        # planner reports the other one (learned on the way).
        return orch.Plan(rationale="paste is done too", reached=["Paste the text"], groups=[
            orch.GroupPlan(key="B", title="Explore View", objective="Open View", tools=["click"])])

    fake_llm.answers["orchestrator"] = planner
    fake_llm.answers["task_explorer"] = narrow_explorer  # tasks of the user get their own role, not "explorer"

    run = await R.create_run("editor", budget_usd=0.3, targets=["copy text", "paste text"])
    assert run["goal"].startswith("Learn to do exactly these tasks in Editor")
    assert run["settings"]["targets"] == ["copy text", "paste text"]
    assert await R.execute_run(run["id"]) == {"status": "done"}

    assert fake_llm.calls[:2] == ["researcher", "home_reader"]  # before any plan
    assert "A text editor." in prompts[0] and "An editor with File, Edit and View menus." in prompts[0]
    assert "The user asked for these tasks ONLY" in prompts[0] and "- copy text\n" in prompts[0]
    assert "- copy text (reached)" in prompts[1] and "- paste text\n" in prompts[1]
    assert len(prompts) == 2 and generated == ["editor"]  # every target reached: no group B
    async with get_engine().connect() as conn:
        groups = [dict(r._mapping) for r in await conn.execute(
            select(task_groups).where(task_groups.c.run_id == run["id"]))]
        kinds = [r.type for r in await conn.execute(select(events.c.type).where(events.c.run_id == run["id"]))]
        row = (await conn.execute(select(runs).where(runs.c.id == run["id"]))).first()
    assert [g["title"] for g in groups if not g["title"].startswith("Unexplored")] == ["Copy text"]
    assert not any("View" in g["title"] for g in groups)  # nothing outside the target
    assert all("Never complete these in this app" in g["objective"] and "Share Online" in g["objective"] for g in groups)
    # the first look said nothing about what a fresh copy needs, so the research's "start" leads every group
    # content to edit, not an empty document; the first look's step only when the app opens no files
    assert all(g["objective"].startswith("First, unless a file with content is already open: open the sample file")
               and "photo.png (a picture)" in g["objective"]
               and "Only when the app opens no files: type a line of sample text" in g["objective"] for g in groups)
    assert "Before the tasks: type a line of sample text" in prompts[0]
    assert "explorer" not in fake_llm.calls
    assert all(g["budget"]["wanted"] == ["copy text", "paste text"] for g in groups)  # the group knows the tasks
    # the planner asked for click and key only: a task keeps every action tool (typing finds things)
    assert all({"click", "key", "type", "finish"} <= set(g["tools"]) for g in groups)
    assert "research" in kinds and "home" in kinds
    assert row.settings["research"]["brief"]["category"] == "text editor"
    assert row.settings["home"]["starts"] == ["copy text: the Edit menu"]


@pytest.mark.db
async def test_groups_that_did_nothing_reached_nothing(db, fake_llm) -> None:
    run = await R.create_run("calculator", budget_usd=0.1, research=False, targets=["add two numbers"])
    fake_llm.answers["orchestrator"] = orch.Plan(rationale="done", done=True, reached=["add two numbers"])
    blank = {"key": "A", "title": "Numbers", "status": "done", "steps": 0, "finish_reason": "explored every reachable screen"}
    config = {"configurable": {"thread_id": run["id"]}}
    out = await orch.plan({**R.initial_state(run), "iteration": 1, "history": [blank]}, config)
    assert not out.get("reached")
    out = await orch.plan({**R.initial_state(run), "iteration": 1, "history": [{**blank, "steps": 3}]}, config)
    assert out["reached"] == ["add two numbers"]


@pytest.mark.db
async def test_a_run_without_research_goes_straight_to_planning(db, fake_llm, monkeypatch):
    run = await R.create_run("calculator", budget_usd=0.1, research=False)
    state = R.initial_state(run)
    assert state["no_research"] is True
    out = await orch.research_node({**state}, {})
    assert out == {"brief": "", "home": "", "avoid": []} and fake_llm.calls == []


async def test_the_first_look_waits_for_the_splash_screen_to_go() -> None:
    """GIMP shows a splash screen for half a minute: the first look reads the window that comes after it."""
    from types import SimpleNamespace

    def snap(*names: str) -> SimpleNamespace:
        items = [SimpleNamespace(role="menu", name=n) for n in names]
        return SimpleNamespace(actionable=lambda: items, texts=[])

    shots = [snap(), snap(), snap("File"), snap("File", "Edit", "Image"), snap("File", "Edit", "Image")]

    class Driver:
        calls = 0

        async def snapshot(self):  # noqa: ANN202
            self.calls += 1
            return shots[min(self.calls, len(shots)) - 1]

    d = Driver()
    got = await orch._settled(d, wait_s=5, every_s=0)
    assert [e.name for e in got.actionable()] == ["File", "Edit", "Image"] and d.calls == 5
    stuck = Driver()
    shots_empty = shots[:1]
    shots[:] = shots_empty
    assert (await orch._settled(stuck, wait_s=0.05, every_s=0.01)).actionable() == []


@pytest.mark.db
async def test_targets_done_on_the_way_count_as_reached(db):
    """A GIMP group flipped and rotated the image, then ran out of steps in the Scale dialog: flip and rotate are
    reached; 'Scale Image...' only opened a dialog, and a failed click did nothing."""
    from sqlalchemy import insert

    def action(role: str, name: str, ok: bool = True) -> dict[str, Any]:
        return {"run_id": "r-pass", "type": "action", "payload": {"ok": ok, "target": {"role": role, "name": name}}}

    async with get_engine().begin() as conn:
        await conn.execute(insert(events), [
            action("menu item", "Flip Horizontally"), action("menu item", "Rotate 90\u00b0 clockwise"),
            action("menu item", "Scale Image..."), action("push button", "Export", ok=False),
            action("menu", "Image"), {"run_id": "other", "type": "action",
                                      "payload": {"ok": True, "target": {"role": "menu item", "name": "Export As..."}}}])
    got = await orch._done_in_passing("r-pass", ["flip the image horizontally", "rotate the image 90 degrees",
                                                 "scale the image", "export the image as png"])
    assert got == ["flip the image horizontally", "rotate the image 90 degrees"]
    assert await orch._done_in_passing("r-pass", []) == []


def test_words_every_target_shares_do_not_make_a_control_relevant() -> None:
    """In GIMP every target says 'image', and so does the app's name: 'Flatten Image' is not about scaling, and
    'Duplicate the image' is not a capability of 'scale the image'."""
    targets = ["flip the image horizontally", "rotate the image 90 degrees", "scale the image", "export the image as png"]
    generic = rs.generic_words(targets, "GNU Image Manipulation Program")
    assert "image" in generic and "scale" not in generic
    assert not rs.relevant("menu item 'Flatten Image'", ["scale the image"], ignore=generic)
    assert not rs.relevant("Duplicate the image", ["scale the image"], strong=True, ignore=generic)
    assert rs.relevant("menu item 'Scale Image...'", ["scale the image"], ignore=generic)
    assert rs.relevant("Export the image as a PNG file", ["export the image as png"], strong=True, ignore=generic)
    # a target made only of generic words still matches on them
    assert rs.relevant("New image", ["image"], ignore={"image"})
    assert rs.generic_words(["scale the image"]) == set()


def test_a_group_for_several_targets_does_not_reach_them_by_its_title():
    """A GIMP group 'Flip, rotate and scale an image' said 'objective reached' after it only scaled the image."""
    wanted = ["flip the image horizontally", "rotate the image 90 degrees", "scale the image"]
    done = {"status": "done", "finish_reason": "objective reached (flip, rotate and scale were performed)"}
    several = [{**done, "title": "Flip, rotate and scale an image via the Image menu"}]
    assert orch.reached_by_groups(several, wanted, []) == []
    one = [{**done, "title": "Scale the image via Image > Scale Image"}]
    assert orch.reached_by_groups(one, wanted, ["flip it horizontally"]) == ["flip it horizontally", "scale the image"]
    stuck = [{"status": "done", "finish_reason": "step budget (20) used", "title": "Scale the image"}]
    assert orch.reached_by_groups(stuck, wanted, []) == []


def _lite_learn(monkeypatch: pytest.MonkeyPatch, tmp_path, ask: bool) -> dict[str, Any]:
    from nightskill import cli, lite

    seen: dict[str, Any] = {}
    monkeypatch.setattr(cli, "_resolve_app", lambda name, **k: name)
    monkeypatch.setattr(cli, "_host_ready", lambda *a, **k: None)
    monkeypatch.setattr(cli, "_ok_to_use_screen", lambda *a, **k: False)
    monkeypatch.setattr(cli, "_interactive", lambda: ask)

    def fake_run(app_name, opts, console):  # noqa: ANN001, ARG001
        seen.update(app=app_name, targets=opts.targets, research=opts.research)
        return {"status": "done", "app": app_name, "outputs": str(tmp_path)}

    monkeypatch.setattr(lite, "run_lite", fake_run)
    return seen


def test_learn_asks_what_to_learn_when_no_target_is_given(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    from typer.testing import CliRunner

    from nightskill import cli

    seen = _lite_learn(monkeypatch, tmp_path, ask=True)
    res = CliRunner().invoke(cli.app, ["learn", "gimp", "--lite", "--no-research", "--no-browser"],
                             input="crop an image\n- add text; Crop an image\n\n")
    assert res.exit_code == 0, res.output
    assert "anything in particular" in res.output and "only these 2" in res.output
    assert seen["targets"] == ["crop an image", "add text"]
    # Enter at once: the whole app, as before
    res = CliRunner().invoke(cli.app, ["learn", "gimp", "--lite", "--no-research", "--no-browser"], input="\n")
    assert res.exit_code == 0 and seen["targets"] == [] and "whole app" in res.output


def test_learn_does_not_ask_with_targets_yes_or_without_a_terminal(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    from typer.testing import CliRunner

    from nightskill import cli

    seen = _lite_learn(monkeypatch, tmp_path, ask=True)
    res = CliRunner().invoke(cli.app, ["learn", "gimp", "--lite", "--no-research", "--no-browser", "-t", "add text"])
    assert res.exit_code == 0 and "anything in particular" not in res.output and seen["targets"] == ["add text"]
    res = CliRunner().invoke(cli.app, ["learn", "gimp", "--lite", "--no-research", "--no-browser", "--yes"])
    assert res.exit_code == 0 and "anything in particular" not in res.output and seen["targets"] == []
    _lite_learn(monkeypatch, tmp_path, ask=False)
    res = CliRunner().invoke(cli.app, ["learn", "gimp", "--lite", "--no-research", "--no-browser"])
    assert res.exit_code == 0 and "anything in particular" not in res.output


def _no_search_keys(monkeypatch: pytest.MonkeyPatch, tmp_path) -> Any:
    env = tmp_path / ".env"
    monkeypatch.setenv("NIGHTSKILL_ENV_FILE", str(env))
    for var in ("NIGHTSKILL_SEARCH_PROVIDER", "TAVILY_API_KEY", "BRAVE_API_KEY", "BRAVE_SEARCH_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    return env


def test_learn_asks_for_a_tavily_key_and_saves_it(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    import getpass
    import os

    from typer.testing import CliRunner

    from nightskill import cli
    from nightskill import search as web

    seen = _lite_learn(monkeypatch, tmp_path, ask=True)
    env = _no_search_keys(monkeypatch, tmp_path)
    monkeypatch.setattr(getpass, "getpass", lambda prompt="": "tvly-test-key")
    checked = []
    monkeypatch.setattr(web, "check_key", lambda name, key, client=None: checked.append((name, key)) or (True, "key works"))
    res = CliRunner().invoke(cli.app, ["learn", "gimp", "--lite", "--no-browser", "-t", "crop"])
    assert res.exit_code == 0, res.output
    assert "No Tavily key found" in res.output and "1000 free searches" in res.output
    assert checked == [("tavily", "tvly-test-key")]
    assert "TAVILY_API_KEY=" in env.read_text() and os.environ["TAVILY_API_KEY"] == "tvly-test-key"
    assert seen["research"] is True
    monkeypatch.delenv("TAVILY_API_KEY")


def test_learn_goes_on_without_a_tavily_key(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    import getpass

    from typer.testing import CliRunner

    from nightskill import cli

    _lite_learn(monkeypatch, tmp_path, ask=True)
    env = _no_search_keys(monkeypatch, tmp_path)
    monkeypatch.setattr(getpass, "getpass", lambda prompt="": "")
    res = CliRunner().invoke(cli.app, ["learn", "gimp", "--lite", "--no-browser", "-t", "crop"])
    assert res.exit_code == 0 and "Going on with DuckDuckGo" in res.output and not env.exists()
    # a key found, a provider chosen or --no-research: no question
    for extra, var in ((["-t", "crop"], ("TAVILY_API_KEY", "x")), (["-t", "crop"], ("NIGHTSKILL_SEARCH_PROVIDER", "duckduckgo")),
                       (["-t", "crop", "--no-research"], None)):
        if var:
            monkeypatch.setenv(*var)
        res = CliRunner().invoke(cli.app, ["learn", "gimp", "--lite", "--no-browser", *extra])
        assert res.exit_code == 0 and "No Tavily key found" not in res.output
        if var:
            monkeypatch.delenv(var[0])


class _ReachDriver:
    def __init__(self, errors: list[str]) -> None:
        self.errors, self.launches = errors, 0

    async def launch(self, app, keep=False):  # noqa: ANN001, ARG002
        self.launches += 1

    async def page_status(self):  # noqa: ANN202
        return {"url": "chrome-error://chromewebdata/", "title": "", "text": "",
                "load_error": self.errors[min(self.launches, len(self.errors)) - 1]}


def _reach_pool(monkeypatch, driver: _ReachDriver) -> None:
    from contextlib import asynccontextmanager
    from types import SimpleNamespace

    class Pool:
        @asynccontextmanager
        async def acquire(self, **kw):  # noqa: ANN003, ARG002
            yield SimpleNamespace(name="slot1", vnc_url=""), driver

    monkeypatch.setattr(orch, "get_pool", lambda: Pool())
    monkeypatch.setattr(orch, "REACH_RETRY_S", 0)


async def test_a_web_app_whose_host_does_not_resolve_stops_before_planning(monkeypatch) -> None:
    d = _ReachDriver(["net::ERR_NAME_NOT_RESOLVED at http://todoapp/"])
    _reach_pool(monkeypatch, d)
    with pytest.raises(orch.AppUnreachable) as err:
        await orch.check_reachable("r1", {"name": "todo", "kind": "web", "url": "http://todoapp/"})
    assert str(err.value).startswith("http://todoapp/ cannot be reached: its host name does not resolve")
    assert d.launches == 2  # tried again once, for a server that is still starting


@pytest.mark.parametrize("error", ["", "net::ERR_TIMED_OUT", "net::ERR_CONNECTION_RESET"])
async def test_a_page_that_loads_or_fails_for_a_moment_goes_on_to_planning(monkeypatch, error: str) -> None:
    _reach_pool(monkeypatch, _ReachDriver([error]))
    await orch.check_reachable("r1", {"name": "site", "kind": "web", "url": "https://example.com/"})


async def test_a_server_that_was_starting_goes_on_to_planning(monkeypatch) -> None:
    d = _ReachDriver(["net::ERR_CONNECTION_REFUSED", ""])
    _reach_pool(monkeypatch, d)
    await orch.check_reachable("r1", {"name": "site", "kind": "web", "url": "http://127.0.0.1:9/"})
    assert d.launches == 2


async def test_a_desktop_app_that_tells_nothing_about_its_window_stops_before_planning(monkeypatch) -> None:
    class Driver:
        said = "App 'xfig' did not appear on the accessibility bus. The app cannot be read: its window 'Xfig' is open"

        async def launch(self, app: dict) -> None:  # noqa: ARG002
            raise RuntimeError(self.said)

    _reach_pool(monkeypatch, d := Driver())
    with pytest.raises(orch.AppUnreachable, match="cannot learn xfig.*accessibility"):
        await orch.check_reachable("r1", {"name": "xfig", "kind": "desktop"})
    d.said = "exited with code 1"  # it may start the next time: the groups try again
    await orch.check_reachable("r1", {"name": "xfig", "kind": "desktop"})


@pytest.mark.db
async def test_an_unreachable_app_fails_the_run_without_a_plan(db, fake_llm, monkeypatch) -> None:
    from nightskill.config import load_apps_config

    apps = {**load_apps_config(), "gone": {"name": "gone", "title": "Gone", "kind": "web", "url": "http://gone.invalid/"}}
    monkeypatch.setattr(orch, "get_app", lambda name: apps[name])
    _reach_pool(monkeypatch, _ReachDriver(["net::ERR_NAME_NOT_RESOLVED"]))
    run = await R.create_run("calculator", budget_usd=0.1)
    state = {**R.initial_state(run), "app": "gone"}
    with pytest.raises(orch.AppUnreachable):
        await orch.research_node(state, {})
    assert fake_llm.calls == []  # no research, no first look, no plan


# Supporting tasks: what the user's tasks need first or after ----------------------------------------------------


@pytest.mark.db
async def test_a_send_task_gets_the_contact_search_and_the_planner_learns_both(db, fake_llm, monkeypatch) -> None:
    """"Message my wife" needs the search that finds she is saved as "Canim Karicigim": with no supporting task from
    the model, a task that reaches a person still gets it, the planner sees it and the run's settings keep it."""
    run = await R.create_run("calculator", budget_usd=0.2, research=False, targets=["send a message to my wife"])
    state = R.initial_state(run)
    out = await orch.research_node({**state}, {})
    assert fake_llm.calls == ["task_planner"]
    assert out["support"] == ["find a contact or chat by part of its name and list the matches with their full names"]
    async with get_engine().connect() as conn:
        row = (await conn.execute(select(runs).where(runs.c.id == run["id"]))).first()
        kinds = [r.type for r in await conn.execute(select(events.c.type).where(events.c.run_id == run["id"]))]
    assert row.settings["support"][0]["serves"] == "send a message to my wife" and "support" in kinds
    # A restart does not plan them again.
    assert "support" not in await orch.research_node({**state, **out}, {})

    prompts: list[str] = []

    def planner(messages, schema):  # noqa: ANN001, ARG001
        prompts.append(str(messages[-1].content))
        return orch.Plan(rationale="both", groups=[orch.GroupPlan(key="A", title="Find a contact", objective="search",
                                                                  tools=["click"])])

    fake_llm.answers["orchestrator"] = planner
    await orch.plan({**state, **out, "iteration": 0}, {"configurable": {"thread_id": run["id"]}})
    assert "- send a message to my wife\n" in prompts[0]
    assert "- find a contact or chat by part of its name and list the matches with their full names (supporting" in prompts[0]
    async with get_engine().connect() as conn:
        groups = [dict(r._mapping) for r in await conn.execute(
            select(task_groups).where(task_groups.c.run_id == run["id"]))]
    assert groups[0]["budget"]["wanted"] == ["send a message to my wife", out["support"][0]]


@pytest.mark.db
async def test_supporting_tasks_from_the_model_skip_sends_and_tasks_already_asked(db, fake_llm) -> None:
    fake_llm.answers["task_planner"] = orch.Support(tasks=[
        orch.SupportTask(name="open an image from a file path", serves="invert the colors", why="the user names a file"),
        orch.SupportTask(name="Invert the colors", serves="invert the colors"),  # already a task
        orch.SupportTask(name="send the image to Ada", serves="invert the colors"),  # sends: never a supporting task
        orch.SupportTask(name="read the image size", serves="scale the image", why="scale needs the size"),
    ])
    run = await R.create_run("calculator", budget_usd=0.2, research=False,
                             targets=["invert the colors", "scale the image"])
    got = await orch.supporting_tasks(run["id"], "gimp", {"title": "GIMP"}, ["invert the colors", "scale the image"])
    assert [g["name"] for g in got] == ["open an image from a file path", "read the image size"]
    assert got[1] == {"name": "read the image size", "serves": "scale the image", "why": "scale needs the size"}


def test_the_supporting_tasks_are_built_and_chained() -> None:
    from nightskill.prompts import render

    app = {"name": "gimp", "title": "GIMP"}
    support = [{"name": "open an image from a file path", "serves": "invert the colors", "why": "the user names it"}]
    f = rs.focus(app, {"targets": ["invert the colors"], "support": support})
    assert f["targets"] == ["invert the colors", "open an image from a file path"]
    assert f["tool_hint"] == "invert the colors; open an image from a file path" and f["support"] == support
    assert rs.focus(app, {"support": support})["support"] == []  # no tasks of the user: nothing to support
    text = render("codegen_context", app="gimp", title="GIMP", tool_hint=f["tool_hint"], knowledge="", skills="",
                  screens="", edges="", results="", app_prefix="gimp", outward=[], account=False, support=f["support"],
                  samples="- /tmp/nightskill-samples/photo.png: a picture", start="Open or create an image first.")
    assert "- open an image from a file path (for: invert the colors): the user names it" in text
    # GIMP opens with no image: tests of edits set up with the open tool, or their tool acts on nothing
    assert "is not ready for its tasks: Open or create an image first." in text and "starts with `setup` calls" in text
    assert "Call gimp_find_contact first" in text and "/tmp/nightskill-samples/photo.png" in text
    plan = render("task_planner", app="gimp", title="GIMP", targets=["invert the colors"], brief="", account=True,
                  limit=4)
    assert "- invert the colors" in plan and "only open, search and read" in plan


def test_sample_files_are_a_colorful_photo_and_a_text_file(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    from PIL import Image

    from nightskill import samples

    monkeypatch.setattr(samples.tempfile, "gettempdir", lambda: str(tmp_path))
    d = samples.ensure()
    img = Image.open(d / samples.PHOTO).convert("RGB")
    assert img.size == (640, 400) and len(img.getcolors(maxcolors=1 << 20) or []) > 50  # not one color: every edit shows
    (d / samples.PHOTO).write_bytes(b"exported over")
    (d / "result.png").write_bytes(b"an earlier export")
    samples.ensure()  # an export over the photo is undone before the next launch, and what was saved is gone
    assert sorted(p.name for p in d.iterdir()) == [samples.NOTES, samples.PHOTO, samples.SOUND]
    assert Image.open(d / samples.PHOTO).size == (640, 400)
    assert str(d / samples.PHOTO) in samples.describe() and (d / samples.NOTES).read_text().startswith("Shopping")
