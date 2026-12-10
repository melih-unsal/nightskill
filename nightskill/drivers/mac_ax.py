"""MacAXDriver: desktop apps on macOS through the Accessibility API (AXUIElement).

Reads the app's AX tree with pyobjc (ApplicationServices): its windows from
AXWindows, plus the menu bar from AXMenuBar, because on macOS the menus belong
to the app, not to a window. Open menus are AXMenu children of the menu bar item.

- roles: AXRole / AXSubrole -> the shared role names (AXButton -> "push button",
  AXTextField -> "text", AXMenuBarItem -> "menu", AXMenuItem -> "menu item", ...)
- names: AXTitle, then AXDescription, AXPlaceholderValue and AXHelp
- values: AXValue; states: AXEnabled, AXFocused, AXSelected, AXExpanded,
  AXValue of check boxes, AXMenuItemMarkChar of check menu items
- bbox: AXPosition + AXSize, in points (screenshots are scaled to points too)
- input: real mouse and keyboard events (CGEvent through pynput); AXPress when an
  element has no box. Shortcuts use cmd: the snapshot tells the agent so.
- the window buttons (close, minimize, zoom, full screen) are skipped

The daemon needs two permissions in System Settings > Privacy & Security:
Accessibility (read the tree, send input) and Screen Recording (screenshots).
Install with `pip install "nightskill[macos]"`, then `nightskill daemon --port 7101`.
"""

from __future__ import annotations

import subprocess
import time
from typing import Any

from nightskill.drivers.native import NativeDriver, NodeInfo

AX_ROLES = {
    "AXButton": "push button",
    "AXMenuButton": "push button",
    "AXCheckBox": "check box",
    "AXRadioButton": "radio button",
    "AXTextField": "text",
    "AXTextArea": "text",
    "AXSecureTextField": "password text",
    "AXSearchField": "text",
    "AXComboBox": "combo box",
    "AXPopUpButton": "combo box",
    "AXStaticText": "label",
    "AXHeading": "heading",
    "AXMenuBarItem": "menu",
    "AXMenuItem": "menu item",
    "AXLink": "link",
    "AXSlider": "slider",
    "AXIncrementor": "spin button",
    "AXStepper": "spin button",
    "AXCell": "table cell",
    "AXRow": "list item",
    "AXDisclosureTriangle": "toggle button",
    "AXSwitch": "switch",
    "AXImage": "icon",
}
WINDOW_CHROME = {"AXCloseButton", "AXMinimizeButton", "AXZoomButton", "AXFullScreenButton", "AXToolbarButton"}
SKIP_SUBTREE_ROLES = {"AXScrollBar", "AXValueIndicator"}
EDITABLE_AX = {"AXTextField", "AXTextArea", "AXSecureTextField", "AXSearchField", "AXComboBox"}


def map_role(ax_role: str, subrole: str = "") -> str:
    if subrole == "AXTabButton":
        return "page tab"
    if subrole == "AXSwitch":
        return "switch"
    if ax_role == "AXButton" and subrole == "AXToggle":
        return "toggle button"
    return AX_ROLES.get(ax_role, "")


def ax_name(attrs: dict[str, Any]) -> str:
    for key in ("AXTitle", "AXDescription", "AXPlaceholderValue", "AXHelp"):
        v = attrs.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def ax_states(ax_role: str, attrs: dict[str, Any]) -> list[str]:
    states = []
    if attrs.get("AXFocused"):
        states.append("focused")
    checked = (ax_role in ("AXCheckBox", "AXRadioButton", "AXSwitch") and attrs.get("AXValue") in (1, True)) or bool(
        attrs.get("AXMenuItemMarkChar")
    )
    if checked:
        states.append("checked")
    if attrs.get("AXSelected"):
        states.append("selected")
    if attrs.get("AXExpanded"):
        states.append("expanded")
    if ax_role in EDITABLE_AX:
        states.append("editable")
    if attrs.get("AXEnabled") is False:
        states.append("insensitive")
    return states


ATTRS = (
    "AXRole", "AXSubrole", "AXTitle", "AXDescription", "AXPlaceholderValue", "AXHelp", "AXValue",
    "AXEnabled", "AXFocused", "AXSelected", "AXExpanded", "AXMenuItemMarkChar", "AXPosition", "AXSize",
)


class MacAXDriver(NativeDriver):
    name = "mac_ax"
    platform = "macos"
    select_all = "cmd+a"

    def __init__(self, **kw: Any) -> None:
        super().__init__(**kw)
        self._pid: int | None = None

    @staticmethod
    def _ax():  # noqa: ANN205
        import ApplicationServices as AX

        return AX

    def _attr(self, el: Any, name: str) -> Any:
        err, value = self._ax().AXUIElementCopyAttributeValue(el, name, None)
        return value if err == 0 else None

    # App process -----------------------------------------------------------
    def _running_app(self) -> Any:
        from AppKit import NSWorkspace

        bundle = self.app.get("bundle_id")
        name = (self.app.get("process") or self.app.get("title") or "").lower()
        for ra in NSWorkspace.sharedWorkspace().runningApplications():
            if bundle and ra.bundleIdentifier() == bundle:
                return ra
            if not bundle and name and (ra.localizedName() or "").lower() == name:
                return ra
        return None

    def _app_element(self) -> Any:
        ra = self._running_app()
        if ra is None:
            self._pid = None
            return None
        self._pid = int(ra.processIdentifier())
        return self._ax().AXUIElementCreateApplication(self._pid)

    def _start_app(self) -> None:
        if not self._ax().AXIsProcessTrusted():
            raise RuntimeError(
                "This process has no Accessibility permission. Allow it in System Settings > "
                "Privacy & Security > Accessibility (the terminal or Python that runs `nightskill daemon`)."
            )
        cmd = self.app.get("launch")
        if not cmd:
            cmd = f"open -b {self.app['bundle_id']}" if self.app.get("bundle_id") else f"open -a {self.app.get('process')!r}"
        subprocess.Popen(cmd, shell=True)  # noqa: S602 - command from config/apps.yaml

    def _stop_app(self) -> None:
        ra = self._running_app()
        if ra is None:
            return
        ra.forceTerminate()
        for _ in range(30):
            if self._running_app() is None:
                return
            time.sleep(0.1)

    # Tree -----------------------------------------------------------------
    def _windows(self) -> list[tuple[str, Any, bool]]:
        app = self._app_element()
        if app is None:
            return []
        focused = self._attr(app, "AXFocusedWindow")
        out = []
        for w in self._attr(app, "AXWindows") or []:
            title = self._attr(w, "AXTitle") or self._attr(w, "AXDescription") or ""
            out.append((str(title), w, focused is not None and w == focused))
        bar = self._attr(app, "AXMenuBar")
        if bar is not None and out:
            out.append(("menu bar", bar, False))
        return out

    def _children(self, node: Any) -> list[Any]:
        return list(self._attr(node, "AXChildren") or [])

    def _read(self, node: Any) -> dict[str, Any]:
        AX = self._ax()
        try:  # one IPC round trip for all attributes
            err, values = AX.AXUIElementCopyMultipleAttributeValues(node, ATTRS, 0, None)
        except Exception:  # noqa: BLE001
            err, values = -1, None
        attrs: dict[str, Any] = {}
        if err == 0 and values is not None:
            for k, v in zip(ATTRS, values):
                # Missing attributes come back as AXValue error objects: keep plain values only.
                if v is None or (type(v).__name__.startswith("AXValue") and k not in ("AXPosition", "AXSize")):
                    continue
                attrs[k] = v
        else:
            for k in ATTRS:
                v = self._attr(node, k)
                if v is not None:
                    attrs[k] = v
        return attrs

    def _bbox(self, attrs: dict[str, Any]) -> tuple[int, int, int, int] | None:
        AX = self._ax()
        pos, size = attrs.get("AXPosition"), attrs.get("AXSize")
        if pos is None or size is None:
            return None
        ok1, p = AX.AXValueGetValue(pos, AX.kAXValueCGPointType, None)
        ok2, s = AX.AXValueGetValue(size, AX.kAXValueCGSizeType, None)
        if not (ok1 and ok2):
            return None
        return int(p.x), int(p.y), int(s.width), int(s.height)

    def _info(self, node: Any) -> NodeInfo:
        attrs = self._read(node)
        ax_role = str(attrs.get("AXRole") or "")
        subrole = str(attrs.get("AXSubrole") or "")
        if subrole in WINDOW_CHROME or ax_role in SKIP_SUBTREE_ROLES:
            return NodeInfo(role="", skip_children=True)
        if ax_role == "AXMenu":
            # A closed menu keeps its items in the tree with no position: skip them until it opens.
            if self._bbox(attrs) is None:
                return NodeInfo(role="", hidden=True)
        role = map_role(ax_role, subrole)
        raw_value = attrs.get("AXValue")
        value = raw_value.strip() if isinstance(raw_value, str) else None
        return NodeInfo(role=role, name=ax_name(attrs), value=value or None, states=ax_states(ax_role, attrs),
                        bbox=self._bbox(attrs))

    def _press(self, node: Any) -> bool:
        AX = self._ax()
        err, names = AX.AXUIElementCopyActionNames(node, None)
        if err != 0 or not names:
            return False
        action = "AXPress" if "AXPress" in names else names[0]
        return AX.AXUIElementPerformAction(node, action) == 0

    def _activate(self) -> None:
        from AppKit import NSApplicationActivateIgnoringOtherApps, NSWorkspace

        ra = self._running_app()
        if ra is None:
            return
        front = NSWorkspace.sharedWorkspace().frontmostApplication()
        if front is not None and front.processIdentifier() == ra.processIdentifier():
            return  # already in front: activating again would close an open menu
        ra.activateWithOptions_(NSApplicationActivateIgnoringOtherApps)
        time.sleep(0.2)

    def _screen_size(self) -> tuple[int, int]:
        try:
            import Quartz

            b = Quartz.CGDisplayBounds(Quartz.CGMainDisplayID())
            return int(b.size.width), int(b.size.height)
        except Exception:  # noqa: BLE001
            return 1440, 900
