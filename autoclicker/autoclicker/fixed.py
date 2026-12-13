"""Classic autoclicker: click at a fixed rate, no model involved.

This is the feature set most SourceForge autoclickers offer, with three
additions: a hard duration limit, a stop file, and a random jitter so the
interval is not a perfect metronome.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Callable

from .safety import stop_requested


@dataclass
class FixedConfig:
    interval: float = 0.1          # seconds between clicks
    count: int | None = None       # stop after this many clicks, None means no limit
    duration: float | None = None  # stop after this many seconds, None means no limit
    button: str = "left"           # left, right or middle
    x: int | None = None           # fixed position; None clicks wherever the cursor is
    y: int | None = None
    jitter: float = 0.0            # up to this fraction of the interval added or removed
    stop_file: str | None = None


def run_fixed(
    config: FixedConfig,
    click: Callable[[int | None, int | None, str], None],
    *,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    rng: random.Random | None = None,
) -> int:
    """Click until a limit is reached or a stop is requested. Returns the number of clicks made."""
    if config.interval < 0:
        raise ValueError("interval must not be negative")
    if config.button not in {"left", "right", "middle"}:
        raise ValueError("button must be left, right or middle")
    if (config.x is None) != (config.y is None):
        raise ValueError("give both x and y, or neither")

    rng = rng or random.Random()
    started = clock()
    clicks = 0
    while True:
        if config.count is not None and clicks >= config.count:
            break
        if config.duration is not None and clock() - started >= config.duration:
            break
        if stop_requested(config.stop_file):
            break

        click(config.x, config.y, config.button)
        clicks += 1

        delay = config.interval
        if config.jitter:
            delay *= 1 + rng.uniform(-config.jitter, config.jitter)
        sleep(max(0.0, delay))
    return clicks


def pyautogui_click(x: int | None, y: int | None, button: str) -> None:
    """The real click. pyautogui's failsafe also stops everything if the mouse hits a screen corner."""
    import pyautogui

    pyautogui.click(x=x, y=y, button=button)
