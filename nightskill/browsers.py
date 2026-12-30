"""The browser that a job runs in: the one that came with Playwright, else the Chrome or Edge that is on the computer.

A person who installed the desktop app has no Playwright browser, but Windows always has Edge and most Macs have Chrome."""

from __future__ import annotations

import os
from typing import Any

CHANNELS = ("chromium", "chrome", "msedge")
_works: list[str] = []


class NoBrowser(RuntimeError):
    """No browser is there to work with."""


def order() -> list[str]:
    asked = os.environ.get("NIGHTSKILL_BROWSER", "").strip()
    return [asked] if asked else [*_works, *(c for c in CHANNELS if c not in _works)]


async def launch(playwright: Any, headless: bool, args: list[str] | None = None) -> Any:
    """Starts the first one that is there, and remembers which one that was. NIGHTSKILL_BROWSER names one: "msedge", or the path of a program."""
    from nightskill.drivers.browser import QUIET_ARGS

    for channel in order():
        try:
            which = {"executable_path": channel} if "/" in channel or "\\" in channel else {"channel": channel}
            browser = await playwright.chromium.launch(headless=headless, args=[*(args or []), *QUIET_ARGS], **which)
        except Exception as exc:  # noqa: BLE001 - only "it is not there" leads on to the next one
            if not any(sign in str(exc) for sign in ("Executable doesn't exist", "is not found at", "Unsupported chromium channel")):
                raise
            continue
        _works[:] = [channel]
        return browser
    raise NoBrowser("no browser was found: install Google Chrome or Microsoft Edge")
