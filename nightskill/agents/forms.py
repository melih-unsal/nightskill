"""Forms: every settings dialog behind the rows of the app, found, proven and turned into tools without a model.

An explorer opens one form at a time and tells the next agent about it in words. In a real OpenRocket run that was
the bottleneck: it opened the nose cone's form again and again, the app graph kept one edge for "click Edit"
whatever row was selected (a list's rows are content, not places), and of a dozen forms with a hundred fields three
became tools with one argument each. A person who has seen one row's Edit knows how the others open. So does this:

    1. find     on every page of the main window (its tabs), each row of its tree or list is selected and each button
                that edits it (Edit, Properties, Configure) pressed; the form that opens is read tab by tab and
                cancelled
    2. prove    each form is opened again, every field gets another value, OK, the form is opened once more: a field
                that holds the new value is one a tool can set. The old values are put back the same way. A field
                that did not hold with the others is tried once alone (fields that depend on each other). Only the
                app's throwaway copy is changed, and it is started again at the end
    3. tools    (generation/forms.py) one tool per form with an optional argument for every proven field, and one
                that reads the form of any row

No step calls a model: the cost is a few seconds a form. Desktop apps only: a web page's forms differ too much in
what their buttons do.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from nightskill.agents.safety import EDITS_RX, forbidden_by_rules, is_hard_danger
from nightskill.agents.survey import (
    ITEM_ROLES,
    NO_SWEEP,
    Dialog,
    MenuEntry,
    Record,
    _wait,
    children,
    close_menus,
    open_route,
    opens_dialog,
)
from nightskill.drivers.base import Action, Element, Snapshot
from nightskill.drivers.statehash import normalize_title
from nightskill.log import get_logger
from nightskill.runtime.ns_runtime import add_tab, form_fields, form_tables, form_tabs

log = get_logger(__name__)

ROW_ROLES = ("tree item", "table row", "list item")
MAX_ROWS = {"tree item": 24, "list item": 12, "table row": 2}  # a table's rows are data: two show whether they are alike
MAX_VIEWS = 12
MAX_OPENERS = 4
OPEN_WAIT_S = 4.0
CLOSE_WAIT_S = 4.0
FIND_SECONDS = 420.0
PROVE_SECONDS = 1500.0
ALONE_MAX = 3  # fields of a form tried one at a time after the round that sets them all
# A button that opens a row's settings. Not New, Add, Duplicate, Delete, Move: those change the app at once.
OPENER_RX = re.compile(r"^(edit|configure|configuration|modify|change|properties|settings|options|details|customi[sz]e|"
                       r"format)\b(?!.*\b(all|undo)\b)|(\.\.\.|\u2026)$", re.I)
CONFIRM = ("OK", "Ok", "_OK", "Apply", "Save", "Done", "Set", "Confirm")
CANCEL = ("Cancel", "_Cancel", "Discard", "Close", "_Close")
LEAVE = ("Yes", "Discard", "Don't Save", "Don\u2019t Save", "Discard changes", "OK")  # "Discard your changes?"


class FormField(BaseModel):
    key: str = Field(description="its name in the form's record: 'Length', 'Shoulder: Length'")
    label: str
    role: str
    tab: str = ""        # the tab it is on; "" when it is above the tabs or the form has none
    value: str = ""      # what it held when the form was read
    checked: bool | None = None
    unit: str = ""
    options: list[str] = Field(default_factory=list)
    enabled: bool = True
    css: str = ""        # web: its stable selector
    kind: str = ""       # web: the type of an input (email, number, date)
    required: bool = False
    proven: str | None = None  # another value the form kept after OK
    why: str = ""        # why it is not proven
    renames: bool = False  # it is the name of its row: the form is found by the new one afterwards


class Form(BaseModel):
    view: list[str] = Field(default_factory=list)  # the tabs of the main window clicked to get to the row
    row_role: str = ""
    row: str = ""        # the row selected before the opener, "" when the button needs none
    rows: list[str] = Field(default_factory=list)  # every row whose form is alike (the simulations of a table)
    opener: dict[str, str] = Field(default_factory=dict)  # {"role", "name", "op"}
    menu: list[str] = Field(default_factory=list)  # the menu entry that opens it instead: ["Tools", "Component analysis"]
    host: str = ""       # the window `menu` opens, when the row is in it ("Manage Payees"): "" for the main window
    host_cancel: str = ""  # the button that closes it
    window: str = ""
    tabs: list[str] = Field(default_factory=list)
    confirm: str = ""
    cancel: str = ""
    fields: list[FormField] = Field(default_factory=list)
    tables: list[str] = Field(default_factory=list)  # the tabs that show a table ("" without tabs)
    tried: bool = False  # its fields were tried: what is not proven did not hold
    sample: str = ""     # a cell of a table with data, for the read tool's test

    @property
    def name(self) -> str:
        return f"{self.row or self.window}"

    def alike(self) -> tuple:
        return (tuple(self.view), tuple(self.menu), self.window.lstrip("*").strip(), tuple(f.key for f in self.fields))


Relaunch = Callable[[], Awaitable[Snapshot]]


def _windows(snap: Snapshot) -> list[str]:
    """The app's windows by title. One without a title is a tooltip or a closed list's popup, which some toolkits
    keep: with it counted, a form that was closed long ago never was "back to the windows it had"."""
    return sorted(normalize_title(w) for w in snap.windows if w.strip("* "))


def _click(el: Element, op: str = "click") -> Action:
    return Action(kind=op, element_id=el.id, selector=el.selector())


def _main(snap: Snapshot, window: str) -> list[Element]:
    return [e for e in snap.elements if e.window.lstrip("*") == window.lstrip("*")]


def title_key(title: str) -> str:
    """A window title without the mark of unsaved changes."""
    return (title or "").strip().lstrip("*").strip()


def row_name(e: Element) -> str:
    """What a tool calls a row by: a table's row by its first cell (the rest changes: a simulation's motor and
    results), another by its name."""
    return (e.attrs.get("first") or e.name or "").strip()


def rows_of(snap: Snapshot, window: str) -> list[tuple[str, str]]:
    """(role, name) of the rows of the main window's tree, list or table, each once, in screen order."""
    out: list[tuple[str, str]] = []
    count: dict[str, int] = {}
    for e in _main(snap, window):
        row = (e.role, row_name(e))
        if e.role in ROW_ROLES and row[1] and row not in out and count.get(e.role, 0) < MAX_ROWS[e.role]:
            out.append(row)
            count[e.role] = count.get(e.role, 0) + 1
    return out


async def more_rows(driver: Any, snap: Snapshot, window: str, last: tuple[str, str]) -> Snapshot:
    """Scrolls a tree or a list past its last row on screen, as a person does: the row is selected and Down
    pressed a few times. A driver lists only the rows that show."""
    el = find(snap, *last, window)
    if el is None:
        return snap
    await driver.act(_click(el))
    for _ in range(4):
        await driver.act(Action(kind="key", keys="Down"))
    return await driver.snapshot()


def openers_of(snap: Snapshot, window: str, rules: list[str]) -> list[Element]:
    out = []
    for e in _main(snap, window):
        name = (e.name or "").strip()
        if e.role != "push button" or "insensitive" in e.states or not OPENER_RX.search(name):
            continue
        if NO_SWEEP.search(name) or is_hard_danger(name) or forbidden_by_rules(name, rules):
            continue
        out.append(e)
    return out[:MAX_OPENERS]


def find(snap: Snapshot, role: str, name: str, window: str = "") -> Element | None:
    want = name.strip().lower()
    here = [e for e in snap.elements if e.role == role and (not window or title_key(e.window) == title_key(window))]
    return next((e for e in here if (e.name or "").strip().lower() == want), None) or (
        next((e for e in here if row_name(e).lower() == want), None) if role == "table row" else None)


def _button(snap: Snapshot, window: str, names: tuple[str, ...]) -> Element | None:
    for n in names:
        if (el := find(snap, "push button", n, window)) is not None and "insensitive" not in el.states:
            return el
    return None


def _new_window(before: list[str], snap: Snapshot) -> str:
    """The window that opened: the active one when it is new, else the first new one with controls."""
    old = {title_key(w) for w in before}
    if title_key(snap.window_title) not in old:
        return snap.window_title
    return next((w for w in snap.windows if w and title_key(w) not in old
                 and any(e.window == w and e.actions for e in snap.elements)), "")


async def close_form(driver: Any, base: list[str], window: str) -> Snapshot | None:
    """Cancels the form, and answers "Discard your changes?" when it asks: the screen once the app is back to the
    windows it had, else None."""
    snap = await driver.snapshot()
    stuck = False
    for _ in range(6):  # a form in a window a menu opened: its Cancel, a question, then the window's Close
        if _windows(snap) == base:
            return snap
        front = snap.window_title
        asks = title_key(front) != title_key(window) and find(snap, "push button", "Cancel", front) is None
        button = _button(snap, front, LEAVE if asks else CANCEL) or _button(snap, front, LEAVE) or _button(snap, front, CANCEL)
        # A window without such a button that Escape does not close (a report) has only its title bar's.
        keys = "alt+F4" if stuck and title_key(front) == title_key(window) else "Escape"
        await driver.act(_click(button) if button is not None and not stuck else Action(kind="key", keys=keys))
        was = _windows(snap)
        snap = await _wait(driver, lambda s, w=was: _windows(s) != w, 1.5) or await driver.snapshot()
        stuck = _windows(snap) == was
    return snap if _windows(snap) == base else None


async def go_to(driver: Any, view: list[str], window: str, snap: Snapshot | None = None) -> Snapshot | None:
    """Opens a page of the main window by its tabs: the screen that shows it, None when a tab is gone."""
    snap = snap or await driver.snapshot()
    for tab in view:
        el = find(snap, "page tab", tab, window)
        if el is None:
            return None
        if "selected" not in el.states:
            await driver.act(_click(el))
            snap = await _wait(driver, lambda s, t=tab: "selected" in getattr(find(s, "page tab", t), "states", []),
                               2.0) or await driver.snapshot()
            await asyncio.sleep(0.2)
            snap = await driver.snapshot()
            now = find(snap, "page tab", tab, window)
            told = any(e.role == "page tab" and "selected" in e.states for e in _main(snap, window))
            if now is None or (told and "selected" not in now.states):
                return None  # greyed out without saying so: the page in front is still the one before
    return snap


async def open_form(driver: Any, form: Form, window: str, record: Record | None = None,
                    row: str | None = None) -> tuple[Snapshot, str] | None:
    """Selects the form's row and presses its opener: (the screen with the form, its window), None when none opens."""
    snap = None
    if form.menu:
        got = await _open_menu_form(driver, form.menu, record if not form.host else None)
        if got is None or not form.host:
            return got
        snap, window = got
    snap = await go_to(driver, form.view, window, snap)
    if snap is None:
        return None
    row = form.row if row is None else row
    if row:
        el = find(snap, form.row_role, row, window)
        # A row below the end of its list is not on the screen: the driver scrolls to it by its name.
        act = _click(el) if el is not None else Action(kind="click", selector={"role": form.row_role, "name": row})
        for _ in range(2):
            if not (await driver.act(act)).ok:
                return None
            await asyncio.sleep(0.15)
            snap = await driver.snapshot()
            picked = [e for e in _main(snap, window) if e.role == form.row_role and "selected" in e.states]
            if not picked or any(row.lower() in ((e.name or "").strip().lower(), row_name(e).lower()) for e in picked):
                break  # the row asked for, or an app that does not tell which one is selected
            act = Action(kind="click", selector={"role": form.row_role, "name": row})
        else:
            return None  # the click took another row: its form is not this one's
    if not form.opener:  # the window shows the selected row's fields next to its list
        await asyncio.sleep(0.2)
        return await driver.snapshot(), window
    base = list(snap.windows)
    op = form.opener.get("op", "click")
    el = find(snap, form.opener["role"], form.opener["name"] or row, window)
    if el is None or "insensitive" in el.states:
        return None
    act = _click(el, op)
    await driver.act(act)
    after = await _wait(driver, lambda s: bool(_new_window(base, s)), OPEN_WAIT_S)
    if after is None:
        return None
    await asyncio.sleep(0.2)  # its fields show a moment after its window
    after = await driver.snapshot()
    opened = _new_window(base, after)
    if not opened:
        return None
    if record is not None:
        await record(snap, act, after)
    return after, opened


async def _open_menu_form(driver: Any, route: list[str], record: Record | None = None,
                          wait: float = OPEN_WAIT_S, took: list[float] | None = None) -> tuple[Snapshot, str] | None:
    """`took` gets the seconds from the click to the window."""
    opened = await open_route(driver, route[:-1], record=record, fast=True)
    if opened is None:
        return None
    snap, menu = opened
    el = next((e for e in children(snap, menu) if e.role in ITEM_ROLES and (e.name or "").strip() == route[-1]), None)
    if el is None or "insensitive" in el.states:
        await close_menus(driver, snap)
        return None
    base, act = list(snap.windows), _click(el)
    started = time.monotonic()
    await driver.act(act)
    after = await _wait(driver, lambda s: bool(_new_window(base, s)), wait)
    if after is None:
        await close_menus(driver)
        return None
    if took is not None:
        took.append(time.monotonic() - started)
    await asyncio.sleep(0.4)
    after = await driver.snapshot()
    opened_window = _new_window(base, after)
    if not opened_window:
        return None
    if record is not None:
        await record(snap, act, after)
    return after, opened_window


# Entries of a menu that act at once or leave the app: never opened to see whether they are windows.
NOT_A_WINDOW = re.compile(r"\b(new|open|save|import|export|undo|redo|hide|show all|close|online|website|web ?site|bug report|"
                          r"report|forum|tours?|recent|restart|restore|revert|minimi[sz]e|full ?screen|clear|reset|group|ungroup|all|none)\b", re.I)
OF_DOCUMENT = re.compile(r"\bpropert(y|ies)\b", re.I)  # settings of the open file: its OK changes the document
APP_WIDE = re.compile(r"\b(preferences|settings|options|language)\b", re.I)
MENU_ENTRIES = 40  # an app with more plain entries than this (GIMP) has commands in its menus, not windows


def window_entries(menus: list[MenuEntry]) -> list[MenuEntry]:
    """The menu entries that may open a window to read or set: the ones ending in "..." and, in an app with few plain
    entries, those too (OpenRocket's "Component analysis" and "Preferences" open windows and end in no dots)."""
    from nightskill.agents.todo import SKIP_NAME

    out, plain = [], []
    for m in menus:
        name = m.route[-1]
        if m.role not in ITEM_ROLES or not m.enabled or len(m.route) > 3 or SKIP_NAME.search(name) or is_hard_danger(name) \
                or NO_SWEEP.search(name) or NOT_A_WINDOW.search(name) or EDITS_RX.search(name):
            continue
        if opens_dialog(name):
            out.append(m)
        elif len(m.route) == 2 and m.role in ("menu item", "menuitem"):  # a ticked entry (View > Toolbar) is a switch
            plain.append(m)
    return out + (plain if len(plain) <= MENU_ENTRIES else [])


async def _tab(driver: Any, snap: Snapshot, window: str, tab: str) -> Snapshot:
    el = find(snap, "page tab", tab, window)
    if el is None or "selected" in el.states:
        return snap
    await driver.act(_click(el))
    await asyncio.sleep(0.25)
    return await driver.snapshot()


async def read_form(driver: Any, snap: Snapshot, window: str,
                    form: Form | None = None) -> tuple[list[str], list[FormField]]:
    """The open form's tabs and fields, each tab opened in turn: named as the tools' own form read names them."""
    raw = snap.model_dump()
    tabs = [t["name"] for t in form_tabs(raw, window)]
    seen: dict[str, tuple[Any, dict[str, Any]]] = {}
    fields: list[FormField] = []
    everywhere: set[str] | None = None
    for tab in tabs or [""]:
        if tab:
            snap = await _tab(driver, snap, window, tab)
        now = snap.model_dump()
        shown = form_fields(now, _same_window(snap, window))
        if form is not None and (grids := form_tables(now, _same_window(snap, window))):
            form.tables.append(tab)
            # Text of a first column stays what it is; numbers may be worked out anew each time.
            form.sample = form.sample or next((v for rows in grids for r in rows for v in r.values()
                                               if re.search(r"[A-Za-z]{3}", v)), "")
        paths = {el.get("path") or "" for _, el in shown.values()}
        everywhere = paths if everywhere is None else everywhere & paths
        for key in add_tab(seen, tab, shown):
            value, el = seen[key]
            fields.append(FormField(
                key=key, label=(el.get("name") or "").strip(), role=el["role"], tab=tab, value=str(el.get("value") or ""),
                checked=value if isinstance(value, bool) else None, unit=(el.get("attrs") or {}).get("unit") or "",
                options=[o for o in ((el.get("attrs") or {}).get("options") or "").split(" | ") if o],
                enabled="insensitive" not in (el.get("states") or [])))
    if len(tabs) > 1:
        for f in fields:  # a field above the tabs needs no tab opened before it
            if (seen[f.key][1].get("path") or "") in (everywhere or set()):
                f.tab = ""
    return tabs, fields


def _same_window(snap: Snapshot, window: str) -> str:
    """The form's window as it is titled now: a changed form gets a '*' in front of its title in some apps."""
    return next((w for w in snap.windows if title_key(w) == title_key(window)), window)


async def _host_forms(driver: Any, route: list[str], snap: Snapshot, host: str, rules: list[str],
                      record: Record | None) -> list[Form]:
    """The forms of the rows of a window a menu opened: the ones its Edit button opens, or the fields the window
    shows next to its list for the selected row (HomeBank's accounts), which apply as they are typed. The window stays
    open."""
    out: list[Form] = []
    _, idle = await read_form(driver, snap, host)
    before = {f.key: f for f in idle}
    close = _button(snap, _same_window(snap, host), CANCEL)
    rows = rows_of(await driver.snapshot(), host)
    for role, row in [r for r in rows if r[1]][:HOST_ROWS]:
        snap = await driver.snapshot()
        el = find(snap, role, row, host)
        if el is None:
            continue
        await driver.act(_click(el))
        await asyncio.sleep(0.3)
        snap = await driver.snapshot()
        openers = openers_of(snap, host, rules)
        found: list[Form] = []
        base = Form(menu=route, host=host, host_cancel=close.name if close else "", row_role=role, row=row)
        for o in openers[:1]:
            form = base.model_copy(update={"opener": {"role": o.role, "name": (o.name or "").strip(), "op": "click"}})
            windows = list(snap.windows)
            act = _click(o)
            await driver.act(act)
            after = await _wait(driver, lambda s, w=windows: bool(_new_window(w, s)), OPEN_WAIT_S)
            if after is None:
                continue
            await asyncio.sleep(0.2)
            after = await driver.snapshot()
            form.window = title_key(_new_window(windows, after))
            if record is not None:
                await record(snap, act, after)
            form.tabs, form.fields = await read_form(driver, after, form.window, form)
            shown = await driver.snapshot()
            front = _same_window(shown, form.window)
            ok = _button(after, _new_window(windows, after), CONFIRM) or _button(shown, front, CONFIRM)
            no = _button(shown, front, CANCEL)
            form.confirm, form.cancel = (ok.name if ok else ""), (no.name if no else "")
            if await close_form(driver, _windows(snap), form.window) is None:
                return out  # the caller closes everything
            found.append(form)
        if not found:
            form = base.model_copy(update={"window": host, "confirm": base.host_cancel, "cancel": base.host_cancel})
            form.tabs, fields = await read_form(driver, snap, host, form)
            form.tables, form.sample = [], ""  # the list is the window's own
            form.fields = [f for f in fields if (b := before.get(f.key)) is None or b.enabled != f.enabled
                           or (b.value, b.checked) != (f.value, f.checked)]
            if any(f.enabled for f in form.fields) and form.confirm:
                found.append(form)
        for form in found:
            twin = next((f for f in out if f.window == form.window and f.opener == form.opener), None)
            if twin is not None:
                twin.rows.append(row)
            elif form.fields:
                form.rows = [row]
                out.append(form)
    return out


_WORTH = ("text", "entry", "password", "combo box", "spin button", "check box", "radio button", "slider", "list", "table", "tree",
          "page tab", "document")  # what a window has that can be set or read
CREATES = re.compile(r"^(add|new|create|insert|import|export|open|save)\b", re.I)
HOST_ROWS = 2  # rows looked at in a window a menu opens: its rows are data, alike


async def discover_menus(driver: Any, menus: list[MenuEntry], *, relaunch: Relaunch, rules: list[str] | None = None,
                         record: Record | None = None, on_step: Callable[[str], None] | None = None,
                         known: list[Form] | None = None, seconds: float = FIND_SECONDS,
                         dialogs: list[Dialog] | None = None) -> list[Form]:
    """Every window a menu entry opens, read tab by tab and closed again, except the ones a row's button opens too
    (`known`: Edit > Edit opens the form of the selected part). `dialogs`: what the sweep of the menus saw: the ones that only
    say something are not opened again."""
    step = on_step or (lambda _m: None)
    deadline = time.monotonic() + seconds
    home = await close_menus(driver)
    out: list[Form] = []
    empty = {tuple(d.route) for d in dialogs or [] if d.controls and not any(c.startswith(_WORTH) for c in d.controls)}
    took: list[float] = []
    stuck = 0
    for m in window_entries(menus):
        if time.monotonic() > deadline:
            step("windows of the menus: time is up")
            break
        if forbidden_by_rules(m.route[-1], rules or []) or tuple(m.route) in empty:
            continue
        form = Form(menu=m.route)
        # An entry without "..." is most often a command. How long the app takes for a window is known by then, so the wait
        # for one that will not come is short: 30 commands took CherryTree's survey two and a half minutes.
        sure = opens_dialog(m.route[-1])
        wait = OPEN_WAIT_S if sure or not took else min(OPEN_WAIT_S, max(1.0, 2 * max(took)))
        got = await _open_menu_form(driver, m.route, record, wait=wait, took=took)
        if got is None and sure and stuck < 3:
            # A window nobody sees (a list that popped up) can hold all input: every later entry then opens nothing.
            stuck += 1
            home = await relaunch()
            got = await _open_menu_form(driver, m.route, record, wait=wait, took=took)
        if got is None:
            snap = await driver.snapshot()
            if _windows(snap) != _windows(home):
                home = await relaunch()
            continue
        after, window = got
        form.window = title_key(window)
        if CREATES.search(form.window):  # it makes something new: a task, not settings to read or change
            if await close_form(driver, _windows(home), form.window) is None:
                home = await relaunch()
            continue
        form.tabs, form.fields = await read_form(driver, after, form.window, form)
        shown = await driver.snapshot()
        front = _same_window(shown, form.window)
        ok = _button(after, got[1], CONFIRM) or _button(shown, front, CONFIRM)
        no = _button(shown, front, CANCEL)
        form.confirm, form.cancel = (ok.name if ok else ""), (no.name if no else "")
        inner = await _host_forms(driver, m.route, shown, form.window, rules or [], record)
        for f in inner:
            step(f"form '{f.window}' of '{f.row}': {len(f.fields)} fields" + (f" on {len(f.tabs)} tabs" if f.tabs else ""))
        out += inner
        if await close_form(driver, _windows(home), form.window) is None:
            home = await relaunch()
        same = any(k.window == form.window and not k.host and {f.key for f in k.fields} == {f.key for f in form.fields}
                   for k in [*(known or []), *out])
        if (form.fields or form.tables) and not same:
            out.append(form)
            step(f"window '{form.window}' of {m.path}: {len(form.fields)} fields"
                 + (f", {len(form.tables)} tables" if form.tables else ""))
    return out


def _held(form: Form) -> list[tuple]:
    return [(f.key, f.value, f.checked) for f in form.fields]


async def discover(driver: Any, *, relaunch: Relaunch, rules: list[str] | None = None, record: Record | None = None,
                   on_step: Callable[[str], None] | None = None, seconds: float = FIND_SECONDS) -> list[Form]:
    """Every form the rows of the main window open, read and cancelled."""
    step = on_step or (lambda _m: None)
    rules = rules or []
    deadline = time.monotonic() + seconds
    home = await close_menus(driver)
    window = home.window_title
    out: list[Form] = []
    failed: set[tuple] = set()
    crashed: set[tuple] = set()
    # A button that worked before any row was selected and shows two rows the same values is the app's ("Edit
    # preferences" in a toolbar), not the row's: its form needs no row, and the rows are opened another way.
    at_start = {(o.name or "").strip() for o in openers_of(home, window, rules)}
    of_app: set[str] = set()
    views: list[list[str]] = [[]]
    seen_tabs = set()
    for e in _main(home, window):
        if e.role == "page tab" and e.name and "insensitive" not in e.states and e.name not in seen_tabs:
            seen_tabs.add(e.name)
            views.append([e.name])
    if len(views) > 1:
        views.pop(0)
    n = 0
    while n < len(views) and n < MAX_VIEWS and time.monotonic() < deadline:
        view = views[n]
        n += 1
        snap = await driver.snapshot()
        if n > 1 and snap.window_title != home.window_title:
            # A click on a row changed the document (a check box in a table): the next page is read as the app opens.
            window = (await relaunch()).window_title
        snap = await go_to(driver, view, window)
        if snap is None:
            continue
        for e in _main(snap, window):  # tabs inside this page
            if e.role == "page tab" and e.name and e.name not in seen_tabs and "insensitive" not in e.states:
                seen_tabs.add(e.name)
                views.append([*view, e.name])
        rows = rows_of(snap, window) or [("", "")]
        i = -1
        while (i := i + 1) < len(rows):
            role, row = rows[i]
            if time.monotonic() > deadline:
                step("forms: time is up")
                break
            if role:
                el = find(snap, role, row, window)
                if el is None:
                    continue
                await driver.act(_click(el))
                await asyncio.sleep(0.15)
                snap = await driver.snapshot()
            openers = [{"role": o.role, "name": (o.name or "").strip(), "op": "click"}
                       for o in openers_of(snap, window, rules) if (o.name or "").strip() not in of_app]
            if not openers and role:
                openers = [{"role": role, "name": "", "op": "double_click"}]  # no button: a row opens itself
            for opener in openers:
                key = (tuple(view), role if role != "tree item" else row, opener["name"], opener["op"])
                if key in failed:
                    continue
                form = Form(view=view, row_role=role, row=row, opener=opener)
                got = await open_form(driver, form, window, record)
                if got is None:
                    snap = await driver.snapshot()
                    if not snap.windows and key not in crashed:  # the app died, not the form: once more
                        crashed.add(key)
                        step(f"forms: the app closed at '{opener['name']}' of '{row}': starting it again")
                        snap = await relaunch()
                        window = snap.window_title
                        snap = await go_to(driver, view, window, snap) or snap
                        i -= 1
                        break
                    failed.add(key)
                    if _windows(snap) != _windows(home):
                        step(f"forms: '{opener['name'] or 'double click'}' on '{row}' opened {snap.windows}: starting again")
                        snap = await relaunch()
                        window = snap.window_title
                        snap = await go_to(driver, view, window) or snap
                    continue
                after, form.window = got
                form.window = title_key(form.window)
                base = _windows(home)
                form.tabs, form.fields = await read_form(driver, after, form.window, form)
                shown = await driver.snapshot()
                front = _same_window(shown, form.window)
                # On the last tab its buttons may be others ("Plot" where the first tabs have "OK").
                ok = _button(after, got[1], CONFIRM) or _button(shown, front, CONFIRM)
                no = _button(shown, front, CANCEL)
                form.confirm, form.cancel = (ok.name if ok else ""), (no.name if no else "")
                back = await close_form(driver, base, form.window)
                if back is None:
                    back = await relaunch()
                    window = back.window_title
                snap = await go_to(driver, view, window, back) or back
                twin = next((f for f in out if f.alike() == form.alike() and f.row_role == role
                             and f.opener == form.opener), None)
                if twin is not None and role and opener["name"] in at_start and _held(twin) == _held(form):
                    of_app.add(opener["name"])
                    twin.row_role, twin.row, twin.rows = "", "", []
                    step(f"form '{form.window}' is the same for every row: it is the app's, not a row's")
                    i = -1  # the rows once more, by their other ways in
                    break
                if twin is not None:
                    twin.rows.append(row)
                elif form.fields:
                    form.rows = [row] if row else []
                    out.append(form)
                    step(f"form '{form.window}'" + (f" of '{row}'" if row else "") + f": {len(form.fields)} fields"
                         + (f" on {len(form.tabs)} tabs" if form.tabs else ""))
            if i == len(rows) - 1 and role in ("tree item", "list item"):
                snap = await more_rows(driver, snap, window, (role, row))
                rows += [r for r in rows_of(snap, window) if r not in rows and r[0] == role][:MAX_ROWS[role] - len(rows)]
    return out


def other_value(f: FormField) -> str | None:
    """Another value to try in the field, near the one it holds; None when it cannot be told."""
    if not f.enabled:
        return None
    if f.checked is not None:
        return "off" if f.checked else "on"
    if f.role == "combo box":
        return next((o for o in f.options if o.strip().lower() != f.value.strip().lower()), None) if f.value else None
    m = re.fullmatch(r"-?\d+(?:\.\d+)?", f.value.strip())
    if not m:
        # Free text: a comment, a number of an account. A field that takes only some words (a category, a date) does
        # not keep this one and is no argument then.
        return f"{f.value or 'Test'} 2" if f.role in ("text", "entry") and len(f.value) <= 60 and "\n" not in f.value else None
    v = float(f.value)
    if "." not in f.value:
        return str(int(v) + 1).zfill(len(f.value.strip()))  # an account number keeps its leading zero
    places = min(len(f.value.split(".")[1]), 3)
    new = f"{v * 1.2:.{places}f}"
    return new if float(new) != v else f"{v + 10 ** -places:.{places}f}"


def same_value(a: str, b: str) -> bool:
    a, b = (a or "").strip().lower(), (b or "").strip().lower()
    if a == b:
        return True
    try:
        return abs(float(a) - float(b)) < 1e-6 * max(1.0, abs(float(a)))
    except ValueError:
        return False


def held(f: FormField, now: dict[str, FormField], want: str) -> bool:
    g = now.get(f.key)
    if g is None:
        return False
    return (g.checked == (want == "on")) if f.checked is not None else same_value(g.value, want)


def _as_shown(f: FormField, now: dict[str, FormField], v: str) -> str:
    """The value as the form shows it once kept (3.00 is shown as 3.0): what a test must look for."""
    return v if f.checked is not None else now[f.key].value


async def _set_tab(driver: Any, snap: Snapshot, window: str, values: list[tuple[FormField, str]]) -> Snapshot:
    """Sets fields of one tab, one after the other, and looks at the screen once they all are."""
    if values and values[0][0].tab:
        snap = await _tab(driver, snap, window, values[0][0].tab)
    for f, value in values:
        el = find(snap, f.role, f.label, window)
        if el is None or "insensitive" in el.states:
            continue
        if f.checked is not None:
            if ("checked" in el.states) != (value == "on"):
                await driver.act(_click(el))
                snap = await driver.snapshot()  # a check box may grey out the fields after it
        elif f.role == "combo box":
            await driver.act(Action(kind="select", element_id=el.id, selector=el.selector(), text=value))
            snap = await driver.snapshot()  # an option may change the fields after it
        else:
            await driver.act(Action(kind="type", element_id=el.id, selector=el.selector(), text=value, clear=True))
            await driver.act(Action(kind="key", keys="Tab"))
    await asyncio.sleep(0.1)
    return await driver.snapshot()


async def _round(driver: Any, form: Form, window: str, base: list[str],
                 values: list[tuple[FormField, str]], row_after: str | None = None) -> dict[str, FormField] | None:
    """Sets the values, confirms, opens the form again (of the row `row_after`, when it has another name then) and
    reads it: what it holds now. None when a step failed."""
    got = await open_form(driver, form, window)
    if got is None:
        return None
    snap, front = got
    for tab in dict.fromkeys(f.tab for f, _ in values):
        snap = await _set_tab(driver, snap, _same_window(snap, front), [(f, v) for f, v in values if f.tab == tab])
        if title_key(snap.window_title) != title_key(front) and _windows(snap) != base:
            return None  # a question or another window came up: a field does more than hold a value
    ok = find(snap, "push button", form.confirm, _same_window(snap, front))
    if ok is None:
        return None
    was = _windows(snap)
    await driver.act(_click(ok))
    if form.host:  # its form is closed, the window it is in is still open
        if await _wait(driver, lambda s: _windows(s) != was, CLOSE_WAIT_S) is None or \
                await close_form(driver, base, form.host) is None:
            return None
    elif await _wait(driver, lambda s: _windows(s) == base, CLOSE_WAIT_S) is None:
        return None
    if (got := await open_form(driver, form, window, row=row_after)) is None:
        return None
    _, now = await read_form(driver, *got)
    if await close_form(driver, base, got[1]) is None:
        return None
    return {f.key: f for f in now}


def names_row(form: Form, f: FormField) -> bool:
    """Whether the field holds the name its row is called by ("Alimony" of the row "Alimony [-]")."""
    mine, row = f.value.strip().lower(), form.row.strip().lower()
    return f.role in ("text", "entry") and bool(mine) and (mine == row or (len(mine) > 2 and row.startswith(mine + " ")))


def renamed_row(form: Form, f: FormField, new: str) -> str:
    """What the row is called once its name is `new`: what it shows besides stays ("Alimony [-]", "Alimony 2 [-]")."""
    return new + form.row.strip()[len(f.value.strip()):]


def settable(form: Form) -> list[tuple[FormField, str]]:
    out = []
    for f in form.fields:
        if names_row(form, f):
            f.why = "it names the row the tools find the form by"
            continue
        new = other_value(f)
        if new is None:
            f.why = f.why or ("greyed out" if not f.enabled else "no other value to try is known")
        else:
            out.append((f, new))
    return out


class Progress:
    """The forms of a run on disk, written after each step: a run that is stopped half way (the computer restarts)
    goes on with the next form instead of opening and trying them all again."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> tuple[list[Form], bool]:
        """(the forms, whether all of them were found)."""
        try:
            data = json.loads(self.path.read_text())
            return [Form.model_validate(f) for f in data["forms"]], bool(data["found"])
        except (OSError, ValueError, KeyError, TypeError):
            return [], False

    def save(self, forms: list[Form], found: bool = True) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        part = self.path.with_suffix(".part")
        part.write_text(json.dumps({"found": found, "forms": [f.model_dump() for f in forms]}))
        part.replace(self.path)


async def prove(driver: Any, forms: list[Form], *, relaunch: Relaunch, on_step: Callable[[str], None] | None = None,
                seconds: float = PROVE_SECONDS, save: Callable[[list[Form]], None] | None = None) -> int:
    """Sets every field of every form and looks whether the form kept it: the number of proven fields. The app is
    changed only in its throwaway copy; the caller starts it again."""
    step = on_step or (lambda _m: None)
    deadline = time.monotonic() + seconds
    total = 0
    hopeless: set[tuple[str, str, str]] = set()
    snap = await driver.snapshot()
    for form in forms:
        if form.tried:
            total += sum(f.proven is not None for f in form.fields)
            hopeless |= {(f.tab, f.label, f.role) for f in form.fields if f.proven is None and f.why.startswith("it did not keep")}
            continue
        if not form.confirm or time.monotonic() > deadline:
            continue
        todo = settable(form)
        named = next((f for f in form.fields if f.enabled and names_row(form, f)), None)
        if not todo and named is None:
            continue
        if form.menu and not form.host and form.confirm.strip("_").lower() != "ok":
            continue  # Export, Apply: a command of the menu, not settings that stay
        if APP_WIDE.search(form.menu[-1] if form.menu else "" if form.row else f"{form.opener.get('name')} {form.window}"):
            # The app's language, units and folders stay after a restart and change every other form: read only.
            for f, _ in todo:
                f.why = "a setting of the whole app: not tried"
            continue
        window, base = snap.window_title, _windows(snap)
        was = title_key(window) == window  # nothing unsaved in the document
        started = time.monotonic()

        async def attempt(values: list[tuple[FormField, str]]) -> bool:
            """One round; the fields that held are marked. False when the form did not get through it."""
            nonlocal snap, window, base
            now = await _round(driver, form, window, base, values)
            if now is None:
                snap = await relaunch()
                window, base = snap.window_title, _windows(snap)
                return False
            for f, v in values:
                if held(f, now, v):
                    f.proven = _as_shown(f, now, v)
                else:
                    f.why = f"it did not keep {v!r}"
            return True

        def left() -> list[tuple[FormField, str]]:
            return [(f, v) for f, v in todo if f.proven is None]

        if todo and not await attempt(todo):  # one field opened something: each tab on its own finds which tab it is on
            for tab in list(dict.fromkeys(f.tab for f, _ in todo)):
                await attempt([(f, v) for f, v in todo if f.tab == tab])
        elif 1 < len(left()) < len(todo):
            await attempt(left())  # without the fields that held: they may have worked out these (a sweep's angle)
        # Alone, but only fields no other form has shown to be hopeless: the forms of one app share theirs (the
        # greyed out mass on the Override tab of every part), so what the first form taught is not tried again.
        alone = [(f, v) for f, v in left() if (f.tab, f.label, f.role) not in hopeless][:ALONE_MAX]
        for f, v in alone:
            if time.monotonic() > deadline:
                break
            if not await attempt([(f, v)]):
                f.why = "setting it opened something else"
            if f.proven is None:
                hopeless.add((f.tab, f.label, f.role))
        if form.menu and not form.host and was and not OF_DOCUMENT.search(form.menu[-1]) and title_key(snap.window_title) == title_key(window):
            now_title = (await driver.snapshot()).window_title
            if now_title != window:  # OK changed the document: a command (a filter, a scaling), not settings
                for f in form.fields:
                    f.proven, f.why = None, "its OK changes the document"
                snap = await relaunch()
        # Its name last, on its own: with the new name the row is found, or the field is no argument.
        if named is not None:
            new = f"{named.value} 2"
            row_after = renamed_row(form, named, new)
            now = await _round(driver, form, window, base, [(named, new)], row_after=row_after)
            if now is not None and held(named, now, new):
                named.proven, named.renames, named.why = new, True, ""
            snap = await relaunch()  # the row has its old name again
            window, base = snap.window_title, _windows(snap)
        form.tried = True
        if save is not None:
            save(forms)
        kept = [f for f in form.fields if f.proven is not None]
        total += len(kept)
        step(f"form '{form.window}'" + (f" of '{form.row}'" if form.row else "")
             + f": {len(kept)} of {len(form.fields)} fields hold a new value ({time.monotonic() - started:.0f} s)")
    return total


def _words(text: str) -> set[str]:
    return {re.sub(r"(?<=\w{3})s$", "", w) for w in re.findall(r"[a-z0-9]+", text.lower())}


CHANGE_RX = re.compile(r"\b(change|set|edit|adjust|modify|configure|resize|choose|select|read|view|check|show|turn)\b", re.I)


def covers_task(forms: list[Form], task: str) -> bool:
    """Whether a proven form does the task already ("change the body tube length"): it names the form's row or
    subject and one of its proven fields, and asks for a change or a look, not for a new or deleted part."""
    from nightskill.generation.forms import subject

    want = _words(task)
    if not CHANGE_RX.search(task) or re.search(r"\b(add|new|create|delete|remove|export|import|run|open)\b", task, re.I):
        return False
    for f in forms:
        about = [_words(f.row), _words(subject(f).replace("_", " "))]
        # "the fin count": the last word of a part's name is often left out or used alone ("fin set", "tube").
        named = any(a and (a <= want or len(a) > 1 and len(a & want) * 2 >= len(a)) for a in about)
        if named and any((_words(x.label) - {"of", "to"}) & want for x in f.fields if x.proven is not None):
            return True
    return False


def text(forms: list[Form]) -> str:
    """The proven forms in a few lines, for the planner: what needs no group of its own."""
    lines = []
    for f in forms:
        kept = [x.key for x in f.fields if x.proven is not None]
        if kept:
            lines.append(f"- {f.window}" + (f" of {f.row!r}" if f.row else "") + f": {', '.join(kept[:14])}"
                         + (f" and {len(kept) - 14} more" if len(kept) > 14 else ""))
    return "\n".join(lines)
