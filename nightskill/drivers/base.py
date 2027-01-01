"""UIDriver interface and the data model shared by every driver.

A driver turns an operating system accessibility tree (AT-SPI, UI Automation,
macOS AX, a browser accessibility snapshot) into a flat list of `Element`s and
performs `Action`s on them. Agents never guess pixels: they act on element ids
from the latest snapshot. Coordinates are only used for the overlay and for
the vision fallback, when the accessibility tree is missing or useless.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from nightskill.drivers.drawn_rows import names_row
from nightskill.drivers.words import ACCOUNT_DANGER_RX, COMPOSER_RX, MESSAGE_RX, SEARCH_RX, fold

ACTIONABLE_ROLES = {
    "push button",
    "button",
    "toggle button",
    "menu item",
    "check menu item",
    "radio menu item",
    "menu",
    "combo box",
    "combobox",
    "text",
    "textbox",
    "entry",
    "password text",
    "check box",
    "checkbox",
    "radio button",
    "radio",
    "page tab",
    "tab",
    "list item",
    "listitem",
    "table cell",
    "link",
    "spin button",
    "spinbutton",
    "slider",
    "tree item",
    "treeitem",
    "icon",
    "menuitem",
    "option",
    "switch",
}

TEXT_ROLES = {"label", "status bar", "heading", "paragraph", "static", "statictext", "text", "caption", "terminal"}

ActionKind = Literal["click", "double_click", "type", "key", "select", "scroll", "click_xy", "focus", "wait", "navigate", "drag",
                     "draw", "canvas_change", "read_drawn", "upload"]
DRAG_DEFAULT = (0.35, 0.35, 0.65, 0.65)


def own_home() -> bool:
    """Whether the apps run with a HOME of nightskill's (a private desktop, the sandbox container), not yours."""
    home = Path.home()
    return os.environ.get("NIGHTSKILL_OWN_HOME") == str(home) or "private-desktop" in home.parts or "DESKTOP_SLOTS" in os.environ


def clean_up(app: dict[str, Any]) -> bool:
    """Runs the command that clears what an app keeps (`reset`), so it starts as new. Only in a HOME of nightskill's: the
    command empties Documents too, and on your own screen those are your files. Whether it ran."""
    command = app.get("reset")
    if not command or not own_home():
        return False
    shell: Any = ["bash", "-lc", command] if shutil.which("bash") else command
    subprocess.run(shell, shell=isinstance(shell, str), capture_output=True, timeout=30, errors="ignore")  # noqa: S602
    return True


def drag_fractions(text: str | None) -> tuple[float, float, float, float]:
    """'0.2,0.3 -> 0.6,0.7': where a drag starts and ends, as fractions of the element's box (so a tool works
    whatever the size of the canvas). Missing or unreadable: across the middle of the element."""
    nums = [float(n) for n in re.findall(r"\d*\.?\d+", text or "")]
    if len(nums) != 4:
        return DRAG_DEFAULT
    return tuple(min(max(n, 0.0), 1.0) for n in nums)  # type: ignore[return-value]


def drag_points(box: tuple[float, float, float, float], text: str | None) -> tuple[float, float, float, float]:
    """Start and end of a drag in the coordinates of box (x, y, width, height)."""
    x, y, w, h = box
    fx1, fy1, fx2, fy2 = drag_fractions(text)
    return x + fx1 * w, y + fy1 * h, x + fx2 * w, y + fy2 * h


DRAW_MODES = ("drag", "clicks")
POINT_RX = re.compile(r"(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)")


def draw_strokes(text: str | None) -> list[list[tuple[float, float]]]:
    """'10,20 30,40; 50,60 70,80': strokes in an image's own pixels, each a list of points, ';' between strokes (a
    new line works too). A stroke of one point is a dab."""
    strokes = []
    for part in re.split(r"[;\n]", text or ""):
        pts = [(float(a), float(b)) for a, b in POINT_RX.findall(part)]
        if pts:
            strokes.append(pts)
    return strokes

# Web element hints shown to the agent, in this order (see BrowserDriver).
WEB_HINTS = ("detail", "icon", "css", "href", "placeholder", "type", "unit", "options", "context", "expanded", "required", "repeat", "hint")


SHORT_ID = re.compile(r"^e\d+\s+")
QUOTED = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"")


def parse_short(line: str) -> tuple[str, str, str]:
    """(role, name, rest) of a line Element.short() wrote: "e1 textbox 'New task title' [focused] #new-todo
    in 'new-form'" gives ('textbox', 'New task title', "[focused] #new-todo in 'new-form'"). The name is the
    first quoted text right after the role words; a line with no name has an empty one."""
    import ast

    text = SHORT_ID.sub("", line.strip(), count=1)
    role_words: list[str] = []
    pos = 0
    for m in re.finditer(r"\S+", text):
        word = m.group(0)
        if word[0] in "'\"[#(" or "=" in word or (word == "in" and text[m.end():].lstrip()[:1] in "'\""):
            pos = m.start()
            break
        role_words.append(word)
        pos = m.end()
    rest = text[pos:].strip()
    name = ""
    q = QUOTED.match(rest)
    if q:
        try:
            name = str(ast.literal_eval(q.group(0)))
        except (ValueError, SyntaxError):
            name = q.group(0)[1:-1]
        rest = rest[q.end():].strip()
    return " ".join(role_words), name, rest


SILENT = "The app cannot be read"  # said of an app without accessibility (agents/orchestrator.check_readable)


class Element(BaseModel):
    id: str  # short id valid for one snapshot, e.g. "e12" (accessibility) or "v3" (vision)
    role: str
    name: str = ""
    value: str | None = None  # current text content (entries, labels, displays)
    states: list[str] = Field(default_factory=list)
    bbox: tuple[int, int, int, int] | None = None  # x, y, w, h in screen coordinates
    actions: list[str] = Field(default_factory=list)
    path: str = ""  # structural path, stable across snapshots of the same screen
    window: str = ""
    source: Literal["accessibility", "vision"] = "accessibility"
    # Web only: what the HTML says beyond the accessibility tree. css is a stable unique selector
    # (data-testid, #id, name), href the link target, context the row or form the element sits in.
    attrs: dict[str, str] = Field(default_factory=dict)

    @property
    def center(self) -> tuple[int, int] | None:
        if not self.bbox:
            return None
        x, y, w, h = self.bbox
        return x + w // 2, y + h // 2

    def selector(self) -> dict[str, Any]:
        sel = {"role": self.role, "name": self.name, "path": self.path, "window": self.window}
        if self.attrs.get("css"):
            sel["css"] = self.attrs["css"]
        if self.attrs.get("detail"):
            sel["entry"] = True  # one of a list that moves: its place says nothing about which one it is
        return sel

    def label(self) -> str:
        name = self.name or (self.value or "")[:40]
        return f"{self.role} '{name}'" if name else self.role

    def short(self) -> str:
        """One line per element, the format agents see."""
        parts = [self.id, self.role]
        if self.name:
            parts.append(repr(self.name[:CUT_NAME]))
        if self.value and self.value != self.name:
            parts.append(f"value={self.value[:60]!r}")
        flags = [s for s in self.states if s in ("checked", "selected", "focused", "expanded", "insensitive", "editable")]
        if flags:
            parts.append("[" + ",".join(flags) + "]")
        for key in WEB_HINTS:
            v = self.attrs.get(key)
            if not v or (key == "placeholder" and v == self.name):
                continue
            if key == "css":
                parts.append(v)
            elif key == "detail":  # an entry of a list: what it shows now, next to the name it keeps
                parts.append(f"shows {v[:60]!r}")
            elif key == "context":
                parts.append(f"in {v[:50]!r}")
            elif key == "href":
                parts.append(f"href={v[:60]}" + (" (leaves the app)" if self.attrs.get("external") else ""))
            elif key in ("required",):
                parts.append(key)
            elif key == "repeat":
                parts.append(f"(one of {v} alike entries)")
            else:
                parts.append(f"{key}={v[:60]}")
        return " ".join(parts)


class Snapshot(BaseModel):
    app: str
    driver: str
    window_title: str = ""
    windows: list[str] = Field(default_factory=list)
    elements: list[Element] = Field(default_factory=list)
    texts: list[str] = Field(default_factory=list)  # visible static text (labels, displays)
    screen: tuple[int, int] = (1280, 800)
    platform: str = "linux"  # linux | windows | macos | web
    url: str = ""  # web: the page address
    frames: list[str] = Field(default_factory=list)  # web: the addresses of the app's frames (a frameset's pages)
    # Data tables as {"columns": [...], "rows": [[cell, ...]]}, and the confirmations or errors on the page (desktop: what
    # the message box in front says).
    tables: list[dict[str, Any]] = Field(default_factory=list)
    messages: list[str] = Field(default_factory=list)
    human_check: str = ""  # web: how the page asks to prove that a person is there ("Prove your humanity"), or ""
    toolkit: str = ""  # desktop: the toolkit the app is built with, as the accessibility API names it ("" if unknown)
    ts: float = Field(default_factory=time.time)
    error: str | None = None

    def actionable(self) -> list[Element]:
        return [e for e in self.elements if e.actions and "insensitive" not in e.states]

    def by_id(self, element_id: str) -> Element | None:
        for e in self.elements:
            if e.id == element_id:
                return e
        return None

    @property
    def useful(self) -> bool:
        """True when the accessibility tree is good enough to act on without vision."""
        named = [e for e in self.actionable() if e.name or e.value]
        return len(named) >= 2

    def compact(self, max_elements: int = 80) -> str:
        """Token-cheap text rendering for prompts."""
        lines = [f"window: {self.window_title!r}"]
        if self.platform == "macos":
            lines.append("platform: macOS (shortcuts use cmd, for example cmd+s)")
        elif self.platform == "windows":
            lines.append("platform: Windows")
        elif self.platform == "web":
            if self.url:
                lines.append(f"url: {self.url}")
            lines.append("web hints: #id or [data-testid] = stable selector, in '...' = the row or form it belongs to, "
                         "href = where a link goes (open_url opens it)")
        if len(self.windows) > 1:
            lines.append("open windows: " + ", ".join(repr(w) for w in self.windows))
        if self.texts:
            lines.append("visible text: " + " | ".join(t[:60] for t in self.texts[:20]))
        # A desktop table as its rows. Cell by cell, the first table on the screen filled the list and hid the one that an
        # action had just opened beside it.
        tables = [t for t in self.tables if t.get("rows")][:4] if self.platform != "web" else []
        for t in tables:
            lines.append(table_text(t))
        acts = self.actionable()
        lines.append(f"actionable elements ({len(acts)}):")
        if tables and len(acts) > max_elements:
            acts = sorted(acts, key=lambda e: e.role == "table cell")
        if len(acts) > max_elements:
            # What does not fit is what says nothing: 91 nameless swatches of a color palette hid Inkscape's menus.
            acts = sorted(acts, key=lambda e: not (e.name or e.value or e.attrs))
        # The window in front first: with a dialog open over a big main window (GIMP's Export Image), the dialog's
        # own controls would otherwise come after the main window's and be cut off.
        front = [e for e in acts if e.window and e.window == self.window_title] if len(self.windows) > 1 else []
        if front and len(front) < len(acts):
            rest = [e for e in acts if e.window != self.window_title]
            acts = front + rest
            heads = {0: f"  in the window in front, {self.window_title!r}:", len(front): "  in the other windows:"}
        else:
            heads = {}
        for i, e in enumerate(acts[:max_elements]):
            if i in heads:
                lines.append(heads[i])
            lines.append("  " + e.short())
        if len(acts) > max_elements:
            lines.append(f"  ... {len(acts) - max_elements} more")
        return "\n".join(lines)


def table_text(table: dict[str, Any], most: int = 14) -> str:
    """A data table for a prompt: its size, its columns and its first rows."""
    def line(cells: list[Any]) -> str:
        return " | ".join(str(c or "")[:28] for c in cells[:16])

    rows = table["rows"]
    named = [c for c in table.get("columns") or [] if c]
    head = f"table, {len(rows)} rows" + (f", columns: {line(table['columns'])}" if named else "") + ":"
    more = [f"    ... {len(rows) - most} more rows"] if len(rows) > most else []
    return "\n".join([head, *("    " + line(r) for r in rows[:most]), *more])


class Action(BaseModel):
    kind: ActionKind
    element_id: str | None = None
    selector: dict[str, Any] | None = None  # role/name/path/window; resolved by the driver
    text: str | None = None  # for type / select
    keys: str | None = None  # for key, xdotool syntax, e.g. "ctrl+s", "Escape"
    # for navigate (web): a path or URL of the same site, in `text`
    x: int | None = None  # for click_xy
    y: int | None = None
    clear: bool = False  # for type: replace current content
    delta: int = 0  # for scroll
    # for draw: "drag" (the button is held along each stroke: a brush stroke, a box from corner to corner) or
    # "clicks" (a click on each point: the corners of a free selection)
    mode: str | None = None
    # web: the browser's own question that this action brings up ("Delete this task?") is answered OK. Without it a
    # question about deleting, sending or paying is answered Cancel.
    confirm: bool = False

    def key(self) -> str:
        """Stable identity of the action for the app graph."""
        target = ""
        if self.selector:
            target = f"{self.selector.get('role')}|{self.selector.get('name')}|{self.selector.get('path')}"
        elif self.x is not None:
            target = f"xy:{self.x // 20},{self.y // 20}"
        arg = self.text if self.kind in ("type", "select", "navigate", "drag", "upload") else self.keys or ""
        return f"{self.kind}:{target}:{arg or ''}"

    def describe(self) -> str:
        target = ""
        if self.selector:
            target = f"{self.selector.get('role')} '{self.selector.get('name')}'"
        if self.kind == "type":
            return f"type {self.text!r} into {target}"
        if self.kind == "key":
            return f"press {self.keys}"
        if self.kind == "click_xy":
            return f"click at ({self.x},{self.y})"
        if self.kind == "navigate":
            return f"open {self.text}"
        if self.kind == "drag":
            f = drag_fractions(self.text)
            return f"drag in {target} from {f[0]:g},{f[1]:g} to {f[2]:g},{f[3]:g}"
        if self.kind == "draw":
            strokes = draw_strokes(self.text)
            n = sum(len(s) for s in strokes)
            how = "click at" if self.mode == "clicks" else "drag through"
            return f"{how} {n} point{'s' * (n != 1)} of the image in {len(strokes)} stroke{'s' * (len(strokes) != 1)}"
        if self.kind == "canvas_change":
            return "measure how much of the canvas changed since the last draw"
        if self.kind == "read_drawn":
            return "read the text that is only drawn on the screen"
        return f"{self.kind} {target}".strip()


class ActionResult(BaseModel):
    ok: bool
    error: str | None = None
    target: Element | None = None  # resolved element, for the UI overlay
    point: tuple[int, int] | None = None  # where the pointer went, for the overlay
    note: str | None = None  # what the action did that the screen's text does not show (a canvas that changed)
    waited: float | None = None  # the driver watched the app until it was done, for this many seconds: no pause is needed


# learn --account: the app is your own account, not a throwaway copy. Whatever an agent plans or a generated
# test does, the driver refuses what would act in it for real: a click on Send, Post, Reply, Delete and the like,
# typing into a message box, Enter outside a search field, and clicks on bare screen points (an unnamed icon may
# be Send). The run still opens, reads and searches everything.
ACCOUNT_ENV = "NIGHTSKILL_ACCOUNT_MODE"
SEARCH_ROLES = {"search box", "searchbox", "combo box", "combobox", "spin button"}
ENTER_KEYS = {"return", "enter", "kp_enter"}
# Keys that only move around or look things up. Any other key may be an app's shortcut in your account (Gmail
# deletes a mail with #, archives with e): refused.
SAFE_KEYS = {"escape", "esc", "tab", "shift+tab", "up", "down", "left", "right", "page_up", "page_down", "pageup",
             "pagedown", "prior", "next", "home", "end", "ctrl+a", "ctrl+c", "ctrl+f", "ctrl+k", "ctrl+home",
             "ctrl+end", "alt+left", "alt+right", "f5", "space", "shift+up", "shift+down", "arrowup", "arrowdown",
             "arrowleft", "arrowright", "backspace", "ctrl+backspace"}


def account_mode() -> bool:
    return os.environ.get(ACCOUNT_ENV, "").strip().lower() in ("1", "true", "yes", "on")


def _label(el: "Element") -> str:
    a = el.attrs or {}
    # What the page calls the control whatever language it shows: an icon's name ("send"), a test id ("compose-box").
    marks = [re.sub(r"[\W_]+", " ", a.get(k, "")) for k in ("icon", "css", "href")]
    return " ".join(x for x in (el.name, a.get("placeholder", ""), a.get("aria", ""), a.get("title", ""), *marks) if x)


def _is_search(el: "Element | None") -> bool:
    if el is None:
        return False
    if (el.role or "").lower() in SEARCH_ROLES or el.attrs.get("type") == "search" or el.attrs.get("search"):
        return True
    if el.attrs.get("editor") and MESSAGE_RX.search(_label(el)):
        return False  # a message box, also when the person it writes to has a name that reads like a search
    return bool(SEARCH_RX.search(_label(el)))


def writes_message(el: "Element") -> bool:
    """A field that is not a search and writes something others may read: named like a message box, or any rich or
    many-line text field, whatever its name says in whatever language."""
    return not _is_search(el) and (bool(el.attrs.get("editor")) or bool(COMPOSER_RX.search(_label(el))))


def account_refusal(driver: Any, action: "Action", el: "Element | None" = None) -> str | None:
    """Why the action must not run in your own account (learn --account), or None. Call it before acting, once
    without the element and once with it when one was found. Off unless NIGHTSKILL_ACCOUNT_MODE is set."""
    if not account_mode():
        return None
    why = "not done in your own account (learn --account)"
    kind = action.kind
    if kind == "key":
        combos = [k.lower() for k in (action.keys or "").split()]
        for c in combos:
            if c.split("+")[-1] in ENTER_KEYS:
                if not getattr(driver, "_account_search", False):
                    return f"Enter outside a search field may send: {why}"
            elif c not in SAFE_KEYS:
                return f"the key {c} may be a shortcut that changes the account: {why}"
        return None
    if kind == "click_xy" or (kind == "type" and el is None and action.x is not None):
        return f"a click on a bare screen point may hit Send: {why}"
    if kind == "type" and "\n" in (action.text or ""):
        return f"a line break in a message box sends it: {why}"
    if el is None:
        return None
    label = _label(el)
    if kind in ("click", "double_click", "select", "focus", "drag"):
        driver._account_search = False  # the focus moves: a chat opened after a search focuses its message box
        m = ACCOUNT_DANGER_RX.search(f"{label} {action.text or ''}" if kind == "select" else label)
        if m and not _is_search(el):
            return f"{el.role} '{el.name}' ({m.group(0)}) would act in the account: {why}"
        return None
    if kind == "type":
        search = _is_search(el)
        driver._account_search = search
        if writes_message(el):
            return f"typing into '{el.name or label}' writes a message: {why}"
    return None


class UIDriver(ABC):
    """Common interface. Implementations: LinuxAtspiDriver (AT-SPI2), WindowsUIADriver
    (UI Automation), MacAXDriver (macOS Accessibility), BrowserDriver (Playwright) and
    RemoteDriver (HTTP proxy to a sandbox slot or host daemon running one of them)."""

    name: str = "base"

    @abstractmethod
    async def launch(self, app: dict[str, Any]) -> None: ...

    @abstractmethod
    async def snapshot(self) -> Snapshot: ...

    @abstractmethod
    async def act(self, action: Action) -> ActionResult: ...

    @abstractmethod
    async def screenshot(self) -> bytes: ...

    @abstractmethod
    async def reset(self, hard: bool = False) -> None: ...

    async def close(self) -> None:  # pragma: no cover - optional
        return None


# Roles of list entries, named after their data and more. Never buttons: "Delete" must not find "Delete all".
ENTRY_ROLES = {"link", "listitem", "list item", "row", "table row", "cell", "table cell", "option", "heading"}


ROW_ROLES = ENTRY_ROLES | {"tree item", "treeitem", "label", "icon"}


CUT_NAME = 60  # Element.short() shows this many characters of a name


def _selected_first(same: list[Element]) -> Element:
    """Of several rows a name fits, the selected one: an app selects what it just added, and the step after adding a
    second "Armchair" means that one, not the first of the list."""
    if len(same) > 1 and same[0].role in ROW_ROLES:
        return next((e for e in same if "selected" in e.states), same[0])
    return same[0]


BUTTON_ROLES = ("push button", "toggle button", "button")


def name_apart(elements: list[Element], groups: dict[str, str]) -> None:
    """Buttons with one name in different panels of a window are told apart by the panel: OBS has an "Add" under Scenes and
    an "Add" under Sources, and every click went to the first. That one keeps its name, for the tools that know it; the
    other one is "Add (Sources)". `groups`: the names of the panels, by their paths."""
    first: dict[tuple[str, str, str], str] = {}
    for e in elements:
        if e.role not in BUTTON_ROLES or not e.name:
            continue
        parts = e.path.split(".")
        group = next((g for n in range(len(parts) - 1, 1, -1) if (g := groups.get(".".join(parts[:n])))), "")
        if not group:
            continue
        e.attrs["group"] = group
        if first.setdefault((e.window or "", e.role, e.name), group) != group:
            e.attrs["plain"], e.name = e.name, f"{e.name} ({group})"


KEYS_AFTER = re.compile(r"\s+(?:(?:ctrl|control|shift|alt|meta|super|cmd)\s?[+-]\s?)+\S+(?: \S+)?$|\s+F\d{1,2}$", re.I)


def resolve_selector(elements: list[Element], selector: dict[str, Any]) -> Element | None:
    """Find an element by path first, then by role and name. Used by every driver."""
    if not selector:
        return None
    role, name, path = selector.get("role"), selector.get("name"), selector.get("path")
    css = selector.get("css")
    if css:  # web: a stable selector beats position and text
        same = [e for e in elements if e.attrs.get("css") == css]
        if len(same) == 1:
            return same[0]
    if path:
        for e in elements:
            if e.path == path and e.role == role and (not name or e.name == name):
                return e
    if name:
        exact = [e for e in elements if e.role == role and name in (e.name, e.attrs.get("plain"))]
        if not exact and role in BUTTON_ROLES and (part := re.fullmatch(r"(.+) \((.+)\)", str(name))):
            # "Add (Sources)" while the other panel's Add is hidden: then it is called "Add" (name_apart).
            exact = [e for e in elements if e.role == role and (e.name, e.attrs.get("group")) == part.groups()]
        if exact:
            # Of several alike, one that can be used: a filter with four rows of the same fields has only the first enabled.
            return _selected_first([e for e in exact if "insensitive" not in e.states] or exact)
        # The label with or without its colon, before a control of another role that has the bare name: a Java spin
        # button "Price:" holds a text "Price", and each look for the "Price" spin button waited for it to show.
        label = str(name).strip().rstrip(": ").lower()
        if colon := [e for e in elements if e.role == role and label and e.name.strip().rstrip(": ").lower() == label]:
            return colon[0]
        # A Java menu shows the keys of an item in its name, or does not, by the version of its accessibility library:
        # "Debug log" is "Debug log Ctrl+Shift+D".
        if "menu item" in str(role) and (bare := KEYS_AFTER.sub("", str(name)).strip().lower()):
            keyed = [e for e in elements if e.role == role and KEYS_AFTER.sub("", e.name).strip().lower() == bare]
            if len({e.name for e in keyed}) == 1:
                return keyed[0]
        if role == "table row":  # by the cell a person calls it by: "Cheque account" is the row "1 | Cheque account".
            # Before a row of another list with just that name: a catalog holds the "Double bed" that was added too.
            mine = [e for e in elements if e.role == role and (e.attrs.get("first") or "").strip().lower() == str(name).strip().lower()]
            if mine:
                return _selected_first(mine)
            # Or by another cell that only this row has: an order by its number, not by the customer before it.
            cell = [e for e in elements if e.role == role and str(name).strip().lower() in (e.attrs.get("cells") or "").lower().split("\n")]
            if len(cell) == 1:
                return cell[0]
            # A cell under a column of a table with one row, whatever that row is called by now: a row named after what is in
            # its cells has another name as soon as one of them was changed.
            under = [e for e in elements if e.role == role and (c := e.attrs.get("column")) and str(name).lower().endswith(f", {c}".lower())]
            if len(under) == 1:
                return under[0]
            # The one row that holds this text: a search for "O8000" left the single motor "40960O8000-P" in the list,
            # and the row is called by its whole name. Only one row, so nothing is guessed between.
            part = str(name).strip().lower()
            holds = [e for e in elements if e.role == role and len(part) > 2 and part in f"{e.name} {e.attrs.get('cells', '')}".lower()]
            if len(holds) == 1:
                return holds[0]
        # Another case, or another role (a control learned as one role and read as another). The same role
        # first; a disabled control of another role never: the 'Body Tube' button that adds a part is not the
        # 'Body tube' row of a parts tree, and clicking it does nothing while the step seems to have worked.
        # A row of data is never a control: with an inner tube selected that button is enabled, and adds a part.
        row = role in ROW_ROLES
        loose = [e for e in elements if e.name.strip().lower() == str(name).strip().lower()
                 and (e.role == role or ("insensitive" not in e.states and (not row or e.role in ROW_ROLES)))]
        if loose:
            return next((e for e in loose if e.role == role), loose[0])
        if role in ("list item", "tree item"):  # a row shown cut short: "Air conditioner" is "Air conditio..."
            short = [e for e in elements if e.role == role and e.attrs.get("drawn") and names_row(e.name, str(name))]
            if short:
                return short[0]
        # As a person retypes it: "canim ablacigim" is "Canım Ablacığım❤️". Two different ones that read the same
        # are not guessed between.
        want = fold(str(name))
        # A field for a password is a plain one while it shows what is in it.
        alike = ("text", "password text") if role in ("text", "password text") else (role,)
        if by_tip := [e for e in elements if e.role in alike and (tip := e.attrs.get("tooltip")) and (
                tip == name or len(str(name)) >= CUT_NAME and tip.startswith(str(name)))]:
            return by_tip[0]
        same = [e for e in elements if e.role == role and want and fold(e.name) == want]
        if same and len({e.name for e in same}) == 1:
            return same[0]
        if len(str(name)) >= CUT_NAME:
            # Screens list long names cut short (Element.short), and a name copied from there is the same control.
            cut = [e for e in elements if e.role in alike and (e.name.startswith(str(name)) or fold(
                f"{e.name} {e.attrs.get('detail', '')}").startswith(want))]
            if cut and len({e.name for e in cut}) == 1:
                return cut[0]
        if role in ENTRY_ROLES and len(str(name).strip()) > 1:
            # A list entry is named after its data and more ("rails 8.1.4 Full-stack framework. 831,370,423"):
            # a tool names it by the data alone. The first entry that starts with the whole word is the one.
            head = str(name).strip().lower()
            entry = [e for e in elements if e.role == role and e.name.strip().lower().startswith(head + " ")]
            if entry:
                return entry[0]
        # A tab or link that shows a count next to its name ("3832 Dependants", "Merged 999+") is the same control.
        head, count = re.escape(str(name).strip().lower()), r"\(?[\d.,]+[kmb]?\+?\)?"
        counted = [e for e in elements if e.role == role
                   and re.fullmatch(rf"{count}\s+{head}|{head}\s+{count}", e.name.strip().lower())]
        if len(counted) == 1:
            return counted[0]
        label = re.match(r"^([^:]{2,40}):\s+\S", str(name))
        if label:  # a control that shows its value ("Flavor: PCRE2") is the same control showing another one
            shown = [e for e in elements if e.role == role and e.name.startswith(label.group(1) + ":")]
            if len(shown) == 1:
                return shown[0]
    if path and not (name and selector.get("entry")):
        for e in elements:
            if e.path == path and not (name and e.attrs.get("detail")):  # another entry took the place: not this one
                return e
    if role and not name and not path:
        # Unnamed element (e.g. the main text area): the one the keyboard is in, else the first one with that role. After a
        # Tab the next value goes into the next field: three spin buttons of a GIMP filter were all typed into the first.
        same = [e for e in elements if e.role == role and (not e.name or e.attrs.get("nameless"))]
        if same:
            return next((e for e in same if "focused" in e.states), same[0])
    return None
