"""Adapter: nightskill's UIDriver as the clicker's Screen.

The clicker thinks in screenshot pixels and fine-grained steps. A UIDriver works with
Actions (click_xy, type, key, scroll) and reports failures in ActionResult. This adapter
does the translation, so the same agent runs on a browser page, a desktop slot or a web app.
"""

from __future__ import annotations

import asyncio

from nightskill.drivers.base import Action, UIDriver

from .actions import Step

# Key names the model uses, mapped to the xdotool names the drivers expect.
KEY_NAMES = {"enter": "Return", "return": "Return", "esc": "Escape", "escape": "Escape",
             "tab": "Tab", "backspace": "BackSpace", "delete": "Delete", "space": "space",
             "up": "Up", "down": "Down", "left": "Left", "right": "Right", "pagedown": "Next", "pageup": "Prior"}


class UIDriverScreen:
    def __init__(self, driver: UIDriver) -> None:
        self.driver = driver
        self._scale = (1.0, 1.0)
        self._last_point: tuple[int, int] | None = None

    async def screenshot(self) -> tuple[str, int, int]:
        from nightskill.drivers.vision import prepare_image

        png = await self.driver.screenshot()
        b64, sx, sy, (width, height) = prepare_image(png)
        self._scale = (sx, sy)
        return b64, width, height

    async def perform(self, step: Step) -> str | None:
        sx, sy = self._scale
        if step.kind in {"click", "double_click"}:
            x, y = round(step.x * sx), round(step.y * sy)
            for _ in range(2 if step.kind == "double_click" else 1):
                result = await self.driver.act(Action(kind="click_xy", x=x, y=y))
                if not result.ok:
                    return result.error or "click failed"
            self._last_point = (x, y)
            return None
        if step.kind == "right_click":
            return "right click is not available on this driver"
        if step.kind == "type_text":
            if self._last_point is not None:  # the driver clicks the field first, then types
                action = Action(kind="type", text=step.text, x=self._last_point[0], y=self._last_point[1])
            else:
                action = Action(kind="type", text=step.text)
        elif step.kind == "press_key":
            action = Action(kind="key", keys=KEY_NAMES.get((step.text or "").lower(), step.text))
        elif step.kind == "scroll":
            action = Action(kind="scroll", delta=step.amount or 0)
        elif step.kind == "wait":
            await asyncio.sleep(step.seconds or 1.0)
            return None
        else:
            return f"unknown step {step.kind}"
        result = await self.driver.act(action)
        return None if result.ok else (result.error or f"{action.kind} failed")
