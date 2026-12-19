"""Shared base for the native desktop drivers on Windows (UI Automation) and macOS (AX).

Both platforms expose a tree of accessible nodes. A platform driver only has to
say how to list the app's windows, how to read one node and how to press one;
this module turns that into `Snapshot`s, resolves selectors and performs
`Action`s with real input events (pynput) so the app sees what a user would do.

Keys use the same xdotool syntax as the Linux driver ("Return", "Escape",
"ctrl+s", "ctrl+a BackSpace"), so prompts, learned skills and generated tools
work the same on every operating system. `cmd`, `super` and `meta` map to the
Command key on macOS and the Windows key on Windows.

Screenshots are scaled to the coordinate space the accessibility API uses
(points on a Retina Mac), so vision fallback coordinates can be clicked as is.
"""

from __future__ import annotations

import asyncio
import io
import subprocess
import time
from abc import abstractmethod
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Callable

from nightskill.drivers.base import (
    ACTIONABLE_ROLES,
    TEXT_ROLES,
    Action,
    account_refusal,
    ActionResult,
    Element,
    Snapshot,
    UIDriver,
    resolve_selector,
)

MAX_NODES = 2500
MAX_DEPTH = 40
MAX_CHILDREN = 200
EDITABLE_ROLES = {"text", "entry", "password text", "textbox"}

# xdotool key names -> pynput `Key` attribute names. Anything else of length 1 is typed as a character.
SPECIAL_KEYS = {
    "return": "enter", "enter": "enter", "kp_enter": "enter",
    "escape": "esc", "esc": "esc",
    "backspace": "backspace", "tab": "tab", "space": "space",
    "delete": "delete", "del": "delete", "kp_delete": "delete", "insert": "insert",
    "up": "up", "down": "down", "left": "left", "right": "right",
    "home": "home", "end": "end",
    "prior": "page_up", "page_up": "page_up", "pageup": "page_up",
    "next": "page_down", "page_down": "page_down", "pagedown": "page_down",
    "ctrl": "ctrl", "control": "ctrl", "control_l": "ctrl", "control_r": "ctrl_r", "ctrl_l": "ctrl",
    "alt": "alt", "alt_l": "alt", "alt_r": "alt_r", "option": "alt",
    "shift": "shift", "shift_l": "shift", "shift_r": "shift_r",
    "super": "cmd", "super_l": "cmd", "cmd": "cmd", "command": "cmd", "meta": "cmd", "win": "cmd",
    "caps_lock": "caps_lock", "menu": "menu",
}
SPECIAL_KEYS.update({f"f{i}": f"f{i}" for i in range(1, 21)})

# xdotool keysym names for printable characters.
CHAR_KEYS = {
    "plus": "+", "minus": "-", "asterisk": "*", "slash": "/", "backslash": "\\",
    "period": ".", "comma": ",", "equal": "=", "colon": ":", "semicolon": ";",
    "percent": "%", "parenleft": "(", "parenright": ")", "bracketleft": "[", "bracketright": "]",
    "underscore": "_", "apostrophe": "'", "quotedbl": '"', "question": "?", "exclam": "!",
    "at": "@", "numbersign": "#", "dollar": "$", "ampersand": "&", "less": "<", "greater": ">",
    "kp_add": "+", "kp_subtract": "-", "kp_multiply": "*", "kp_divide": "/", "kp_decimal": ".",
    "kp_equal": "=",
}
CHAR_KEYS.update({f"kp_{i}": str(i) for i in range(10)})


def parse_key_combo(combo: str) -> list[tuple[str, str]]:
    """'ctrl+shift+s' -> [('special','ctrl'), ('special','shift'), ('char','s')]."""
    combo = combo.strip()
    if not combo:
        return []
    parts = [combo] if combo == "+" else [p for p in combo.split("+") if p != ""]
    if combo.endswith("++"):  # "ctrl++" means ctrl and the plus key
        parts.append("+")
    out: list[tuple[str, str]] = []
    for p in parts:
        low = p.lower()
        if low in SPECIAL_KEYS:
            out.append(("special", SPECIAL_KEYS[low]))
        elif low in CHAR_KEYS:
            out.append(("char", CHAR_KEYS[low]))
        elif len(p) == 1:
            out.append(("char", p.lower() if len(parts) > 1 else p))
        else:
            raise ValueError(f"unknown key {p!r} in {combo!r}")
    return out


def parse_key_sequence(keys: str) -> list[list[tuple[str, str]]]:
    """'ctrl+a BackSpace' -> two combos, pressed one after the other."""
    return [parse_key_combo(c) for c in (keys or "").split()]


class PynputInput:
    """Mouse and keyboard through pynput (SendInput on Windows, CGEvent on macOS)."""

    def __init__(self) -> None:
        from pynput import keyboard, mouse

        self._keyboard, self._mouse = keyboard, mouse
        self.kb = keyboard.Controller()
        self.ms = mouse.Controller()

    def _key(self, kind: str, name: str) -> Any:
        return getattr(self._keyboard.Key, name) if kind == "special" else name

    def press_keys(self, keys: str) -> None:
        for combo in parse_key_sequence(keys):
            held = [self._key(k, n) for k, n in combo]
            for k in held:
                self.kb.press(k)
                time.sleep(0.02)
            for k in reversed(held):
                self.kb.release(k)
            time.sleep(0.08)

    def type_text(self, text: str) -> None:
        for ch in text:
            if ch == "\n":
                self.press_keys("Return")
            else:
                self.kb.type(ch)
            time.sleep(0.02)

    def move(self, x: int, y: int) -> None:
        self.ms.position = (x, y)

    def click(self, x: int, y: int, count: int = 1) -> None:
        self.move(x, y)
        time.sleep(0.1)
        self.ms.click(self._mouse.Button.left, count)

    def scroll(self, delta: int) -> None:
        self.ms.scroll(0, -delta if delta else -3)


def grab_png(target_size: tuple[int, int] | None = None) -> bytes:
    """Screenshot of the primary display, resized to `target_size` (the accessibility coordinate space)."""
    import mss
    from PIL import Image

    with mss.mss() as sct:
        mon = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
        raw = sct.grab(mon)
        img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
    if target_size and img.size != tuple(target_size):
        img = img.resize(target_size)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


@dataclass
class NodeInfo:
    """What a platform driver reads from one accessibility node."""

    role: str  # already mapped to the roles in base.ACTIONABLE_ROLES / TEXT_ROLES ("" to skip the node)
    name: str = ""
    value: str | None = None
    states: list[str] = field(default_factory=list)  # focused, checked, selected, expanded, editable, insensitive
    bbox: tuple[int, int, int, int] | None = None
    skip_children: bool = False  # title bars, window chrome
    hidden: bool = False  # off screen: skip the node and its subtree


class NativeDriver(UIDriver):
    """Template for accessibility-tree drivers. All platform calls run on one thread (COM / AX)."""

    platform = "native"
    select_all = "ctrl+a"

    def __init__(self, input_factory: Callable[[], Any] | None = None) -> None:
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix=self.name, initializer=self._thread_init)
        self._input_factory = input_factory or PynputInput
        self._input: Any = None
        self.app: dict[str, Any] = {}
        self._last: list[tuple[Element, Any]] = []
        self._last_ts = 0.0

    # Platform hooks -------------------------------------------------------
    def _thread_init(self) -> None:
        """Runs once on the driver thread (COM init on Windows)."""

    @abstractmethod
    def _start_app(self) -> None: ...

    @abstractmethod
    def _stop_app(self) -> None: ...

    @abstractmethod
    def _windows(self) -> list[tuple[str, Any, bool]]:
        """Top level windows of the app (and its menu bar on macOS): (title, node, active)."""

    @abstractmethod
    def _children(self, node: Any) -> list[Any]: ...

    @abstractmethod
    def _info(self, node: Any) -> NodeInfo: ...

    @abstractmethod
    def _press(self, node: Any) -> bool:
        """Accessibility action (Invoke / AXPress). False when the node has none."""

    @abstractmethod
    def _activate(self) -> None:
        """Bring the app to the front unless one of its windows already is (keeps open menus open)."""

    @abstractmethod
    def _screen_size(self) -> tuple[int, int]: ...

    def is_running(self) -> bool:
        return bool(self._windows())

    async def running(self) -> bool:
        return await self._call(self.is_running)

    # Lifecycle -------------------------------------------------------------
    async def _call(self, fn, *args):  # noqa: ANN001, ANN202
        return await asyncio.get_running_loop().run_in_executor(self._pool, fn, *args)

    def _io(self) -> Any:
        if self._input is None:
            self._input = self._input_factory()
        return self._input

    async def launch(self, app: dict[str, Any]) -> None:
        self.app = app
        await self._call(self._launch_sync)

    def _launch_sync(self) -> None:
        self._last, self._last_ts = [], 0.0
        if not self.is_running():
            self._start_app()
        deadline = time.time() + float(self.app.get("startup_timeout", 20))
        while time.time() < deadline:
            if self._windows():
                time.sleep(0.6)
                self._activate()
                return
            time.sleep(0.3)
        raise RuntimeError(f"App '{self.app.get('name')}' did not show a window in time")

    async def reset(self, hard: bool = False) -> None:
        await self._call(self._reset_sync)

    def _reset_sync(self) -> None:
        self._stop_app()
        time.sleep(0.8)
        if self.app.get("reset"):
            subprocess.run(self.app["reset"], shell=True, capture_output=True, timeout=30)  # noqa: S602
        self._launch_sync()

    async def close(self) -> None:
        if self.app:
            await self._call(self._stop_app)

    # Snapshot --------------------------------------------------------------
    async def snapshot(self) -> Snapshot:
        return await self._call(self._snapshot_sync)

    def _snapshot_sync(self) -> Snapshot:
        sw, sh = self._screen_size()
        snap = Snapshot(app=self.app.get("name", ""), driver=self.name, screen=(sw, sh), platform=self.platform)
        windows = self._windows()
        if not windows:
            snap.error = "application window not found through the accessibility API"
            self._last = []
            return snap
        pairs: list[tuple[Element, Any]] = []
        texts: list[str] = []
        counter = 0
        active_title = ""
        for wi, (title, root, active) in enumerate(windows):
            if title:
                snap.windows.append(title)
            if active and title:
                active_title = title
            stack = [(root, f"{wi}", 0)]
            seen = 0
            while stack and seen < MAX_NODES:
                node, path, depth = stack.pop()
                seen += 1
                try:
                    info = self._info(node)
                except Exception:  # noqa: BLE001
                    continue
                if info.hidden and depth > 0:
                    continue
                el = _element(info, path, title, sw, sh)
                if el is not None:
                    if el.actions:
                        counter += 1
                        el.id = f"e{counter}"
                        pairs.append((el, node))
                    elif (el.value or el.name) and (el.value or el.name) not in texts:
                        texts.append(el.value or el.name)
                if depth < MAX_DEPTH and not info.skip_children:
                    try:
                        kids = self._children(node)[:MAX_CHILDREN]
                    except Exception:  # noqa: BLE001
                        kids = []
                    for ci in reversed(range(len(kids))):
                        stack.append((kids[ci], f"{path}.{ci}", depth + 1))
        snap.window_title = active_title or (snap.windows[-1] if snap.windows else "")
        snap.elements = [p[0] for p in pairs]
        snap.texts = texts[:40]
        self._last, self._last_ts = pairs, time.time()
        return snap

    # Actions --------------------------------------------------------------
    async def act(self, action: Action) -> ActionResult:
        return await self._call(self._act_sync, action)

    def _resolve(self, action: Action) -> tuple[Element | None, Any]:
        if not self._last or time.time() - self._last_ts > 1.0:
            self._snapshot_sync()
        el = None
        if action.selector:
            el = resolve_selector([p[0] for p in self._last], action.selector)
        if el is None and action.element_id:
            el = next((p[0] for p in self._last if p[0].id == action.element_id), None)
        if el is None and action.selector:
            self._snapshot_sync()
            el = resolve_selector([p[0] for p in self._last], action.selector)
        if el is None:
            return None, None
        return el, next((p[1] for p in self._last if p[0] is el), None)

    def _act_sync(self, action: Action) -> ActionResult:
        if why := account_refusal(self, action):
            return ActionResult(ok=False, error=why)
        io_ = self._io()
        try:
            if action.kind == "key":
                self._activate()
                io_.press_keys(action.keys or "")
                time.sleep(0.25)
                return ActionResult(ok=True)
            if action.kind == "click_xy":
                io_.click(action.x or 0, action.y or 0)
                time.sleep(0.25)
                return ActionResult(ok=True, point=(action.x or 0, action.y or 0))
            if action.kind == "type" and not action.selector and not action.element_id and action.x is not None:
                io_.click(action.x, action.y or 0)
                time.sleep(0.15)
                io_.type_text(action.text or "")
                return ActionResult(ok=True, point=(action.x, action.y or 0))
            if action.kind == "wait":
                time.sleep(min(float(action.text or 1), 5))
                return ActionResult(ok=True)
            if action.kind == "scroll":
                io_.scroll(action.delta)
                return ActionResult(ok=True)
            el, node = self._resolve(action)
            if el is None:
                return ActionResult(ok=False, error="element not found in the current screen")
            if why := account_refusal(self, action, el):
                return ActionResult(ok=False, error=why, target=el)
            point = el.center
            if action.kind in ("click", "double_click", "focus", "select"):
                self._click(el, node, double=action.kind == "double_click")
                if action.kind == "select" and action.text:
                    time.sleep(0.4)
                    self._snapshot_sync()
                    elems = [p[0] for p in self._last]
                    opt = resolve_selector(elems, {"role": "menu item", "name": action.text}) or resolve_selector(
                        elems, {"role": "list item", "name": action.text}
                    )
                    if opt is None:
                        return ActionResult(ok=False, error=f"option {action.text!r} not found", target=el, point=point)
                    self._click(opt, next(p[1] for p in self._last if p[0] is opt))
                time.sleep(0.3)
                return ActionResult(ok=True, target=el, point=point)
            if action.kind == "type":
                self._click(el, node)
                time.sleep(0.15)
                if action.clear:
                    io_.press_keys(f"{self.select_all} BackSpace")
                io_.type_text(action.text or "")
                time.sleep(0.2)
                return ActionResult(ok=True, target=el, point=point)
            return ActionResult(ok=False, error=f"unsupported action {action.kind}")
        except Exception as exc:  # noqa: BLE001
            return ActionResult(ok=False, error=f"{type(exc).__name__}: {exc}")

    def _click(self, el: Element, node: Any, double: bool = False) -> None:
        """Real pointer click at the element centre; the accessibility action when it has no box."""
        center = el.center
        if center is not None and self.app.get("click_mode", "mouse") == "mouse":
            self._activate()
            self._io().click(center[0], center[1], 2 if double else 1)
            return
        if node is not None and self._press(node):
            return
        if center is not None:
            self._io().click(center[0], center[1], 2 if double else 1)

    async def screenshot(self) -> bytes:
        return await self._call(lambda: grab_png(self._screen_size()))


def _element(info: NodeInfo, path: str, window: str, sw: int, sh: int) -> Element | None:
    role, name, value, states = info.role, (info.name or "").strip(), info.value, list(info.states)
    if not role:
        return None
    bbox = info.bbox
    if bbox is not None:
        x, y, w, h = bbox
        if w <= 0 or h <= 0 or x >= sw or y >= sh or x + w <= 0 or y + h <= 0:
            bbox = None
    actions: list[str] = []
    if role in ACTIONABLE_ROLES and bbox is not None:
        if role in EDITABLE_ROLES:
            actions = ["type", "click"] if "editable" in states else []
        elif role == "combo box":
            actions = ["click", "select"]
        else:
            actions = ["click"]
    if not actions and not (role in TEXT_ROLES and (value or name)):
        return None
    if value is not None:
        value = value.strip()[:400] or None
    return Element(id="", role=role, name=name, value=value, states=states, bbox=bbox, actions=actions, path=path, window=window)
