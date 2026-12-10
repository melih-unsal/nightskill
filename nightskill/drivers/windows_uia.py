"""WindowsUIADriver: interface stub for desktop apps on Windows (UI Automation).

The design is ready for it: the agents only depend on `UIDriver`. To implement:

TODO(windows): walk the UIA tree with `uiautomation` or `pywinauto` (backend="uia"),
    starting from the target app's top level window (match by process id).
TODO(windows): map ControlType to the roles in `nightskill.drivers.base.ACTIONABLE_ROLES`
    (ButtonControl -> "push button", MenuItemControl -> "menu item", EditControl -> "text").
TODO(windows): bbox from `BoundingRectangle`, value from ValuePattern / TextPattern,
    states from IsEnabled, HasKeyboardFocus, TogglePattern.ToggleState.
TODO(windows): click with InvokePattern when available, else SendInput mouse events;
    type with ValuePattern.SetValue or SendInput keyboard events.
TODO(windows): screenshots with `mss`; sandbox with Windows Sandbox or a Hyper-V VM,
    exposing the same daemon API as `nightskill.sandbox.daemon`.
"""

from __future__ import annotations

from typing import Any

from nightskill.drivers.base import Action, ActionResult, Snapshot, UIDriver


class WindowsUIADriver(UIDriver):
    name = "windows_uia"

    def _todo(self) -> NotImplementedError:
        return NotImplementedError("WindowsUIADriver is a stub. See the TODOs in nightskill/drivers/windows_uia.py")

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
