"""MacAXDriver: interface stub for desktop apps on macOS (Accessibility API, AXUIElement).

TODO(macos): get the app element with `AXUIElementCreateApplication(pid)` via pyobjc
    (ApplicationServices), walk kAXChildrenAttribute from kAXWindowsAttribute.
TODO(macos): roles from kAXRoleAttribute (AXButton -> "push button", AXMenuItem -> "menu item",
    AXTextField -> "text"), names from kAXTitleAttribute / kAXDescriptionAttribute,
    values from kAXValueAttribute, bbox from kAXPositionAttribute + kAXSizeAttribute.
TODO(macos): click with AXUIElementPerformAction(kAXPressAction), keys with CGEventCreateKeyboardEvent.
TODO(macos): the process needs the Accessibility permission (System Settings > Privacy).
TODO(macos): sandbox with a macOS VM (for example tart or UTM) running the same daemon API
    as `nightskill.sandbox.daemon`.
"""

from __future__ import annotations

from typing import Any

from nightskill.drivers.base import Action, ActionResult, Snapshot, UIDriver


class MacAXDriver(UIDriver):
    name = "mac_ax"

    def _todo(self) -> NotImplementedError:
        return NotImplementedError("MacAXDriver is a stub. See the TODOs in nightskill/drivers/mac_ax.py")

    async def launch(self, app: dict[str, Any]) -> None:
        raise self._todo()

    async def snapshot(self) -> Snapshot:
        raise self._todo()

    async def act(self, action: Action) -> ActionResult:
        raise self._todo()

    async def screenshot(self) -> bytes:
        raise self._todo()

    async def reset(self, hard: bool = False) -> None:
        raise self._todo()
