"""Orchestrator: a task list agent in the style of deep research (not a ReAct loop).

    research (web search + a look at the first screen) -> plan -> dispatch (parallel sub-agents) -> plan ...
         -> generate -> verify -> [repair: plan focused groups for failed tools -> dispatch -> generate] -> finalize

Research first: before anything is clicked, a research agent (agents/research.py) reads about the app on the web
and lists the tasks people do with it, and a vision model looks at the app's first screen with that list. The
planner starts from those tasks instead of clicking every control. With targets from the user (`learn -t TASK`)
the run learns only those tasks and ends when the planner reports them all reached.

Like open_deep_research's supervisor, `dispatch` runs one sub-agent graph per
ready task group with asyncio.gather, each on its own sandbox slot and with its
own checkpointed thread. Like deepagents, the plan is an explicit, visible task
list (stored in `task_groups`) and sub-agents only get a narrow context.

Exploring until done: the app's todo list (agents/todo.py) holds every menu, tab and button an
agent saw and nobody clicked. The run keeps planning task groups while that list has open items,
and gives each group a share of them, until the list is empty or the exploration budget is spent
(the budget minus a small reserve for generating the tools). Then, if items are still open, the
run pauses and asks: raise the budget and go on, or finish with what was learned.

Durability: every graph uses the Postgres checkpointer. After a crash or a
restart, `resume_run` invokes the graphs with `None` and they continue from the
last checkpoint; finished groups are read back from the database.
"""

from __future__ import annotations

import asyncio
import os
import time
import uuid
from pathlib import Path
from typing import Any, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field
from sqlalchemy import insert, select, update

from nightskill import control, samples
from nightskill.agents import catalog as capcat
from nightskill.agents import graph_store, todo, working_file
from nightskill.agents.access import ensure_run_access
from nightskill.agents.login import ensure_run_login
from nightskill.agents.subagent import Runtime, build_graph as build_explorer, initial_state
from nightskill.agents.tools import DEFAULT_TOOLS, catalog, validate
from nightskill.config import get_app, get_settings
from nightskill.db.engine import get_engine
from nightskill.db.tables import events, runs, task_groups
from nightskill.drivers.base import Action, Snapshot, account_mode
from nightskill.drivers.words import SEARCH_RX, asks_to_send
from nightskill.events import emit
from nightskill.generation.cleanup import put_back
from nightskill.generation.render import app_runtime_spec
from nightskill.log import get_logger, log_context
from nightskill.memory import l3
from nightskill.memory.l0 import render_l0
from nightskill.memory.l1 import MemoryManager
from nightskill.models.llm import BudgetExceeded, CallContext, invoke
from nightskill.prompts import render
from nightskill.sandbox.pool import app_platform, get_pool

log = get_logger(__name__)
RECURSION_LIMIT = 2000
MAX_ROUNDS = 30  # planning rounds per run, a guard against a todo list that never shrinks
STALL_ROUNDS = 2  # rounds in a row with no progress before exploring stops
TASKS_PER_GROUP = 4  # tasks of the research and the survey, done end to end, per group
TASK_GROUPS = 2      # such groups per planning round
CAPS_PER_GROUP = 5  # capabilities one task group does end to end


def reserve_usd(budget: float) -> float:
    """What exploring leaves for generating and testing the tools (and for the round that is running).
    Generating costs about $0.01 to $0.02 for a small desktop app and about $0.05 for a web app with many
    pages (consolidating the memory, codegen, a second look, fix rounds): a tenth of a $0.20 budget ran out
    in the middle of it."""
    return max(0.02, 0.25 * budget)


class GroupPlan(BaseModel):
    key: str = Field(description="short id: A, B, C ...")
    title: str
    objective: str
    tools: list[str]
    max_steps: int = 15
    depends_on: list[str] = Field(default_factory=list)


class Plan(BaseModel):
    rationale: str
    done: bool = False
    groups: list[GroupPlan] = Field(default_factory=list)
    reached: list[str] = Field(default_factory=list, description="Tasks from the task list that earlier groups did "
                               "end to end, with the controls they used written down")


class HomeLook(BaseModel):
    screen: str = Field(description="What the first screen shows, in two or three sentences")
    signed_in: bool | None = Field(None, description="For an app with accounts: whether someone is signed in; "
                                   "null when the app has no accounts")
    starts: list[str] = Field(default_factory=list, description="Tasks from the list whose first step is on this "
                              "screen, each as 'task: the control to start from'")
    order: list[str] = Field(default_factory=list, description="The tasks in the order worth exploring them")
    notes: str = Field("", description="Anything the planner must know: a dialog to close first, a login wall, "
                       "a tour, an empty state")
    first: str = Field("", description="What every group must do first on this screen before the tasks can be done, "
                       "in the app itself: 'close the Tip of the Day dialog', 'create a blank image with File > New, "
                       "then OK' when no document is open; '' when the tasks can start here")
    document: str = Field("", description="What people keep their work in here, as a file they save and open again, in one or two "
                          "words: 'notebook', 'password database', 'drawing'; '' for an app without such files (a calculator, "
                          "a game, a clock)")
    ending: str = Field("", description="With `document`: the ending of such a file, with its dot: '.kdbx', '.ods'")
    example: str = Field("", description="With `document`: what a small example of it holds, so that every menu has something to "
                         "work on, in one sentence: 'two notes, one below the other, each with a line of text'")


class SupportTask(BaseModel):
    name: str = Field(description="The supporting task in the person's words: 'find a contact by name'")
    serves: str = Field(description="The task from the list it serves, copied")
    why: str = Field("", description="Why the agent needs it for that task, in one sentence")


class Support(BaseModel):
    tasks: list[SupportTask] = Field(default_factory=list, description="Supporting tasks, the most needed first; "
                                     "empty when the tasks need nothing more")


class RunState(TypedDict, total=False):
    run_id: str
    app: str
    goal: str
    iteration: int
    repairs: int
    plan_done: bool
    history: list[dict[str, Any]]
    pending_groups: list[str]
    failed_tools: list[dict[str, Any]]
    repair_targets: list[str]
    repair_only: bool  # a repair run (`nightskill repair`): after the repair round, generate
    generation: dict[str, Any]
    status: str
    open_before: int  # progress (see _progress) when the last round was planned
    stalled: int  # rounds in a row that made no progress
    targets: list[str]  # the user's tasks (`learn -t`): learn only these, end when they are reached
    support: list[str]  # the tasks the user's tasks need first or after (find the contact, open the image): learned too
    reached: list[str]  # tasks the planner reported done end to end
    brief: str  # what research found about the app (empty: no research), for the planner
    home: str  # what the first screen shows and where the tasks start
    avoid: list[str]  # actions never to complete in this app, from the research
    start: str  # what every group does first on a fresh copy (create a blank image), from the first look or research
    no_research: bool  # `learn --no-research`


# Helpers ---------------------------------------------------------------------


async def _run_row(run_id: str) -> dict[str, Any]:
    async with get_engine().connect() as conn:
        r = (await conn.execute(select(runs).where(runs.c.id == run_id))).first()
    if r is None:
        raise KeyError(run_id)
    return dict(r._mapping)


async def set_run_status(run_id: str, status: str, **extra: Any) -> None:
    async with get_engine().begin() as conn:
        await conn.execute(update(runs).where(runs.c.id == run_id).values(status=status, **extra))
    await emit(run_id, "run_status", {"status": status, **{k: v for k, v in extra.items() if k != "summary"}})


async def groups_of(run_id: str) -> list[dict[str, Any]]:
    async with get_engine().connect() as conn:
        rows = await conn.execute(select(task_groups).where(task_groups.c.run_id == run_id).order_by(task_groups.c.created_at))
        return [dict(r._mapping) for r in rows]


async def _set_group(group_id: str, **values: Any) -> None:
    async with get_engine().begin() as conn:
        await conn.execute(update(task_groups).where(task_groups.c.id == group_id).values(**values))


async def _progress(app: str, done: int, open_items: list[dict[str, Any]]) -> int:
    """How much is known: items tried, items seen and not tried yet, and screens. It grows when a round
    clicks something new, and also when it only finds new menus and screens to try next."""
    return done + len(open_items) + len(await graph_store.all_states(app))


async def _graph_summary(app: str) -> str:
    states = await graph_store.all_states(app)
    edges = await graph_store.all_edges(app)
    if not states:
        return "(empty: the app was never explored)"
    lines = [f"{len(states)} screens, {len(edges)} actions known."]
    for s in states[:25]:
        n_out = sum(1 for e in edges if e["from_hash"] == s["hash"])
        lines.append(f"- {s['name'] or s['window']}: {n_out} actions tried" + (" (dead end)" if s["dead_end"] else ""))
    danger = [e["description"] for e in edges if e["dangerous"]][:8]
    if danger:
        lines.append("Dangerous: " + "; ".join(d[:80] for d in danger))
    return "\n".join(lines)


# Nodes ---------------------------------------------------------------------


def _norm(title: str) -> str:
    return " ".join(title.lower().replace("'", "").split())


# Words that say how, not what: "Verify README headings, read-only, signed out" is "README headings".
_FILLER = {"verify", "check", "confirm", "read", "only", "readonly", "signed", "out", "again", "explore", "learn",
           "test", "remaining", "unexplored", "open", "and", "the", "with", "from", "that", "this", "their", "its",
           "into", "for", "page", "screen", "without", "changing", "anything", "them", "list", "lists", "one", "each",
           "all", "view", "show", "shows", "item", "items"}


def _topic(text: str) -> set[str]:
    import re

    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 and w not in _FILLER}


def repeats_earlier(title: str, objective: str, earlier: list[dict[str, Any]], threshold: float = 0.6) -> bool:
    """A planned group whose topic is mostly one an earlier group already worked on (GitLab: 'Verify README
    headings ...' planned five times in different words)."""
    mine = _topic(f"{title} {objective}")
    if not mine:
        return False
    for g in earlier:
        theirs = _topic(f"{g['title']} {g.get('objective', '')}")
        if not theirs:
            continue
        common = len(mine & theirs)
        # alike as a whole, or the shorter one is (nearly) inside the other
        if common / len(mine | theirs) >= threshold or (min(len(mine), len(theirs)) >= 3 and common / min(len(mine), len(theirs)) >= 0.8):
            return True
    return False


async def ask_to_continue(run_id: str, open_items: list[dict[str, Any]]) -> bool:
    """The exploration budget is spent but parts of the app are still unexplored: pause and ask.

    The user raises the budget and resumes (True), or chooses to finish with what was learned
    (False, the run goes on to generate its tools). Stop ends the run as usual."""
    row = await _run_row(run_id)
    await set_run_status(run_id, "paused", pause_reason="budget")
    await control.set_mode(run_id, "paused", reason="budget")
    await emit(run_id, "budget_reached", {
        "cost_usd": row["cost_usd"], "budget_usd": row["budget_usd"], "reserve_usd": reserve_usd(row["budget_usd"]),
        "todo_left": len(open_items), "next": [i["describe"] for i in open_items[:8]],
    }, agent_id="orchestrator")
    log.info("explore_budget_reached", run_id=run_id, cost=row["cost_usd"], todo_left=len(open_items))
    await control.AgentGate(run_id, "orchestrator").checkpoint()
    if await control.wrapping_up(run_id):
        return False
    await set_run_status(run_id, "running", pause_reason=None)
    return True


def unique_key(wanted: str, taken: set[str]) -> str:
    """A short group key (at most 8 characters) not used yet in this run. The model often calls every new group
    "A" when it plans again: the next ones become A2, A3 and so on."""
    base = "".join(ch for ch in (wanted or "") if ch.isalnum())[:3] or "A"
    key, n = base, 1
    while key in taken:
        n += 1
        key = f"{base}{n}"[:8]
    return key

async def _merge_run_settings(run_id: str, **values: Any) -> None:
    row = await _run_row(run_id)
    merged = {**(row.get("settings") or {}), **values}
    async with get_engine().begin() as conn:
        await conn.execute(update(runs).where(runs.c.id == run_id).values(settings=merged))


def _controls_text(snap: Any, limit: int = 80) -> str:
    """The controls and texts of a snapshot, one per line, for a model that also sees the screenshot."""
    lines = []
    for e in (snap.actionable() if hasattr(snap, "actionable") else [])[:limit]:
        name = (e.name or "").strip()
        if name:
            lines.append(f"- {e.role} '{name[:80]}'")
    texts = [t.strip()[:120] for t in getattr(snap, "texts", []) or [] if t.strip()][:30]
    return "\n".join(lines + ([f"Text on screen: {' | '.join(texts)}"] if texts else [])) or "(no accessible controls)"


async def _settled(driver: Any, wait_s: float = 45.0, every_s: float = 1.5) -> Any:
    """The app's screen once it stops changing: a slow app shows a splash screen first (GIMP loads its plug-ins for
    half a minute), and the first look must see the window the explorers will use. Waits until two snapshots in a
    row list the same controls, at least one of them; gives up after `wait_s` with the last snapshot."""
    loop = asyncio.get_running_loop()
    end = loop.time() + wait_s
    before: tuple[tuple[str, str], ...] | None = None
    while True:
        snap = await driver.snapshot()
        seen = tuple(sorted((e.role, (e.name or "").strip()) for e in (snap.actionable() if hasattr(snap, "actionable")
                                                                        else [])))
        if seen and seen == before or loop.time() >= end:
            return snap
        before = seen
        await asyncio.sleep(every_s)


async def look_at_home(run_id: str, app_spec: dict[str, Any], brief: str, targets: list[str]) -> HomeLook | None:
    """Opens the app once, as the first group would, and lets a vision model read its first screen together with
    the research brief: where each task starts, what to do first (a dialog, a login wall). None when it fails."""
    from nightskill.drivers.vision import _image_message, prepare_image

    agent_id = "home"
    try:
        async with get_pool().acquire(run_id=run_id, agent_id=agent_id, platform=app_platform(app_spec)) as (slot, driver):
            await emit(run_id, "app_restart", {"slot": slot.name, "reason": "home", "detail": "first look"},
                       agent_id=agent_id)
            await _launch_with_retries(driver, app_spec, slot.name)
            if app_spec.get("kind") == "web":
                access = await ensure_run_access(driver, app_spec, run_id, agent_id)
                if access.get("kind") == "app_error" and not access.get("ok"):
                    raise AppShowsError(app_error_message(app_spec, str(access.get("note") or "")))
                if access.get("ok"):
                    await ensure_run_login(driver, app_spec, run_id, agent_id)
            snap = await _settled(driver)
            png = await driver.screenshot()
        b64, _, _, _ = prepare_image(png)
        text = render("home_reader", app=app_spec.get("title") or app_spec["name"], brief=brief or "(no research)",
                      targets=targets, controls=_controls_text(snap))
        _, parsed = await invoke(
            CallContext(role="home_reader", run_id=run_id, agent_id=agent_id, tags=["home"], vision=True),
            [SystemMessage(content="You look at an application's first screen before it is explored. Answer with "
                                   "the structured result only."), _image_message(b64, text)],
            schema=HomeLook,
        )
    except (control.StopRequested, BudgetExceeded, AppShowsError):
        raise
    except Exception as exc:  # noqa: BLE001 - the first look helps planning; the groups still open the app
        log.warning("home_look_failed", run_id=run_id, error=error_text(exc)[:300])
        return None
    if parsed is not None:
        await emit(run_id, "home", parsed.model_dump(), agent_id=agent_id)
    return parsed


async def make_working_file(run_id: str, app_spec: dict[str, Any], home: HomeLook, brief: Any = None) -> working_file.Working | None:
    """The example file the app opens with while it is learned (agents/working_file.py), for an app that keeps its work in
    files. An image editor has the sample picture, and an app started with a file has its content already."""
    from nightskill.agents import survey
    from nightskill.teach import Spent

    folder, name = os.environ.get("NIGHTSKILL_DESKTOP_HOME", ""), app_spec["name"]
    if not home.document.strip() or app_spec.get("kind") == "web" or not os.environ.get("NIGHTSKILL_WORKING_FILES") \
            or not Path(folder).is_dir() or not working_file.simple_launch(app_spec) \
            or survey.sample_for(app_spec, home.document).endswith(samples.PHOTO):
        return None
    if kept := samples.working_file(name):
        return working_file.Working(name=kept.name)

    class Ask(Spent):
        async def ask(self, role: str, system: str, content: Any, schema: Any) -> Any:
            if self.usd >= self.budget:
                raise BudgetExceeded(f"${self.budget:.2f} for the example file is spent")
            raw, parsed = await invoke(CallContext(role=role, run_id=run_id, agent_id="working", vision=not isinstance(content, str)),
                                       [SystemMessage(content=system), HumanMessage(content=content)], schema=schema)
            self.usd += float((raw.response_metadata.get("nightskill") or {}).get("cost_usd") or 0)
            return parsed

    loop = asyncio.get_running_loop()
    say = lambda m: asyncio.run_coroutine_threadsafe(  # noqa: E731
        emit(run_id, "survey", {"phase": "step", "message": f"example file: {m}"}, agent_id="working", persist=False), loop)
    try:
        async with get_pool().acquire(run_id=run_id, agent_id="working", platform=app_platform(app_spec)) as (slot, _):
            made = await working_file.make(app_spec, home.document.strip(), home.example.strip(), slot.api_url, Path(folder),
                                           Ask(working_file.MAX_USD), say=say,
                                           how=working_file.how_lines(brief.targets) if brief else "", ending=home.ending)
    except control.StopRequested:
        raise
    except Exception as exc:  # noqa: BLE001 - without it the app is learned as it opens
        log.warning("working_file_failed", run_id=run_id, error=error_text(exc)[:300])
        return None
    log.info("working_file", run_id=run_id, app=name, made=made.model_dump() if made else None)
    return made


async def survey_app(run_id: str, app_spec: dict[str, Any], research: Any = None) -> dict[str, Any] | None:
    """Opens every menu of the app once, then the dialog of every entry that opens one, and puts every entry, and
    every task of the research and the screen the menus do not cover, on the app's todo list, each once
    (agents/survey.py). The dialogs go into the app graph as an explorer would record them, so the catalog and
    codegen know their fields without a group opening each. None when it fails or the app has no menus."""
    from nightskill.agents import research as rs, survey

    if app_spec.get("kind") == "web":
        return await survey_web(run_id, app_spec)
    agent_id = "survey"
    app_name = app_spec["name"]

    async def step(message: str) -> None:
        await emit(run_id, "survey", {"phase": "step", "message": message}, agent_id=agent_id, persist=False)

    loop = asyncio.get_running_loop()
    on_step = lambda m: loop.create_task(step(m))  # noqa: E731
    brief = rs.brief_text(research) if research is not None else ""
    record = _survey_recorder(run_id, app_name)
    try:
        async with get_pool().acquire(run_id=run_id, agent_id=agent_id, platform=app_platform(app_spec)) as (slot, driver):
            await emit(run_id, "app_restart", {"slot": slot.name, "reason": "survey", "detail": "open every menu"},
                       agent_id=agent_id)
            await _launch_with_retries(driver, app_spec, slot.name)
            home = await survey.clear_start(driver, await _settled(driver))
            await record.screen(home)  # the app as it opens is where every route starts
            opened_with = app_spec

            async def relaunch() -> Snapshot:
                await driver.launch(opened_with)
                return await survey.clear_start(driver, await _settled(driver))

            found = (await survey.crawl(driver, on_step=on_step, relaunch=relaunch) if survey.top_menus(home)
                     else survey.Survey())
            png = await driver.screenshot()
            controls = _controls_text(home)
            greyed = survey.greyed_menus(found)
            sample = (survey.sample_for(app_spec, brief)
                      if any(not m.enabled for m in found.menus) and not samples.working_file(app_name) else "")
            opened_with = survey.with_file(app_spec, sample) if sample else app_spec
            if sample:  # GIMP greys out Filters with no image: open the sample picture for the rest
                on_step(f"opening {sample}: {sum(not m.enabled for m in found.menus)} entries are greyed out without it")
                await relaunch()
                if greyed:
                    again = await survey.crawl(driver, on_step=on_step, only=greyed, relaunch=relaunch)
                    found = survey.merge_surveys(found, again)
                found.with_file = sample
            entries = survey.dialog_entries(found)
            if entries:
                on_step(f"opening the {len(entries)} dialogs of the menus, one at a time, and closing them unchanged")
                started = time.monotonic()
                found.dialogs, found.dialog_failed = await survey.sweep(driver, entries, record=record,
                                                                        on_step=on_step, relaunch=relaunch)
                found.dialog_seconds = round(time.monotonic() - started, 1)
            known_forms = (await _learn_forms(run_id, driver, app_spec, record, on_step, found.menus, found.dialogs)
                           if get_settings().forms else [])
            await driver.launch(app_spec)  # the next group starts from the app as it opens
    except (control.StopRequested, BudgetExceeded, AppShowsError):
        raise
    except Exception as exc:  # noqa: BLE001 - the survey helps planning; exploring still finds the menus
        log.warning("survey_failed", run_id=run_id, error=error_text(exc)[:300])
        return None
    look = await survey.vision_survey(png, app_spec, controls, run_id)
    research_tasks = [t.model_dump() for t in research.brief.targets] if research is not None else []
    understood = await survey.understand(app_spec, found, look, research_tasks, run_id)
    tasks = (understood.tasks if understood is not None else
             [survey.SeenTask(name=t["name"], how=t.get("how", ""), risky=bool(t.get("risky"))) for t in research_tasks])
    from nightskill.agents import forms as fm

    left = [t for t in tasks if not fm.covers_task(known_forms, t.name)]
    by_form = len(tasks) - len(left)  # a proven form does them: no group explores what is known to work
    tasks = left
    items, extra = survey.todo_rows(found, tasks)
    await todo.remember(app_name, [*items, *extra], "survey", run_id)
    result = {"menus": len(found.menus), "opened": found.opened, "failed": found.failed[:20],
              "greyed": sum(1 for m in found.menus if not m.enabled), "with_file": found.with_file,
              "dialogs": len(found.dialogs), "dialog_failed": found.dialog_failed, "dialog_seconds": found.dialog_seconds,
              "tasks": len(tasks), "new_tasks": len(extra), "seconds": found.seconds,
              "forms": [f.model_dump() for f in known_forms], "tasks_by_forms": by_form,
              "screen": (look.model_dump() if look is not None else {}),
              "summary": understood.summary if understood is not None else ""}
    await emit(run_id, "survey", {"phase": "done", **{k: v for k, v in result.items() if k not in ("screen", "forms")},
                                  "forms": len(known_forms)},
               agent_id=agent_id)
    log.info("survey_done", run_id=run_id, menus=result["menus"], opened=found.opened, failed=len(found.failed),
             dialogs=len(found.dialogs), dialog_failed=found.dialog_failed, tasks=len(tasks), new_tasks=len(extra),
             seconds=found.seconds, dialog_seconds=found.dialog_seconds)
    return result


async def survey_web(run_id: str, app_spec: dict[str, Any]) -> dict[str, Any] | None:
    """A web app's lists of records and the forms behind them, found by its links and, on an app that runs on this
    computer or its private network, proven by changing a record and putting it back (agents/webforms.py). No model
    is called. On a public site, and in your own account, nothing is submitted. None when it fails or finds none."""
    from nightskill.agents import webforms as wf
    from nightskill.agents.safety import app_rules

    if not get_settings().forms:
        return None
    agent_id, loop = "survey", asyncio.get_running_loop()

    async def step(message: str) -> None:
        await emit(run_id, "survey", {"phase": "step", "message": message}, agent_id=agent_id, persist=False)
    on_step = lambda m: loop.create_task(step(m))  # noqa: E731
    found: list[Any] = []
    proven, started = 0, time.monotonic()
    try:
        async with get_pool().acquire(run_id=run_id, agent_id=agent_id, platform=app_platform(app_spec)) as (slot, driver):
            await emit(run_id, "app_restart", {"slot": slot.name, "reason": "survey", "detail": "open every list and form"},
                       agent_id=agent_id)
            await _launch_with_retries(driver, app_spec, slot.name)
            access = await ensure_run_access(driver, app_spec, run_id, agent_id)
            if access.get("kind") == "app_error" and not access.get("ok"):
                raise AppShowsError(app_error_message(app_spec, str(access.get("note") or "")))
            await ensure_run_login(driver, app_spec, run_id, agent_id)
            await _settled(driver)
            found = await wf.discover(driver, app_spec.get("url") or "", rules=app_rules(app_spec),
                                      on_step=on_step)
            if found and wf.private(app_spec.get("url") or "") and not account_mode():
                proven = await wf.prove(driver, found, on_step=on_step)
            await driver.launch(app_spec)  # the next group starts from the app as it opens
    except (control.StopRequested, BudgetExceeded, AppShowsError):
        raise
    except Exception as exc:  # noqa: BLE001 - exploring still finds the lists
        log.warning("web_survey_failed", run_id=run_id, error=error_text(exc)[:300])
    if not found:
        return None
    on_step(f"lists: {len(found)} with {proven} fields that keep a new value, {time.monotonic() - started:.0f} s in all, "
            "no model call")
    for x in found:  # for codegen and the memory: what the app's records are and how they are reached
        await l3.write(run_id=run_id, app=app_spec["name"], kind="observation", agent_id=agent_id, text=(
            f"The page {x.path} lists {x.subject} records with the columns {', '.join(x.columns)}; a record opens by the link "
            f"named by its {x.item_column} (link '{x.item}')." + (f" Its form has the fields "
                                                                  f"{', '.join(f.key for f in x.edit.fields)}." if x.edit else "")))
    return {"lists": [x.model_dump() for x in found], "seconds": round(time.monotonic() - started, 1)}


async def _learn_forms(run_id: str, driver: Any, app_spec: dict[str, Any], record: Any, on_step: Any,
                       menus: list[Any], dialogs: list[Any] | None = None) -> list[Any]:
    """The forms behind the rows and the menus of the app, found and proven without a model (agents/forms.py). A failure costs the
    forms not learned yet, never the survey."""
    from nightskill.agents import forms as fm, survey
    from nightskill.agents.safety import app_rules

    async def relaunch() -> Snapshot:
        await driver.launch(app_spec)
        return await survey.clear_start(driver, await _settled(driver))

    kept = fm.Progress(get_settings().runs_dir / run_id / "forms.json")
    found, all_found = kept.load()
    rules = app_rules(app_spec)
    started = time.monotonic()
    try:
        await relaunch()
        if not all_found:
            found = await fm.discover(driver, relaunch=relaunch, rules=rules, record=record, on_step=on_step)
            await relaunch()
            found += await fm.discover_menus(driver, menus, relaunch=relaunch, known=found, rules=rules, record=record,
                                             on_step=on_step, dialogs=dialogs)
            kept.save(found)
            on_step(f"forms: {len(found)} with {sum(len(f.fields) for f in found)} fields found in "
                    f"{time.monotonic() - started:.0f} s; trying each field")
            await relaunch()
        else:
            on_step(f"forms: going on after {sum(f.tried for f in found)} of {len(found)} forms tried before the run stopped")
        if found:
            n = await fm.prove(driver, found, relaunch=relaunch, on_step=on_step, save=kept.save)
            on_step(f"forms: {n} fields keep a new value, {time.monotonic() - started:.0f} s in all, no model call")
    except (control.StopRequested, BudgetExceeded):
        raise
    except Exception as exc:  # noqa: BLE001
        log.warning("forms_failed", app=app_spec.get("name"), error=error_text(exc)[:300])
    return found


class _survey_recorder:  # noqa: N801 - used as a function
    """Records the survey's clicks in the app graph the way an explorer does (agents/subagent.py observe): each
    screen as a state, each click as an edge with what it showed, each dialog as a note for codegen."""

    def __init__(self, run_id: str, app: str) -> None:
        self.run_id, self.app = run_id, app

    async def screen(self, snap: Snapshot, first: list[str] | None = None) -> str:
        from nightskill.drivers.statehash import hash_of, structure

        struct = structure(snap)
        h = hash_of(struct)
        els = snap.actionable()
        if first:  # a dialog's controls before the main window's, so they are kept
            els = [e for e in els if e.window in first] + [e for e in els if e.window not in first]
        await graph_store.upsert_state(self.app, h, window=snap.window_title, elements=graph_store.kept_controls(els),
                                       run_id=self.run_id, screenshot=None, structure=struct)
        return h

    async def __call__(self, before: Snapshot, action: Action, after: Snapshot) -> None:
        from nightskill.agents.subagent import _controls, _effect_line
        from nightskill.drivers.statehash import describe_effect, effect_text, volatile_view

        new = [w for w in after.windows if w not in before.windows]
        hb = await self.screen(before)
        ha = await self.screen(after, first=new)
        effect = describe_effect(volatile_view(before), volatile_view(after))
        line = (f"{action.describe()} -> "
                + _effect_line(after.window_title, ha != hb, effect_text(effect), _controls(before), _controls(after)))
        await graph_store.add_edge(self.app, hb, ha, action.model_dump(), action.key(), line, effect, self.run_id)
        if new:
            from nightskill.agents.survey import dialog_controls

            await l3.write(run_id=self.run_id, app=self.app, kind="observation", agent_id="survey", state_hash=ha,
                           text=f"New screen '{after.window_title}', opened by {action.describe()} on "
                                f"'{before.window_title}': " + "; ".join(dialog_controls(before, after)))


def forms_text(seen: dict[str, Any]) -> str:
    """The forms the survey proved, for the planner."""
    from nightskill.agents import forms as fm, webforms as wf

    known = "\n".join(t for t in (fm.text([fm.Form.model_validate(f) for f in seen.get("forms") or []]),
                                  wf.text([wf.WebList.model_validate(x) for x in seen.get("lists") or []])) if t)
    return known and ("Learned and tested already without you, each field with a new value that was kept. Tools for "
                      "listing, reading and changing them are built from that: plan no group that only does one of these:\n" + known)


def home_text(h: HomeLook | None) -> str:
    if h is None:
        return ""
    lines = [h.screen.strip()]
    if h.signed_in is not None:
        lines.append("Signed in." if h.signed_in else "Not signed in.")
    if h.starts:
        lines.append("Where tasks start on this screen: " + "; ".join(h.starts[:15]))
    if h.order:
        lines.append("Suggested order: " + "; ".join(h.order[:15]))
    if h.notes.strip():
        lines.append("Note: " + h.notes.strip())
    if h.first.strip():
        lines.append("First, in every group: " + h.first.strip())
    return "\n".join(lines)


SUPPORT_MAX = 4  # supporting tasks per run: each one is learned and built like a task of the user


async def supporting_tasks(run_id: str, app_name: str, app: dict[str, Any], targets: list[str],
                           brief: str = "") -> list[dict[str, str]]:
    """The tasks the user's tasks need first or after, so an agent can work in steps: "message my wife" needs the
    contact search that finds she is saved as "Canim Karicigim"; "rotate the photo in Downloads" needs opening an
    image from a path and reading its size. They are learned and built like the user's own tasks; none sends or
    changes anything in an account."""
    from nightskill.agents import research as rs

    if not targets:
        return []
    prompt = render("task_planner", app=app_name, title=app.get("title") or app_name, targets=targets, brief=brief,
                    account=account_mode(), limit=SUPPORT_MAX)
    try:
        _, parsed = await invoke(
            CallContext(role="task_planner", run_id=run_id, agent_id="orchestrator", tags=["support"]),
            [SystemMessage(content="You plan the steps an agent takes to do a person's tasks in an app. Answer with "
                                   "the supporting tasks only."), HumanMessage(content=prompt)],
            schema=Support,
        )
    except (control.StopRequested, BudgetExceeded):
        raise
    except Exception as exc:  # noqa: BLE001 - the user's tasks are learned without them
        log.warning("support_failed", run_id=run_id, error=error_text(exc)[:300])
        parsed = None
    out: list[dict[str, str]] = []
    for t in parsed.tasks if isinstance(parsed, Support) else []:
        name = " ".join(t.name.split())[:120]
        if not name or asks_to_send(name) or len(out) >= SUPPORT_MAX:
            continue  # one that sends would be a task of its own, and only the user asks for those
        if any(rs.is_reached(name, [x]) or rs.is_reached(x, [name]) for x in [*targets, *(o["name"] for o in out)]):
            continue  # already a task
        out.append({"name": name, "serves": " ".join(t.serves.split())[:200], "why": " ".join(t.why.split())[:300]})
    # A task that reaches a person always gets the search that finds them: the person says "my wife", the app has
    # her under the name she was saved with, and a send tool that is given the wrong name opens no chat.
    sends = [t for t in targets if asks_to_send(t)]
    if sends and not any(SEARCH_RX.search(o["name"]) or o["name"].lower().startswith("list") for o in out):
        out.insert(0, {"name": "find a contact or chat by part of its name and list the matches with their full names",
                       "serves": sends[0],
                       "why": "the person names someone in their own words; the app knows them by the name they "
                              "were saved with"})
        out = out[:SUPPORT_MAX]
    return out


async def research_node(state: RunState, config: RunnableConfig) -> dict[str, Any]:
    """Before anything is clicked: read about the app, look at its first screen, and with the user's tasks, list the
    supporting tasks they need (supporting_tasks)."""
    out = await _research(state)
    targets = list(state.get("targets") or [])
    if targets and "support" not in state and not state.get("repair_only"):
        run_id, app_name = state["run_id"], state["app"]
        support = await supporting_tasks(run_id, app_name, get_app(app_name), targets, out.get("brief") or "")
        await _merge_run_settings(run_id, support=support)
        await emit(run_id, "support", {"tasks": support}, agent_id="orchestrator")
        out = {**out, "support": [s["name"] for s in support]}
    return out


async def _research(state: RunState) -> dict[str, Any]:
    """Read about the app on the web, then look at its first screen."""
    from nightskill.agents import research as rs

    run_id, app_name = state["run_id"], state["app"]
    if state.get("repair_only") or "brief" in state:  # a repair run, or done before a restart
        return {}
    await check_reachable(run_id, get_app(app_name))
    if not get_settings().research or state.get("no_research"):  # NIGHTSKILL_RESEARCH=false, --no-research
        return {"brief": "", "home": "", "avoid": []}
    app = get_app(app_name)
    targets = list(state.get("targets") or [])
    await set_run_status(run_id, "researching")

    async def step(message: str) -> None:
        await emit(run_id, "research", {"phase": "step", "message": message}, agent_id="research", persist=False)

    loop = asyncio.get_running_loop()
    try:
        r = await rs.research_app(app_name, app, targets=targets, run_id=run_id,
                                  on_step=lambda m: loop.create_task(step(m)))
    except (control.StopRequested, BudgetExceeded):
        raise
    except Exception as exc:  # noqa: BLE001 - research helps; a run without it explores as before
        log.warning("research_failed", run_id=run_id, error=error_text(exc)[:300])
        await emit(run_id, "research", {"phase": "failed", "error": error_text(exc)[:300]}, agent_id="research")
        return {"brief": "", "home": "", "avoid": []}
    brief = rs.brief_text(r)
    await _merge_run_settings(run_id, research=rs.as_json(r))
    await emit(run_id, "research", {"phase": "done", "provider": r.provider, "searched": r.searched,
                                    "note": r.note, "cost_usd": r.cost_usd, "queries": r.queries,
                                    **r.brief.model_dump()}, agent_id="research")
    home = await look_at_home(run_id, app, brief, targets or r.target_names()[:20])
    if home is not None:
        await _merge_run_settings(run_id, home=home.model_dump())
    start = ((home.first if home is not None else "") or r.brief.start).strip()
    working = await make_working_file(run_id, app, home, r.brief) if home is not None else None
    if working is not None:  # nothing to create first any more
        start = ""
        await _merge_run_settings(run_id, home={**home.model_dump(), "first": ""}, working=working.model_dump(),
                                  research=rs.as_json(r.model_copy(update={"brief": r.brief.model_copy(update={"start": ""})})))
        brief = f"{brief}\n\n{working_file.note(working)}"
    if not targets and get_settings().survey:  # a focused run learns its tasks; a whole app gets surveyed first
        seen = await survey_app(run_id, app, r)
        if seen:
            await _merge_run_settings(run_id, survey=seen)
            if learned := forms_text(seen):
                brief = f"{brief}\n\n{learned}"
    await set_run_status(run_id, "running")
    return {"brief": brief, "home": home_text(home), "avoid": list(r.brief.avoid), "start": start[:300]}


def reached_by_groups(history: list[dict[str, Any]], wanted: list[str], reached: list[str]) -> list[str]:
    """`reached` plus the targets of groups planned for one target that reached their objective. A group for several
    targets ("Flip, rotate and scale the image") may claim all of them after doing one: each of those counts only
    when its command was run (_done_in_passing) or the planner reports it."""
    from nightskill.agents import research as rs

    out = list(reached)
    for h in history:
        if h.get("status") == "done" and str(h.get("finish_reason") or "").startswith("objective reached"):
            about = [t for t in wanted if rs.is_reached(t, [h.get("title", "")])]
            if len(about) == 1 and not rs.is_reached(about[0], out):
                out.append(about[0])
            # "Open the chat and find its message box" is the whole task of sending in the user's own account: the
            # title does not say so in the user's words, the screen it ended on does.
            sends = [t for t in wanted if asks_to_send(t) and not rs.is_reached(t, out)]
            if not about and h.get("at_message_box") and len(sends) == 1:
                out.append(sends[0])
    return out


COMMAND_ROLES = ("menu item", "push button", "button", "check menu item", "radio menu item", "tool bar item")


async def _done_in_passing(run_id: str, targets: list[str], ignore: set[str] | None = None) -> list[str]:
    """Targets a group did on the way: a successful click on a command that runs at once (a menu item or button
    whose name has no "...", which would only open a dialog) and names the target, such as 'Flip Horizontally' for
    'flip the image horizontally'. A group that did three targets and ran out of steps on the fourth did three."""
    from nightskill.agents import research as rs

    if not targets:
        return []
    async with get_engine().connect() as conn:
        rows = await conn.execute(select(events.c.payload).where(events.c.run_id == run_id,
                                                                 events.c.type == "action"))
        names = set()
        for (p,) in rows:
            t = (p or {}).get("target") or {}
            name = str(t.get("name") or "").strip()
            if p.get("ok") and t.get("role") in COMMAND_ROLES and name and not name.endswith(("...", "\u2026")):
                names.add(name)
    return [t for t in targets if any(rs.relevant(n, [t], strong=True, ignore=ignore or set()) for n in names)]


async def plan(state: RunState, config: RunnableConfig) -> dict[str, Any]:
    from nightskill.agents import research as rs

    run_id, app_name = state["run_id"], state["app"]
    settings = get_settings()
    app = get_app(app_name)
    goal = (state.get("goal") or app["goal"]).strip()  # `learn --goal` and the Runs page can override the app's goal
    # The user's tasks and the supporting tasks they need (find the contact first): learn only these.
    wanted = list(state.get("targets") or [])
    wanted += [s for s in state.get("support") or [] if wanted and s not in wanted]
    reached = list(state.get("reached") or [])
    reached = reached_by_groups(state.get("history", []), wanted, reached)
    generic = rs.generic_words(wanted, app.get("title") or app_name)  # 'image' in GIMP says nothing
    if wanted and state.get("history"):
        reached += [t for t in await _done_in_passing(run_id, [t for t in wanted if not rs.is_reached(t, reached)],
                                                      generic) if not rs.is_reached(t, reached)]
    unreached = [t for t in wanted if not rs.is_reached(t, reached)]
    iteration = state.get("iteration", 0) + 1
    repairing = bool(state.get("failed_tools")) and state.get("repairs", 0) > 0
    stop = {"plan_done": True, "iteration": iteration, "pending_groups": []}

    if not repairing and state.get("repair_only"):  # a repair run after its repair round: nothing else to explore
        return stop
    # The user's targets are the tools to build; otherwise the research's tasks join the app's tool hint.
    run_settings = (await _run_row(run_id)).get("settings") or {}
    app = rs.focus(app, {"targets": state.get("targets") or [], "support": run_settings.get("support") or [],
                         "research": run_settings.get("research")})
    open_items: list[dict[str, Any]] = []
    untried: list[dict[str, Any]] = []
    done_now = len(await todo.done_keys(app_name))
    stalled = state.get("stalled", 0)
    if not repairing:
        if iteration > MAX_ROUNDS or await control.wrapping_up(run_id):
            return stop
        if wanted and not unreached:
            log.info("targets_reached", run_id=run_id, targets=len(wanted))
            return stop
        open_items = await todo.open_items(app_name)
        done_now = await _progress(app_name, done_now, open_items)
        untried = await _untried_capabilities(run_id, app_name, app, goal)
        if wanted:  # a focused run leaves alone what is not about its tasks
            open_items = [i for i in open_items if rs.relevant(i.get("describe", ""), unreached, ignore=generic)]
            untried = [c for c in untried if rs.relevant(c.get("title", ""), unreached, strong=True, ignore=generic)]
        else:  # the money may not last for everything: what people do every day is learned first
            common = [t.get("name", "") for t in ((run_settings.get("research") or {}).get("brief") or {}).get("targets") or []]
            title = rs.words(app.get("title") or app_name)
            open_items = rs.common_first(open_items, "describe", common, title)
            untried = rs.common_first(untried, "title", common, title)
        if iteration > 1 and open_items and not untried and done_now <= state.get("open_before", -1):
            # Items are open but the last round clicked nothing new, found no new item and reached no new
            # screen. One such round can be bad luck (a modal in front, a group that lost its way); two in
            # a row mean more rounds would only spend budget. A round that only found new things is progress.
            stalled += 1
            if stalled >= STALL_ROUNDS:
                log.info("explore_stalled", run_id=run_id, open=len(open_items), rounds=stalled)
                return stop
            log.info("round_stalled", run_id=run_id, open=len(open_items), rounds=stalled)
        else:
            stalled = 0
        while True:
            row = await _run_row(run_id)
            explore_left = row["budget_usd"] - reserve_usd(row["budget_usd"]) - row["cost_usd"]
            if explore_left > 0.002:
                break
            left = open_items or [{"describe": t} for t in unreached]
            if not (left or untried) or not await ask_to_continue(run_id, left):
                return stop
    row = await _run_row(run_id)
    remaining = max(row["budget_usd"] - row["cost_usd"], 0.0)
    explore_left = remaining if repairing else max(remaining - reserve_usd(row["budget_usd"]), 0.0)
    if not repairing and not open_items and not untried and iteration > settings.max_replans + 1 and not unreached:
        return stop
    if not repairing and wanted and iteration > settings.max_replans + 3:
        return stop  # a focused run that did not reach a task in this many rounds will not by planning more

    mm = MemoryManager(app_name, run_id, "orchestrator", budget_tokens=settings.l1_max_tokens)
    await mm.load(f"{goal} {app.get('tool_hint', '')}")
    history = "\n".join(
        f"- Group {h['key']} '{h['title']}' ({h['status']}, {h.get('steps', 0)} steps): {h.get('summary', '')[:300]}"
        + (f" Open questions: {'; '.join(h.get('open_questions', [])[:3])}" if h.get("open_questions") else "")
        for h in state.get("history", [])
    )
    repair = "\n".join(f"- {f['name']}: {f.get('reason', '')[:300]}" for f in state.get("failed_tools", [])) if repairing else ""
    prompt = render(
        "orchestrator", app=app_name, goal=goal, tool_hint=app.get("tool_hint", ""), l0=await render_l0(app_name),
        l1=mm.render(), graph=await _graph_summary(app_name), history=history, repair=repair,
        remaining_usd=explore_left, max_groups=4 if iteration == 1 else 3, tools=catalog(), iteration=iteration,
        todo_count=len(open_items), todo_open=todo.summary(open_items, limit=20),
        caps_count=len(untried), caps_open="\n".join(f"- {capcat.describe(c, with_route=False)}" for c in untried[:25]),
        brief=state.get("brief") or "", home=state.get("home") or "", targets=wanted, unreached=unreached,
        reached=reached, account=account_mode(), support=[t for t in wanted if t in (state.get("support") or [])],
        samples=samples.describe(app["name"]) if app.get("kind") != "web" else "",
    )
    _, parsed = await invoke(
        CallContext(role="orchestrator", run_id=run_id, agent_id="orchestrator", tags=["plan"]),
        [SystemMessage(content="You plan autonomous exploration of software. Answer with the plan only."), HumanMessage(content=prompt)],
        schema=Plan,
    )
    if parsed is None:
        parsed = Plan(rationale="fallback plan (planner output unreadable)", groups=[
            GroupPlan(key="A", title=f"Explore {app_name}", objective=goal, tools=DEFAULT_TOOLS, max_steps=20)
        ]) if iteration == 1 else Plan(rationale="planner output unreadable", done=True)
    if repairing and not parsed.groups:
        parsed.done = True
    if not repairing:  # what the planner says earlier groups did end to end
        # Groups that did nothing (a blank page) reached nothing, whatever the planner reads into their titles.
        acted = any(int(h.get("steps") or 0) or str(h.get("finish_reason") or "").startswith("objective reached")
                    for h in state.get("history", []))
        reached += [r for r in (parsed.reached if acted else []) if r.strip() and not rs.is_reached(r, reached)]
        unreached = [t for t in wanted if not rs.is_reached(t, reached)]
        if wanted and not unreached:
            # Every task the user asked for is done: what else the app has is not explored in this run.
            parsed.done, parsed.groups, open_items, untried = True, [], [], []

    existing = await groups_of(run_id)
    planned = [] if parsed.done and not repairing else list(parsed.groups[:4])
    if not repairing:  # a group that repeats an earlier one, by title or by topic, would repeat its work
        titles = {_norm(g["title"]) for g in existing}
        done = [g for g in existing if g["status"] in ("done", "running", "pending")]
        planned = [g for g in planned if _norm(g.title) not in titles and not repeats_earlier(g.title, g.objective, done)]
    # The todo list decides when exploring is over, not the planner: open items get groups of their own
    # when the planner has none, and are shared among its groups otherwise.
    # Tasks (from the research and the survey, agents/survey.py) are done end to end by groups of their own; menus,
    # tabs and buttons are opened and recorded.
    task_items = [i for i in open_items if todo.is_task(i)]
    open_items = [i for i in open_items if not todo.is_task(i)]
    n = max(len(planned), max(1, settings.max_parallel_agents) if open_items else 0)
    shares = todo.split(open_items[: n * 20], n) if open_items else []
    for i, share in enumerate(shares[len(planned):]):
        planned.append(GroupPlan(
            key=chr(ord("A") + (len(existing) + i) % 26), title=f"Unexplored: {todo.preview(share, 3)}"[:200],
            objective="Open each of these, record what it shows and what it is for, then close it without changing "
                      "anything (Cancel, Close or Escape): " + todo.preview(share, 30),
            tools=DEFAULT_TOOLS, max_steps=settings.max_steps_per_group,
        ))
    targets = {i: shares[i] if i < len(shares) else [] for i in range(len(planned))}
    for share in [task_items[j:j + TASKS_PER_GROUP] for j in range(0, len(task_items), TASKS_PER_GROUP)][:TASK_GROUPS]:
        targets[len(planned)] = share
        planned.append(GroupPlan(
            key=chr(ord("A") + (len(existing) + len(planned)) % 26),
            title=f"Tasks: {'; '.join(todo.task_name(i) for i in share)}"[:200],
            objective="Do each of these tasks end to end with example values, the way a user would, check on screen "
                      "that it worked, then undo it or close the dialog before the next one: "
                      + "; ".join(i["describe"] for i in share),
            tools=DEFAULT_TOOLS, max_steps=settings.max_steps_per_group,
        ))
    open_items = [*open_items, *task_items]  # both keep the run going while they are open
    # Capabilities the catalog found and nobody did end to end yet get groups that do them with data: the
    # click-everything pass shows what is there, these groups learn how to use it (fill, confirm, read back).
    cap_groups = capability_groups(untried, max(1, settings.max_parallel_agents), len(existing) + len(planned))
    for g, _ in cap_groups:
        targets[len(planned)] = []
        planned.append(g)
    await capcat.mark_tried([c["id"] for _, caps in cap_groups for c in caps])

    start = (state.get("start") or "").strip()
    if start:  # a fresh copy is not ready for the tasks (no image open): every group makes it ready first
        lead = f"First, unless it is already done on the screen: {start}\n"
        if get_app(app_name).get("kind") != "web":  # an edit on an empty document shows nothing: a sample file has content
            lead = (f"First, unless a file with content is already open: open the sample file the app edits, "
                    f"{samples.samples_dir() / samples.PHOTO} (a picture), {samples.samples_dir() / samples.NOTES} "
                    f"(text) or {samples.samples_dir() / samples.SOUND} (a sound), by typing its path into the app's open dialog, not an empty new document, whose edits "
                    f"show nothing. Only when the app opens no files: {start}\n")
        planned = [g.model_copy(update={"objective": lead + g.objective[:1500 - len(lead)]})
                   if not g.objective.startswith(lead) else g for g in planned]
    avoid = [a for a in state.get("avoid") or [] if a.strip()]
    if avoid:  # the research's final actions that reach other people or cannot be undone, in every group
        rule = ("\nNever complete these in this app (find them, fill them in if you must, then cancel or close): "
                + "; ".join(avoid[:10]))[:400]
        planned = [g.model_copy(update={"objective": g.objective[:1500 - len(rule)] + rule}) for g in planned]
    new_ids: list[str] = []
    if planned:
        per_group_usd = round(max(explore_left * 0.9 / len(planned), 0.005), 4)
        keys_taken = {g["key"] for g in existing}
        key_map: dict[str, str] = {}
        rows = []
        for idx, g in enumerate(planned):
            key = unique_key(g.key, keys_taken)
            keys_taken.add(key)
            key_map[g.key] = key
            gid = f"{run_id}-{key}-{uuid.uuid4().hex[:4]}"
            steps = int(g.max_steps or 15) + (10 if targets[idx] else 0)  # room for the todo share
            rows.append({
                "id": gid, "run_id": run_id, "key": key, "title": g.title[:200], "objective": g.objective[:1500],
                # A task for the user keeps every action tool: a planner that left out `type` for "read a chat" also
                # took away the search that finds the chat, and the agent's typing was dropped without a word.
                "tools": validate([*(g.tools or []), *DEFAULT_TOOLS] if wanted or not g.tools else g.tools),
                "depends_on": g.depends_on, "status": "pending",
                "budget": {"max_steps": max(5, min(steps, settings.max_steps_per_group)), "max_usd": per_group_usd,
                           **({"focused": True, "wanted": wanted} if wanted else {})},
                "plan_version": iteration, "targets": targets[idx],
            })
        for r in rows:  # map dependency keys to the renamed keys of this round
            r["depends_on"] = [key_map.get(d, d) for d in r["depends_on"] if key_map.get(d, d) in keys_taken]
        async with get_engine().begin() as conn:
            for r in rows:
                await conn.execute(insert(task_groups).values(**r))
            await conn.execute(update(runs).where(runs.c.id == run_id).values(plan_version=iteration))
        new_ids = [r["id"] for r in rows]
    await emit(
        run_id, "plan",
        {"iteration": iteration, "rationale": parsed.rationale, "done": not new_ids, "todo_left": len(open_items),
         "groups": await groups_of(run_id),
         "targets": [{"name": t, "reached": rs.is_reached(t, reached)} for t in wanted],
         "reached": reached[:40]},
        agent_id="orchestrator",
    )
    log.info("plan_ready", run_id=run_id, iteration=iteration, groups=len(new_ids), todo_left=len(open_items))
    return {
        "iteration": iteration,
        "plan_done": not new_ids and not repairing,
        "pending_groups": new_ids,
        "open_before": done_now,
        "stalled": stalled,
        "reached": reached,
        "repairs": state.get("repairs", 0) - (1 if repairing else 0),
        "failed_tools": [] if repairing else state.get("failed_tools", []),
        "repair_targets": [f["name"] for f in state.get("failed_tools", [])] if repairing else state.get("repair_targets", []),
    }


async def _untried_capabilities(run_id: str, app_name: str, app: dict[str, Any], goal: str) -> list[dict[str, Any]]:
    """Brings the catalog up to date with what the last round explored and returns what nobody did yet."""
    try:
        await capcat.update_catalog(app_name, run_id, title=app.get("title", app_name), goal=goal)
    except Exception as exc:  # noqa: BLE001 - the catalog helps planning; a failed update never stops a run
        log.warning("catalog_update_failed", run_id=run_id, error=str(exc)[:300])
    return await capcat.capabilities(app_name, untried=True, limit=200)


def capability_groups(untried: list[dict[str, Any]], n: int, first_index: int) -> list[tuple[GroupPlan, list[dict[str, Any]]]]:
    """Up to `n` task groups, each doing CAPS_PER_GROUP capabilities end to end."""
    out = []
    for i in range(min(n, -(-len(untried) // CAPS_PER_GROUP))):
        caps = untried[i * CAPS_PER_GROUP:(i + 1) * CAPS_PER_GROUP]
        if not caps:
            break
        lines = "\n".join(capcat.describe(c) for c in caps)
        out.append((GroupPlan(
            key=chr(ord("A") + (first_index + i) % 26), title=f"Use: {'; '.join(c['title'] for c in caps)}"[:200],
            objective=("Do each of these tasks end to end, one after the other, with the example values: reach it by "
                       "its route, fill its arguments, confirm (OK, Insert, Replace), then read what changed (the "
                       "document text, a status, the numbers a dialog shows) and write down exactly which controls you "
                       "used, in order, and what you saw. Type some sample text into the document first when a task "
                       "acts on text (select it before formatting). Close dialogs with Escape before the next task.\n"
                       + lines)[:1500],
            tools=DEFAULT_TOOLS, max_steps=40,
        ), caps))
    return out


class AppLaunchError(RuntimeError):
    """The app could not be started in a slot. Planning again cannot fix that, so the run ends."""


class AppUnreachable(AppLaunchError):
    """The web app's address cannot load at all: its host does not resolve, or nothing listens there."""


class AppShowsError(AppUnreachable):
    """The app opens but shows its own error, also after reloads: exploring it would only learn the error."""


def app_error_message(app_spec: dict[str, Any], note: str) -> str:
    from nightskill import accounts
    from nightskill.sessions import host_of

    url = app_spec.get("url", "")
    msg = (f"{url or app_spec['name']} opened, but {note.removeprefix('the app shows an error: ')} is all it "
           "shows. Nothing was planned or explored.")
    if url and accounts.profile_for(url):
        return (f"{msg} This is the window you signed in to with --account: its saved sign-in is probably "
                f"incomplete. Run `nightskill session delete {host_of(url)}`, then start the run again with "
                "--account and sign in once more; wait until the window closes by itself.")
    return f"{msg} Open it in your browser to check that it works, then start the run again."


REACH_RETRY_S = 3.0


async def check_readable(run_id: str, app_spec: dict[str, Any], again: bool = False) -> None:
    """Before anything is read or planned: opens a desktop app once. One whose window tells nothing about its controls (an old X
    toolkit, a game) cannot be learned, and a run found that out after 19 minutes. One that ends with an error twice cannot
    either, and its plan was paid for. Any other failure is left to the groups."""
    from nightskill.drivers.base import SILENT

    try:
        async with get_pool().acquire(run_id=run_id, agent_id="reach", platform=app_platform(app_spec)) as (_, driver):
            await driver.launch(app_spec)
    except control.StopRequested:
        raise
    except Exception as exc:  # noqa: BLE001 - it may start the next time
        if SILENT in error_text(exc):
            raise AppUnreachable(f"nightskill cannot learn {app_spec['name']}: it opens, and its window tells nothing about its buttons "
                                 "and fields. nightskill reads an app through the accessibility interface of the system, and this "
                                 "one does not use it (an old X toolkit, or an app that draws its whole window itself). "
                                 "Nothing was planned or explored.") from exc
        if "could not be started" in error_text(exc) and "exited with code" in error_text(exc):  # it ended by itself
            if not again:
                return await check_readable(run_id, app_spec, again=True)
            raise AppUnreachable(f"nightskill cannot learn {app_spec['name']}: {error_text(exc)[:500]} Nothing was planned or explored.") from exc
        log.warning("first_launch_failed", run_id=run_id, error=error_text(exc)[:300])


async def check_reachable(run_id: str, app_spec: dict[str, Any]) -> None:
    """Before planning: open a web app once and stop the run when its address cannot load for good (the host does
    not resolve, nothing listens there). Every group would fail the same way after the plan was paid for. A slow or
    flaky load, a bot check and a login page go on as before: the access agent handles them in each group."""
    from nightskill.drivers.page_access import permanent_network_error

    if app_spec.get("kind") != "web":
        await check_readable(run_id, app_spec)
        return
    async with get_pool().acquire(run_id=run_id, agent_id="reach", platform=app_platform(app_spec)) as (slot, driver):
        if not hasattr(driver, "page_status"):
            return
        why = None
        for attempt in range(2):  # a server that is still starting refuses the first connection
            if attempt:
                await asyncio.sleep(REACH_RETRY_S)
            await _launch_with_retries(driver, app_spec, slot.name)
            try:
                status = await driver.page_status()
            except Exception:  # noqa: BLE001 - an older daemon has no /page: the groups find out
                return
            why = permanent_network_error(status)
            if why is None:
                return
    url = app_spec.get("url", "")
    raise AppUnreachable(f"{url or app_spec['name']} cannot be reached: {why}. Nothing was planned or explored. "
                         "Check the address and that the app is running, then start the run again.")


def error_text(exc: BaseException) -> str:
    """A readable error: some exceptions (httpx timeouts) have an empty message."""
    return str(exc) or type(exc).__name__


LAUNCH_ATTEMPTS = 3
LAUNCH_BACKOFF_S = (2.0, 5.0)


async def _launch_with_retries(driver: Any, app_spec: dict[str, Any], slot_name: str) -> None:
    """A page that did not load once (a network hiccup, a slow server) must not end the run: try again
    with a pause before giving up on this slot."""
    for attempt in range(LAUNCH_ATTEMPTS):
        try:
            await driver.launch(app_spec)
            return
        except Exception as exc:  # noqa: BLE001
            if attempt == LAUNCH_ATTEMPTS - 1:
                raise AppLaunchError(f"could not start '{app_spec['name']}' in {slot_name}: {error_text(exc)}") from exc
            log.warning("launch_retry", app=app_spec["name"], slot=slot_name, attempt=attempt + 1, error=error_text(exc))
            await asyncio.sleep(LAUNCH_BACKOFF_S[min(attempt, len(LAUNCH_BACKOFF_S) - 1)])


async def _run_group(run_id: str, app_spec: dict[str, Any], group: dict[str, Any], checkpointer: Any) -> dict[str, Any]:
    agent_id = f"agent-{group['key'].replace(chr(39), 'p')}-{group['id'][-4:]}"
    graph = build_explorer().compile(checkpointer=checkpointer)
    thread = {"configurable": {"thread_id": f"{run_id}:{group['id']}"}}
    with log_context(run_id=run_id, agent_id=agent_id, group_id=group["id"]):
        async with get_pool().acquire(run_id=run_id, agent_id=agent_id, group_id=group["id"],
                                      platform=app_platform(app_spec)) as (slot, driver):
            await _set_group(group["id"], status="running", agent_id=agent_id, slot=slot.name)
            await emit(run_id, "group_status", {"status": "running", "slot": slot.name, "vnc_url": slot.vnc_url},
                       agent_id=agent_id, group_id=group["id"])
            gate = control.AgentGate(run_id, agent_id)
            await gate.checkpoint()
            # The launch closes whatever the slot was running, so every group starts from a clean app.
            await emit(run_id, "app_restart", {"slot": slot.name, "reason": "group",
                                               "detail": f"{group['key']}. {group.get('title') or ''}".strip()},
                       agent_id=agent_id, group_id=group["id"])
            await _launch_with_retries(driver, app_spec, slot.name)
            if app_spec.get("kind") == "web":
                # A certificate error, a bot check or a cookie wall is not the app: get past it first.
                access = await ensure_run_access(driver, app_spec, run_id, agent_id, group["id"])
                if not access.get("ok"):
                    raise AppLaunchError(f"'{app_spec['name']}' is not reachable in {slot.name}: {access.get('note')}")
                # A first page that asks to log in: the saved login, or you are asked (and for a 2FA code).
                await ensure_run_login(driver, app_spec, run_id, agent_id, group["id"])
            rt = Runtime(driver=driver, gate=gate, memory=MemoryManager(app_spec["name"], run_id, agent_id),
                         slot={"name": slot.name, "vnc_url": slot.vnc_url})
            config = {"configurable": {**thread["configurable"], "runtime": rt}, "recursion_limit": RECURSION_LIMIT}
            snapshot = await graph.aget_state(thread) if checkpointer else None
            if app_spec.get("kind") == "web" and hasattr(driver, "watch_ticks"):
                await driver.watch_ticks()
            try:
                if snapshot is not None and snapshot.next:
                    log.info("group_resumed", group=group["id"], next=list(snapshot.next))
                    final = await graph.ainvoke(None, config)
                else:
                    final = await graph.ainvoke(initial_state(run_id=run_id, app_spec=app_spec, group=group, agent_id=agent_id), config)
            finally:
                await put_back(app_runtime_spec(app_spec), driver, slot.api_url, run_id)
    return final.get("result") or {}


async def dispatch(state: RunState, config: RunnableConfig) -> dict[str, Any]:
    """Run every pending group, independent ones in parallel, respecting dependencies."""
    run_id = state["run_id"]
    settings = get_settings()
    app_spec = get_app(state["app"])
    checkpointer = config["configurable"].get("checkpointer")
    await set_run_status(run_id, "running")  # also after a generation round that asked for repairs
    sem = asyncio.Semaphore(max(1, settings.max_parallel_agents))
    history = list(state.get("history", []))
    from nightskill.queue.base import get_queue

    launch_errors: list[str] = []

    async def one(group: dict[str, Any]) -> None:
        async with sem:
            try:
                result = await _run_group(run_id, app_spec, group, checkpointer)
                status = "done"
            except control.StopRequested:
                result, status = {"summary": "stopped by the user"}, "stopped"
            except AppLaunchError as exc:
                log.error("group_failed", group=group["id"], error=str(exc))
                launch_errors.append(str(exc))
                result, status = {"summary": f"failed: {exc}"}, "failed"
            except Exception as exc:  # noqa: BLE001 - one failed group must not kill the run
                log.exception("group_failed", group=group["id"], error=error_text(exc))
                result, status = {"summary": f"failed: {error_text(exc)}"}, "failed"
            await _set_group(group["id"], status=status, result=result)
            await emit(run_id, "group_status", {"status": status, "result": result}, group_id=group["id"])
            try:  # dreaming: consolidate this group's raw memory in the background (full batches only)
                await get_queue().enqueue("consolidate_l2", {"run_id": run_id, "min_rows": settings.l2_batch_size})
            except Exception as exc:  # noqa: BLE001
                log.warning("enqueue_consolidation_failed", error=str(exc))

    while True:
        if (await control.get_state(run_id)).mode == "stopping":
            break
        groups = {g["id"]: g for g in await groups_of(run_id)}
        by_key = {g["key"]: g for g in groups.values()}
        waiting = [g for g in groups.values() if g["status"] in ("pending", "running", "paused")]
        if not waiting:
            break
        ready = [
            g for g in waiting
            if all(by_key.get(d, {}).get("status") in ("done", "failed", "stopped", None) for d in g["depends_on"])
        ]
        if not ready:  # dependency cycle or unknown key: run them anyway
            ready = waiting
        launch_errors.clear()
        await asyncio.gather(*(one(g) for g in ready))
        if launch_errors and len(launch_errors) == len(ready):
            # No group of this round could even start the app (not installed, wrong launch command):
            # every further plan would fail the same way and only spend budget.
            raise AppLaunchError(
                f"{launch_errors[0]}. Check that the app is installed in the sandbox and that its "
                "`launch` command in config/apps.yaml works."
            )
    try:  # the end of a round: what its groups learned goes all the way up, so the next plan and groups have it
        await get_queue().enqueue("consolidate_l2", {"run_id": run_id, "min_rows": 1, "promote": True})
    except Exception as exc:  # noqa: BLE001
        log.warning("enqueue_consolidation_failed", error=str(exc))
    done = await todo.done_keys(state["app"])
    missed: list[str] = []
    for g in await groups_of(run_id):
        if g["id"] in state.get("pending_groups", []):
            history.append({"key": g["key"], "title": g["title"], "status": g["status"], **(g["result"] or {})})
            if g["status"] == "done" and not await control.wrapping_up(run_id):
                # A task is done when its group finished; no click says so, as a click does for a menu.
                await todo.finish(state["app"], [t["key"] for t in g.get("targets") or [] if todo.is_task(t)])
                missed += [t["key"] for t in g.get("targets") or [] if t["key"] not in done and not todo.is_task(t)]
    await todo.count_tries(state["app"], missed)  # items a group was sent to but could not reach
    if (await control.get_state(run_id)).mode == "stopping":
        raise control.StopRequested()
    return {"history": history, "pending_groups": []}


async def generate(state: RunState, config: RunnableConfig) -> dict[str, Any]:
    from nightskill.generation.pipeline import generate_for_run

    await set_run_status(state["run_id"], "generating")
    targets = state.get("repair_targets") or None
    # A repair round merges its tools, tests and e2e outcome into the earlier result, and its report covers both.
    earlier = {"previous": state["generation"]} if targets and state.get("generation") else {}
    result = await generate_for_run(state["run_id"], state["app"], only=targets, **earlier)
    # Exploring again helps only when the knowledge was missing. A tool whose test failed was already given
    # its test output and fixed by codegen (generation/pipeline.py); more exploring would not change it.
    failed = [t for t in result.get("tools", []) if t["status"] == "failed" and t.get("needs_knowledge")]
    return {"generation": result, "failed_tools": failed, "repair_targets": []}


async def finalize(state: RunState, config: RunnableConfig) -> dict[str, Any]:
    from nightskill.queue.base import get_queue

    run_id = state["run_id"]
    row = await _run_row(run_id)
    summary = {
        "groups": len(await groups_of(run_id)),
        "generation": {k: v for k, v in (state.get("generation") or {}).items() if k not in ("tools", "tests")},
        "tools": [{"name": t["name"], "status": t["status"]} for t in (state.get("generation") or {}).get("tools", [])],
        "cost_usd": row["cost_usd"],
    }
    await set_run_status(run_id, "done", summary=summary)
    try:
        await get_queue().enqueue("promote_l0", {"run_id": run_id})
    except Exception as exc:  # noqa: BLE001
        log.warning("enqueue_promotion_failed", error=str(exc))
    return {"status": "done"}


def _after_plan(state: RunState) -> str:
    return "generate" if state.get("plan_done") else "dispatch"


def _after_generate(state: RunState) -> str:
    if state.get("failed_tools") and state.get("repairs", 0) > 0:
        return "plan"
    return "finalize"


def build_graph() -> StateGraph:
    g = StateGraph(RunState)
    g.add_node("research", research_node)
    g.add_node("plan", plan)
    g.add_node("dispatch", dispatch)
    g.add_node("generate", generate)
    g.add_node("finalize", finalize)
    g.add_edge(START, "research")
    g.add_edge("research", "plan")
    g.add_conditional_edges("plan", _after_plan, {"dispatch": "dispatch", "generate": "generate"})
    g.add_edge("dispatch", "plan")
    g.add_conditional_edges("generate", _after_generate, {"plan": "plan", "finalize": "finalize"})
    g.add_edge("finalize", END)
    return g
