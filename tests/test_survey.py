"""The survey (agents/survey.py): every menu opened once and written down with its route, the research's tasks
merged with it so nothing reaches the todo list twice, and explorers opening a deep menu entry by its route."""

from __future__ import annotations

from contextlib import asynccontextmanager

import pytest
from sqlalchemy import select

from nightskill.agents import survey, todo
from nightskill.agents.subagent import _todo_here
from nightskill.db.engine import get_engine
from nightskill.db.tables import app_todo
from nightskill.drivers.base import ActionResult, Element, Snapshot, UIDriver

# A menu bar as GTK2 shows it: a submenu's entries are in the tree only while it is open. Tuples are submenus,
# a name ending in "!" is greyed out until a picture is open.
TREE = {
    "File": ["New", "Open...", ("Open Recent", ["Document History"]), "Quit"],
    "Edit": ["Undo", "Preferences..."],
    "Image": [("Transform", ["Flip Horizontally"]), "Scale Image...!"],
    "Layer": [("Transform", ["Flip Horizontally"]), "New Layer...!"],
    "Filters": ["Repeat Last!", ("Blur", ["Gaussian Blur...!", "Pixelize...!"]), ("Enhance", ["Sharpen...!"])],
}


MAIN = "GNU Image Manipulation Program"
STUBBORN = {"Sharpen": "Cancel", "Pixelize": "nothing"}  # dialogs Escape does not close: with Cancel, or never


class MenuApp(UIDriver):
    """An entry ending in "..." opens a dialog window with a field; Escape closes it (but see STUBBORN)."""

    name = "fake"

    def __init__(self) -> None:
        self.open: list[int] = []  # indexes of the open menus, from the menu bar down
        self.picture = False
        self.dialog: str | None = None
        self.clicks: list[str] = []
        self.launches: list[str] = []

    async def launch(self, app):  # noqa: ANN001
        self.open, self.dialog, self.picture = [], None, " " in str(app.get("launch", "")).strip()
        self.launches.append(app.get("launch", ""))

    async def close(self) -> None:
        return None

    async def reset(self) -> None:
        self.open = []

    async def screenshot(self) -> bytes:
        return b"png"

    def _entries(self, items, path: str, depth: int) -> list[Element]:  # noqa: ANN001
        out = []
        for j, it in enumerate(items):
            sub = isinstance(it, tuple)
            name = it[0] if sub else it
            grey = name.endswith("!") and not self.picture
            p = f"{path}.{j}"
            out.append(Element(id=f"e{p}", role="menu" if sub else "menu item", name=name.rstrip("!"), path=p,
                               actions=["click"], states=["insensitive"] if grey else []))
            if sub and len(self.open) > depth and self.open[depth] == j:
                out += self._entries(it[1], p, depth + 1)
        return out

    async def snapshot(self) -> Snapshot:
        els = [Element(id="bar", role="menu bar", name="", path="0", window=MAIN)]
        for i, (top, items) in enumerate(TREE.items()):
            els.append(Element(id=f"m{i}", role="menu", name=top, path=f"0.{i}", actions=["click"], window=MAIN))
            if self.open and self.open[0] == i:
                els += self._entries(items, f"0.{i}", 1)
        windows = [MAIN]
        if self.dialog:
            windows.append(self.dialog)
            els += [Element(id="d1", role="spin button", name="Radius", value="1.5", path="1.0", actions=["click"],
                            window=self.dialog),
                    Element(id="d2", role="push button", name="Cancel", path="1.1", actions=["click"], window=self.dialog)]
        return Snapshot(app="gimp", driver="fake", window_title=self.dialog or MAIN, windows=windows, elements=els)

    async def act(self, action):  # noqa: ANN001
        if action.kind == "key" and action.keys == "Escape":
            if self.dialog and self.dialog not in STUBBORN:
                self.dialog = None
            self.open = self.open[:-1]
            return ActionResult(ok=True)
        el = next(e for e in (await self.snapshot()).elements if e.id == action.element_id)
        self.clicks.append(el.name)
        if el.name == "Cancel" and STUBBORN.get(self.dialog or "") != "nothing":
            self.dialog = None
        elif el.role == "menu" and "insensitive" not in el.states:
            idx = [int(x) for x in el.path.split(".")[1:]]
            self.open = idx if len(idx) == 1 else self.open[: len(idx) - 1] + [idx[-1]]
        elif el.role == "menu item" and el.name.endswith("...") and "insensitive" not in el.states:
            self.open, self.dialog = [], el.name[:-3]
        elif el.role == "menu item":
            self.open = []
        return ActionResult(ok=True)


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(survey, "SETTLE_S", 0)
    monkeypatch.setattr(survey, "POLL_S", 0)
    monkeypatch.setattr(survey, "DIALOG_WAIT_S", 0.05)
    monkeypatch.setattr(survey, "CLOSE_WAIT_S", 0.05)


async def test_the_sweep_opens_each_dialog_once_records_it_and_leaves_the_app_as_it_was():
    app = MenuApp()
    app.picture = True
    s = await survey.crawl(app)
    entries = survey.dialog_entries(s)
    assert [e.route[-1] for e in entries] == ["Open...", "Preferences...", "Scale Image...", "New Layer...",
                                              "Gaussian Blur...", "Pixelize...", "Sharpen..."]
    seen = []

    async def record(before, action, after):  # noqa: ANN001
        seen.append((before.window_title, action.selector["name"], after.window_title))

    relaunched = []

    async def relaunch():  # noqa: ANN202
        relaunched.append(1)
        await app.launch({"launch": "gimp photo.png"})
        return await app.snapshot()

    dialogs, failed = await survey.sweep(app, entries, record=record, relaunch=relaunch)
    by_name = {d.route[-1]: d for d in dialogs}
    assert list(by_name) == [e.route[-1] for e in entries]
    assert by_name["Gaussian Blur..."].window == "Gaussian Blur"
    assert by_name["Gaussian Blur..."].controls == ["spin button 'Radius' = 1.5", "push button 'Cancel'"]
    assert (MAIN, "Blur", MAIN) in seen and (MAIN, "Gaussian Blur...", "Gaussian Blur") in seen
    assert failed == 1 and len(relaunched) == 1  # Pixelize would not close; Sharpen closed with Cancel
    assert app.dialog is None and app.open == []
    assert "Cancel" in app.clicks and "Repeat Last" not in app.clicks and "Undo" not in app.clicks
    risky = survey.Survey(menus=[survey.MenuEntry(route=["File", n], role="menu item")
                                 for n in ("Print...", "Send by Email...", "Delete Layer...", "Export As...")])
    assert [e.route[-1] for e in survey.dialog_entries(risky)] == ["Export As..."]


async def test_the_crawl_opens_every_menu_and_submenu_and_clicks_nothing_else():
    app = MenuApp()
    s = await survey.crawl(app)
    paths = [m.path for m in s.menus]
    assert "Filters > Blur > Gaussian Blur..." in paths and "File > Open Recent > Document History" in paths
    assert "Image > Transform > Flip Horizontally" in paths and "Layer > Transform > Flip Horizontally" in paths
    assert len(paths) == len(set(paths)) == 19
    assert s.opened == 10 and not s.failed
    assert {c for c in app.clicks} <= {"File", "Edit", "Image", "Layer", "Filters", "Open Recent", "Transform",
                                       "Blur", "Enhance"}  # menus only: no command ran
    greyed = {m.path for m in s.menus if not m.enabled}
    assert "Filters > Blur > Pixelize..." in greyed and "Filters > Blur" not in greyed
    assert app.open == []  # every menu closed at the end
    assert "Filters > Blur: Gaussian Blur... (greyed), Pixelize... (greyed)" in survey.menus_text(s)


async def test_a_greyed_out_submenu_is_crawled_again_with_the_sample_open(monkeypatch):
    monkeypatch.setitem(TREE, "Colors", [("Auto!", ["Equalize"]), "Levels...!"])
    app = MenuApp()
    s = await survey.crawl(app)
    assert survey.greyed_menus(s) == {"Colors"}
    assert "Colors > Auto > Equalize" not in [m.path for m in s.menus]
    sample = survey.sample_for({"name": "gimp", "launch": "gimp"}, "GIMP is an image editor")
    assert sample.endswith(".jpg") or sample.endswith(".png")
    await app.launch(survey.with_file({"name": "gimp", "launch": "gimp"}, sample))
    again = await survey.crawl(app, only={"Colors"})
    merged = survey.merge_surveys(s, again)
    by_path = {m.path: m for m in merged.menus}
    assert by_path["Colors > Auto > Equalize"].enabled and by_path["Colors > Levels..."].enabled
    assert "File > New" in by_path and len(by_path) == len(merged.menus)
    assert survey.sample_for({"name": "x", "launch": "x"}, "a calculator") == ""
    assert survey.sample_for({"name": "x", "kind": "web", "url": "https://x"}, "photo editor") == ""


def test_tasks_a_menu_entry_does_go_on_that_entry_and_only_new_ones_are_added():
    s = survey.Survey(menus=[
        survey.MenuEntry(route=["Filters", "Blur", "Gaussian Blur..."], role="menu item", enabled=False, screen="h1"),
        survey.MenuEntry(route=["Filters", "Blur"], role="menu", screen="h1"),
        survey.MenuEntry(route=["Image", "Transform"], role="menu", screen="h1"),
        survey.MenuEntry(route=["Layer", "Transform"], role="menu", screen="h2"),
        survey.MenuEntry(route=["File", "Close All"], role="menu item", screen="h1"),
        survey.MenuEntry(route=["File", "Quit"], role="menu item", screen="h1"),
    ])
    tasks = [
        survey.SeenTask(name="Blur an image", menu="Filters > Blur > Gaussian Blur..."),
        survey.SeenTask(name="blur an image", menu=""),  # the same task twice
        survey.SeenTask(name="Soften a photo", how="Filters > Blur > Gaussian Blur"),  # found by its 'how'
        survey.SeenTask(name="Paint with the brush", how="toolbox: Paintbrush", source="screen"),
    ]
    items, extra = survey.todo_rows(s, tasks)
    by_key = {i["key"]: i for i in items}
    gauss = by_key["menu item|Gaussian Blur..."]
    assert gauss["route"] == ["Filters", "Blur", "Gaussian Blur..."] and gauss["h"] == "h1"
    assert "for: Blur an image; Soften a photo" in gauss["describe"] and "greyed out" in gauss["describe"]
    assert [i["key"] for i in items].count("menu|Transform") == 1  # one item per label, as explorers mark them
    assert "menu item|Close All" not in by_key  # never clicked: closing windows, quitting
    assert [e["key"] for e in extra] == ["task|Paint with the brush"]
    assert todo.is_task(extra[0]) and not todo.is_task(gauss)


def test_menu_route_and_route_step_open_a_deep_entry_one_menu_at_a_time():
    def snap(*els: Element) -> Snapshot:
        return Snapshot(app="gimp", driver="fake", elements=[Element(id="bar", role="menu bar", path="0"), *els])

    filters = Element(id="f", role="menu", name="Filters", path="0.4", actions=["click"])
    blur = Element(id="b", role="menu", name="Blur", path="0.4.1", actions=["click"])
    gauss = Element(id="g", role="menu item", name="Gaussian Blur...", path="0.4.1.0", actions=["click"])
    route = ["Filters", "Blur", "Gaussian Blur..."]
    assert todo.menu_route(snap(filters, blur, gauss), gauss) == route
    assert todo.menu_route(snap(filters), Element(id="x", role="push button", name="OK", path="1")) == []
    assert todo.route_step(snap(filters), route).id == "f"
    assert todo.route_step(snap(filters, blur), route).id == "b"
    assert todo.route_step(snap(filters, blur, gauss), route) is None  # it is showing: find() clicks it
    assert todo.route_step(snap(), route) is None  # no menu bar (a dialog is open)
    items = todo.screen_items(snap(filters, blur, gauss), "h", dangerous=lambda e: False)
    assert {i["describe"]: i["route"] for i in items}["menu item 'Gaussian Blur...' in Filters > Blur"] == route


async def test_an_explorer_opens_the_menus_on_the_way_to_a_todo_item_and_then_clicks_it():
    app = MenuApp()
    app.picture = True
    item = {"key": "menu item|Gaussian Blur...", "h": "other screen", "describe": "menu item 'Gaussian Blur...'",
            "prio": 2, "route": ["Filters", "Blur", "Gaussian Blur..."]}
    tracking = {"todo": [item], "todo_tries": {}, "todo_nav": {}}
    reasons = []
    for _ in range(3):
        s = await app.snapshot()
        pick = _todo_here(s, "here", tracking)
        reasons.append(pick["reason"])
        await app.act(type("A", (), {"kind": "click", "element_id": pick["element_id"], "keys": None})())
    assert app.clicks == ["Filters", "Blur", "Gaussian Blur..."]
    assert reasons[0].startswith("todo: open menu 'Filters'") and reasons[2].startswith("todo: explore")
    # A menu that never opens is given up after as many clicks as the route is deep, plus one.
    stuck = {"todo": [{**item, "key": "menu item|Nowhere", "route": ["Filters", "Gone", "Nowhere"]}],
             "todo_tries": {}, "todo_nav": {}}
    app.open = []
    picks = [_todo_here(await app.snapshot(), f"here{i}", stuck) for i in range(6)]  # each try a new screen
    assert sum(p is not None for p in picks) == 4 and picks[-1] is None


async def test_the_survey_route_reaches_an_item_listed_before_without_one(db):
    await todo.remember("gimp-route", [{"key": "menu item|Gaussian Blur...", "h": "h1", "describe": "menu item 'Gaussian Blur...'",
                                  "prio": 2}], "w", "run1")
    await todo.count_tries("gimp-route", ["menu item|Gaussian Blur..."])
    await todo.remember("gimp-route", [{"key": "menu item|Gaussian Blur...", "h": "h9", "describe": "with route", "prio": 2,
                                  "route": ["Filters", "Blur", "Gaussian Blur..."]},
                                 {"key": "task|Paint with the brush", "h": "", "describe": "task", "prio": 1}], "survey", "run2")
    # A route already known is kept: a later screen without one does not take it away.
    await todo.remember("gimp-route", [{"key": "menu item|Gaussian Blur...", "h": "h3", "describe": "again", "prio": 2}], "w", "run3")
    async with get_engine().connect() as conn:
        rows = {r.key: r for r in (await conn.execute(select(app_todo).where(app_todo.c.app == "gimp-route"))).all()}
    g = rows["menu item|Gaussian Blur..."]
    assert g.route == ["Filters", "Blur", "Gaussian Blur..."] and g.tries == 0 and g.describe == "with route"
    left = await todo.open_items("gimp-route")
    assert {i["key"]: i["route"] for i in left}["menu item|Gaussian Blur..."] == g.route
    await todo.finish("gimp-route", ["task|Paint with the brush"])
    assert "task|Paint with the brush" not in {i["key"] for i in await todo.open_items("gimp-route")}


async def test_survey_app_puts_every_menu_entry_and_the_new_tasks_on_the_todo_list(db, fake_llm, monkeypatch):
    from nightskill.agents import orchestrator as orch
    from nightskill.agents import research as rs
    from nightskill.sandbox.pool import Slot

    app = MenuApp()

    class Pool:
        @asynccontextmanager
        async def acquire(self, **kw):  # noqa: ANN003, ARG002
            yield Slot(name="s1", index=1, api_url="", vnc_url=""), app

    async def nothing(*a, **kw):  # noqa: ANN002, ANN003, ARG001
        return None

    async def settled(driver):  # noqa: ANN001
        return await driver.snapshot()

    monkeypatch.setattr(orch, "get_pool", lambda: Pool())
    monkeypatch.setattr(orch, "emit", nothing)
    monkeypatch.setattr(orch, "_settled", settled)
    monkeypatch.setattr(survey, "invoke", fake_llm)
    import nightskill.drivers.vision as vision
    monkeypatch.setattr(vision, "prepare_image", lambda png: ("b64", 1, 1, 1))
    fake_llm.answers["home_reader"] = survey.ScreenLook(areas=["canvas: the picture"], tools=["Paintbrush: paints"])
    fake_llm.answers["researcher"] = survey.Understanding(summary="An image editor.", tasks=[
        survey.SeenTask(name="Blur an image", menu="Filters > Blur > Gaussian Blur..."),
        survey.SeenTask(name="Paint with the brush", how="toolbox", source="screen"),
    ])
    research = rs.Research(app="gimp", title="GIMP", brief=rs.AppBrief(summary="GIMP is an image editor", category="image editor", targets=[
        rs.Target(name="Blur an image", how="Filters > Blur")]))
    result = await orch.survey_app("run1", {"name": "gimp", "title": "GIMP", "launch": "gimp"}, research)
    assert result["menus"] == 19 and result["new_tasks"] == 1 and result["screen"]["tools"] == ["Paintbrush: paints"]
    assert result["dialogs"] == 7 and result["dialog_failed"] == 1 and result["with_file"].endswith("photo.png")
    keys = {i["key"]: i for i in await todo.open_items("gimp")}
    assert "task|Paint with the brush" in keys and keys["menu item|Flip Horizontally"]["route"][1] == "Transform"
    # A dialog the survey opened is in the app graph, as an explorer would have recorded it: off the todo list.
    assert "menu item|Gaussian Blur..." not in keys and "menu|Blur" not in keys
    from nightskill.agents import graph_store

    edges = {e["action_key"]: e for e in await graph_store.all_edges("gimp")}
    gauss = next(e for k, e in edges.items() if "|Gaussian Blur...|" in k)
    assert (await graph_store.get_state("gimp", gauss["to_hash"]))["window"] == "Gaussian Blur"
    assert "spin button 'Radius'" in " ".join((await graph_store.get_state("gimp", gauss["to_hash"]))["elements"][:2])
    states = await graph_store.all_states("gimp")
    assert states[0]["window"] == MAIN  # the app as it opens stays the graph's first screen
    assert app.launches[0] == "gimp" and "photo.png" in app.launches[1]
    assert app.launches[-1] == "gimp"  # the next group starts from the app as it opens


def test_gimps_window_title_names_one_screen_whatever_image_is_open():
    from nightskill.drivers.statehash import normalize_title

    a = normalize_title("[photo] (imported)-1.0 (RGB color 8-bit gamma integer, 1 layer) 640x400 \u2013 GIMP")
    b = normalize_title("*[photo] (imported)-1.0 (RGB color 8-bit gamma integer, 2 layers) 640x400 \u2013 GIMP")
    assert a == b == normalize_title("notes.txt \u2014 GIMP") != normalize_title("GNU Image Manipulation Program")


def test_a_menu_whose_label_shows_a_state_is_found_by_its_name():
    """With an image open GIMP shows View > Zoom as "Zoom (100%)": the route the survey wrote without an image
    still opens it."""
    from nightskill.agents.survey import bare, find_menu

    view = Element(id="v", role="menu", name="View", path="0.3", actions=["click"])
    zoom = Element(id="z", role="menu", name="Zoom (100%)", path="0.3.4", actions=["click"])
    snap = Snapshot(app="gimp", driver="fake", elements=[Element(id="bar", role="menu bar", path="0"), view, zoom])
    assert bare("Zoom (100%)") == "Zoom" and bare("Open...") == "Open..."
    assert find_menu(snap, "Zoom", "0.3") is zoom
    assert todo.route_step(snap, ["View", "Zoom", "Other zoom factor..."]).id == "z"


def test_menu_entries_named_after_the_last_action_leave_the_screen_the_same():
    """GIMP's Filters menu says Repeat "Gaussian Blur" after a blur and Repeat "Pixelize" after that: the open menu
    is one screen, so the edge that opens it keeps one target."""
    from nightskill.drivers.statehash import state_hash

    def filters(last: str, zoom: str) -> Snapshot:
        return Snapshot(app="gimp", driver="fake", window_title="GIMP", windows=["GIMP"], elements=[
            Element(id="f", role="menu", name="Filters", path="0.1", actions=["click"]),
            Element(id="r", role="menu item", name=f'Repeat "{last}"', path="0.1.0", actions=["click"]),
            Element(id="s", role="menu item", name=f'Re-Show "{last}"', path="0.1.1", actions=["click"]),
            Element(id="u", role="menu item", name=f"Undo {last}", path="0.1.2", actions=["click"]),
            Element(id="z", role="menu", name=zoom, path="0.1.3", actions=["click"])])

    assert state_hash(filters("Gaussian Blur", "Zoom (100%)")) == state_hash(filters("Pixelize", "Zoom (50%)"))
    assert state_hash(filters("Gaussian Blur", "Zoom")) != state_hash(filters("Gaussian Blur", "Flip & Rotate"))


async def test_a_dialog_the_app_opens_with_is_closed_before_the_menus_are_read():
    app = MenuApp()
    app.dialog = "Image Recovery"
    snap = await survey.clear_start(app, await app.snapshot())
    assert snap.windows == [MAIN] and app.dialog is None


def test_a_route_click_that_changed_nothing_is_not_repeated_on_that_screen():
    # A modal dialog in front takes the clicks: the menu does not open and the screen stays the same.
    filters = Element(id="f", role="menu", name="Filters", path="0.4", actions=["click"])
    snap = Snapshot(app="gimp", driver="fake", elements=[Element(id="bar", role="menu bar", path="0"), filters])
    items = [{"key": f"menu item|{n}", "h": "elsewhere", "describe": n, "prio": 2, "route": ["Filters", "Blur", n]}
             for n in ("Gaussian Blur...", "Pixelize...")]
    tracking = {"todo": items, "todo_tries": {}, "todo_nav": {}}
    assert _todo_here(snap, "modal", tracking)["element_id"] == "f"
    assert _todo_here(snap, "modal", tracking) is None  # not again for the other item either
    # A click that did open the menu is offered again when the run comes back to that screen.
    tracking = {"todo": items, "todo_tries": {}, "todo_nav": {}}
    assert _todo_here(snap, "main", tracking)["element_id"] == "f"
    _todo_here(snap, "menu open", tracking)
    assert _todo_here(snap, "main", tracking)["element_id"] == "f"


def test_route_step_leaves_an_open_menu_whose_next_entry_is_greyed_out():
    bar = Element(id="bar", role="menu bar", path="0")
    filters = Element(id="f", role="menu", name="Filters", path="0.4", actions=["click"])
    other = Element(id="s", role="menu", name="Distorts", path="0.4.2", actions=["click"])
    snap = Snapshot(app="gimp", driver="fake", elements=[bar, filters, other])
    assert todo.route_step(snap, ["Filters", "Blur", "Gaussian Blur..."]) is None  # clicking would close it


async def test_the_sweep_looks_once_per_wait_when_the_screen_is_already_there():
    # A look costs about 0.3 s on GIMP: the sweep looks at once instead of after a pause, and reuses the screen
    # a closed dialog left instead of reading it again. On GIMP 40 dialogs took 126 s instead of 192 s.
    app = MenuApp()
    looks = []
    real = app.snapshot

    async def counted():  # noqa: ANN202
        looks.append(1)
        return await real()

    app.snapshot = counted
    assert await survey._wait(app, lambda s: True, 5) is not None and len(looks) == 1
    looks.clear()
    s = await survey.crawl(app)
    looks.clear()
    dialogs, failed = await survey.sweep(app, survey.dialog_entries(s)[:2])
    assert [d.route[-1] for d in dialogs] == ["Open...", "Preferences..."] and failed == 0
    assert len(looks) <= 2 * 6  # per dialog: two menus, the dialog, the way back, at most one more each
