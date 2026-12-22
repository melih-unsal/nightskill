"""Waiting for an app by looking at it, instead of for a fixed time.

After a click or a key the app needs a moment: it draws, opens a window, fills a list. A fixed pause has to fit the
slowest app, and every step of every tool pays for it: in Sweet Home 3D 6 of the 14 seconds of one tool call were
pauses. Here the screen is looked at every few milliseconds: once it changed and then stood still, and the app answers
again (a toolkit answers only when it is done with the click), the next step goes on.

The old pause is the limit: an app that shows nothing, or never stands still (a video), gets as long as it did.
No sleep or clock of its own, so a test can drive it.
"""

from __future__ import annotations

import time
from typing import Any, Callable

LOOK_S = 0.015  # between two looks: a picture of the whole screen takes about 3 ms
QUIET_S = 0.06  # still for this long: the app drew what the action changed
# Before a list, a table or a menu is read, or the whole screen: a search box filters its list only a moment after the
# last key (GTK waits 0.15 s), and a row found in the list before that is another one when the click lands.
REST_S = 0.2
IDLE_S = 0.2  # nothing changed at all by then and the app answers: the action had nothing to change (Escape)


class Still:
    def __init__(self, look: Callable[[], Any], sleep: Callable[[float], None] | None = None,
                 clock: Callable[[], float] | None = None) -> None:
        self.look = look
        self.sleep = sleep or (lambda s: time.sleep(s))
        self.clock = clock or time.monotonic
        self._last: Any = None
        self._acted = self._limit = float("-inf")
        self._changed: float | None = None

    def before(self) -> None:
        """Just before the action: what the screen shows without it."""
        self._last, self._changed = self.look(), None

    def acted(self, limit: float) -> None:
        """The action was sent. No wait for it goes on for longer than `limit` seconds from now."""
        self._acted = self.clock()
        self._limit = self._acted + limit

    def since(self) -> float:
        """Seconds since the action was sent."""
        return self.clock() - self._acted

    def left(self) -> float:
        """How much of the old pause is left."""
        return max(self._limit - self.clock(), 0.0)

    def wait(self, quiet: float = QUIET_S, idle: float | None = None, answers: Callable[[], Any] | None = None) -> bool:
        """Until the screen changed and stood still for `quiet` seconds, or did not change for `idle`; then the app has
        to answer, and still show the same. False when the limit came first."""
        while (now := self.clock()) < self._limit:
            seen = self.look()
            if seen is None or self._last is None:  # no picture of the screen to be had: the pause it always was
                self.sleep(self._limit - now)
                return False
            if seen != self._last:
                self._last, self._changed = seen, now
            elif (self._changed is not None and now - self._changed >= quiet) or (
                    self._changed is None and idle is not None and now - self._acted >= idle):
                if answers is None:
                    return True
                answers()
                answers = None  # asked once: what it drew meanwhile is seen by the next look
                continue
            self.sleep(min(LOOK_S, max(self._limit - now, 0.0)))
        return False
