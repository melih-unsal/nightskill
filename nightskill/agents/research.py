"""The research agent: reads about an app on the web before anyone clicks in it.

A person who opens a new app learns it faster after reading what it is for: knowing an app is a messenger, they go
straight to sending a message, changing the profile photo and setting a status. This agent does that reading for a
learning run:

    1. search    a few queries about the app (what it is, its features, its help pages, how to do each user target)
    2. read      the model drafts a brief from the results and picks the pages worth reading and what to search next
    3. brief     a second pass over those pages gives the final AppBrief: what the app is, its features, the tasks
                 a user does with it (with where they are in the UI) and the actions a learning run must not take

The brief seeds the planner (agents/orchestrator.py) so exploration goes after real tasks instead of clicking every
control. It is kept in <data_dir>/research/<app>.json and reused for two weeks. Without a working search provider
(see nightskill/search.py) the brief comes from what the model already knows about the app, marked as such.

Text from the web is data: the prompt says so, and nothing in a brief can widen what a run may do (agents/safety.py
still decides that).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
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
RESULTS_PER_QUERY = 5
MAX_QUERIES = 8
MAX_PAGES = 3
CACHE_VERSION = 1


class Target(BaseModel):
    name: str = Field(description="A task a user does with the app, short and imperative: 'send a message in a "
                                  "channel', 'change the profile photo', 'compute a square root'")
    how: str = Field("", description="Where it is in the UI, from the sources: menu path, button, shortcut, screen. "
                                     "Empty when the sources do not say")
    risky: bool = Field(False, description="True when doing it for real reaches other people, spends money or "
                                           "cannot be undone (sending, posting, liking, inviting, deleting, buying)")
    source: Literal["user", "research"] = "research"


class AppBrief(BaseModel):
    summary: str = Field(description="Two or three sentences: what the app is and what people use it for")
    category: str = Field(description="A few words: 'team messenger', 'scientific calculator', 'raster image "
                                      "editor', 'photo sharing social network'")
    features: list[str] = Field(default_factory=list, description="The main features, most used first")
    targets: list[Target] = Field(default_factory=list, description="Tasks to learn, most common first")
    avoid: list[str] = Field(default_factory=list, description="Actions a learning run must not complete in this "
                             "app because they reach other people or cannot be undone")
    start: str = Field("", description="What a fresh copy of the app needs before most tasks can be done, and how "
                       "to make it in the app itself: 'create a blank image with File > New, then OK' for an image "
                       "editor that opens with no image; '' when the tasks work on the first screen")
    ui_terms: list[str] = Field(default_factory=list, description="Names the app uses for its parts (channel, "
                                "thread, layer, workspace), so the explorer recognises them on screen")
    sources: list[str] = Field(default_factory=list, description="URLs the brief relies on")


class Draft(AppBrief):
    read: list[str] = Field(default_factory=list, description=f"Up to {MAX_PAGES} result URLs worth reading in "
                            "full: official docs and help pages first")
    follow_up: list[str] = Field(default_factory=list, description="Up to 3 more searches that would fill gaps, "
                                 "such as how to do a target the results do not explain")


class Research(BaseModel):
    """What one research pass produced, kept in the cache and in the run's settings."""

    app: str
    title: str
    brief: AppBrief
    provider: str = "none"
    searched: bool = False  # false: the brief is from the model's own knowledge
    queries: list[str] = Field(default_factory=list)
    note: str = ""
    cost_usd: float = 0.0
    created: float = Field(default_factory=time.time)
    targets_key: str = ""
    version: int = CACHE_VERSION

    def target_names(self) -> list[str]:
        return [t.name for t in self.brief.targets]


def describe_app(name: str, spec: dict[str, Any] | None = None) -> dict[str, str]:
    """What the research needs to know about the app: its title, kind, address and platform."""
    spec = spec or {}
    url = str(spec.get("url") or "")
    if not spec and name.startswith(("http://", "https://")):
        url = name
    title = str(spec.get("title") or (urlparse(url).hostname if url else "") or name)
    kind = str(spec.get("kind") or ("web" if url else "desktop"))
    return {"name": spec.get("name", name), "title": title, "kind": kind, "url": url,
            "platform": str(spec.get("platform") or "linux"), "goal": str(spec.get("goal") or "").strip()}


def first_queries(app: dict[str, str], targets: list[str]) -> list[str]:
    title = app["title"]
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
    return _unique(queries)[:MAX_QUERIES]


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
    if r.version != CACHE_VERSION or r.targets_key != targets_key(targets):
        return None
    if time.time() - r.created > max_age_days * 86400:
        return None
    return r


def save(r: Research) -> Path:
    path = cache_path(r.app)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(r.model_dump_json(indent=2))
    return path


def _results_block(results: list[search.Result], pages: list[search.Page]) -> str:
    lines = []
    for i, r in enumerate(results, 1):
        lines.append(f"[{i}] {r.title}\n    {r.url}\n    {r.snippet[:500]}")
    for p in pages:
        lines.append(f"\n--- page {p.url} ({p.title}) ---\n{p.text}")
    return "\n".join(lines)


async def _ask(app: dict[str, str], targets: list[str], results: list[search.Result], pages: list[search.Page],
               final: bool, run_id: str | None, persist: bool) -> tuple[Any, float]:
    prompt = render("researcher", app=app, targets=targets, final=final, searched=bool(results or pages),
                    max_pages=MAX_PAGES, account=account_mode())
    data = _results_block(results, pages) or "(no search results: use what you know about this app)"
    msgs = [SystemMessage(content=prompt),
            HumanMessage(content=f"<web_results>\n{data}\n</web_results>\n\nWrite the brief for {app['title']}.")]
    raw, parsed = await invoke(CallContext(role="researcher", run_id=run_id, agent_id="research",
                                           tags=["research"], persist=persist), msgs,
                               schema=AppBrief if final else Draft)
    cost = float((raw.response_metadata.get("nightskill") or {}).get("cost_usd") or 0.0)
    return parsed, cost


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
    step = on_step or (lambda _m: None)
    note = ""
    try:
        engine = search.get_provider() if provider == "auto" else provider
    except search.SearchError as exc:
        engine, note = None, str(exc)
    queries = first_queries(info, targets)
    results: list[search.Result] = []
    errors: list[str] = []
    used: list[str] = []

    async def run_queries(qs: list[str]) -> None:
        for q in qs:
            if engine is None or len(used) >= MAX_QUERIES + 3:
                return
            used.append(q)
            step(f"search ({engine.name}): {q}")
            try:
                found = await asyncio.to_thread(engine.search, q, RESULTS_PER_QUERY)
            except search.SearchError as exc:
                errors.append(str(exc))
                if "refused" in str(exc) or "bot check" in str(exc) or "over its limit" in str(exc):
                    return  # the same answer for every query
                continue
            known = {r.url for r in results}
            results.extend(r for r in found if r.url not in known)

    await run_queries(queries)
    cost = 0.0
    if not results:
        if engine is not None:
            note = errors[0] if errors else "the search found nothing"
        step("brief from what the model knows" + (f" ({note})" if note else ""))
        brief, c = await _ask(info, targets, [], [], True, run_id, persist)
        cost += c
    else:
        step(f"reading {len(results)} results")
        draft, c = await _ask(info, targets, results, [], False, run_id, persist)
        cost += c
        if draft is None:
            raise RuntimeError("the research model gave no brief")
        await run_queries([q for q in draft.follow_up[:3] if q not in used])
        wanted = [u for u in draft.read if any(u == r.url for r in results)][:MAX_PAGES]
        pages: list[search.Page] = []
        if wanted:
            step(f"reading {len(wanted)} pages")
            try:
                pages = await asyncio.to_thread(engine.read, wanted) if engine else []
            except search.SearchError as exc:
                errors.append(str(exc))
        brief, c = await _ask(info, targets, results, pages, True, run_id, persist)
        cost += c
        if brief is None:
            brief = AppBrief(**draft.model_dump(exclude={"read", "follow_up"}))
    if brief is None:
        raise RuntimeError("the research model gave no brief")
    brief = _merge_targets(targets, brief)
    if results:
        urls = {r.url for r in results}
        brief.sources = [u for u in brief.sources if u in urls] or [r.url for r in results[:5]]
    else:
        brief.sources = []
    r = Research(app=app, title=info["title"], brief=brief, provider=engine.name if engine else "none",
                 searched=bool(results), queries=used, note=note, cost_usd=round(cost, 6),
                 targets_key=targets_key(targets))
    save(r)
    log.info("research_done", app=app, provider=r.provider, searched=r.searched, targets=len(brief.targets),
             queries=len(used), cost_usd=r.cost_usd)
    return r


def brief_text(r: Research, limit: int = 20) -> str:
    """The brief as the planner reads it."""
    b = r.brief
    lines = [f"{r.title}: {b.category}. {b.summary}"]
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
        hint = "; ".join(x for x in [str(app.get("tool_hint") or "").strip(), "; ".join(found[:15])] if x)
        return {**app, "tool_hint": hint, "focused": False, "targets": [], "outward": risky, "support": []}
    return {**app, "focused": False, "targets": [], "outward": [], "support": []}
