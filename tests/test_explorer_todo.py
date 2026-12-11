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

MENUS = {"File": ["New", "Open...", "Quit"], "Edit": ["Copy", "Paste", "Preferences..."], "View": ["Zoom In", "Zoom Out"]}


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
    assert prio["menu 'Rows'"] == prio["menu item 'Chart...'"] == todo.PRIORITY["menu item"]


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
    dangerous = [{"element_id": "paste", "reason": "pastes unknown clipboard content"}] if "'Paste'" in text else []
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

    clicked = set(pool.drivers[0].clicks)
    # Every menu, every safe menu item and both tabs of the dialog the menus led to.
    assert {"File", "Edit", "View", "New", "Open...", "Copy", "Preferences...", "Zoom In", "Zoom Out", "General", "Advanced"} <= clicked
    # Never: Quit (dangerous by name), Paste (flagged by the model), OK (would apply settings).
    assert not clicked & {"Quit", "Paste", "OK"}

    async with get_engine().connect() as conn:
        rows = [r.payload for r in await conn.execute(
            select(events.c.payload).where(events.c.run_id == run["id"], events.c.type == "todo").order_by(events.c.id))]
        group = dict((await conn.execute(select(task_groups).where(task_groups.c.run_id == run["id"]))).first()._mapping)
    lefts = [p["left"] for p in rows]
    assert any(p["added"] for p in rows[1:])  # menus and the dialog added items: the list grew
    assert max(lefts) > lefts[0] and lefts[-1] == 0  # and it was worked down to nothing
    assert group["result"]["finish_reason"].startswith("objective reached")
    assert group["result"]["todo_left"] == []
