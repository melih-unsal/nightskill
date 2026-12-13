"""Screen access for the command line: pyautogui for the real mouse and keyboard, and a fake for tests and dry runs.

The pipeline does not use this file. It drives nightskill's own UIDriver through uidriver.UIDriverScreen.
"""

from __future__ import annotations

import asyncio
import base64
import io
import time

from .actions import Step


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

    async def screenshot(self) -> tuple[str, int, int]:
        return await asyncio.to_thread(self._screenshot)

    def _screenshot(self) -> tuple[str, int, int]:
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

    async def perform(self, step: Step) -> str | None:
        return await asyncio.to_thread(self._perform, step)

    def _perform(self, step: Step) -> str | None:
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
        return None


class FakeDriver:
    """Records what would have happened. Used by tests and by dry runs.

    `frames` lets a test script what the screen shows on each observation; the last frame repeats.
    """

    def __init__(self, width: int = 1000, height: int = 800, image: str = "ZmFrZQ==", frames: list[str] | None = None) -> None:
        self.width = width
        self.height = height
        self.image = image
        self.frames = list(frames or [])
        self.performed: list[Step] = []
        self.observations = 0

    async def screenshot(self) -> tuple[str, int, int]:
        self.observations += 1
        if self.frames:
            image = self.frames.pop(0) if len(self.frames) > 1 else self.frames[0]
        else:
            image = self.image
        return image, self.width, self.height

    async def perform(self, step: Step) -> str | None:
        self.performed.append(step)
        return None
