"""Whether a job sends something to the site, by what the browser does. The words of a button do not always say so: "Return gift" and "Go" send, too.

It matters because a job that only reads is tried again at once, and one that sends something must not be done twice."""

from __future__ import annotations

import asyncio
import re
from typing import Any
from urllib.parse import urlparse

from nightskill import web_job as W

LOOKS_UP = re.compile(r"(?<![a-z])(search|find|query|lookup|filter|suggest|autocomplete)", re.I)
SIGNS_IN = re.compile(r"(?<![a-z])(log-?in|sign-?in|signon|session|auth|oauth|token)", re.I)

MEASURES = re.compile(r"(?<![a-z])(cdn-cgi|rum|beacon|telemetry|analytics|metrics|sentry)(?![a-z])", re.I)  # what a page tells about the visit


class Sends(Exception):
    """A job that was thought to only read was about to send something."""


def _home(url: str) -> str:
    host = urlparse(url).hostname or ""
    return host if host.replace(".", "").isdigit() else ".".join(host.split(".")[-2:])


def sends(request: Any, reads: bool) -> bool:
    """Whether a request changes something on the site it comes from. `reads`: the job reads a value, so a POST of the page's own code may only ask for it."""
    if request.method in ("GET", "HEAD", "OPTIONS", "QUERY") or request.resource_type not in ("document", "xhr", "fetch"):
        return False
    path = urlparse(request.url).path
    if LOOKS_UP.search(path) or SIGNS_IN.search(path) or MEASURES.search(path):
        return False
    if request.resource_type == "document" or request.method in ("PUT", "PATCH", "DELETE"):
        return True
    return not reads and _home(request.url) == _home(request.headers.get("referer") or request.url)


def values_read(job: W.WebJob) -> bool:
    return any("(?P<" in r["pattern"] for r in job.reads)


async def trial(job: W.WebJob, given: dict[str, Any], browser: W.Browser, **more: Any) -> str:
    """A run of a job that only reads. What it would send is held back, and it ends with Sends."""
    held: asyncio.Future[str] = asyncio.get_running_loop().create_future()

    async def look(route: Any) -> None:
        if not sends(route.request, values_read(job)):
            return await route.continue_()
        if not held.done():
            held.set_result(route.request.url)
        await route.abort()

    run = asyncio.ensure_future(W.run(job, given, browser, guard=look, **more))
    await asyncio.wait({run, held}, return_when=asyncio.FIRST_COMPLETED)
    if held.done():
        run.cancel()
        await asyncio.gather(run, return_exceptions=True)
        raise Sends(held.result())
    held.cancel()
    return await run
