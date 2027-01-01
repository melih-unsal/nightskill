"""The explorer's todo list: it grows when menus and dialogs show new items, shrinks as items are
tried, and keeps the agent exploring after a narrow plan (or an early `finish`) ran out."""

from contextlib import asynccontextmanager

import pytest
from sqlalchemy import select

from nightskill.agents import orchestrator as orch
from nightskill.agents import runs as R
from nightskill.agents import todo
from nightskill.agents.subagent import ExplorerDecision, GroupSummary, PlannedAction
from nightskill.db.engine import get_engine
from nightskill.db.tables import events, task_groups
from nightskill.drivers.base import Action, ActionResult, Element, Snapshot, UIDriver, resolve_selector
from nightskill.sandbox.pool import Slot

MENUS = {"File": ["New", "Open...", "Quit"], "Edit": ["Copy", "Share Online", "Preferences..."], "View": ["Zoom In", "Zoom Out"]}


def el(name: str, role: str, path: str, states: list[str] | None = None) -> Element:
    return Element(id=name.lower().replace(" ", "_").replace(".", ""), role=role, name=name, actions=["click"], path=path,
                   states=states or [], bbox=(10, 10, 30, 20))


# Unit tests --------------------------------------------------------------------------------------


def test_screen_items_pick_menus_first_and_skip_what_should_not_be_clicked():
    snap = Snapshot(app="x", driver="fake", window_title="W", windows=["W"], elements=[
        el("Save", "push button", "0.5"), el("Edit", "menu", "0.1"), el("Quit", "menu item", "0.2"),
        el("OK", "push button", "0.3"), el("Close Window", "menu item", "0.4"), el("Advanced", "page tab", "0.6"),
        Element(id="t", role="text", name="Body", actions=["click"], path="0.7"),
        Element(id="u", role="push button", name="", actions=["click"], path="0.8"),
        el("Edit", "menu", "1.1"),  # the same menu twice (menu bar under an open menu): one item
    ])
    items = todo.screen_items(snap, "h1", dangerous=lambda e: "quit" in e.name.lower())
    assert [i["describe"] for i in items] == ["menu 'Edit'", "page tab 'Advanced'", "push button 'Save'"]
    assert all(i["h"] == "h1" for i in items)


def test_a_submenu_ranks_with_the_items_of_its_menu():
    snap = Snapshot(app="x", driver="fake", window_title="W", windows=["W"], elements=[
        el("Insert", "menu", "0.3"), el("Rows", "menu", "0.3.0"), el("Chart...", "menu item", "0.3.1"), el("Data", "menu", "0.4"),
    ])
    prio = {i["describe"]: i["prio"] for i in todo.screen_items(snap, "h", dangerous=lambda e: False)}
    assert prio["menu 'Insert'"] == prio["menu 'Data'"] == 0
    assert prio["menu 'Rows' in Insert"] == prio["menu item 'Chart...' in Insert"] == todo.PRIORITY["menu item"]


def test_merge_and_prune_track_what_is_left():
    a = {"key": "menu|Edit", "h": "h1", "describe": "menu 'Edit'", "prio": 0}
    b = {"key": "menu item|Copy", "h": "h2", "describe": "menu item 'Copy'", "prio": 2}
    lst, added = todo.merge([], [a], done=set())
    lst, added2 = todo.merge(lst, [a, b], done=set())
    assert (added, added2, len(lst)) == (1, 1, 2)
    left, removed = todo.prune(lst, done={"menu|Edit"}, tries={"menu item|Copy": 1})
    assert left == [b] and removed == 1
    left, removed = todo.prune(left, done=set(), tries={"menu item|Copy": todo.MAX_TRIES})
    assert left == [] and removed == 1
    assert todo.action_key({"kind": "click", "selector": {"role": "menu", "name": "Edit", "path": "9"}}) == "menu|Edit"
    assert todo.action_key({"kind": "key", "keys": "Escape"}) is None


# A whole run on a fake editor --------------------------------------------------------------------


class FakeEditor(UIDriver):
    """Menu bar with three menus; Edit > Preferences... opens a dialog with two tabs."""

    name = "fake"

    def __init__(self) -> None:
        self.menu: str | None = None
        self.dialog = False
        self.tab = "General"
        self.clicks: list[str] = []

    async def launch(self, app):  # noqa: ANN001, ARG002
        self.menu, self.dialog, self.tab = None, False, "General"

    async def snapshot(self) -> Snapshot:
        if self.dialog:
            els = [el("General", "page tab", "1.0", ["selected"] if self.tab == "General" else []),
                   el("Advanced", "page tab", "1.1", ["selected"] if self.tab == "Advanced" else []),
                   el("OK", "push button", "1.2"), el("Cancel", "push button", "1.3")]
            return Snapshot(app="editor", driver="fake", window_title="Preferences", windows=["Preferences"], elements=els,
                            texts=[f"{self.tab} settings"])
        els = [el(m, "menu", f"0.{i}") for i, m in enumerate(MENUS)]
        els.append(Element(id="doc", role="text", name="Document", actions=["click"], path="0.9", states=["editable"]))
        if self.menu:
            els += [el(item, "menu item", f"0.{list(MENUS).index(self.menu)}.{j}") for j, item in enumerate(MENUS[self.menu])]
        return Snapshot(app="editor", driver="fake", window_title="Editor", windows=["Editor"], elements=els, texts=["Editor"])

    async def act(self, action: Action) -> ActionResult:
        if action.kind == "key":
            if (action.keys or "").lower() == "escape":
                self.dialog, self.menu = (False, self.menu) if self.dialog else (False, None)
            return ActionResult(ok=True)
        snap = await self.snapshot()
        e = snap.by_id(action.element_id) if action.element_id else resolve_selector(snap.elements, action.selector or {})
        if e is None:
            return ActionResult(ok=False, error="element not found")
        self.clicks.append(e.name)
        if e.role == "menu":
            self.menu = None if self.menu == e.name else e.name
        elif e.role == "menu item":
            self.menu = None
            self.dialog = e.name == "Preferences..."
        elif e.role == "page tab":
            self.tab = e.name
        elif e.name in ("OK", "Cancel"):
            self.dialog = False
        return ActionResult(ok=True, target=e, point=e.center)

    async def screenshot(self) -> bytes:
        return b"\x89PNG fake"

    async def reset(self, hard: bool = False) -> None:  # noqa: ARG002
        await self.launch({})


class Pool:
    def __init__(self) -> None:
        self.drivers: list[FakeEditor] = []

    @asynccontextmanager
    async def acquire(self, *, run_id, agent_id, group_id=None, platform="linux"):  # noqa: ANN001, ARG002
        d = FakeEditor()
        self.drivers.append(d)
        yield Slot(name="slot1", index=1, api_url="http://fake", vnc_url="http://fake/vnc"), d


def narrow_explorer(messages, schema):  # noqa: ANN001
    """Like a small model with a narrow objective: it declares victory on the main screen at once."""
    if schema is GroupSummary:
        return GroupSummary(summary="explored the editor")
    text = str(messages[-1].content)
    dangerous = [{"element_id": "share_online", "reason": "publishes the document online"}] if "'Share Online'" in text else []
    plan = [PlannedAction(tool="finish", reason="typing works")] if "Current screen" in text and "Editor" in text else []
    return ExplorerDecision(state_name="screen", state_summary="a screen", dangerous=dangerous, plan=plan)


@pytest.mark.db
async def test_the_todo_list_drives_exploration_past_a_narrow_plan(db, fake_llm, monkeypatch):
    pool = Pool()
    monkeypatch.setattr(orch, "get_pool", lambda: pool)
    import nightskill.generation.pipeline as pipeline

    async def no_generation(run_id, app_name, only=None, e2e=None):  # noqa: ANN001, ARG001
        return {"verified": 0, "failed": 0, "tools": []}

    monkeypatch.setattr(pipeline, "generate_for_run", no_generation)
    from nightskill.config import get_settings

    monkeypatch.setattr(type(get_settings()), "action_delay_s", 0.0, raising=False)
    import nightskill.config as config

    real_get_app = config.get_app
    editor = {"name": "editor", "title": "Editor", "kind": "desktop", "goal": "Learn typing", "launch": "true"}
    monkeypatch.setattr(orch, "get_app", lambda name: editor if name == "editor" else real_get_app(name))
    monkeypatch.setattr(R, "get_app", lambda name: editor if name == "editor" else real_get_app(name), raising=False)
    calls = {"n": 0}

    def one_group(messages, schema):  # noqa: ANN001, ARG001
        calls["n"] += 1
        if calls["n"] > 1:
            return orch.Plan(rationale="enough", done=True)
        return orch.Plan(rationale="one group", groups=[
            orch.GroupPlan(key="A", title="Typing", objective="Learn typing in the document", tools=["click", "key"], max_steps=40)])

    fake_llm.answers["orchestrator"] = one_group
    fake_llm.answers["explorer"] = narrow_explorer

    run = await R.create_run("editor", budget_usd=0.2)
    assert await R.execute_run(run["id"]) == {"status": "done"}

    clicked = set(pool.drivers[1].clicks)  # the first one only opens the app, to see whether it can be read
    # Every menu, every safe menu item and both tabs of the dialog the menus led to.
    assert {"File", "Edit", "View", "New", "Open...", "Copy", "Preferences...", "Zoom In", "Zoom Out", "General", "Advanced"} <= clicked
    # Never: Quit (dangerous by name), Share Online (flagged by the model, it leaves the sandbox), OK (would apply settings).
    assert not clicked & {"Quit", "Share Online", "OK"}

    async with get_engine().connect() as conn:
        rows = [r.payload for r in await conn.execute(
            select(events.c.payload).where(events.c.run_id == run["id"], events.c.type == "todo").order_by(events.c.id))]
        group = dict((await conn.execute(select(task_groups).where(task_groups.c.run_id == run["id"]))).first()._mapping)
    lefts = [p["left"] for p in rows]
    assert any(p["added"] for p in rows[1:])  # menus and the dialog added items: the list grew
    assert max(lefts) > lefts[0] and lefts[-1] == 0  # and it was worked down to nothing
    assert group["result"]["finish_reason"].startswith("objective reached")
    assert group["result"]["todo_left"] == []


# What may be dangerous, menus, effects ------------------------------------------------------------


def test_opening_something_is_never_dangerous():
    from nightskill.agents.safety import can_be_dangerous

    assert not can_be_dangerous("menu", "File")  # "it holds Quit" is no reason to never open it
    assert not can_be_dangerous("menu item", "Preferences")
    assert not can_be_dangerous("menu item", "Save As...")
    assert not can_be_dangerous("text", "Name")
    assert not can_be_dangerous("page tab", "Advanced")
    # The model's flag counts only where the control may leave the sandbox or end the session: clearing or
    # discarding the scratch copy is a feature to learn, not a danger.
    assert not can_be_dangerous("push button", "Discard")
    assert not can_be_dangerous("push button", "Clear")
    assert not can_be_dangerous("push button", "Accept")
    assert not can_be_dangerous("menu", "Format")  # a menu of Writer, not formatting a disk
    assert can_be_dangerous("menu item", "Send Feedback")
    assert can_be_dangerous("push button", "Print")
    assert can_be_dangerous("menu item", "Format Drive")
    # Editing the scratch text is what the tools are built from, even all of it at once.
    assert not can_be_dangerous("push button", "Replace All")
    assert not can_be_dangerous("check box", "Replace all in:")
    assert not can_be_dangerous("menu item", "Select All")
    assert can_be_dangerous("menu item", "Quit")
    assert can_be_dangerous("menu", "Delete all")  # a hard danger whatever the role


def test_an_open_menu_is_closed_before_another_menu_title_is_clicked():
    from nightskill.agents.subagent import menus_to_close, open_menus

    closed = Snapshot(app="x", driver="fake", window_title="W", windows=["W"],
                      elements=[el("File", "menu", "0.0"), el("Edit", "menu", "0.1")])
    assert open_menus(closed) == [] and menus_to_close(closed, "menu", "Edit") == 0
    file_open = Snapshot(app="x", driver="fake", window_title="W", windows=["W"], elements=[
        el("File", "menu", "0.0"), el("Edit", "menu", "0.1"), el("Recent", "menu", "0.0.3"),
        el("New", "menu item", "0.0.0"), el("a.txt", "menu item", "0.0.3.0")])
    assert [m.name for m in open_menus(file_open)] == ["File", "Recent"]
    assert menus_to_close(file_open, "menu", "Edit") == 2  # the submenu, then File
    assert menus_to_close(file_open, "menu", "File") == 2  # clicking an open title would close it
    assert menus_to_close(file_open, "menu", "Recent", "0.0.3") == 1  # inside File: only Recent itself
    assert menus_to_close(file_open, "push button", "Save") == 0


def test_an_effect_names_the_controls_a_menu_showed():
    from nightskill.agents.subagent import _effect_line

    line = _effect_line("Editor", True, "no visible change", ["menu 'File'"], ["menu 'File'", "menu item 'New'", "menu item 'Open...'"])
    assert "showed menu item 'New', menu item 'Open...'" in line and "no visible change" not in line
    assert _effect_line("Editor", False, "no visible change", ["menu 'File'"], ["menu 'File'"]) == "no visible change"
    assert "closed 1 controls" in _effect_line("Editor", True, "no visible change", ["menu 'File'", "menu item 'New'"], ["menu 'File'"])


@pytest.mark.db
async def test_a_performed_action_keeps_its_edge_when_flagged_later(db):
    from nightskill.agents import graph_store

    click = {"kind": "click", "selector": {"role": "push button", "name": "Replace"}}
    await graph_store.add_edge("ed", "h1", "h2", click, "k1", "click push button 'Replace' -> text changed", {}, "r")
    await graph_store.mark_dangerous("ed", "h1", "k1", click, "rewrites the document", "r")
    menu = {"kind": "click", "selector": {"role": "menu", "name": "File"}}
    await graph_store.mark_dangerous("ed", "h1", "k2", menu, "the File menu holds Quit", "r")
    edges = {e["action_key"]: e for e in await graph_store.all_edges("ed")}
    assert edges["k1"]["description"].startswith("click push button 'Replace'") and not edges["k1"]["dangerous"]
    assert "menu|File" not in await todo.done_keys("ed")  # a stale flag on a menu does not hide it
    assert await graph_store.path_to_states("ed", "h1", {"h2"})


# Exploring until the app's todo list is done ------------------------------------------------------


def _editor_world(monkeypatch, fake_llm, name: str) -> Pool:
    pool = Pool()
    monkeypatch.setattr(orch, "get_pool", lambda: pool)
    import nightskill.config as config
    import nightskill.generation.pipeline as pipeline
    from nightskill.config import get_settings

    async def no_generation(run_id, app_name, only=None, e2e=None):  # noqa: ANN001, ARG001
        return {"verified": 0, "failed": 0, "tools": []}

    monkeypatch.setattr(pipeline, "generate_for_run", no_generation)
    monkeypatch.setattr(type(get_settings()), "action_delay_s", 0.0, raising=False)
    real_get_app = config.get_app
    editor = {"name": name, "title": "Editor", "kind": "desktop", "goal": "Learn typing", "launch": "true"}
    monkeypatch.setattr(orch, "get_app", lambda n: editor if n == name else real_get_app(n))
    monkeypatch.setattr(R, "get_app", lambda n: editor if n == name else real_get_app(n), raising=False)
    fake_llm.answers["explorer"] = narrow_explorer
    return pool


@pytest.mark.db
async def test_the_run_goes_on_while_the_apps_todo_list_has_items(db, fake_llm, monkeypatch):
    pool = _editor_world(monkeypatch, fake_llm, "editor2")
    plans = {"n": 0}

    def short_then_done(messages, schema):  # noqa: ANN001, ARG001
        plans["n"] += 1  # one short group, then the planner thinks the goal is covered
        if plans["n"] > 1:
            return orch.Plan(rationale="typing is covered", done=True)
        return orch.Plan(rationale="one group", groups=[
            orch.GroupPlan(key="A", title="Typing", objective="Learn typing", tools=["click", "key"], max_steps=5)])

    fake_llm.answers["orchestrator"] = short_then_done
    run = await R.create_run("editor2", budget_usd=0.5)
    assert await R.execute_run(run["id"]) == {"status": "done"}

    async with get_engine().connect() as conn:
        groups = [dict(r._mapping) for r in await conn.execute(
            select(task_groups).where(task_groups.c.run_id == run["id"]).order_by(task_groups.c.created_at))]
    assert groups[0]["result"]["steps"] == 5 and groups[0]["result"]["todo_left"]  # it ran out of steps
    later = groups[1:]
    assert later and all(g["title"].startswith("Unexplored: ") and g["targets"] for g in later)
    clicked = {c for d in pool.drivers for c in d.clicks}
    assert {"File", "Edit", "View", "New", "Open...", "Copy", "Preferences...", "Zoom In", "Zoom Out", "Advanced"} <= clicked
    assert not clicked & {"Quit", "Share Online", "OK"}
    assert await todo.open_items("editor2") == []


@pytest.mark.db
async def test_near_the_budget_the_run_asks_and_can_finish_with_what_it_learned(db, fake_llm, monkeypatch):
    import asyncio

    from nightskill import control
    from nightskill.drivers.statehash import state_hash

    _editor_world(monkeypatch, fake_llm, "editor3")
    fake_llm.answers["orchestrator"] = orch.Plan(rationale="explore", groups=[
        orch.GroupPlan(key="A", title="Menus", objective="Open the menus", tools=["click", "key"], max_steps=10)])
    start = await FakeEditor().snapshot()
    await todo.remember("editor3", todo.screen_items(start, state_hash(start), lambda e: False), "Editor", "earlier-run")

    run = await R.create_run("editor3", budget_usd=0.005)  # less than the reserve generation keeps: nothing to explore with
    task = asyncio.create_task(R.execute_run(run["id"]))
    asked = None
    for _ in range(200):
        await asyncio.sleep(0.05)
        async with get_engine().connect() as conn:
            asked = (await conn.execute(select(events.c.payload).where(
                events.c.run_id == run["id"], events.c.type == "budget_reached"))).scalar_one_or_none()
        if asked:
            break
    assert asked and asked["todo_left"] == 3 and "menu 'File'" in asked["next"]
    assert (await orch._run_row(run["id"]))["status"] == "paused"

    await control.wrap_up(run["id"])  # "Finish with what it learned"
    assert await asyncio.wait_for(task, 20) == {"status": "done"}
    async with get_engine().connect() as conn:
        n_groups = len(list(await conn.execute(select(task_groups.c.id).where(task_groups.c.run_id == run["id"]))))
    assert n_groups == 0  # no exploring past the budget


@pytest.mark.db
async def test_a_ticked_option_gets_one_more_decision_on_the_same_screen(db, monkeypatch):
    import nightskill.agents.subagent as SA

    asked: list[str] = []

    async def decide(state, rt, tried, todo_text):  # noqa: ANN001, ARG001
        asked.append(state["cur_hash"])
        return None, 1

    async def nowhere(state, rt, tried_map, tracking):  # noqa: ANN001, ARG001
        return {}

    async def no(run_id):  # noqa: ANN001, ARG001
        return False

    monkeypatch.setattr(SA, "_llm_decide", decide)
    monkeypatch.setattr(SA, "_navigation", nowhere)
    monkeypatch.setattr(SA.control, "wrapping_up", no)
    snap = Snapshot(app="ed", driver="atspi", elements=[el("Replace all in:", "check box", "0.1")], window_title="Find and Replace")
    tracking = {"todo": [], "todo_tries": {}}
    tick = {"action": {"kind": "click", "selector": {"role": "check box", "name": "Replace all in:"}}, "key": "k1"}
    state = {"app": "ed", "run_id": "r", "cur_hash": "h1", "group": {"id": "g", "budget": {}}, "max_steps": 9,
             "decided": ["h1"], "last_action": tick}
    out = await SA._choose(state, None, snap, tracking)
    assert asked == ["h1"]  # the option changed what Replace does: the model looks again
    await SA._choose({**state, "decided": out["decided"]}, None, snap, tracking)
    assert asked == ["h1"]  # once per toggle, not on every step
    await SA._choose({**state, "last_action": {**tick, "action": {"kind": "click", "selector": {"role": "push button"}}}},
                     None, snap, tracking)
    assert asked == ["h1"]  # a plain button on a decided screen does not ask again


def test_a_planned_action_finds_its_control_again_after_the_ids_shift():
    from nightskill.agents.subagent import _to_action

    def page(extra: list[Element]) -> Snapshot:
        box = lambda i, n, p: Element(id=i, role="textbox", name=n, actions=["click"], path=p, bbox=(1, 1, 9, 9))  # noqa: E731
        return Snapshot(app="r", driver="browser", platform="web", window_title="T", windows=["T"],
                        elements=extra + [box(f"e{len(extra)}", "Regular expression", "0.1"),
                                          Element(id=f"e{len(extra) + 1}", role="button", name="Copy", actions=["click"],
                                                  path="0.2", bbox=(1, 1, 9, 9))])

    planned = page([])
    item = {"tool": "type", "element_id": "e0", "text": "a+"}
    _, el0, err = _to_action(item, planned)
    assert err is None and el0 is not None
    item["selector"] = el0.selector()  # what the explorer stores when it queues the plan
    later = page([Element(id="e0", role="link", name="Docs", actions=["click"], path="0.0", bbox=(1, 1, 9, 9))])
    action, el1, err = _to_action(item, later)
    assert err is None and el1 is not None and el1.name == "Regular expression" and action.element_id == "e1"
    gone = page([])
    gone.elements = [e for e in gone.elements if e.role != "textbox"]
    assert _to_action(item, gone)[2] is not None  # never falls back to whatever now has the old id


def _crate_page(crate: str, versions: list[str], keywords: list[str]) -> Snapshot:
    """A crates.io crate page: tabs, a version list and keyword links, all made from the crate's data."""
    els = [el("Readme", "tab", "body0/main0/nav0/a0"), el("Dependencies", "tab", "body0/main0/nav0/a1"),
           el("Log in with GitHub", "button", "body0/header0/button2"), el("Browse All Crates", "link", "body0/header0/a1")]
    els += [el(v, "link", f"body0/main0/aside0/ul0/li{i}/a0") for i, v in enumerate(versions)]
    els += [el(k, "link", f"body0/main0/div1/ul0/li{i}/a0") for i, k in enumerate(keywords)]
    els.append(el("0 Tags", "link", "body0/main0/div2/a0"))
    return Snapshot(app="crates", driver="browser", platform="web", window_title=f"{crate} - crates.io", elements=els)


def test_web_lists_and_data_named_controls_are_one_item_across_pages():
    """Every crate page brings new versions and keywords: they must not grow the todo list page after page."""
    a = _crate_page("serde", ["1.0.230, published Dec 1, 2026", "1.0.229, published Nov 2, 2026", "1.0.228, published Oct 9, 2026"],
                    ["# serde", "# serialization", "# no_std"])
    b = _crate_page("tokio", ["1.48.0, published Nov 20, 2026", "1.47.1, published Aug 1, 2026", "1.47.0, published Jul 25, 2026"],
                    ["# async", "# io", "# non-blocking"])
    items_a = todo.screen_items(a, "ha", dangerous=lambda e: False)
    items_b = todo.screen_items(b, "hb", dangerous=lambda e: False)
    keys_a = {i["key"] for i in items_a}
    # one item per list, not one per entry; tabs and navigation stay items of their own
    assert len([k for k in keys_a if "|list:" in k]) == 2
    assert {"tab|Readme", "tab|Dependencies", "link|Browse All Crates"} <= keys_a
    # the second crate page adds nothing new
    todo_list, _ = todo.merge(items_a, items_a, done=set())
    _, added = todo.merge(todo_list, items_b, done=set())
    assert added == 0
    # data comes after the controls
    prio = {i["key"]: i["prio"] for i in items_a}
    assert max(prio[k] for k in keys_a if "|list:" in k or "|data:" in k) > prio["link|Browse All Crates"]
    # clicking one version on one page covers the version lists of all crate pages
    click = {"kind": "click", "selector": {"role": "link", "name": "1.47.1, published Aug 1, 2026",
                                           "path": "body0/main0/aside0/ul0/li1/a0"}}
    left, _ = todo.prune(items_b, done=todo.action_keys(click), tries={})
    assert not [i for i in left if "aside0/ul0" in i["key"]]
    # and the item is found on a page by its list
    version_item = next(i for i in items_a if "aside0/ul0" in i["key"])
    assert todo.find(b, version_item) is not None


def test_desktop_buttons_named_with_digits_stay_controls():
    snap = Snapshot(app="calc", driver="atspi", platform="linux", window_title="Calculator",
                    elements=[el(str(d), "push button", f"0.1.{d}") for d in range(10)])
    keys = {i["key"] for i in todo.screen_items(snap, "h", dangerous=lambda e: False)}
    assert "push button|7" in keys and len(keys) == 10


async def test_a_round_that_only_finds_new_items_is_progress(monkeypatch):
    # A round that opened no listed item but found new menus and screens must not end exploring: on
    # galculator one such round found 32 new items and the run stopped with most of its budget left.
    states = [{"hash": "a"}]

    async def all_states(app):  # noqa: ANN001, ARG001
        return states

    monkeypatch.setattr(orch.graph_store, "all_states", all_states)
    before = await orch._progress("x", 5, [{"key": "menu|A"}])
    states.append({"hash": "b"})
    assert await orch._progress("x", 5, [{"key": "menu|A"}, {"key": "menu|B"}]) > before
    assert await orch._progress("x", 5, [{"key": "menu|A"}]) > before  # a new screen alone counts too
    states.pop()
    assert await orch._progress("x", 5, [{"key": "menu|A"}]) == before  # nothing new: stalled


async def test_exploring_stops_after_two_rounds_without_progress(monkeypatch):
    # One round that reached nothing new (a modal in front, a lost group) is not the end: on GIMP a
    # single such round stopped a run with 379 items open. Two in a row are.
    def returning(value):  # noqa: ANN001, ANN202
        async def f(*a, **k):  # noqa: ANN002, ANN003, ARG001
            return value
        return f

    asked: list[int] = []

    async def ask(run_id, items):  # noqa: ANN001, ARG001
        asked.append(len(items))
        return False

    monkeypatch.setattr(orch, "get_app", lambda n: {"name": n, "goal": "learn it", "title": "App"})
    monkeypatch.setattr(orch, "_run_row", returning({"settings": {}, "budget_usd": 0.0, "cost_usd": 0.0}))
    monkeypatch.setattr(orch.control, "wrapping_up", returning(False))
    monkeypatch.setattr(orch.todo, "done_keys", returning({"a", "b"}))
    monkeypatch.setattr(orch.todo, "open_items", returning([{"key": "menu|X", "describe": "open X"}]))
    monkeypatch.setattr(orch, "_progress", returning(7))
    monkeypatch.setattr(orch, "_untried_capabilities", returning([]))
    monkeypatch.setattr(orch, "ask_to_continue", ask)
    state = {"run_id": "r", "app": "a", "iteration": 3, "open_before": 7}

    out = await orch.plan({**state, "stalled": 0}, {})
    assert out["plan_done"] and asked == [1]  # one stalled round: it goes on (here to the budget question)
    out = await orch.plan({**state, "stalled": 1}, {})
    assert out["plan_done"] and asked == [1]  # the second in a row: stop before anything else
    await orch.plan({**state, "open_before": 6, "stalled": 1}, {})
    assert asked == [1, 1]  # progress resets the count


def test_an_explorer_that_keeps_doing_the_same_thing_is_told_and_then_stopped():
    # OpenRocket: the explorer clicked "Nose Cone" then "Edit" 20 times, each time sure the next one would open the
    # dialog. Key presses repeat on purpose (Down, Down, Down to a tree row) and are never counted.
    from nightskill.agents import subagent as sa

    loop = ["click push button 'Nose Cone' -> a part was added", "click push button 'Edit' -> no visible change"] * 5
    assert sa.going_round(loop) == "click push button 'Nose Cone' and click push button 'Edit'"
    assert sa.going_round(loop[:-1]) is None  # not 10 actions yet
    assert sa.going_round(["press Down -> row 2"] * 12) is None
    assert sa.going_round([*loop[:8], "click push button 'OK' -> closed", "click push button 'Edit' -> x"]) is None
    note = sa.repeat_note(loop[:6])
    assert "click push button 'Nose Cone' (3 times)" in note and "Do not do it again" in note
    assert sa.repeat_note(loop[:4]) == "" and sa.repeat_note(["press Down -> x"] * 6) == ""


def test_what_lies_behind_an_open_window_waits_until_it_is_closed():
    from nightskill.agents.subagent import _todo_here, in_front
    from nightskill.drivers.in_the_way import left_alone

    def button(name: str, window: str) -> Element:
        return el(name, "push button", "0").model_copy(update={"window": window})

    main, box = "Vault", "Create a new vault"
    snap = Snapshot(app="x", driver="fake", window_title=box, windows=[main, box],
                    elements=[button("Import", main), button("Settings", main), button("Advanced", box)])
    front = in_front(left_alone({"text": box, "buttons": ["Continue"]}, "it has a field to fill in"))
    assert front == box and in_front("element not found") == ""
    tracking = {"todo": todo.screen_items(snap, "h", dangerous=lambda e: False), "todo_tries": {}, "todo_nav": {}}
    assert _todo_here(snap, "h", tracking, front)["element_id"] == "advanced"
    tracking["todo"] = [i for i in tracking["todo"] if "Advanced" not in i["key"]]
    assert _todo_here(snap, "h", tracking, front) is None and "push button|Import" not in tracking["todo_tries"]
    snap.windows, snap.elements = [main], [e for e in snap.elements if e.window == main]
    assert _todo_here(snap, "h2", tracking, front)["element_id"] == "import"  # the window is closed: the way is free
