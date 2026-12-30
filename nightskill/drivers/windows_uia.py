"""WindowsUIADriver: desktop apps on Windows through Microsoft UI Automation.

Reads the UIA tree with the `uiautomation` package (COM, no extra service),
starting from the app's top level windows, matched by process name or window
title. Popup menus and dialogs are separate top level windows of the same
process, so they show up as extra windows in the snapshot, like on Linux.

- roles: UIA ControlType -> the shared role names (ButtonControl -> "push button",
  EditControl -> "text", MenuItemControl -> "menu item", ...)
- values: ValuePattern, then the Name of text controls
- states: IsEnabled, HasKeyboardFocus, TogglePattern, SelectionItemPattern,
  ExpandCollapsePattern, ValuePattern.IsReadOnly
- input: real mouse and keyboard events through SendInput (pynput); the
  InvokePattern when an element has no bounding box
- the title bar (minimize, maximize, close) is skipped: closing the app is never a
  useful exploration step

Install on the Windows machine with `pip install "nightskill[windows]"`, then
start the daemon: `nightskill daemon --port 7101`. The process makes itself
DPI aware, so element boxes, clicks and screenshots share physical pixels.
"""

from __future__ import annotations

import re
import subprocess
import sys
from typing import Any

from nightskill.drivers.native import NativeDriver, NodeInfo

UIA_ROLES = {
    "ButtonControl": "push button",
    "SplitButtonControl": "push button",
    "CheckBoxControl": "check box",
    "RadioButtonControl": "radio button",
    "EditControl": "text",
    "DocumentControl": "text",
    "TextControl": "label",
    "MenuItemControl": "menu item",
    "ComboBoxControl": "combo box",
    "ListItemControl": "list item",
    "TabItemControl": "page tab",
    "TreeItemControl": "tree item",
    "HyperlinkControl": "link",
    "SliderControl": "slider",
    "SpinnerControl": "spin button",
    "DataItemControl": "table cell",
    "HeaderItemControl": "push button",
    "StatusBarControl": "status bar",
    "ImageControl": "icon",
}
SKIP_SUBTREE = {"TitleBarControl", "ScrollBarControl"}


def map_role(control_type: str, *, in_menubar: bool = False, toggle: bool = False) -> str:
    """UIA ControlTypeName -> shared role name ("" for containers that are only walked through)."""
    role = UIA_ROLES.get(control_type, "")
    if control_type == "MenuItemControl" and in_menubar:
        return "menu"
    if role == "push button" and toggle:
        return "toggle button"
    return role


def node_states(*, enabled: bool, focused: bool, toggle_on: bool | None, selected: bool | None,
                expanded: bool | None, editable: bool) -> list[str]:
    states = []
    if focused:
        states.append("focused")
    if toggle_on:
        states.append("checked")
    if selected:
        states.append("selected")
    if expanded:
        states.append("expanded")
    if editable:
        states.append("editable")
    if not enabled:
        states.append("insensitive")
    return states


def _set_dpi_aware() -> None:
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per monitor DPI aware
    except Exception:  # noqa: BLE001
        try:
            import ctypes

            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:  # noqa: BLE001
            pass


class WindowsUIADriver(NativeDriver):
    name = "windows_uia"
    platform = "windows"
    select_all = "ctrl+a"

    def __init__(self, **kw: Any) -> None:
        if sys.platform == "win32":
            _set_dpi_aware()
        super().__init__(**kw)
        self.proc: subprocess.Popen | None = None
        self._com: Any = None

    def _thread_init(self) -> None:
        if sys.platform != "win32":
            return
        import uiautomation as auto

        # UI Automation is COM: initialise it on the one thread that makes every call.
        self._com = auto.UIAutomationInitializerInThread()

    @staticmethod
    def _auto():  # noqa: ANN205
        import uiautomation as auto

        return auto

    # App process -----------------------------------------------------------
    def _process_names(self) -> set[str]:
        names = self.app.get("process") or []
        if isinstance(names, str):
            names = [names]
        return {n.lower() for n in names} | {n.lower().removesuffix(".exe") for n in names}

    def _pids(self) -> set[int]:
        import psutil

        want = self._process_names()
        pids = set()
        for p in psutil.process_iter(["pid", "name"]):
            name = (p.info.get("name") or "").lower()
            if name in want or name.removesuffix(".exe") in want:
                pids.add(p.info["pid"])
        return pids

    def _start_app(self) -> None:
        self.proc = subprocess.Popen(self.app["launch"], shell=True)  # noqa: S602 - command from config/apps.yaml

    def _stop_app(self) -> None:
        import psutil

        for pid in self._pids():
            try:
                psutil.Process(pid).kill()
            except psutil.Error:
                pass

    # Tree -----------------------------------------------------------------
    def _windows(self) -> list[tuple[str, Any, bool]]:
        auto = self._auto()
        pids = self._pids()
        title_re = self.app.get("window_title")
        fg = 0
        try:
            fg = auto.GetForegroundWindow()
        except Exception:  # noqa: BLE001
            pass
        out = []
        for w in auto.GetRootControl().GetChildren():
            try:
                mine = w.ProcessId in pids or (title_re and re.search(title_re, w.Name or "", re.I))
                if not mine or w.IsOffscreen:
                    continue
                out.append((w.Name or "", w, bool(fg) and w.NativeWindowHandle == fg))
            except Exception:  # noqa: BLE001
                continue
        # Popups (menus, dialogs) come first in z order; list the main window first like AT-SPI does.
        return list(reversed(out))

    def _children(self, node: Any) -> list[Any]:
        return node.GetChildren()

    def _pattern(self, node: Any, name: str) -> Any:
        auto = self._auto()
        try:
            return node.GetPattern(getattr(auto.PatternId, name))
        except Exception:  # noqa: BLE001
            return None

    def _info(self, node: Any) -> NodeInfo:
        auto = self._auto()
        ctype = node.ControlTypeName
        if ctype in SKIP_SUBTREE:
            return NodeInfo(role="", skip_children=True)
        if node.IsOffscreen:
            return NodeInfo(role="", hidden=True)
        toggle = self._pattern(node, "TogglePattern")
        value_p = self._pattern(node, "ValuePattern")
        sel = self._pattern(node, "SelectionItemPattern")
        exp = self._pattern(node, "ExpandCollapsePattern")
        in_menubar = False
        if ctype == "MenuItemControl":
            try:
                in_menubar = node.GetParentControl().ControlTypeName == "MenuBarControl"
            except Exception:  # noqa: BLE001
                pass
        role = map_role(ctype, in_menubar=in_menubar, toggle=toggle is not None and ctype == "ButtonControl")
        value = None
        editable = False
        if value_p is not None:
            try:
                value = value_p.Value or None
                editable = not value_p.IsReadOnly
            except Exception:  # noqa: BLE001
                pass
        if ctype in ("EditControl", "DocumentControl") and value is None:
            text_p = self._pattern(node, "TextPattern")
            if text_p is not None:
                try:
                    value = text_p.DocumentRange.GetText(400) or None
                except Exception:  # noqa: BLE001
                    pass
            editable = editable or (ctype == "EditControl" and value_p is not None)
        r = node.BoundingRectangle
        bbox = (r.left, r.top, r.right - r.left, r.bottom - r.top) if r and r.right > r.left else None
        states = node_states(
            enabled=bool(node.IsEnabled),
            focused=bool(node.HasKeyboardFocus),
            toggle_on=(toggle.ToggleState == auto.ToggleState.On) if toggle is not None else None,
            selected=bool(sel.IsSelected) if sel is not None else None,
            expanded=(exp.ExpandCollapseState == auto.ExpandCollapseState.Expanded) if exp is not None else None,
            editable=editable,
        )
        # A menu item of a classic app has its keys behind a tab: "Replace...\tCtrl+H" is "Replace...".
        return NodeInfo(role=role, name=(node.Name or "").split("\t")[0], value=value, states=states, bbox=bbox)

    def _press(self, node: Any) -> bool:
        for name, call in (("InvokePattern", "Invoke"), ("TogglePattern", "Toggle"),
                           ("SelectionItemPattern", "Select"), ("ExpandCollapsePattern", "Expand")):
            p = self._pattern(node, name)
            if p is not None:
                getattr(p, call)()
                return True
        return False

    def _activate(self) -> None:
        auto = self._auto()
        wins = self._windows()
        if not wins:
            return
        try:
            fg = auto.GetForegroundWindow()
            if any(w.NativeWindowHandle == fg for _, w, _ in wins):
                return  # already in front: re-activating would close an open menu
            main = wins[0][1]
            auto.SetForegroundWindow(main.NativeWindowHandle)
        except Exception:  # noqa: BLE001
            pass

    def _screen_size(self) -> tuple[int, int]:
        try:
            import ctypes

            return ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1)
        except Exception:  # noqa: BLE001
            return 1920, 1080
