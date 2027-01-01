"""The survey: before exploring, open every menu of the app once and write down what is in it.

Exploring finds a menu's items by clicking through it, one screen at a time, and an item deep in a submenu
(GIMP's Filters > Blur > Gaussian Blur) is easy to miss: in a real GIMP run eleven Blur filters were seen
once, sent to groups twice, never reached, and dropped. A person who sits down at a new app does something
simpler first: they open each menu, read it, and only then start working.

The survey does that, without clicking a single command:

    1. crawl      with the app open on its first screen, every menu of the menu bar is opened, and every
                  submenu in it, depth first; the items of each (enabled or not) are written down with their
                  route from the menu bar ("Filters > Blur > Gaussian Blur..."). Only menus are clicked, never
                  an item, so nothing in the app changes. Menus greyed out without a document (GIMP's Filters
                  with no image) are crawled again with the sample file open.
    2. look       a vision model reads a screenshot of the main window for what the accessibility tree does
                  not name: toolbox icons, panels, a canvas, the main areas (vision_survey)
    3. merge      a model call reads the menus, what the screenshot shows and the research's tasks, and says
                  which tasks the menus already cover (by their route) and which tasks are new, so nothing
                  reaches the todo list twice

Every menu entry goes on the app's todo list with its route, so an explorer can open the menus leading to it
by name from any screen (agents/todo.py route_step) instead of needing a path between two screen hashes; the
tasks the menus do not cover go on it as tasks, which the planner gives to groups that do them end to end.
"""

from __future__ import annotations

import asyncio
import re
import shlex
import time
from collections.abc import Awaitable, Callable
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from nightskill.drivers.base import Action, Element, Snapshot
from nightskill.drivers.statehash import normalize_title, state_hash
from nightskill.log import get_logger
from nightskill.models.llm import CallContext, invoke
from nightskill.prompts import render

log = get_logger(__name__)

MENU_ROLES = {"menu"}
ITEM_ROLES = {"menu item", "menuitem", "check menu item", "radio menu item"}
MAX_MENUS = 200          # submenus opened per crawl
MAX_ITEMS_PER_MENU = 80  # a "recent files" list is data: its first entries are enough
MAX_DEPTH = 4
CRAWL_SECONDS = 900.0
SETTLE_S = 0.4
DIALOG_SECONDS = 1800.0  # the sweep of the dialogs, at about 3 s a dialog
DIALOG_WAIT_S = 4.0      # for a dialog to open after its menu entry was clicked
CLOSE_WAIT_S = 3.0
MENU_WAIT_S = 2.0        # for a submenu to open after its title was clicked, in the sweep
POLL_S = 0.1             # between two looks while waiting: a look itself takes about 0.3 s on GIMP
# Entries whose dialog is opened only by a group that means to: they reach other people or remove things.
NO_SWEEP = re.compile(r"\b(print|send|e-?mail|mail|quit|exit|log ?out|sign ?out|delete|remove|purge|empty|"
                      r"uninstall|install|update|upgrade|buy|order|pay|share|publish|upload|post)\b", re.I)
CLOSE_NAMES = ("Cancel", "Close", "_Cancel", "_Close")
FIELD_ROLES = {"text", "entry", "spin button", "combo box", "slider", "password text"}

Record = Callable[[Snapshot, Action, Snapshot], Awaitable[None]]


class MenuEntry(BaseModel):
    route: list[str] = Field(description="The labels from the menu bar to the entry: ['Filters', 'Blur', 'Gaussian Blur...']")
    role: str
    enabled: bool = True
    screen: str = ""  # hash of the screen it was seen on

    @property
    def path(self) -> str:
        return " > ".join(self.route)


class Dialog(BaseModel):
    route: list[str]
    window: str = ""
    controls: list[str] = Field(default_factory=list, description="'spin button 'Width' = 640', in screen order")


class Survey(BaseModel):
    menus: list[MenuEntry] = Field(default_factory=list)
    opened: int = 0          # menus and submenus opened
    failed: list[str] = Field(default_factory=list)  # routes that would not open
    with_file: str = ""      # the sample file the app was opened with for its greyed out menus
    seconds: float = 0.0
    dialogs: list[Dialog] = Field(default_factory=list)  # what the menu entries ending in "..." opened
    dialog_failed: int = 0   # dialogs that would not open or close
    dialog_seconds: float = 0.0


def _depth(path: str) -> int:
    return path.count(".")


def top_menus(snap: Snapshot) -> list[Element]:
    """The menus of the menu bar, in order."""
    bars = [e.path for e in snap.elements if e.role == "menu bar" and e.path]
    menus = [e for e in snap.elements if e.role in MENU_ROLES and e.path and (e.name or "").strip()]
    if bars:
        return [m for m in menus if any(m.path.startswith(b + ".") and _depth(m.path) == _depth(b) + 1 for b in bars)]
    # No menu bar in the tree: the outermost menus.
    return [m for m in menus if not any(m.path.startswith(o.path + ".") for o in menus if o is not m)]


def children(snap: Snapshot, menu: Element) -> list[Element]:
    """The entries of an open menu, in order: its items and submenus, not the entries of those submenus."""
    inside = [e for e in snap.elements if e.path.startswith(menu.path + ".") and (e.role in MENU_ROLES | ITEM_ROLES)]
    subs = [e for e in inside if e.role in MENU_ROLES]
    out = [e for e in inside if not any(e.path.startswith(s.path + ".") for s in subs if s is not e)]
    return [e for e in out if (e.name or "").strip()]


_STATE_SUFFIX = re.compile(r"\s*\([^()]*\)$")


def bare(label: str) -> str:
    """A menu's label without the state some apps add to it: GIMP's "Zoom (100%)" is "Zoom" with no image open."""
    return _STATE_SUFFIX.sub("", (label or "").strip())


def find_menu(snap: Snapshot, name: str, inside: str = "") -> Element | None:
    """The menu called `name`, inside the menu at path `inside` when given (two menus share 'Transform'). A label
    with a state in parentheses matches without it ("Zoom (100%)" for "Zoom") when no label matches exactly."""
    menus = [e for e in snap.elements if e.role in MENU_ROLES and (not inside or e.path.startswith(inside + "."))
             and "insensitive" not in e.states]
    return (next((e for e in menus if (e.name or "").strip() == name), None)
            or next((e for e in menus if bare(e.name) == bare(name)), None))


def is_open(snap: Snapshot, menu: Element) -> bool:
    return any(e.path.startswith(menu.path + ".") for e in snap.elements if e.role in ITEM_ROLES | MENU_ROLES)


def _shows(snap: Snapshot, name: str, inside: str) -> bool:
    menu = find_menu(snap, name, inside)
    return menu is not None and is_open(snap, menu)


async def _snap(driver: Any) -> Snapshot:
    await asyncio.sleep(SETTLE_S)
    return await driver.snapshot()


async def close_menus(driver: Any, snap: Snapshot | None = None) -> Snapshot:
    """Escape until no menu is open (at most four times)."""
    snap = snap or await driver.snapshot()
    for _ in range(4):
        if not any(is_open(snap, m) for m in top_menus(snap)):
            return snap
        await driver.act(Action(kind="key", keys="Escape"))
        snap = await _snap(driver)
    return snap


async def clear_start(driver: Any, snap: Snapshot) -> Snapshot:
    """The app as it opens, without a dialog in front of it: GIMP opened after a crash asks about Image Recovery
    first, and its menus do nothing until the question is gone. Escape (twice at most) answers it the safe way."""
    for _ in range(2):
        if len(snap.windows) < 2 or snap.window_title == snap.windows[0]:
            return snap
        await driver.act(Action(kind="key", keys="Escape"))
        snap = await _snap(driver)
    return snap


async def open_route(driver: Any, route: list[str], record: Record | None = None, snap: Snapshot | None = None,
                     fast: bool = False) -> tuple[Snapshot, Element] | None:
    """Opens the menus of `route` from the menu bar, by name: the snapshot with the last one open, and it.
    `record` is told every click with the screens before and after it. `snap`: the screen as it is now, when the
    caller has it. `fast`: go on as soon as the clicked menu shows its entries, instead of after a fixed pause
    (the sweep, which opens hundreds of routes; the crawl keeps the pause, as it lists every entry it sees)."""
    snap = await close_menus(driver, snap)
    inside = ""
    menu: Element | None = None
    for i, name in enumerate(route):
        menu = find_menu(snap, name, inside)
        if menu is None:
            return None
        if not (i == len(route) - 1 and is_open(snap, menu)):
            act = Action(kind="click", element_id=menu.id, selector=menu.selector())
            await driver.act(act)
            if fast:
                after = await _wait(driver, lambda s, n=name, i=inside: _shows(s, n, i), MENU_WAIT_S) or await driver.snapshot()
            else:
                after = await _snap(driver)
            if record is not None:
                await record(snap, act, after)
            snap = after
            menu = find_menu(snap, name, inside) or menu
        inside = menu.path
    if menu is None or not is_open(snap, menu):
        return None
    return snap, menu


async def crawl(driver: Any, *, on_step: Callable[[str], None] | None = None, only: set[str] | None = None,
                deadline: float | None = None, relaunch: Callable[[], Awaitable[Snapshot]] | None = None) -> Survey:
    """Opens every menu and submenu once and lists their entries. `only`: the top menus to crawl. When a click opened
    a window instead of a menu (it landed on an entry), the app is started again (`relaunch`) and the menu tried once
    more: the menus after it were all missed in a real run."""
    step = on_step or (lambda _m: None)
    started = time.monotonic()
    deadline = deadline or started + CRAWL_SECONDS
    out = Survey()
    snap = await close_menus(driver)
    queue: list[list[str]] = [[m.name.strip()] for m in top_menus(snap) if not only or m.name.strip() in only]
    seen: set[str] = set()
    base, again = _windows(snap), 0
    while queue and out.opened < MAX_MENUS and time.monotonic() < deadline:
        route = queue.pop(0)
        key = " > ".join(route).lower()
        if key in seen:
            continue
        seen.add(key)
        opened = await open_route(driver, route)
        if opened is None and relaunch is not None and again < 5:
            now = await close_menus(driver)
            if _windows(now) != base:
                again += 1
                step(f"menu {' > '.join(route)}: another window opened, starting again")
                await relaunch()
            opened = await open_route(driver, route)
        if opened is None:
            out.failed.append(" > ".join(route))
            continue
        snap, menu = opened
        out.opened += 1
        h = state_hash(snap)
        entries = children(snap, menu)[:MAX_ITEMS_PER_MENU]
        if len(route) == 1:
            step(f"menu {route[0]}: {len(entries)} entries")
        subs: list[list[str]] = []
        for e in entries:
            name = e.name.strip()
            enabled = "insensitive" not in e.states
            out.menus.append(MenuEntry(route=[*route, name], role=e.role, enabled=enabled, screen=h))
            if e.role in MENU_ROLES and enabled and len(route) < MAX_DEPTH:
                subs.append([*route, name])
        queue[:0] = subs  # depth first: the submenus of this menu before the next menu
    await close_menus(driver)
    out.seconds = round(time.monotonic() - started, 1)
    return out


def merge_surveys(first: Survey, second: Survey) -> Survey:
    """The two crawls as one: an entry enabled in either is enabled."""
    by_path: dict[str, MenuEntry] = {}
    for m in [*first.menus, *second.menus]:
        k = m.path.lower()
        if k not in by_path:
            by_path[k] = m
        elif m.enabled and not by_path[k].enabled:
            by_path[k] = m
    failed = [f for f in first.failed if f.lower() not in by_path] + second.failed
    return Survey(menus=list(by_path.values()), opened=first.opened + second.opened, failed=failed,
                  with_file=second.with_file, seconds=first.seconds + second.seconds)


def opens_dialog(label: str) -> bool:
    """A menu entry whose label ends in "..." opens a dialog that asks for something before it acts."""
    return label.rstrip().endswith(("...", "\u2026"))


def dialog_entries(s: Survey) -> list[MenuEntry]:
    """The entries the sweep opens: every one that opens a dialog, except what reaches other people or removes
    things (Print..., Send by Email...), which only a group that means to opens."""
    from nightskill.agents.safety import is_hard_danger
    from nightskill.agents.todo import SKIP_NAME

    out, seen = [], set()
    for m in s.menus:
        name = m.route[-1]
        if m.role not in ITEM_ROLES or not opens_dialog(name) or m.path.lower() in seen:
            continue
        if SKIP_NAME.search(name) or is_hard_danger(name) or NO_SWEEP.search(name):
            continue
        seen.add(m.path.lower())
        out.append(m)
    return out


def _windows(snap: Snapshot) -> list[str]:
    return sorted(normalize_title(w) for w in snap.windows)


def _menu_open(snap: Snapshot) -> bool:
    return any(is_open(snap, m) for m in top_menus(snap))


def dialog_controls(base: Snapshot, snap: Snapshot, limit: int = 40) -> list[str]:
    """The controls of the windows `snap` has and `base` had not: the dialog's fields, buttons and lists."""
    old = set(base.windows)
    out = []
    for e in snap.actionable():
        if not e.window or e.window in old or e.role in ("icon", "filler", "panel"):
            continue
        if e.name or e.value or e.role in FIELD_ROLES:  # an unnamed field is still where the user types
            out.append(e.label() + (f" = {e.value[:40]}" if e.value and e.name and e.value != e.name else ""))
    return out[:limit]


async def _wait(driver: Any, ok: Callable[[Snapshot], bool], seconds: float) -> Snapshot | None:
    """The first screen for which `ok` holds, looking at once and then every POLL_S; None after `seconds`."""
    end = time.monotonic() + seconds
    while True:
        snap = await driver.snapshot()
        if ok(snap):
            return snap
        if time.monotonic() > end:
            return None
        await asyncio.sleep(POLL_S)


async def close_dialog(driver: Any, base_windows: list[str]) -> Snapshot | None:
    """Escape, then Cancel or Close: the screen once the app is back to the windows it had, else None."""
    await driver.act(Action(kind="key", keys="Escape"))
    if (back := await _wait(driver, lambda s: _windows(s) == base_windows, CLOSE_WAIT_S)) is not None:
        return back
    snap = await driver.snapshot()
    for e in snap.actionable():
        if e.role == "push button" and (e.name or "").strip() in CLOSE_NAMES and e.window not in base_windows:
            await driver.act(Action(kind="click", element_id=e.id, selector=e.selector()))
            return await _wait(driver, lambda s: _windows(s) == base_windows, CLOSE_WAIT_S)
    return None


async def sweep(driver: Any, entries: list[MenuEntry], *, record: Record | None = None,
                on_step: Callable[[str], None] | None = None, deadline: float | None = None,
                relaunch: Callable[[], Awaitable[Snapshot]] | None = None) -> tuple[list[Dialog], int]:
    """Opens the dialog of every entry once and closes it again without changing anything: (what each showed,
    how many would not open or close). Only the entry's menus and the entry are clicked, then Escape (or Cancel);
    a dialog that will not close gets the app opened again (`relaunch`)."""
    step = on_step or (lambda _m: None)
    deadline = deadline or time.monotonic() + DIALOG_SECONDS
    base = await close_menus(driver)
    base_windows = _windows(base)
    out: list[Dialog] = []
    failed = 0
    now: Snapshot | None = base  # the screen as the last entry left it, when known
    for n, m in enumerate(entries, 1):
        if time.monotonic() > deadline:
            step(f"dialogs: time is up after {n - 1} of {len(entries)}")
            break
        if n % 25 == 0:
            step(f"dialogs: {n} of {len(entries)} opened and closed")
        opened = await open_route(driver, m.route[:-1], record=record, snap=now, fast=True)
        now = None
        if opened is None:
            failed += 1
            continue
        snap, menu = opened
        el = next((e for e in children(snap, menu) if e.role in ITEM_ROLES and (e.name or "").strip() == m.route[-1]), None)
        if el is None:  # the menu showed before all of its entries did
            await asyncio.sleep(SETTLE_S)
            snap = await driver.snapshot()
            el = next((e for e in children(snap, menu) if e.role in ITEM_ROLES and (e.name or "").strip() == m.route[-1]), None)
        if el is None or "insensitive" in el.states:
            now = await close_menus(driver, snap)
            continue
        act = Action(kind="click", element_id=el.id, selector=el.selector())
        await driver.act(act)
        after = await _wait(driver, lambda s: _windows(s) != base_windows and not _menu_open(s), DIALOG_WAIT_S)
        if after is not None:
            if record is not None:
                await record(snap, act, after)
            out.append(Dialog(route=m.route, window=after.window_title, controls=dialog_controls(base, after)))
            if (now := await close_dialog(driver, base_windows)) is not None:
                continue
        failed += 1
        now = await driver.snapshot()
        if _windows(now) != base_windows or _menu_open(now):  # something is still open: start again
            if relaunch is None:
                break
            base = now = await relaunch()
            base_windows = _windows(base)
    return out, failed


def greyed_menus(s: Survey) -> set[str]:
    """Top menus with a submenu that could not be opened because it is greyed out."""
    return {m.route[0] for m in s.menus if m.role in MENU_ROLES and not m.enabled}


def sample_for(app: dict[str, Any], brief_text: str) -> str:
    """The sample file to open a desktop app with, so its document menus are enabled: the picture for an image
    or drawing app, the sound for an audio app, the text for an editor; '' for anything else."""
    from nightskill import samples

    if app.get("kind") == "web" or not str(app.get("launch") or "").strip():
        return ""
    text = f"{app.get('title', '')} {app.get('name', '')} {brief_text}".lower()
    if any(w in text for w in ("image", "photo", "picture", "raster", "drawing", "paint", "graphic")):
        return str(samples.samples_dir() / samples.PHOTO)
    if re.search(r"\b(audio|music|mp3|sound (editor|recorder)|podcasts?)\b", text):
        return str(samples.samples_dir() / samples.SOUND)
    if any(w in text for w in ("text editor", "document", "notes", "word processor", "code editor")):
        return str(samples.samples_dir() / samples.NOTES)
    return ""


def with_file(app: dict[str, Any], path: str) -> dict[str, Any]:
    return {**app, "launch": f"{app['launch']} {shlex.quote(path)}"}


def menus_text(s: Survey, limit: int = 60000) -> str:
    """The menus as one line per menu: 'Filters > Blur: Gaussian Blur..., Pixelize... (greyed: Lens Blur...)'."""
    by_parent: dict[str, list[MenuEntry]] = {}
    for m in s.menus:
        by_parent.setdefault(" > ".join(m.route[:-1]), []).append(m)
    lines = []
    for parent, items in by_parent.items():
        names = [m.route[-1] + (" >" if m.role in MENU_ROLES else "") + ("" if m.enabled else " (greyed)") for m in items]
        lines.append(f"{parent}: {', '.join(names)}")
    return "\n".join(lines)[:limit]


# The look and the merge ------------------------------------------------------------------------------


class SeenTask(BaseModel):
    name: str = Field(description="A task a user does with the app, short and imperative: 'blur an image'")
    how: str = Field("", description="Where it is: a menu path, a toolbox tool, a panel, a shortcut")
    menu: str = Field("", description="The menu route of the survey that does it ('Filters > Blur > Gaussian "
                      "Blur...'), exactly as listed; '' when no listed menu entry does it")
    source: str = Field("research", description="research, menus or screen")
    risky: bool = False


class Understanding(BaseModel):
    summary: str = Field("", description="Two sentences: what the menus and the screen show the app can do")
    tasks: list[SeenTask] = Field(default_factory=list, description="Every task, each once")


class ScreenLook(BaseModel):
    areas: list[str] = Field(default_factory=list, description="The main areas of the window and what each is for")
    tools: list[str] = Field(default_factory=list, description="Tools, icons and buttons outside the menus, each as "
                             "'name: what it does', named as the app names them (from a tooltip or label when shown)")


async def vision_survey(png: bytes, app: dict[str, Any], controls: str, run_id: str | None) -> ScreenLook | None:
    """What a screenshot of the main window shows beyond the menus: a toolbox of icons, panels, a canvas."""
    from nightskill.drivers.vision import _image_message, prepare_image

    b64, _, _, _ = prepare_image(png)
    text = render("survey_look", app=app.get("title") or app["name"], controls=controls)
    try:
        _, parsed = await invoke(
            CallContext(role="home_reader", run_id=run_id, agent_id="survey", tags=["survey"], vision=True),
            [SystemMessage(content="You look at an application's main window before it is explored. Answer with "
                                   "the structured result only."), _image_message(b64, text)],
            schema=ScreenLook)
    except Exception as exc:  # noqa: BLE001 - the look adds to the menus; without it the survey still stands
        from nightskill import control
        from nightskill.models.llm import BudgetExceeded

        if isinstance(exc, (BudgetExceeded, control.StopRequested)):
            raise
        log.warning("survey_look_failed", error=str(exc)[:300])
        return None
    return parsed


async def understand(app: dict[str, Any], s: Survey, look: ScreenLook | None, research_tasks: list[dict[str, Any]],
                     run_id: str | None) -> Understanding | None:
    """One list of tasks from the research, the menus and the screen, each once, with the menu route that does it."""
    data = (f"<menus>\n{menus_text(s)}\n</menus>\n\n<screen>\n"
            + "\n".join([*(look.areas if look else []), *(look.tools if look else [])]) + "\n</screen>\n\n<research>\n"
            + "\n".join(f"- {t.get('name', '')}" + (f" (how: {t.get('how')})" if t.get("how") else "")
                        for t in research_tasks) + "\n</research>")
    try:
        _, parsed = await invoke(
            CallContext(role="researcher", run_id=run_id, agent_id="survey", tags=["survey"]),
            [SystemMessage(content=render("survey_merge", app=app.get("title") or app["name"])),
             HumanMessage(content=data + "\n\nList every task, each once.")],
            schema=Understanding)
    except Exception as exc:  # noqa: BLE001
        from nightskill import control
        from nightskill.models.llm import BudgetExceeded

        if isinstance(exc, (BudgetExceeded, control.StopRequested)):
            raise
        log.warning("survey_merge_failed", error=str(exc)[:300])
        return None
    return parsed


def _norm(label: str) -> str:
    return " ".join(label.replace("...", "").replace("\u2026", "").replace("_", "").lower().split())


def covered(task: SeenTask, routes: dict[str, MenuEntry]) -> MenuEntry | None:
    """The menu entry that does a task: the route the model named, else a menu path in its 'how'."""
    for text in (task.menu, task.how):
        for part in [p.strip() for p in text.replace(",", ";").split(";") if ">" in p] + [text]:
            labels = [_norm(x) for x in part.split(">") if x.strip()]
            if not labels:
                continue
            for route, entry in routes.items():
                r = route.split(" > ")
                if len(labels) >= 2 and r[-len(labels):] == labels or len(labels) == 1 and text == task.menu \
                        and r[-1] == labels[0]:
                    return entry
    return None


def todo_rows(s: Survey, tasks: list[SeenTask]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(menu items, task items) for the app's todo list. A task a menu entry does is not added again: its words
    go on that entry's description instead, so the group that opens it knows what it is for."""
    from nightskill.agents.safety import is_hard_danger
    from nightskill.agents.todo import PRIORITY, SKIP_NAME, key

    routes = {" > ".join(_norm(x) for x in m.route): m for m in s.menus}
    purpose: dict[str, list[str]] = {}
    extra: list[dict[str, Any]] = []
    seen_tasks: set[str] = set()
    for t in tasks:
        name = " ".join(t.name.split())
        if not name or name.lower() in seen_tasks:
            continue
        seen_tasks.add(name.lower())
        hit = covered(t, routes)
        if hit is not None:
            purpose.setdefault(hit.path.lower(), []).append(name)
            continue
        extra.append({"key": f"task|{name[:120]}", "h": "", "describe": f"task '{name}'" + (f" (how: {t.how})" if t.how else ""),
                      "prio": 1, "route": [], "risky": t.risky})
    items: list[dict[str, Any]] = []
    have: set[str] = set()
    for m in s.menus:
        name = m.route[-1]
        if SKIP_NAME.search(name) or is_hard_danger(name):
            continue
        k = key(m.role, name)
        if k in have:  # the same label in two menus ("Transform" in Image and in Layer): an explorer marks an
            continue   # item done by its role and label, so the first route stands for both
        have.add(k)
        prio = PRIORITY.get(m.role, PRIORITY["menu item"])
        if m.role in MENU_ROLES and len(m.route) > 1:
            prio = PRIORITY["menu item"]
        uses = purpose.get(m.path.lower(), [])
        describe = f"{m.role} '{name}' in {' > '.join(m.route[:-1])}" if len(m.route) > 1 else f"{m.role} '{name}'"
        if uses:
            describe += f" (for: {'; '.join(uses[:3])})"
        if not m.enabled:
            describe += " (greyed out until a document is open)"
        items.append({"key": k, "h": m.screen, "describe": describe, "prio": prio, "route": m.route})
    return items, extra
