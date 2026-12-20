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


class MenuApp(UIDriver):
    name = "fake"

    def __init__(self) -> None:
        self.open: list[int] = []  # indexes of the open menus, from the menu bar down
        self.picture = False
        self.clicks: list[str] = []
        self.launches: list[str] = []

    async def launch(self, app):  # noqa: ANN001
        self.open, self.picture = [], " " in str(app.get("launch", "")).strip()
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
        els = [Element(id="bar", role="menu bar", name="", path="0")]
        for i, (top, items) in enumerate(TREE.items()):
            els.append(Element(id=f"m{i}", role="menu", name=top, path=f"0.{i}", actions=["click"]))
            if self.open and self.open[0] == i:
                els += self._entries(items, f"0.{i}", 1)
        return Snapshot(app="gimp", driver="fake", window_title="GNU Image Manipulation Program", elements=els)

    async def act(self, action):  # noqa: ANN001
        if action.kind == "key" and action.keys == "Escape":
            self.open = self.open[:-1]
            return ActionResult(ok=True)
        el = next(e for e in (await self.snapshot()).elements if e.id == action.element_id)
        self.clicks.append(el.name)
        if el.role == "menu" and "insensitive" not in el.states:
            idx = [int(x) for x in el.path.split(".")[1:]]
            self.open = idx if len(idx) == 1 else self.open[: len(idx) - 1] + [idx[-1]]
        return ActionResult(ok=True)


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(survey, "SETTLE_S", 0)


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
    picks = [_todo_here(await app.snapshot(), "here", stuck) for _ in range(6)]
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
    keys = {i["key"]: i for i in await todo.open_items("gimp")}
    assert "task|Paint with the brush" in keys and keys["menu item|Pixelize..."]["route"][:2] == ["Filters", "Blur"]
    assert "for: Blur an image" in keys["menu item|Gaussian Blur..."]["describe"]
    assert app.launches[-1] == "gimp"  # the next group starts from the app as it opens


def test_gimps_window_title_names_one_screen_whatever_image_is_open():
    from nightskill.drivers.statehash import normalize_title

    a = normalize_title("[photo] (imported)-1.0 (RGB color 8-bit gamma integer, 1 layer) 640x400 \u2013 GIMP")
    b = normalize_title("*[photo] (imported)-1.0 (RGB color 8-bit gamma integer, 2 layers) 640x400 \u2013 GIMP")
    assert a == b == normalize_title("notes.txt \u2014 GIMP") != normalize_title("GNU Image Manipulation Program")
