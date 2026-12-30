"""Whether a job sends something to the site, by what the browser does. The words of a button do not always say so: "Return gift" and "Go" send, too.

It matters because a job that only reads is tried again at once, and one that sends something must not be done twice."""

from __future__ import annotations

import asyncio
import contextlib
import re
from typing import Any
from urllib.parse import urlparse

from nightskill import web_job as W

LOOKS_UP = re.compile(r"(?<![a-z])(search|find|query|lookup|filter|suggest|autocomplete)", re.I)
SIGNS_IN = re.compile(r"(?<![a-z])(log-?in|sign-?in|signon|session|auth|oauth|token)", re.I)

MEASURES = re.compile(r"(?<![a-z])(cdn-cgi|rum|beacon|telemetry|analytics|metrics|sentry)(?![a-z])", re.I)  # what a page tells about the visit


ASKS = re.compile(r"\b(get|load|fetch|list|on ?change|(read|\w+ read) \w+|\w+ read)\b", re.I)  # get_views, web_read: not a "read" alone, which may mark it
ENTERS = re.compile(r"\b(log ?in|sign ?in|sign ?on|sessions?|auth|authenticate|authorize|oauth2?|tokens?)$", re.I)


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


def _only_asks(request: Any) -> bool:
    """Whether what a page sent only asks for something, by the last word of its address, or by the first of a GraphQL question."""
    path = urlparse(request.url).path.rstrip("/")
    last = re.sub(r"[-_.]", " ", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", path.rsplit("/", 1)[-1]))
    if W.ACTS.search(last):
        return False
    if LOOKS_UP.search(path) or MEASURES.search(path) or ASKS.search(last) or ENTERS.search(last):
        return True
    body = (request.post_data or "")[:20000] if last.lower() in ("graphql", "gql", "graph") else ""
    return bool(body) and not re.search(r"\bmutation\b", body)


class Went:
    """What a run has sent to the site by now. An email, a payment or an order cannot be taken back when a later step does not work, and
    the words of a button do not always say that it sends. So it is not the button that is looked at, it is what the browser sent."""

    def __init__(self, context: Any, job: W.WebJob) -> None:
        self.context, self.job, self.n, self.does, self.clicked = context, job, -1, "", False
        self.own: set[tuple[str, str]] = set()  # what the page asks for by itself, before anything was clicked: the address and the words, as one address may take everything
        self.out: list[Any] = []
        self.steps: dict[Any, int] = {}  # what went out -> the step that sent it
        self.taken: set[Any] = set()
        self.lost: dict[Any, str] = {}  # what never reached the site, or got no answer
        self.no: dict[Any, int] = {}  # what the site did not take
        context.on("request", self._goes)
        context.on("response", self._came)
        context.on("requestfailed", self._broke)

    def step(self, n: int, does: str) -> None:
        self.n, self.does = n, does
        self.clicked = self.clicked or does in ("click", "dblclick", "press", "check", "setChecked", "selectOption")

    def _goes(self, request: Any) -> None:
        with contextlib.suppress(Exception):
            if request.method in ("GET", "HEAD", "OPTIONS", "QUERY") or request.resource_type not in ("document", "xhr", "fetch"):
                return
            what = request.url, request.post_data or ""
            if not self.clicked:
                self.own.add(what)
                return
            if what in self.own and request.resource_type != "document" or _only_asks(request) or self._enters():
                return
            whole = request.resource_type == "document" or request.method != "POST"
            here = _home(request.url) == _home(request.headers.get("referer") or request.url) or "authorization" in request.headers
            if whole or self.job.acts and here:
                self.out.append(request)
                self.steps[request] = self.n
                for old in [r for r in self.lost if (r.url, r.post_data) == (request.url, request.post_data)]:  # the page tries it once more
                    del self.lost[old]

    def _enters(self) -> bool:
        """The click after the password is the login."""
        return self.n > 0 and any("<<login.password" in line for line in self.job.steps[max(0, self.n - 2):self.n + 1])

    def _came(self, response: Any) -> None:
        if response.status < 400:
            self.taken.add(response.request)
        elif response.request in self.steps:
            self.no[response.request] = response.status
        if 400 <= response.status < 500 and response.request in self.out:  # the site did not take it
            self.out.remove(response.request)

    def _broke(self, request: Any) -> None:
        if request in self.steps:
            (self.taken.add(request) if "ERR_ABORTED" in (request.failure or "") else self.lost.update({request: request.failure or ""}))  # aborted: the page was left

    def waits(self) -> bool:
        return any(r not in self.lost and r not in self.no and r not in self.taken for r in self.steps)

    def undone(self) -> str:
        """Why what the last step sent cannot have been done, or may not. Empty when nothing says so."""
        last = [r for r, n in self.steps.items() if n == max(self.steps.values())]
        if gone := [self.lost[r] for r in last if r in self.lost]:
            return f"the connection broke while it was sent ({gone[0].removeprefix('net::')})"
        return f"the site did not take what was sent ({self.no[last[0]]})" if last and all(r in self.no for r in last) else ""

    def __bool__(self) -> bool:
        return bool(self.out)

    def end(self) -> None:
        for event, heard in (("request", self._goes), ("response", self._came), ("requestfailed", self._broke)):
            with contextlib.suppress(Exception):
                self.context.remove_listener(event, heard)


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
