"""Pages: the app's manual, distilled from L2, one page per screen.

L2 is a pile of single notes. An app learned over several runs has hundreds: the same recipe in ten wordings, and
notes that were true of an older nightskill or an earlier try ("this button ignores clicks") next to the ones that
replaced them. An agent that loads the nearest ten gets whichever happen to be near. A page is what the notes of one
screen add up to: what the screen is for, how to do each task there, and what goes wrong.

* The topic of a note is where its evidence happened (its L3 lines' screen in the app graph), never a model's guess:
  `topic_of` names a screen, the same for a stored state and a live snapshot.
* `distill` is a dreaming job, like the consolidation before it: one cheap call per topic that has enough new notes,
  with the old page, the notes oldest first and what the app graph saw happen there. It also names the notes that newer
  evidence made wrong. Those become "superseded" and nothing loads them again.
* Agents get the index (one line per page) and the page of the screen they are on in their L1, and open any other
  page with `memory_open`. Codegen reads the pages before single notes.

Pages are stored in `memory_pages` and mirrored under `<data>/memory/pages/<app>/`, with an index.md.
"""

from __future__ import annotations

import asyncio
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from nightskill.config import get_settings
from nightskill.db.engine import get_engine
from nightskill.db.tables import (
    app_edges,
    app_states,
    memory_l0,
    memory_l2,
    memory_l2_sources,
    memory_l3,
    memory_pages,
    runs,
    skills,
)
from nightskill.events import emit
from nightskill.log import get_logger
from nightskill.memory import l2
from nightskill.models.llm import CallContext, invoke
from nightskill.prompts import render

log = get_logger(__name__)

MIN_NEW = 4  # new notes about a screen before its page is written again while a run explores
MIN_FIRST = 2  # one note about a screen needs no page: it is loaded as it is
BATCH_NOTES = 60  # notes per call; a topic with more is distilled in several, each starting from the last one's page
PARALLEL = 4
RELATED = 12  # newer procedures of other screens shown next to a topic's notes, that may prove one wrong
CONTROLS_SHOWN = 45
EFFECTS_SHOWN = 40


# Topics ------------------------------------------------------------------------------------------------------------

_FILE = r"[^()\[\]/\\]*\.[A-Za-z0-9]{1,5}"
_FILE_SUFFIX = re.compile(rf"\s*[(\[](?:[^()\[\]]*[/\\])?{_FILE}\s*\*?[)\]]\s*$")
_SPACES = re.compile(r"\s+")
_DIGITS = re.compile(r"\d+")
_SELECTED_TAB = re.compile(r"^(?:[ev]\d+ )?(?:page tab|tab item|tab) (['\"])(.+?)\1 .*\[[^\]]*\bselected\b")


def stable_title(title: str) -> str:
    """A window's title without what changes in it: the modified mark, the open file's name.
    '*Budget (budget.ods)' is 'Budget', 'notes.txt - Mousepad' is 'Mousepad'."""
    t = (title or "").strip().strip("*").strip()
    for sep in (" - ", " \u2013 ", " \u2014 "):
        if sep in t:
            t = t.rsplit(sep, 1)[-1]
            break
    t = _FILE_SUFFIX.sub("", t)
    return _SPACES.sub(" ", t).strip()


def topic_of(window: str, windows: Iterable[str] | None = None, elements: Iterable[str] = (), route: str = "") -> tuple[str, str]:
    """(key, title) of the screen a note is about. A web page is its route. A window alone on the screen that has page
    tabs is one topic per tab; with a second window open the tabs of the one behind it are listed too, so the active
    window alone is the topic. `windows` as the state's structure keeps them, None when that is not known."""
    if route:
        title = f"page {route}"
        return title.lower()[:160], title[:120]
    title = stable_title(window) or NO_TITLE
    shown = {w for w in (windows or []) if w.strip()}
    if windows is not None and len(shown) <= 1:
        for line in elements:
            m = _SELECTED_TAB.match(line)
            if m:
                title = f"{title}: {_SPACES.sub(' ', m.group(2)).strip()} tab"
                break
    return _DIGITS.sub("#", title).lower()[:160], title[:120]


_MENU = re.compile(r"^(?:[ev]\d+ )?menu ['\"]")
_SEPARATED = re.compile(r" [-\u2013\u2014] ")
NO_TITLE = "window without a title"


def one_main_window(states: list[dict[str, Any]], known: Iterable[str] = ()) -> dict[str, str]:
    """{window title: the title used for it}, for an app whose main window is named after the open document alone
    ('Rocket' for a new one, 'My plan' for another): one window, whatever is open in it. Such a title is one seen on a
    window that was alone on the screen and has a menu bar. A name with the app in it ('x - Editor') needs no such
    help. The title in use is one of `known` (titles of pages written before), else the most visited."""
    seen: Counter[str] = Counter()
    for s in states:
        shown = {w for w in (s.get("structure") or {}).get("windows") or [] if w.strip()}
        if len(shown) == 1 and not _SEPARATED.search(s["window"] or "") and not (s.get("structure") or {}).get("route") \
                and sum(bool(_MENU.match(e)) for e in s["elements"] or []) >= 2:
            seen[stable_title(s["window"]) or NO_TITLE] += s["visits"] or 1
    if len(seen) < 2:
        return {}
    written = [t for t in known if t in seen]
    use = max(written or seen, key=lambda t: seen[t])
    return {t: use for t in seen}


def topic_of_state(state: dict[str, Any]) -> tuple[str, str]:
    struct = state.get("structure") or {}
    return topic_of(state.get("window") or "", struct.get("windows"), state.get("elements") or [], struct.get("route") or "")


def topic_of_snapshot(snap: Any) -> tuple[str, str]:
    from nightskill.drivers.statehash import structure

    struct = structure(snap)
    return topic_of(snap.window_title, struct["windows"], (e.short() for e in snap.actionable()), struct.get("route", ""))


# Distilling --------------------------------------------------------------------------------------------------------


class HowTo(BaseModel):
    task: str = Field(description="what it does, as a user would ask for it, under 10 words")
    steps: list[str] = Field(description="the steps in order, each with the control's role and exact name")
    sources: list[int] = Field(description="ids of the notes that support it")


class Pitfall(BaseModel):
    text: str = Field(description="what goes wrong and what to do instead, under 25 words")
    sources: list[int] = Field(default_factory=list)


class Obsolete(BaseModel):
    id: int = Field(description="the note that is wrong or out of date")
    by: int = Field(description="id of the newer note that shows it, or 0 when the observed effects show it")


class Page(BaseModel):
    summary: str = Field(description="one line for the index: what can be done here, under 15 words")
    purpose: str = Field(description="what this screen is for and what it holds, under 50 words")
    howtos: list[HowTo] = Field(default_factory=list)
    pitfalls: list[Pitfall] = Field(default_factory=list)
    obsolete: list[Obsolete] = Field(default_factory=list)


def _cite(ids: Iterable[int]) -> str:
    return f" ({', '.join(f'L2#{i}' for i in ids)})" if ids else ""


def render_body(page: Page) -> str:
    lines = [page.purpose.strip()]
    if page.howtos:
        lines += ["", "How to:"]
        for h in page.howtos:
            steps = " ".join(f"{n}. {s.strip().rstrip('.')}." for n, s in enumerate(h.steps, 1) if s.strip())
            lines.append(f"- {h.task.strip().rstrip('.:')}: {steps}{_cite(h.sources)}")
    if page.pitfalls:
        lines += ["", "Watch out:"]
        lines += [f"- {p.text.strip()}{_cite(p.sources)}" for p in page.pitfalls]
    return "\n".join(lines)


async def _topics(app: str, written: Iterable[str] = ()) -> tuple[dict[str, dict[str, Any]], dict[int, str], dict[int, int], list[dict[str, Any]]]:
    """(topics by key, topic of each active note, age of its evidence, the notes). A note belongs to the screen most of
    its log lines come from, the latest one when two are equal."""
    async with get_engine().connect() as conn:
        states = [dict(r._mapping) for r in await conn.execute(select(app_states).where(app_states.c.app == app))]
        notes = [dict(r._mapping) for r in await conn.execute(
            select(memory_l2).where(and_(memory_l2.c.app == app, memory_l2.c.status == "active")).order_by(memory_l2.c.id))]
        places = (await conn.execute(
            select(memory_l2_sources.c.l2_id, memory_l2_sources.c.l3_id, memory_l3.c.state_hash)
            .join(memory_l3, memory_l3.c.id == memory_l2_sources.c.l3_id)
            .join(memory_l2, memory_l2.c.id == memory_l2_sources.c.l2_id)
            .where(and_(memory_l2.c.app == app, memory_l2.c.status == "active", memory_l3.c.state_hash.is_not(None))))).all()
        age = await l2.evidence_age(conn, [n["id"] for n in notes])
    topics: dict[str, dict[str, Any]] = {}
    by_hash: dict[str, str] = {}
    main = one_main_window(states, [t.split(": ")[0] for t in written])
    for s in states:
        key, title = own_key, _ = topic_of_state(s)
        window = stable_title(s["window"] or "") or NO_TITLE
        if (use := main.get(window, window)) != window:
            title = use + title[len(window):]
            key = _DIGITS.sub("#", title).lower()[:160]
        t = topics.setdefault(key, {"title": title, "states": [], "visits": 0, "aliases": set()})
        t["aliases"].add(own_key)
        t["states"].append(s)
        t["visits"] += s["visits"] or 0
        by_hash[s["hash"]] = key
    votes: dict[int, Counter[str]] = defaultdict(Counter)
    latest: dict[int, dict[str, int]] = defaultdict(dict)
    for p in places:
        key = by_hash.get(p.state_hash)
        if key is None:
            continue
        votes[p.l2_id][key] += 1
        latest[p.l2_id][key] = max(latest[p.l2_id].get(key, 0), p.l3_id)
    where = {i: max(c, key=lambda k: (c[k], latest[i][k])) for i, c in votes.items()}
    return topics, where, age, notes


def _bare(line: str) -> str:
    """A control as a state lists it, without its id, value and momentary states."""
    line = re.sub(r"^[ev]\d+ ", "", line)
    return re.split(r" value=| \[(?:checked|selected|focused|expanded|insensitive|editable)", line)[0]


def _controls(topic: dict[str, Any], behind: set[str]) -> list[str]:
    seen: Counter[str] = Counter()
    for s in topic["states"]:
        seen.update({_bare(e) for e in s["elements"] or [] if "'" in e or '"' in e})
    own = [c for c, _ in seen.most_common() if c not in behind]
    return own[:CONTROLS_SHOWN]


async def _effects(app: str, topic: dict[str, Any], order: dict[str, int]) -> tuple[list[str], int]:
    """What actions on this screen were seen to do, the newest runs last, and how new the newest one is (its run's
    place in `order`). An action seen to do nothing is no effect: another try may have worked."""
    async with get_engine().connect() as conn:
        rows = (await conn.execute(
            select(app_edges.c.description, app_edges.c.last_run, app_edges.c.id)
            .where(and_(app_edges.c.app == app, app_edges.c.from_hash.in_([s["hash"] for s in topic["states"]]),
                        app_edges.c.dangerous.is_(False))))).all()
    worked = [r for r in rows if " -> " in r.description and "no visible change" not in r.description
              and "NOT AS EXPECTED" not in r.description]
    worked.sort(key=lambda r: (order.get(r.last_run or "", -1), r.id))
    lines = list(dict.fromkeys(r.description[:170] for r in worked))[-EFFECTS_SHOWN:]
    return lines, max((order.get(r.last_run or "", -1) for r in worked), default=-1)


def _line(n: dict[str, Any]) -> str:
    return f"[{n['id']}] {n['kind']}, conf {n['confidence']:.2f}, seen {n['support']}x: {n['title']}: {n['text']}"


def _related(notes: list[dict[str, Any]], mine: set[int], age: dict[int, int]) -> list[dict[str, Any]]:
    """Newer procedures of other screens close to this screen's notes: a recipe that starts here and ends in a dialog
    is filed under the dialog, and may be what proves a note of this screen wrong."""
    import numpy as np

    own = [n for n in notes if n["id"] in mine and n["embedding"] is not None]
    others = [n for n in notes if n["id"] not in mine and n["kind"] == "procedure" and n["embedding"] is not None]
    if not own or not others:
        return []
    oldest = min(age[n["id"]] for n in own)
    others = [n for n in others if age[n["id"]] > oldest]
    if not others:
        return []
    near = (np.array([np.asarray(n["embedding"], dtype=float) for n in others])
            @ np.array([np.asarray(n["embedding"], dtype=float) for n in own]).T).max(axis=1)
    ranked = sorted(zip(near, others), key=lambda x: -x[0])[:RELATED]
    return sorted((n for _, n in ranked), key=lambda n: age[n["id"]])


def accept_obsolete(page: Page, own: dict[int, dict[str, Any]], given: set[int], age: dict[int, int],
                    order: dict[str, int], effects_run: int, proven: set[int]) -> list[int]:
    """The notes the page may take out of use: one of this screen's notes it was given, replaced by a given note whose
    evidence is newer, or by an effect seen in a run no older than the note's last. Never one a verified tool was
    built from, and never one the page itself cites."""
    cited = {i for part in (*page.howtos, *page.pitfalls) for i in part.sources}
    out = []
    for o in page.obsolete:
        note = own.get(o.id)
        if note is None or o.id in proven or o.id in cited or o.id == o.by:
            continue
        if o.by:
            ok = o.by in given and age.get(o.by, 0) > age.get(o.id, 0)
        else:
            last = max((order.get(r, -1) for r in note["runs"] or []), default=-1)
            ok = effects_run >= 0 and effects_run >= last
        if ok:
            out.append(o.id)
    return list(dict.fromkeys(out))  # each is replaced by a newer one, so two notes cannot retire each other


async def _distill_topic(app: str, key: str, topic: dict[str, Any], notes: list[dict[str, Any]], old: dict[str, Any] | None,
                         related: list[dict[str, Any]], age: dict[int, int], order: dict[str, int], behind: set[str],
                         proven: set[int], run_id: str | None) -> dict[str, int]:
    effects, effects_run = await _effects(app, topic, order)
    controls = _controls(topic, behind)
    active = {n["id"] for n in notes}
    seen = [i for i in (old or {}).get("seen") or [] if i in active]
    done = set(seen)
    fresh = [n for n in notes if n["id"] not in done]
    by_id = {n["id"]: n for n in notes}
    body = (old or {}).get("body") or ""
    sources = [i for i in (old or {}).get("sources") or [] if i in active]
    superseded = 0
    for start in range(0, len(fresh), BATCH_NOTES):
        batch = fresh[start:start + BATCH_NOTES]
        # The notes the old page stands on come along: they may be cited again, and new evidence may retire them.
        shown = sorted([*(by_id[i] for i in sources if i in by_id and by_id[i] not in batch), *batch],
                       key=lambda n: (age[n["id"]], n["id"]))
        own = {n["id"]: n for n in shown}
        given = set(own) | {n["id"] for n in related}
        prompt = render("pages", app=app, title=topic["title"], old=body, notes="\n".join(_line(n) for n in shown),
                        related="\n".join(_line(n) for n in related), controls="; ".join(controls), effects="\n".join(f"- {e}" for e in effects))
        _, page = await invoke(
            CallContext(role="page_writer", run_id=run_id, agent_id="dreamer", tags=["dreaming", "pages"]),
            [SystemMessage(content="You write the manual of an app for software agents, from evidence only."), HumanMessage(content=prompt)],
            schema=Page,
        )
        if page is None or not page.summary.strip():
            break
        for part in (*page.howtos, *page.pitfalls):
            part.sources = [i for i in dict.fromkeys(part.sources) if i in given]
        page.howtos = [h for h in page.howtos if h.steps and h.sources]  # a recipe no note supports is a guess
        gone = accept_obsolete(page, own, given, age, order, effects_run, proven)
        await l2.retire(gone, "superseded")
        superseded += len(gone)
        for i in gone:
            by_id.pop(i, None)
        body = render_body(page)
        sources = list(dict.fromkeys(i for part in (*page.howtos, *page.pitfalls) for i in part.sources))
        seen = [i for i in dict.fromkeys([*seen, *own]) if i in by_id]
        values = {"title": topic["title"], "summary": " ".join(page.summary.split())[:200], "body": body, "sources": sources,
                  "seen": seen, "aliases": sorted(topic["aliases"] - {key})[:20]}
        async with get_engine().begin() as conn:
            await conn.execute(pg_insert(memory_pages).values(app=app, topic=key, **values).on_conflict_do_update(
                index_elements=[memory_pages.c.app, memory_pages.c.topic],
                set_={**values, "version": memory_pages.c.version + 1, "updated_at": func.now()}))
    return {"superseded": superseded}


async def distill(app: str, run_id: str | None = None, min_new: int = MIN_NEW, wait: bool = False) -> dict[str, int]:
    """Writes the pages of the screens with at least `min_new` new notes. One job per app at a time: a second one
    leaves (the first one's next turn sees its notes), or waits with `wait=True` (before the tools are generated)."""
    totals = {"merged": 0, "pages": 0, "superseded": 0}
    lock = func.hashtext(f"nightskill-pages:{app}")
    async with get_engine().connect() as held:
        if wait:
            await held.execute(select(func.pg_advisory_lock(lock)))
        elif not (await held.execute(select(func.pg_try_advisory_lock(lock)))).scalar_one():
            return totals
        await held.commit()  # the lock is the session's, no transaction stays open while models are called
        try:
            return await _distill(app, run_id, min_new, totals)
        finally:
            await held.execute(select(func.pg_advisory_unlock(lock)))
            await held.commit()


async def _distill(app: str, run_id: str | None, min_new: int, totals: dict[str, int]) -> dict[str, int]:
    totals["merged"] = await l2.compact(app)
    async with get_engine().connect() as conn:
        old = {r.topic: dict(r._mapping) for r in await conn.execute(select(memory_pages).where(memory_pages.c.app == app))}
        order = {r.id: n for n, r in enumerate(await conn.execute(select(runs.c.id).where(runs.c.app == app)
                                                                  .order_by(runs.c.created_at)))}
        proven = {i for r in await conn.execute(select(skills.c.source_l2).where(
            and_(skills.c.app == app, skills.c.status == "verified"))) for i in r.source_l2 or []}
    topics, where, age, notes = await _topics(app, [p["title"] for p in old.values()])
    by_topic: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for n in notes:
        if n["id"] in where:
            by_topic[where[n["id"]]].append(n)
    todo = []
    for key, own in by_topic.items():
        seen = set((old.get(key) or {}).get("seen") or [])
        new = sum(n["id"] not in seen for n in own)
        if new >= (min_new if key in old else max(min_new, MIN_FIRST)):
            todo.append((new, key))
    if todo:
        main = max(topics, key=lambda k: topics[k]["visits"])
        # A dialog's state lists the window behind it too: what the busiest window shows is not the dialog's.
        behind = {_bare(e) for k, t in topics.items() if t["title"].split(": ")[0] == topics[main]["title"].split(": ")[0]
                  for s in t["states"] for e in s["elements"] or []}
        own_window = topics[main]["title"].split(": ")[0]
        sem = asyncio.Semaphore(PARALLEL)

        async def one(key: str) -> None:
            t, own = topics[key], by_topic[key]
            async with sem:
                try:
                    r = await _distill_topic(app, key, t, own, old.get(key), _related(notes, {n["id"] for n in own}, age), age, order,
                                             set() if t["title"].split(": ")[0] == own_window else behind, proven, run_id)
                except Exception as exc:  # noqa: BLE001 - one page less; its notes stay new and are tried again
                    log.warning("page_failed", app=app, topic=key, error=str(exc)[:300])
                    return
            totals["pages"] += 1
            totals["superseded"] += r["superseded"]

        await asyncio.gather(*(one(key) for _, key in sorted(todo, reverse=True)))
        if totals["superseded"]:
            await demote_orphans(app)
        await write_mirror(app)
    if any(totals.values()):
        log.info("pages_distilled", app=app, run_id=run_id, **totals)
        await emit(run_id, "pages", {**totals, "app": app}, agent_id="dreamer")
    return totals


async def demote_orphans(app: str) -> int:
    """L0 rules nightskill approved by itself whose every L2 source was superseded: they say what is no longer so."""
    async with get_engine().begin() as conn:
        rules = (await conn.execute(select(memory_l0.c.id, memory_l0.c.source_l2).where(
            and_(memory_l0.c.scope == app, memory_l0.c.status.in_(("approved", "candidate")),
                 func.coalesce(memory_l0.c.approved_by, "auto") == "auto")))).all()
        gone = {r.id for r in await conn.execute(select(memory_l2.c.id).where(
            and_(memory_l2.c.app == app, memory_l2.c.status == "superseded")))}
        out = [r.id for r in rules if r.source_l2 and set(r.source_l2) <= gone]
        if out:
            await conn.execute(update(memory_l0).where(memory_l0.c.id.in_(out)).values(status="demoted"))
    if out:
        from nightskill.memory.l0 import write_versioned_file

        await write_versioned_file()
    return len(out)


# Reading -----------------------------------------------------------------------------------------------------------


async def pages(app: str) -> list[dict[str, Any]]:
    """The app's pages, the ones that stand on most notes first."""
    async with get_engine().connect() as conn:
        rows = [dict(r._mapping) for r in await conn.execute(
            select(memory_pages).where(memory_pages.c.app == app).order_by(memory_pages.c.topic))]
    return sorted(rows, key=lambda p: -len(p["seen"] or []))


def left_out(found: list[dict[str, Any]]) -> set[int]:
    """The notes pages were written from and none cites: they say nothing more than the page, or something doubtful."""
    cited = {i for p in found for i in p["sources"] or []}
    return {i for p in found for i in p["seen"] or []} - cited


def index_line(p: dict[str, Any]) -> str:
    summary = p["summary"]
    if summary.lower().startswith(p["title"].lower() + ":"):
        summary = summary[len(p["title"]) + 1:].strip()
    return f"- {p['title']}: {summary[:110]}"


def by_query(found: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    """The pages that share words with a query first: an index is cut to its budget."""
    words = set(re.findall(r"\w{4,}", query.lower()))
    return sorted(found, key=lambda p: -len(words & set(re.findall(r"\w{4,}", f"{p['title']} {p['summary']}".lower()))))


def find(found: list[dict[str, Any]], topic: str) -> dict[str, Any] | None:
    """The page an agent asks for: its key or title, else the one whose title shares most words with the request."""
    want = _SPACES.sub(" ", (topic or "").strip().strip("'\"")).lower()
    if not want:
        return None
    for p in found:
        if want in (p["topic"], p["title"].lower()):
            return p
    words = set(re.findall(r"\w{3,}", want))

    def shared(p: dict[str, Any]) -> tuple[int, int]:
        return (len(words & set(re.findall(r"\w{3,}", p["title"].lower()))) * 2
                + len(words & set(re.findall(r"\w{3,}", p["summary"].lower()))), -len(p["title"]))

    best = max(found, key=shared, default=None)
    return best if best is not None and shared(best)[0] >= 2 else None


async def open_page(app: str, topic: str) -> str:
    """What `memory_open` answers: the page, or the index when no page is about that."""
    found = await pages(app)
    p = find(found, topic)
    if p is None:
        return "(no such page) Pages:\n" + ("\n".join(index_line(i) for i in found[:40]) or "(none yet)")
    return f"# {p['title']}\n{p['body']}"


async def for_codegen(app: str, query: str, max_tokens: int) -> tuple[str, set[int], set[int]]:
    """(the pages as text, ids they cite, ids they cover) for codegen, within a budget: the pages that share words with
    the wanted capabilities first, then the ones that stand on most notes."""
    found = await pages(app)
    words = set(re.findall(r"\w{4,}", query.lower()))
    found.sort(key=lambda p: -(len(words & set(re.findall(r"\w{4,}", p["body"].lower()))) + len(p["sources"] or [])))
    async with get_engine().connect() as conn:
        active = {r.id for r in await conn.execute(select(memory_l2.c.id).where(
            and_(memory_l2.c.app == app, memory_l2.c.status == "active")))}
    parts, cited, covered, used = [], set(), set(), 0
    for p in found:
        part = f"### {p['title']}\n{p['body']}"
        cost = len(part) // 4
        if used + cost > max_tokens:
            continue
        parts.append(part)
        used += cost
        cited |= set(p["sources"] or []) & active
        covered |= set(p["seen"] or []) & active
    return "\n\n".join(parts), cited, covered


# Mirror ------------------------------------------------------------------------------------------------------------


def mirror_root() -> Path:
    return get_settings().memory_dir / "pages"


async def write_mirror(app: str) -> None:
    folder = mirror_root() / app
    folder.mkdir(parents=True, exist_ok=True)
    found = await pages(app)
    names: dict[str, dict[str, Any]] = {}
    for p in found:
        slug = re.sub(r"[^a-z0-9]+", "-", p["topic"]).strip("-")[:60] or "page"
        name, n = f"{slug}.md", 2
        while name in names:
            name, n = f"{slug}-{n}.md", n + 1
        names[name] = p
    for old in folder.glob("*.md"):
        if old.name not in names and old.name != "index.md":
            old.unlink()
    for name, p in names.items():
        (folder / name).write_text(f"# {p['title']}\n\n> {p['summary']}\n\n{p['body']}\n")
    index = [f"# {app}: what nightskill knows, by screen", ""]
    index += [f"- [{p['title']}]({name}): {p['summary']}" for name, p in names.items()]
    (folder / "index.md").write_text("\n".join(index) + "\n")
