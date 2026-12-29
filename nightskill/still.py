"""Whether a page is still doing something. What is not there on a page that has come to rest will not come: nobody has to wait the whole time for it."""

from __future__ import annotations

import time
from typing import Any
from weakref import WeakKeyDictionary

QUIET_S = 6.0  # nothing is asked of the site and nothing changes on the page for so long
SETTLED_S = 0.6  # and after so long it shows what a click brought, and no longer what was there before
LOADS_S = 2.0
LOOKS_S = 0.2
LOOK = """() => {
  const waits = [...document.querySelectorAll('[aria-busy="true"], [role="progressbar"], progress, [class*="spinner" i], [class*="loading" i], [class*="skeleton" i]')]
    .some(e => e.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }));
  return [[location.href, document.readyState, document.documentElement.innerHTML.length], waits, performance.timeOrigin];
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
        self.waits, self.rests, self.document = False, 0.0, None

    async def look(self) -> None:
        now = time.monotonic()
        if now < self.next:
            return
        self.next = now + LOOKS_S
        asked = _open.get(self.page.context)
        try:
            seen, self.waits, self.document = await self.page.evaluate(LOOK)
        except Exception:  # noqa: BLE001 - it is just leaving
            seen = None
        if asked is None or asked or seen is None or seen != self.seen:
            self.seen, self.since = seen, now
        self.rests = now - self.since

    async def enough(self) -> bool:
        """Whether the page has been at rest for so long that nothing more is to be expected."""
        await self.look()
        return self.rests >= QUIET_S and not self.waits

    async def settled(self, document: float | None) -> bool:
        """Whether the page shows what a step brought: it is another one than before the step, or it asks the site for nothing any more and stands still."""
        await self.look()
        return self.document is not None and self.document != document or self.rests >= SETTLED_S


async def loaded(page: Any) -> None:
    """Waits a moment for what a new page still asks for. A list that comes late would take the place of what the first step brings, and a person is never that fast."""
    until = time.monotonic() + LOADS_S
    while _open.get(page.context) and time.monotonic() < until:
        await page.wait_for_timeout(50)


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
