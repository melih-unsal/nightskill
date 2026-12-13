"""Screen access. The real driver uses pyautogui; tests use FakeDriver."""

from __future__ import annotations

import base64
import io
import time
from typing import Protocol

from .actions import Step


class Driver(Protocol):
    def screen_size(self) -> tuple[int, int]: ...
    def screenshot(self) -> tuple[str, int, int]: ...
    def perform(self, step: Step) -> None: ...


class PyAutoGUIDriver:
    """Real mouse and keyboard. Screenshots are scaled down to keep model cost low.

    The model sees coordinates in the scaled image; perform() maps them back to
    the real screen, so the model never has to know the true resolution.
    """

    def __init__(self, max_width: int = 1280) -> None:
        import pyautogui  # imported here so the rest of the package works headless

        self._gui = pyautogui
        self._max_width = max_width
        self._real_w, self._real_h = pyautogui.size()
        self._scale = 1.0

    def screen_size(self) -> tuple[int, int]:
        return self._real_w, self._real_h

    def screenshot(self) -> tuple[str, int, int]:
        import mss
        from PIL import Image

        with mss.mss() as grabber:
            shot = grabber.grab(grabber.monitors[1])
            image = Image.frombytes("RGB", shot.size, shot.rgb)
        if image.width > self._max_width:
            ratio = self._max_width / image.width
            image = image.resize((self._max_width, round(image.height * ratio)))
        self._scale = self._real_w / image.width
        buffer = io.BytesIO()
        image.save(buffer, format="PNG", optimize=True)
        return base64.b64encode(buffer.getvalue()).decode("ascii"), image.width, image.height

    def perform(self, step: Step) -> None:
        gui = self._gui
        if step.kind in {"click", "double_click", "right_click"}:
            x = round(step.x * self._scale)
            y = round(step.y * self._scale)
            gui.moveTo(x, y, duration=0.15)
            if step.kind == "click":
                gui.click(x, y)
            elif step.kind == "double_click":
                gui.doubleClick(x, y)
            else:
                gui.rightClick(x, y)
        elif step.kind == "type_text":
            # pyautogui types ASCII reliably; other characters may be dropped.
            gui.write(step.text, interval=0.02)
        elif step.kind == "press_key":
            gui.press(step.text)
        elif step.kind == "scroll":
            gui.scroll(-step.amount * 100)
        elif step.kind == "wait":
            time.sleep(step.seconds or 1.0)


class FakeDriver:
    """Records what would have happened. Used by tests and by dry runs."""

    def __init__(self, width: int = 1000, height: int = 800, image: str = "ZmFrZQ==") -> None:
        self.width = width
        self.height = height
        self.image = image
        self.performed: list[Step] = []

    def screen_size(self) -> tuple[int, int]:
        return self.width, self.height

    def screenshot(self) -> tuple[str, int, int]:
        return self.image, self.width, self.height

    def perform(self, step: Step) -> None:
        self.performed.append(step)
