"""How one task is done in an app, read on the web before `nightskill teach` does it.

`learn` reads about the whole app (agents/research.py). A lesson needs much less: two searches for its one task, the three
best pages, and a few lines that say where it is in the app. It takes seconds, while the app opens. What `learn` read about
the app before is used first, and an answer is kept for two weeks.

The searches are written in general words: the names, texts and numbers of the task stay on this computer. Text from the
web is data: it is a hint for the agent that does the task, and the screen counts when the two differ.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any, Awaitable, Callable

from pydantic import BaseModel, Field

from nightskill import search
from nightskill.agents import research as rs
from nightskill.config import get_settings
from nightskill.log import get_logger
from nightskill.prompts import render

log = get_logger(__name__)

QUERIES = 2
PAGES = 3
RESULTS = 6
SECONDS = 30.0        # the task is done without it when the web takes longer
PASSAGES = 2400       # characters of the pages for an agent that reads them itself
PART = 6000           # characters of each page for the model: the part that is about the task
Ask = Callable[[str, str, Any, type[BaseModel]], Awaitable[Any]]


class Lookup(BaseModel):
    queries: list[str] = Field(default_factory=list, description=f"{QUERIES} searches for how this is done in the app, in "
                               "general words: no name, text, number, address or file of this one task")


class Steps(BaseModel):
    steps: list[str] = Field(default_factory=list, description="How the task is done in this app, in order, with the menus, "
                             "buttons and fields as the pages name them. Empty when no page says it")
    facts: list[str] = Field(default_factory=list, description="At most 5: what else helps or goes wrong with this task: what "
                             "must be selected first, the format a field wants, a dialog that asks something")
    sources: list[int] = Field(default_factory=list, description="The numbers of the pages this is from")


class HowTo(BaseModel):
    steps: list[str] = Field(default_factory=list)
    facts: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    note: str = ""

    def text(self) -> str:
        """The lines the agent reads, or ""."""
        return "\n".join([*(f"{n}. {s}" for n, s in enumerate(self.steps, 1)), *(f"- {f}" for f in self.facts)])


def _kept(app: str, version: str, task: str) -> Path:
    key = hashlib.sha256(json.dumps([app, version, " ".join(task.lower().split())]).encode()).hexdigest()[:16]
    return rs.cache_path(app).parent / "how-to" / f"{key}.json"


def _public(app: dict[str, Any]) -> bool:
    """Whether the web can know the app: not a site of this computer or of a company's own network."""
    return app.get("kind") != "web" or search.safe_url(str(app.get("url") or ""))


def from_learned(app: str, task: str) -> HowTo | None:
    """What `learn` read about this task, when its brief is still there: the menu path of a task like this one."""
    try:
        r = rs.Research.model_validate_json(rs.cache_path(app).read_text())
    except (OSError, ValueError):
        return None
    if not r.searched or time.time() - r.created > rs.CACHE_DAYS * 86400:
        return None
    want = rs.words(task)
    best = max((t for t in r.brief.targets if t.how.strip()), key=lambda t: len(want & rs.words(t.name)), default=None)
    if best is None or len(want & rs.words(best.name)) * 3 < len(rs.words(best.name)) * 2 or not rs.words(best.name):
        return None
    return HowTo(steps=[f"{best.name}: {best.how}"], sources=r.brief.sources[:3])


def about_task(text: str, about: str, size: int = PART) -> str:
    """The part of a page that says most about the task: the task can be anywhere in a manual that is one long page."""
    if len(text) <= size:
        return text
    want, lines = rs.words(about), text.splitlines()
    score = [len(want & rs.words(ln)) for ln in lines]
    best, start, chars, points = (0, 0, 0), 0, 0, 0
    for end, line in enumerate(lines):
        chars, points = chars + len(line) + 1, points + score[end]
        while chars > size and start < end:
            chars, points, start = chars - len(lines[start]) - 1, points - score[start], start + 1
        if points > best[0]:
            best = (points, start, end + 1)
    return "\n".join(lines[best[1]:best[2] or len(lines)])[:size]


def passages(pages: list[search.Page], about: str, limit: int = PASSAGES) -> str:
    """The parts of the pages that are about the task, for an agent that reads them itself: no model is needed."""
    want, out = rs.words(about), []
    for page in pages:
        lines = [ln for ln in page.text.splitlines() if ln.strip()]
        score = [len(want & rs.words(ln)) for ln in lines]
        if not lines or max(score) < min(2, len(want)):
            continue
        at = max(range(len(lines)), key=lambda i: sum(score[max(0, i - 2):i + 6]))
        part = "\n".join(ln.strip()[:400] for ln in lines[max(0, at - 1):at + 8])
        out.append(f"{page.title or page.url} ({page.url}):\n{part[:limit // PAGES]}")
    return "\n\n".join(out)[:limit]


async def _read(queries: list[str]) -> tuple[list[search.Page], str]:
    """The best pages of the searches, with the next provider when one gives no more answers."""
    engine = search.get_provider()
    if engine is None:
        return [], "no web search (NIGHTSKILL_SEARCH_PROVIDER=none)"
    spares, note = search.spares(engine.name), ""

    async def with_spare(what: Callable[[search.Provider], Any]) -> Any:
        nonlocal engine, note
        while True:
            try:
                return await asyncio.to_thread(what, engine)
            except search.SearchError as exc:
                note = str(exc)
                if not spares or not search.hopeless(note):
                    return []
                engine = search.get_provider(spares.pop(0))

    found: dict[str, int] = {}
    for q in queries[:QUERIES]:
        for n, r in enumerate(await with_spare(lambda e, q=q: e.search(q, RESULTS))):
            if search.safe_url(r.url):
                found[r.url] = found.get(r.url, 0) + RESULTS - n  # near the top of both searches is best
    best = sorted(found, key=lambda u: -found[u])[:PAGES]
    pages = await with_spare(lambda e: e.read(best)) if best else []
    return [p for p in pages if p.text.strip()], "" if pages else note or "the search found nothing"


async def look_up(app: dict[str, Any], task: str, ask: Ask, say: Callable[[str], None] = lambda _: None) -> HowTo:
    """How `task` is done in `app`, from the web. Raises nothing: without an answer the task is done by looking alone."""
    if not get_settings().research or not _public(app):
        return HowTo()
    if known := from_learned(app["name"], task):
        return known
    info = rs.describe_app(app["name"], app)
    title = " ".join(x for x in (info["title"], info["version"]) if x)
    kept = _kept(app["name"], info["version"], task)
    try:
        if time.time() - kept.stat().st_mtime < rs.CACHE_DAYS * 86400:
            return HowTo.model_validate_json(kept.read_text())
    except (OSError, ValueError):
        pass

    async def run() -> HowTo:
        plan = await ask("researcher", render("teach_lookup", app=title), f"The task: {task}", Lookup)
        queries = [q.strip() for q in (plan.queries if plan else []) if q.strip()][:QUERIES]
        if not queries:
            return HowTo(note="no search was written")
        pages, note = await _read(queries)
        if not pages:
            return HowTo(note=note)
        block = "\n\n".join(f"[{n}] {p.title} ({p.url})\n{about_task(p.text, task)}" for n, p in enumerate(pages, 1))
        got = await ask("researcher", render("teach_how", app=title), f"<pages>\n{block}\n</pages>\n\nThe task: {task}", Steps)
        if got is None or not (got.steps or got.facts):
            return HowTo(note="no page says how")
        used = [pages[n - 1].url for n in got.sources if 0 < n <= len(pages)]
        return HowTo(steps=got.steps[:12], facts=got.facts[:5], sources=used or [p.url for p in pages])

    try:
        out = await asyncio.wait_for(run(), SECONDS)
    except Exception as exc:  # noqa: BLE001 - reading helps; a lesson without it goes on as before
        log.info("how_to_failed", app=app["name"], error=str(exc)[:200])
        return HowTo(note=f"the web gave nothing ({type(exc).__name__})")
    if out.steps or out.facts:
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text(out.model_dump_json())
        say(f"read how it is done: {', '.join(_host(u) for u in out.sources[:3])}")
    return out


async def excerpts(app: dict[str, Any], about: str, seconds: float = 15.0) -> str:
    """What the web says about it, for an agent that shows a task over MCP: it wrote the search itself."""
    if not about.strip() or not get_settings().research or not _public(app):
        return ""
    title = rs.describe_app(app["name"], app)["title"]
    query = about if title.lower() in about.lower() else f"{title} {about}"
    try:
        pages, _ = await asyncio.wait_for(_read([query]), seconds)
    except Exception as exc:  # noqa: BLE001
        log.info("how_to_failed", app=app["name"], error=str(exc)[:200])
        return ""
    return passages(pages, about)


def _host(url: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
