"""Whether a page is still doing something. What is not there on a page that has come to rest will not come: nobody has to wait the whole time for it."""

from __future__ import annotations

import time
from typing import Any
from weakref import WeakKeyDictionary

QUIET_S = 6.0  # nothing is asked of the site and nothing changes on the page for so long
LOOKS_S = 0.4
LOOK = """() => {
  const waits = [...document.querySelectorAll('[aria-busy="true"], [role="progressbar"], progress, [class*="spinner" i], [class*="loading" i], [class*="skeleton" i]')]
    .some(e => e.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }));
  return waits ? null : [location.href, document.readyState, document.documentElement.innerHTML.length];
}"""
_open: WeakKeyDictionary[Any, set[Any]] = WeakKeyDictionary()  # what the pages of a context wait for


def watch(context: Any) -> None:
    if context in _open:
        return
    asked = _open[context] = set()
    context.on("request", lambda r: asked.add(r) if r.resource_type not in ("image", "media", "font", "eventsource", "websocket", "ping") else None)
    context.on("requestfinished", asked.discard)
    context.on("requestfailed", asked.discard)


class Still:
    def __init__(self, page: Any) -> None:
        self.page, self.seen, self.since, self.next = page, None, time.monotonic(), 0.0

    async def enough(self) -> bool:
        """Whether the page has been at rest for so long that nothing more is to be expected."""
        now = time.monotonic()
        if now < self.next:
            return False
        self.next = now + LOOKS_S
        asked = _open.get(self.page.context)
        try:
            seen = await self.page.evaluate(LOOK)
        except Exception:  # noqa: BLE001 - it is just leaving
            seen = None
        if asked is None or asked or seen is None or seen != self.seen:
            self.seen, self.since = seen, now
        return now - self.since >= QUIET_S


async def patience(page: Any, at: Any, wait: float) -> float:
    """So long a step waits for its control: all of the time, or only a moment more when the page came to rest without it."""
    until, still = time.monotonic() + wait, Still(page)
    while (left := until - time.monotonic()) > LOOKS_S:
        try:
            await at.wait_for(state="attached", timeout=LOOKS_S * 1000)
            return max(until - time.monotonic(), LOOKS_S)
        except Exception:  # noqa: BLE001 - not yet
            if await still.enough():
                return LOOKS_S
    return max(left, 0.1)
