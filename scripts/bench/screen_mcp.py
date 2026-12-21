"""The screen of one X display as MCP tools, with the actions of computer use: the "Claude without nightskill" arm
of `gimp.py --task paint`. It looks at the screen and moves the mouse and keyboard there with xdotool, and does
nothing else.

    SCREEN_DISPLAY=:90 python scripts/bench/screen_mcp.py
"""

from __future__ import annotations

import asyncio
import io
import os
import subprocess
from typing import Literal

from fastmcp import FastMCP
from fastmcp.utilities.types import Image

DISPLAY = os.environ.get("SCREEN_DISPLAY", os.environ.get("DISPLAY", ":0"))
SIZE = (1280, 800)
SETTLE = 0.4  # seconds after an action, so the next look sees what it did (as in run.py's computer use)
KEYS = {"enter": "Return", "return": "Return", "esc": "Escape", "escape": "Escape", "backspace": "BackSpace",
        "pagedown": "Page_Down", "pageup": "Page_Up", "arrowdown": "Down", "arrowup": "Up", "arrowleft": "Left",
        "arrowright": "Right", "del": "Delete", "delete": "Delete", "cmd": "super", "command": "super",
        "meta": "super", "control": "ctrl", "space": "space", "tab": "Tab", "home": "Home", "end": "End"}
WHEEL = {"up": "4", "down": "5", "left": "6", "right": "7"}

mcp = FastMCP("screen", instructions=f"The screen of this computer, {SIZE[0]}x{SIZE[1]} pixels: look at it with "
                                     "screenshot, and use the mouse and the keyboard on it. x and y are pixels of "
                                     "the screenshot, from its top left corner.")


def keysym(combo: str) -> str:
    return "+".join(KEYS.get(k.strip().lower(), k.strip()) for k in combo.split("+") if k.strip())


async def xdo(*args: str) -> str:
    p = await asyncio.create_subprocess_exec("xdotool", *args, env={**os.environ, "DISPLAY": DISPLAY},
                                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out, err = await p.communicate()
    if p.returncode:
        raise RuntimeError(err.decode().strip() or f"xdotool {args[0]} failed")
    return out.decode().strip()


async def done() -> str:
    await asyncio.sleep(SETTLE)
    return "OK"


async def with_mods(mods: str | None, *args: str) -> None:
    keys = [keysym(m) for m in (mods or "").split("+") if m.strip()]
    for k in keys:
        await xdo("keydown", k)
    try:
        await xdo(*args)
    finally:
        for k in reversed(keys):
            await xdo("keyup", k)


@mcp.tool
async def screenshot() -> Image:
    """Take a screenshot of the whole screen (1280x800)."""
    from PIL import ImageGrab

    img = await asyncio.to_thread(ImageGrab.grab, xdisplay=DISPLAY)
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG")
    return Image(data=buf.getvalue(), format="png")


@mcp.tool
async def mouse_move(x: int, y: int) -> str:
    """Move the mouse pointer to x, y."""
    await xdo("mousemove", str(x), str(y))
    return await done()


async def click(x: int | None, y: int | None, button: str, times: int, mods: str | None) -> str:
    if x is not None and y is not None:
        await xdo("mousemove", str(x), str(y))
    await with_mods(mods, "click", "--repeat", str(times), "--delay", "80", button)
    return await done()


@mcp.tool
async def left_click(x: int | None = None, y: int | None = None, text: str | None = None) -> str:
    """Click the left button at x, y (or where the pointer is). text: keys to hold while clicking, e.g. 'shift'."""
    return await click(x, y, "1", 1, text)


@mcp.tool
async def double_click(x: int | None = None, y: int | None = None, text: str | None = None) -> str:
    """Double click the left button at x, y (or where the pointer is)."""
    return await click(x, y, "1", 2, text)


@mcp.tool
async def right_click(x: int | None = None, y: int | None = None, text: str | None = None) -> str:
    """Click the right button at x, y (or where the pointer is)."""
    return await click(x, y, "3", 1, text)


@mcp.tool
async def left_click_drag(start_x: int, start_y: int, x: int, y: int, text: str | None = None) -> str:
    """Press the left button at start_x, start_y, move to x, y and release it. text: keys to hold."""
    await with_mods(text, "mousemove", str(start_x), str(start_y), "mousedown", "1", "mousemove", str(x), str(y),
                    "mouseup", "1")
    return await done()


@mcp.tool
async def left_mouse_down() -> str:
    """Press the left button where the pointer is, and keep it pressed (mouse_move then moves with it)."""
    await xdo("mousedown", "1")
    return await done()


@mcp.tool
async def left_mouse_up() -> str:
    """Release the left button."""
    await xdo("mouseup", "1")
    return await done()


@mcp.tool
async def type(text: str) -> str:  # noqa: A001 - the name of the computer use action
    """Type text with the keyboard."""
    await xdo("type", "--delay", "15", "--", text)
    return await done()


@mcp.tool
async def key(text: str, repeat: int = 1) -> str:
    """Press a key or a combination, e.g. 'Return', 'ctrl+z', 'shift+ctrl+e'."""
    await xdo("key", "--repeat", str(max(1, repeat)), "--", keysym(text))
    return await done()


@mcp.tool
async def scroll(x: int, y: int, scroll_direction: Literal["up", "down", "left", "right"], scroll_amount: int = 3,
                 text: str | None = None) -> str:
    """Scroll at x, y. text: keys to hold, e.g. 'ctrl' to zoom."""
    await xdo("mousemove", str(x), str(y))
    await with_mods(text, "click", "--repeat", str(max(1, scroll_amount)), "--delay", "40", WHEEL[scroll_direction])
    return await done()


if __name__ == "__main__":
    mcp.run()
