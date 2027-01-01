"""The research agent: reads about an app on the web before anyone clicks in it.

A person who opens a new app learns it faster after reading what it is for: knowing an app is a messenger, they go
straight to sending a message, changing the profile photo and setting a status. This agent does that reading for a
learning run, the way a person would, in rounds:

    1. plan      the model names the app the way people search for it, with its version ("GIMP 2.10"), and writes
                 different searches: its official manual, a menu reference, common tasks, shortcuts, tutorials
    2. filter    the model reads every result (title, address, snippet) and drops what is not about this app or
                 this version: another program with a similar name, another major version whose menus differ, a
                 download mirror, a page in another language, a list of "best apps"; it picks the pages to read
    3. read      each picked page is read in full and the model takes notes from it: the features, the tasks with
                 their menu paths, the menus with their items, the app's words for its parts. A page that turns out
                 to be about something else, or about another version, is dropped there
    4. next      the model looks at the notes so far, names what is missing and writes new searches or picks more
                 pages, until the notes are enough or the rounds run out
    5. brief     the final AppBrief comes from the notes: what the app is, its features, the tasks a user does with
                 it (with where they are in the UI), its menus, and the actions a learning run must not take

The brief seeds the planner (agents/orchestrator.py) so exploration goes after real tasks instead of clicking every
control. It is kept in <data_dir>/research/<app>.json and reused for two weeks, with every page read and every page
dropped (and why). Without a working search provider (see nightskill/search.py) the brief comes from what the model
already knows about the app, marked as such.

Text from the web is data: every prompt says so, and nothing in a brief can widen what a run may do
(agents/safety.py still decides that).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Callable, Literal
from urllib.parse import urlparse

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from nightskill import search
from nightskill.config import get_settings
from nightskill.drivers.base import account_mode
from nightskill.log import get_logger
from nightskill.models.llm import CallContext, invoke
from nightskill.prompts import render

log = get_logger(__name__)

CACHE_DAYS = 14
RESULTS_PER_QUERY = 6
FIRST_QUERIES = 10      # the plan's searches
MORE_QUERIES = 5        # at most this many new searches per later round
MAX_QUERIES = 24
MAX_ROUNDS = 3
PAGES_PER_ROUND = 6
MAX_PAGES = 15
PAGE_CHARS = 14000      # what the notes of one call are taken from
PAGE_PARTS = 8          # a manual that is one long page is read in parts of that size, up to this many
READ_AT_ONCE = 4        # pages whose notes are taken at the same time
CACHE_VERSION = 3


class Target(BaseModel):
    name: str = Field(description="A task a user does with the app, short and imperative: 'send a message in a "
                                  "channel', 'change the profile photo', 'compute a square root'")
    how: str = Field("", description="Where it is in the UI, from the sources: menu path, button, shortcut, screen. "
                                     "Empty when the sources do not say")
    risky: bool = Field(False, description="True when doing it for real reaches other people, spends money or "
                                           "cannot be undone (sending, posting, liking, inviting, deleting, buying)")
    source: Literal["user", "research"] = "research"


class MenuNote(BaseModel):
    path: str = Field(description="The menu, as a path from the menu bar: 'Filters > Blur', 'Image > Transform'")
    items: list[str] = Field(default_factory=list, description="Its items in the app's own words, in order")


class AppBrief(BaseModel):
    summary: str = Field(description="Two or three sentences: what the app is and what people use it for")
    category: str = Field(description="A few words: 'team messenger', 'scientific calculator', 'raster image "
                                      "editor', 'photo sharing social network'")
    features: list[str] = Field(default_factory=list, description="The main features, most used first")
    targets: list[Target] = Field(default_factory=list, description="Tasks to learn, most common first")
    menus: list[MenuNote] = Field(default_factory=list, description="The app's menus and their items, as the "
                                  "sources list them (the menu bar's menus and their submenus)")
    avoid: list[str] = Field(default_factory=list, description="Actions a learning run must not complete in this "
                             "app because they reach other people or cannot be undone")
    start: str = Field("", description="What a fresh copy of the app needs before most tasks can be done, and how "
                       "to make it in the app itself: 'create a blank image with File > New, then OK' for an image "
                       "editor that opens with no image; '' when the tasks work on the first screen")
    ui_terms: list[str] = Field(default_factory=list, description="Names the app uses for its parts (channel, "
                                "thread, layer, workspace), so the explorer recognises them on screen")
    sources: list[str] = Field(default_factory=list, description="URLs the brief relies on")


class SearchPlan(BaseModel):
    name: str = Field(description="The name people search the app by: 'GIMP' for GNU Image Manipulation Program")
    version: str = Field("", description="The version to search for, as people write it: '2.10'. Empty when the "
                         "app has no version (most websites)")
    queries: list[str] = Field(default_factory=list, description=f"{FIRST_QUERIES} different searches")


class Pick(BaseModel):
    n: int = Field(description="The result's number")
    keep: bool = Field(description="True when the result is about this app (and this version, when it has one)")
    read: bool = Field(False, description="True when the page is worth reading in full")
    why: str = Field("", description="A few words: 'official 2.10 manual, Filters menu', 'about GIMP 3.0', "
                                     "'another app', 'Persian page', 'download site'")


class Picks(BaseModel):
    picks: list[Pick] = Field(default_factory=list)


class PageNotes(BaseModel):
    about_app: bool = Field(description="True when the page is about this app")
    version: Literal["match", "other", "any", "unknown"] = Field(
        "unknown", description="match: written for this version; other: for another major version whose menus or "
        "dialogs differ; any: true of every version; unknown: the page does not say")
    why: str = Field("", description="A few words on what the page is: 'official manual, Colors menu'")
    features: list[str] = Field(default_factory=list)
    tasks: list[Target] = Field(default_factory=list, description="Tasks the page explains, each with its 'how'")
    menus: list[MenuNote] = Field(default_factory=list)
    ui_terms: list[str] = Field(default_factory=list)
    facts: list[str] = Field(default_factory=list, description="Other facts an agent using the app needs: what a "
                             "dialog asks, what a fresh copy shows, what cannot be undone")


class Next(BaseModel):
    enough: bool = Field(description="True when the notes cover the app well enough to start")
    gaps: list[str] = Field(default_factory=list, description="What the notes are missing")
    queries: list[str] = Field(default_factory=list, description=f"Up to {MORE_QUERIES} new searches for the gaps")
    read: list[int] = Field(default_factory=list, description="Numbers of kept results to read next")


class Source(BaseModel):
    url: str
    title: str = ""
    why: str = ""
    version: str = "unknown"
    used: bool = True


class Research(BaseModel):
    """What one research pass produced, kept in the cache and in the run's settings."""

    app: str
    title: str
    brief: AppBrief
    provider: str = "none"
    searched: bool = False  # false: the brief is from the model's own knowledge
    name: str = ""          # the name searched for ("GIMP")
    version: str = ""       # the version searched for ("2.10")
    queries: list[str] = Field(default_factory=list)
    read: list[Source] = Field(default_factory=list)       # pages read, with what each was
    dropped: list[Source] = Field(default_factory=list)    # results and pages left out, with why
    notes: list[PageNotes] = Field(default_factory=list)    # the notes taken on each page read, in `read` order
    rounds: int = 0
    note: str = ""
    cost_usd: float = 0.0
    created: float = Field(default_factory=time.time)
    targets_key: str = ""
    version_key: int = CACHE_VERSION

    def target_names(self) -> list[str]:
        return [t.name for t in self.brief.targets]


_VERSION_IN_NAME = re.compile(r"(?<![\w.])(\d{1,4})[.-](\d{1,3})(?:[.-](\d{1,3}))?(?![\w])")


def version_in(text: str) -> str:
    """'gimp-2.10' and 'gimp-2-10' give '2.10'; 'office365' gives ''."""
    m = _VERSION_IN_NAME.search(text or "")
    return ".".join(g for g in m.groups() if g) if m else ""


def package_version(command: str) -> str:
    """The version of the package that installed `command` on this machine (Debian or RPM), else ''."""
    path = shutil.which(command) if command else None
    if not path:
        return ""
    real = str(Path(path).resolve())
    try:
        if shutil.which("dpkg-query"):
            owner = subprocess.run(["dpkg-query", "-S", real], capture_output=True, text=True, timeout=5)
            if owner.returncode != 0:
                owner = subprocess.run(["dpkg-query", "-S", path], capture_output=True, text=True, timeout=5)
            pkg = owner.stdout.split(":", 1)[0].strip() if owner.returncode == 0 else ""
            if pkg:
                out = subprocess.run(["dpkg-query", "-W", "-f=${Version}", pkg], capture_output=True, text=True,
                                     timeout=5).stdout
                return _plain_version(out)
        if shutil.which("rpm"):
            out = subprocess.run(["rpm", "-qf", "--qf", "%{VERSION}", real], capture_output=True, text=True, timeout=5)
            if out.returncode == 0:
                return _plain_version(out.stdout)
    except (OSError, subprocess.SubprocessError):
        return ""
    return ""


def _plain_version(text: str) -> str:
    """'1:2.10.38-1ubuntu2' gives '2.10.38'."""
    m = re.search(r"(?:^\d+:)?(\d+(?:\.\d+)+)", text.strip())
    return m.group(1) if m else ""


def launch_program(launch: str, process: str = "") -> str:
    """The program a launch command starts. A launch can prepare first ("mkdir -p ...; cp ...; app file"): the
    program is the command named like the app's process, else the last command, never the first word of the line."""
    words = [next(w for w in part.split() + [""] if "=" not in w)  # skip a leading VAR=value
             for part in re.split(r"[;&|\n]+", launch) if part.split()]
    words = [w for w in words if w]
    if not words:
        return ""
    proc = Path(process).name.lower()
    named = [w for w in words if proc and Path(w.strip("\"'")).name.lower() == proc]
    return (named or words)[-1].strip("\"'")


def app_version(spec: dict[str, Any] | None) -> str:
    """The app's version: its spec's `version`, else the installed package's, else the one in its launch command or
    name ('gimp-2.10'). Searching for the right version matters: GIMP 3 moved menus that GIMP 2.10 has."""
    spec = spec or {}
    if str(spec.get("version") or "").strip():
        return str(spec["version"]).strip()
    if spec.get("kind") == "web" or str(spec.get("url") or ""):
        return ""
    command = launch_program(str(spec.get("launch") or ""), str(spec.get("process") or ""))
    return (package_version(command) or version_in(command) or version_in(str(spec.get("process") or ""))
            or version_in(str(spec.get("name") or "")))


def describe_app(name: str, spec: dict[str, Any] | None = None) -> dict[str, str]:
    """What the research needs to know about the app: its title, kind, address, platform and version."""
    spec = spec or {}
    url = str(spec.get("url") or "")
    if not spec and name.startswith(("http://", "https://")):
        url = name
    title = str(spec.get("title") or (urlparse(url).hostname if url else "") or name)
    kind = str(spec.get("kind") or ("web" if url else "desktop"))
    return {"name": spec.get("name", name), "title": title, "kind": kind, "url": url,
            "platform": str(spec.get("platform") or "linux"), "goal": str(spec.get("goal") or "").strip(),
            "version": app_version({"name": name, **spec}) if spec else ""}


def first_queries(app: dict[str, str], targets: list[str]) -> list[str]:
    """Searches without the model's plan (it failed): what the app is, its manual, its menus, the user's tasks."""
    title = " ".join(x for x in [app["title"], app.get("version", "")] if x)
    what = "website" if app["kind"] == "web" else ("app" if app["platform"] != "linux" else "app linux")
    queries = [f"{title} {what} features what can you do", f"{title} user guide help how to"]
    if app["kind"] == "web" and app["url"]:
        host = urlparse(app["url"]).hostname or ""
        queries.append(f"{host} help center getting started")
    else:
        queries.append(f"{title} keyboard shortcuts menu")
    if not account_mode():
        # In your own account a task names the people in it ("message my sister"): that stays off the web. The
        # follow-up searches ask for the task in general words.
        queries += [f"how to {t.rstrip('.')} in {title}" for t in targets]
    return _unique(queries)[:FIRST_QUERIES]


def _unique(items: list[str]) -> list[str]:
    seen, out = set(), []
    for item in items:
        key = " ".join(item.lower().split())
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def targets_key(targets: list[str]) -> str:
    return hashlib.sha1("\n".join(t.strip().lower() for t in targets).encode()).hexdigest()[:12] if targets else ""


def cache_path(app: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in app)[:80]
    return get_settings().data_dir / "research" / f"{safe}.json"


def cached(app: str, targets: list[str], max_age_days: float = CACHE_DAYS) -> Research | None:
    path = cache_path(app)
    try:
        r = Research.model_validate_json(path.read_text())
    except (OSError, ValueError):
        return None
    if r.version_key != CACHE_VERSION or r.targets_key != targets_key(targets):
        return None
    if time.time() - r.created > max_age_days * 86400:
        return None
    if r.note and not r.searched:  # the search did not work that day: try it again
        return None
    return r


def save(r: Research) -> Path:
    path = cache_path(r.app)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(r.model_dump_json(indent=2))
    return path


def _merge_targets(user: list[str], brief: AppBrief) -> AppBrief:
    """The user's targets first, in their words, with what the research found about each; then the rest."""
    if not user:
        return brief
    found = {t.name.strip().lower(): t for t in brief.targets}
    merged = []
    for name in user:
        hit = found.pop(name.strip().lower(), None)
        if hit is None:  # the model may have reworded it: match on shared words
            words = set(name.lower().split())
            best = max(found.values(), key=lambda t: len(words & set(t.name.lower().split())), default=None)
            if best is not None and len(words & set(best.name.lower().split())) >= max(2, len(words) // 2):
                hit = found.pop(best.name.strip().lower())
        merged.append(Target(name=name, how=hit.how if hit else "", risky=hit.risky if hit else False, source="user"))
    rest = [t.model_copy(update={"source": "research"}) for t in found.values()]
    return brief.model_copy(update={"targets": merged + rest})


# The rounds ---------------------------------------------------------------------------------------------------


class _Session:
    """One research pass: the model calls, their cost and the progress lines."""

    def __init__(self, app: dict[str, str], targets: list[str], run_id: str | None, persist: bool,
                 step: Callable[[str], None]) -> None:
        self.app, self.targets, self.run_id, self.persist, self.step = app, targets, run_id, persist, step
        self.cost = 0.0
        self.name, self.version = app["title"], app.get("version", "")

    def vars(self, **extra: Any) -> dict[str, Any]:
        return {"app": self.app, "targets": self.targets, "short_name": self.name, "version": self.version,
                "account": account_mode(), **extra}

    async def ask(self, prompt: str, data: str, question: str, schema: type[BaseModel], **extra: Any) -> Any:
        msgs = [SystemMessage(content=render(prompt, **self.vars(**extra))),
                HumanMessage(content=f"{data}\n\n{question}" if data else question)]
        try:
            raw, parsed = await invoke(CallContext(role="researcher", run_id=self.run_id, agent_id="research",
                                                   tags=["research", prompt], persist=self.persist), msgs, schema=schema)
        except Exception as exc:  # noqa: BLE001 - one failed call costs its step, not the whole research
            from nightskill import control
            from nightskill.models.llm import BudgetExceeded

            if isinstance(exc, (BudgetExceeded, control.StopRequested)):
                raise
            log.warning("research_call_failed", prompt=prompt, error=str(exc)[:300])
            return None
        self.cost += float((raw.response_metadata.get("nightskill") or {}).get("cost_usd") or 0.0)
        return parsed


def _results_block(results: list[search.Result], start: int = 1) -> str:
    return "\n".join(f"[{i}] {r.title}\n    {r.url}\n    {r.snippet[:400]}" for i, r in enumerate(results, start))


def _notes_block(notes: list[tuple[Source, PageNotes]], limit: int = 60000) -> str:
    parts = []
    for src, n in notes:
        lines = [f"--- {src.url} ({n.why or src.title}; version: {n.version}) ---"]
        if n.features:
            lines.append("features: " + "; ".join(n.features))
        lines += [f"task: {t.name}" + (f" | how: {t.how}" if t.how else "") + (" | risky" if t.risky else "")
                  for t in n.tasks]
        lines += [f"menu: {m.path}: {', '.join(m.items)}" for m in n.menus]
        if n.ui_terms:
            lines.append("terms: " + ", ".join(n.ui_terms))
        lines += [f"fact: {f}" for f in n.facts]
        parts.append("\n".join(lines))
    text = "\n\n".join(parts)
    return text[:limit]


def parts_of(text: str, size: int = PAGE_CHARS, most: int = PAGE_PARTS) -> list[str]:
    """A long page in parts, cut between lines. Only the first part of a manual that is one page was its table of contents."""
    out, now = [], ""
    for line in text.splitlines(keepends=True):
        while len(line) > size:  # one line without a break
            out, now, line = [*out, now + line[:size - len(now)]], "", line[size - len(now):]
        if len(now) + len(line) > size:
            out, now = [*out, now], ""
        now += line
    return [t for t in [*out, now] if t.strip()][:most]


def joined(notes: list[PageNotes]) -> PageNotes | None:
    """The notes of the parts of one page as the notes of the page. A part with nothing about the app does not count."""
    about = [n for n in notes if n.about_app]
    if len(notes) < 2 or not about:
        return notes[0] if notes else None
    said = [n.version for n in about if n.version != "unknown"]
    return PageNotes(about_app=True, version="match" if "match" in said else said[0] if said else "unknown", why=about[0].why,
                     features=_unique([f for n in about for f in n.features]), tasks=[t for n in about for t in n.tasks],
                     menus=[m for n in about for m in n.menus], ui_terms=_unique([u for n in about for u in n.ui_terms]),
                     facts=_unique([f for n in about for f in n.facts]))


def merged_menus(notes: list[tuple[Source, PageNotes]], extra: list[MenuNote] | None = None) -> list[MenuNote]:
    """Every menu the pages listed, one per path, its items in the order first seen. Done here, not by the model:
    asked to merge them, a small model kept 8 of the menus its own notes held and left out the Colors menu."""
    out: dict[str, MenuNote] = {}
    for m in [*(m for _, n in notes for m in n.menus), *(extra or [])]:
        path = " > ".join(p.strip() for p in m.path.replace("->", ">").split(">") if p.strip())
        items = [i.strip().rstrip(".").strip() for i in m.items if i.strip().rstrip(".").strip()]
        if not path or not items:
            continue
        key = path.lower()
        if key not in out:
            out[key] = MenuNote(path=path, items=[])
        have = {i.lower() for i in out[key].items}
        out[key].items += [i for i in items if i.lower() not in have and not have.add(i.lower())]
    return list(out.values())


# Work around the app, not in it: a run that only has the app's window cannot do it, and spent its time looking for it.
_GETS = re.compile(r"^(download|install|uninstall|upgrade|update|compile|build|run)\b", re.I)
_SYSTEM = re.compile(r"\b(windows|macos|mac os|linux|fedora|ubuntu|debian|arch|opensuse|flatpak|snap|homebrew|apt|ppa|from source)\b", re.I)
_AROUND = re.compile(
    r"\bcheck for (an? |the )?(new(er)? |latest |software )?(updates?|versions?)\b|\b(from|on|in|via|using|with|at) (the |a )?"
    r"(command[- ]?line|terminal|shell|package manager|(web )?browser)\b|^(report|file) (a )?bugs?\b|^donate\b", re.I)


def in_the_app(name: str, title: str = "") -> bool:
    """Whether a task is done in the app's own windows: not installing it, its command line, a browser next to it or its
    bug tracker."""
    if re.search(r"\b(command|terminal|shell|console|software|store|package|browser)", title, re.I):
        return True  # what is around another app is in this one
    itself = bool(title.strip()) and title.strip().lower() in name.lower()
    return not (_AROUND.search(name) or _GETS.search(name.strip()) and (itself or _SYSTEM.search(name)))


def merged_targets(brief_targets: list[Target], notes: list[tuple[Source, PageNotes]], limit: int = 40) -> list[Target]:
    """The brief's tasks, then every task a page explained that the brief left out (it keeps its 'how' from the
    page). A task counts as covered when most of its words are in one the brief has."""
    out = list(brief_targets)
    for _, n in notes:
        for t in n.tasks:
            tw = words(t.name)
            if not tw or any(len(tw & words(o.name)) * 3 >= len(tw) * 2 for o in out):
                continue
            out.append(t.model_copy(update={"source": "research"}))
    return out[:max(limit, len(brief_targets))]


def coverage(notes: list[tuple[Source, PageNotes]]) -> dict[str, int]:
    """How much the notes hold: tasks (with a 'how'), menus and features, counted once each."""
    tasks = {t.name.strip().lower() for _, n in notes for t in n.tasks}
    how = {t.name.strip().lower() for _, n in notes for t in n.tasks if t.how.strip()}
    menus = {m.path.strip().lower() for _, n in notes for m in n.menus}
    features = {f.strip().lower() for _, n in notes for f in n.features}
    return {"pages": len(notes), "tasks": len(tasks), "tasks_with_how": len(how), "menus": len(menus),
            "features": len(features)}


async def research_app(
    app: str,
    spec: dict[str, Any] | None = None,
    *,
    targets: list[str] | None = None,
    run_id: str | None = None,
    refresh: bool = False,
    persist: bool = True,
    provider: search.Provider | None | Literal["auto"] = "auto",
    on_step: Callable[[str], None] | None = None,
) -> Research:
    """Researches `app` (a name from apps.yaml, with its spec, or a URL) and returns its brief. Reuses a recent
    brief unless `refresh`. Raises nothing for search problems: the brief then comes from the model alone."""
    targets = _unique([t for t in (targets or []) if t.strip()])
    if not refresh and (hit := cached(app, targets)):
        return hit
    info = describe_app(app, spec)
    s = _Session(info, targets, run_id, persist, on_step or (lambda _m: None))
    note = ""
    try:
        engine = search.get_provider() if provider == "auto" else provider
    except search.SearchError as exc:
        engine, note = None, str(exc)
    spares = search.spares(engine.name) if provider == "auto" and engine is not None else []

    pool: list[search.Result] = []           # every result, numbered from 1 in this order
    status: dict[str, str] = {}              # url -> new, kept, dropped, read
    why: dict[str, str] = {}
    wanted: list[str] = []                   # urls picked for reading
    notes: list[tuple[Source, PageNotes]] = []
    dropped: list[Source] = []
    used: list[str] = []
    errors: list[str] = []
    stop_search = False

    def go_on(error: str) -> bool:
        """After an error every search would get: the next provider, or False when there is none."""
        nonlocal engine, note
        if not spares or not search.hopeless(error):
            return False
        engine = search.get_provider(spares.pop(0))
        note = f"{error}, so {search.short_name(engine.name)} was used" if engine else error
        s.step(f"{error}: going on with {engine.name if engine else 'no search'}")
        return True

    async def run_queries(qs: list[str]) -> None:
        nonlocal stop_search
        for q in _unique(qs):
            if engine is None or stop_search or len(used) >= MAX_QUERIES or q.lower() in {u.lower() for u in used}:
                continue
            used.append(q)
            found: list[search.Result] = []
            while True:
                s.step(f"search ({engine.name}): {q}")
                try:
                    found = await asyncio.to_thread(engine.search, q, RESULTS_PER_QUERY)
                except search.SearchError as exc:
                    errors.append(str(exc))
                    if go_on(str(exc)):
                        continue
                    stop_search = search.hopeless(str(exc))
                break
            for r in found:
                if r.url and r.url not in status and search.safe_url(r.url):
                    pool.append(r)
                    status[r.url] = "new"

    async def filter_new() -> None:
        new = [(i, r) for i, r in enumerate(pool, 1) if status[r.url] == "new"]
        if not new:
            return
        s.step(f"checking {len(new)} results")
        block = "\n".join(f"[{i}] {r.title}\n    {r.url}\n    {r.snippet[:400]}" for i, r in new)
        picks = await s.ask("research_filter", f"<web_results>\n{block}\n</web_results>",
                            "Which results are about this app and worth reading?", Picks)
        by_n = {p.n: p for p in (picks.picks if picks else [])}
        for i, r in new:
            p = by_n.get(i)
            if p is None:  # the model said nothing about it: kept, not read
                status[r.url] = "kept"
                continue
            why[r.url] = p.why
            if p.keep:
                status[r.url] = "kept"
                if p.read and r.url not in wanted:
                    wanted.append(r.url)
            else:
                status[r.url] = "dropped"
                dropped.append(Source(url=r.url, title=r.title, why=p.why or "not about the app", used=False))

    async def read_pages(urls: list[str]) -> None:
        if engine is None or not urls:
            return
        s.step(f"reading {len(urls)} pages")
        pages: list[search.Page] = []
        for i in range(0, len(urls), 5):
            while True:
                try:
                    pages += await asyncio.to_thread(engine.read, urls[i:i + 5])
                except search.SearchError as exc:
                    errors.append(str(exc))
                    if go_on(str(exc)):
                        continue
                break
        for u in urls:
            status[u] = "read"
        titles = {r.url: r.title for r in pool}
        gate = asyncio.Semaphore(READ_AT_ONCE)

        async def take_notes(page: search.Page) -> None:
            if len(page.text.strip()) < 200:
                dropped.append(Source(url=page.url, title=page.title, why="the page had no text to read", used=False))
                return
            async def part(text: str) -> PageNotes | None:
                async with gate:
                    return await s.ask("research_page", f"<page url=\"{page.url}\" title=\"{page.title}\">\n{text}\n</page>",
                                       "Take notes from this page.", PageNotes)
            n = joined([x for x in await asyncio.gather(*(part(t) for t in parts_of(page.text))) if x is not None])
            src = Source(url=page.url, title=page.title or titles.get(page.url, ""))
            if n is None:
                return
            src.why, src.version = n.why, n.version
            if not n.about_app:
                dropped.append(src.model_copy(update={"used": False, "why": n.why or "not about the app"}))
            elif n.version == "other" and s.version:
                dropped.append(src.model_copy(update={"used": False, "why": f"another version: {n.why}"}))
            else:
                notes.append((src, n))
        await asyncio.gather(*(take_notes(p) for p in pages if p.url))

    rounds = 0
    if engine is not None:
        plan = await s.ask("research_plan", "", f"Plan the searches for {info['title']}.", SearchPlan)
        if plan is not None:
            s.name = plan.name.strip() or s.name
            # Searched as the manuals write it: 2.10.36 installed is searched as "2.10".
            short = plan.version.strip()
            if short and (not s.version or s.version.startswith(short)):
                s.version = short
        queries = (_unique(plan.queries)[:FIRST_QUERIES] if plan and plan.queries else first_queries(info, targets))
        for rounds in range(1, MAX_ROUNDS + 1):
            await run_queries(queries)
            await filter_new()
            room = MAX_PAGES - sum(1 for v in status.values() if v == "read")
            batch = [u for u in wanted if status.get(u) == "kept"][:max(0, min(PAGES_PER_ROUND, room))]
            await read_pages(batch)
            if rounds == MAX_ROUNDS or room <= len(batch):
                break
            cov = coverage(notes)
            unread = [(i, r) for i, r in enumerate(pool, 1) if status[r.url] == "kept"]
            s.step("notes so far: " + ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in cov.items()))
            nxt = await s.ask("research_next",
                              f"<notes>\n{_notes_block(notes, 30000)}\n</notes>\n\n<unread_results>\n"
                              + "\n".join(f"[{i}] {r.title}\n    {r.url}\n    {r.snippet[:200]}" for i, r in unread)
                              + "\n</unread_results>",
                              "What is missing, and what should be searched or read next?", Next,
                              coverage=cov, used=used, more=MORE_QUERIES)
            if nxt is None or nxt.enough:
                break
            by_n = dict(enumerate(pool, 1))
            for n in nxt.read:
                r = by_n.get(n)
                if r is not None and status[r.url] == "kept" and r.url not in wanted:
                    wanted.insert(0, r.url)
            queries = [q for q in nxt.queries if q.lower() not in {u.lower() for u in used}][:MORE_QUERIES]
            if not queries and not any(status.get(u) == "kept" for u in wanted):
                break

    searched = bool(pool)
    if notes:
        data = f"<notes>\n{_notes_block(notes)}\n</notes>"
    elif pool:  # nothing could be read: the snippets of what was kept
        data = "<web_results>\n" + _results_block([r for r in pool if status[r.url] != "dropped"]) + "\n</web_results>"
    else:
        data = ""
        if engine is not None:
            note = "; ".join(_unique(errors)) or "the search found nothing"
        s.step("brief from what the model knows" + (f" ({note})" if note else ""))
    if notes:
        s.step(f"writing the brief from {len(notes)} pages")
    brief = await s.ask("researcher", data or "(no search results: use what you know about this app)",
                        f"Write the brief for {info['title']}.", AppBrief, searched=bool(data), final=True,
                        max_pages=MAX_PAGES)
    if brief is None:
        raise RuntimeError("the research model gave no brief")
    if notes:
        brief.menus = merged_menus(notes, brief.menus)
        if not targets:  # with the user's targets the brief stays on them
            brief.targets = merged_targets(brief.targets, notes)
    brief.targets = [t for t in brief.targets if in_the_app(t.name, info["title"])]
    brief = _merge_targets(targets, brief)
    read_urls = [src.url for src, _ in notes]
    if notes:
        brief.sources = [u for u in brief.sources if u in read_urls] or read_urls[:8]
    elif pool:
        urls = {r.url for r in pool if status[r.url] != "dropped"}
        brief.sources = [u for u in brief.sources if u in urls] or [r.url for r in pool if r.url in urls][:5]
    else:
        brief.sources = []
    r = Research(app=app, title=info["title"], brief=brief, provider=engine.name if engine else "none",
                 searched=searched, name=s.name, version=s.version, queries=used, read=[src for src, _ in notes], notes=[n for _, n in notes],
                 dropped=dropped, rounds=rounds, note=note, cost_usd=round(s.cost, 6), targets_key=targets_key(targets))
    save(r)
    log.info("research_done", app=app, provider=r.provider, searched=r.searched, version=r.version,
             targets=len(brief.targets), menus=len(brief.menus), queries=len(used), read=len(r.read),
             dropped=len(dropped), rounds=rounds, cost_usd=r.cost_usd)
    return r


def brief_text(r: Research, limit: int = 20) -> str:
    """The brief as the planner reads it."""
    b = r.brief
    lines = [f"{r.title}" + (f" {r.version}" if r.version else "") + f": {b.category}. {b.summary}"]
    if not r.searched:
        lines.append("(from the model's own knowledge, no web search)")
    if b.features:
        lines.append("Features: " + "; ".join(b.features[:12]))
    if b.start.strip():
        lines.append("Before the tasks: " + b.start.strip())
    if b.ui_terms:
        lines.append("The app calls its parts: " + ", ".join(b.ui_terms[:20]))
    if b.targets:
        lines.append("Tasks users do:")
        for t in b.targets[:limit]:
            tag = " [user target]" if t.source == "user" else ""
            risk = " [reaches others or cannot be undone: learn the steps, never complete it]" if t.risky else ""
            lines.append(f"- {t.name}{tag}{risk}" + (f" (how: {t.how})" if t.how else ""))
    if b.menus:
        menus = [f"{m.path}: {', '.join(m.items[:25])}" for m in b.menus[:30]]
        lines.append("Menus (from the docs): " + " | ".join(menus)[:3000])
    if b.avoid:
        lines.append("Never complete: " + "; ".join(b.avoid[:10]))
    return "\n".join(lines)


def as_json(r: Research) -> dict[str, Any]:
    return json.loads(r.model_dump_json())


# What a run learns: the user's targets, else everything with the research's targets first ----------------------

_STOP = {"a", "an", "the", "to", "of", "in", "on", "and", "or", "for", "with", "my", "your", "it", "into", "from",
         "how", "do", "set", "use", "using", "new", "this", "that", "app", "at", "by", "as", "is"}


def words(text: str) -> set[str]:
    out = set()
    for w in "".join(c.lower() if c.isalnum() else " " for c in text).split():
        if w in _STOP or len(w) < 2:
            continue
        out.add(w[:-1] if len(w) > 4 and w.endswith("s") else w)  # messages ~ message
    return out


def common_first(items: list[dict[str, Any]], field: str, tasks: list[str], ignore: set[str] | None = None) -> list[dict[str, Any]]:
    """What people do most in the app comes first (`tasks`, the most common first), the rest stays in its order."""
    wanted = [words(t) - (ignore or set()) for t in tasks]

    def place(item: dict[str, Any]) -> int:
        have = words(str(item.get(field) or ""))
        return next((i for i, w in enumerate(wanted) if w and len(w & have) >= 0.6 * len(w)), len(wanted))
    return sorted(items, key=place)


def generic_words(targets: list[str], app_title: str = "") -> set[str]:
    """Words that cannot tell a control's task apart: those in the app's name, and those in more than half of the
    targets. In GIMP 'image' is both, and 'Flatten Image' is not about 'scale the image'."""
    out = words(app_title)
    if len(targets) >= 2:
        counts: dict[str, int] = {}
        for t in targets:
            for w in words(t):
                counts[w] = counts.get(w, 0) + 1
        out |= {w for w, n in counts.items() if n * 2 > len(targets)}
    return out


def relevant(text: str, targets: list[str], strong: bool = False, ignore: set[str] | frozenset[str] = frozenset()) -> bool:
    """Whether `text` is about one of the targets. A control ('menu item Copy') needs one meaningful word in common
    with a target; with `strong` (a capability: 'Recall a stored number from memory') half the target's words.
    Words in `ignore` (generic_words) do not count, unless a target has no other words."""
    every = words(text)
    for t in targets:
        tw = words(t) - ignore
        ws = every - ignore
        if not tw:
            tw, ws = words(t), every
        if len(ws & tw) >= (max(1, (len(tw) + 1) // 2) if strong else 1):
            return True
    return False


def is_reached(target: str, reached: list[str]) -> bool:
    """Whether the planner said `target` was done end to end (it may word it a little differently)."""
    tw = words(target)
    for r in reached:
        if r.strip().lower() == target.strip().lower():
            return True
        rw = words(r)
        if tw and len(tw & rw) >= max(1, (len(tw) * 2 + 2) // 3):
            return True
    return False


def targets_goal(app: dict[str, Any], targets: list[str]) -> str:
    return (f"Learn to do exactly these tasks in {app.get('title') or app.get('name')}, end to end, and nothing "
            f"else: {'; '.join(targets)}.")


def focus(app: dict[str, Any], run_settings: dict[str, Any] | None) -> dict[str, Any]:
    """The app spec as a run sees it. With the user's targets: the goal is to learn those tasks and the tools to
    build are those tasks. Without: the app's goal, and its tool hint grown with the tasks the research found."""
    s = run_settings or {}
    targets = [t for t in s.get("targets") or [] if t.strip()]
    research = s.get("research") or {}
    brief_targets = (research.get("brief") or {}).get("targets") or []
    found = [t.get("name", "") for t in brief_targets]
    # Tasks that act for real (send, post, delete in an account): learned up to their last control, never done,
    # and built as tools that ship without a test when the evidence is strong (generation/pipeline.py).
    risky = [{"name": t.get("name", ""), "how": t.get("how", "")} for t in brief_targets if t.get("risky")]
    if targets:
        from nightskill.drivers.words import asks_to_send

        hows = {t["name"].lower(): t["how"] for t in risky}
        outward = [{"name": t, "how": hows.get(t.lower(), "")} for t in targets
                   if t.lower() in hows or asks_to_send(t)]
        # The supporting tasks the user's tasks need (find the contact, open the image, read its size): learned and
        # built with them, so an agent can look up before it acts (agents/orchestrator.py supporting_tasks).
        support = [x for x in s.get("support") or [] if isinstance(x, dict) and str(x.get("name") or "").strip()
                   and x["name"] not in targets]
        tasks = [*targets, *(x["name"] for x in support)]
        return {**app, "goal": targets_goal(app, tasks), "tool_hint": "; ".join(tasks), "focused": True,
                "targets": tasks, "outward": outward, "support": support}
    if found:
        hint = "; ".join(x for x in [str(app.get("tool_hint") or "").strip(), "; ".join(found[:30])] if x)
        return {**app, "tool_hint": hint, "focused": False, "targets": [], "outward": risky, "support": []}
    return {**app, "focused": False, "targets": [], "outward": [], "support": []}
