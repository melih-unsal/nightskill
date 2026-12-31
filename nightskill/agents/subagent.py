"""Exploration sub-agent: one LangGraph graph per task group.

    observe -> decide -> act -> observe ... -> finish

Low-cost loop:
* `observe` reads the accessibility tree, hashes the state and records the
  effect of the last action (pure code, no LLM).
* `decide` uses, in order: the navigation path, the queued plan, the stored
  priorities of a known state (all free), and only then the LLM. The LLM is
  called for genuinely new states or when the known options of a state ran out.
* `act` is the safe point: pause, step and stop take effect there.
* The todo list (agents/todo.py) holds the menus, tabs and buttons of every screen the
  agent saw and nobody tried yet. When the plan runs out the agent works through it, going
  back along known paths, so it explores the whole app and not only the objective's path.
  A group can also be sent to items of the app's todo list (`group["targets"]`); they start on
  its list, and the agent goes to their screens by known paths.

The sub-agent only gets its group objective, its tools, its L1 and L0. Runtime
objects (driver, gate, memory) are passed in `config["configurable"]` and never
checkpointed; the graph state is plain JSON, so a run can resume after a restart.
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy import update as update_

from nightskill import control
from nightskill.agents import expect as expectation
from nightskill.agents import graph_store, todo
from nightskill.agents.actions import _is_dangerous, _to_action
from nightskill.agents.catalog import PICK_ROLES
from nightskill.agents.safety import (
    DANGER_KEYS,
    can_be_dangerous,
    edge_blocked,
    forbidden_by_rules,
    hard_danger,
    app_rules,
    selector_of,
    undoes,
)
from nightskill.drivers.words import SEARCH_RX
from nightskill.generation.specs import OUTWARD_RX
from nightskill.agents.tools import ACTION_TOOLS, render_tools
from nightskill.config import get_settings
from nightskill.control import AgentGate
from nightskill.db.engine import get_engine
from nightskill.db.tables import task_groups
from nightskill.drivers import in_the_way
from nightskill.drivers.base import Action, Element, Snapshot, UIDriver, account_mode
from nightskill.drivers.statehash import describe_effect, effect_text, hash_of, structure, volatile_view
from nightskill.events import emit
from nightskill.log import get_logger
from nightskill.memory import l3, lessons
from nightskill.memory.l0 import render_l0
from nightskill.memory.l1 import MemoryManager
from nightskill.memory.pages import topic_of_snapshot
from nightskill.models.llm import CallContext, invoke
from nightskill.prompts import render

VERIFY_TEXT = re.compile(r"(verify you are human|i'?m not a robot|i am human|security verification|checking your browser)", re.I)

log = get_logger(__name__)

MAX_PLAN = 8
OPENED_MIN = 3  # this many controls not seen before: a screen the plan could not know
MENU_ITEM_ROLES = {"menu item", "menuitem", "check menu item", "radio menu item", "menu"}


# Structured outputs ----------------------------------------------------------


class PlannedAction(BaseModel):
    tool: str
    element_id: str | None = None
    text: str | None = None
    keys: str | None = None
    reason: str = ""
    expect: str = Field("", description="What the screen shows after this action, in its own words: the title of the "
                        "window or dialog that opens, a control that appears, the value that changes. Names in quotes.")


class DangerFlag(BaseModel):
    element_id: str
    reason: str


class SkillCandidate(BaseModel):
    name: str
    description: str
    params: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)


class ExplorerDecision(BaseModel):
    state_name: str
    state_summary: str
    already_seen: bool = False
    dead_end: bool = False
    observations: list[str] = Field(default_factory=list)
    dangerous: list[DangerFlag] = Field(default_factory=list)
    plan: list[PlannedAction] = Field(default_factory=list)
    skill_candidates: list[SkillCandidate] = Field(default_factory=list)


class GroupSummary(BaseModel):
    summary: str
    learned: list[str] = Field(default_factory=list)
    skills: list[SkillCandidate] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    task_done: bool | None = Field(None, description="Only for a task the user asked for: whether the trace and the "
                                   "last screen show it done end to end (for a task that acts for real: up to its "
                                   "last control or the field it is sent from)")
    missing: str = Field("", description="When task_done is false: the first step that was not done or not seen")


# State and runtime --------------------------------------------------------------


class ExplorerState(TypedDict, total=False):
    opened: bool  # the last action opened a screen with controls no one had seen when the plan was made
    review: bool  # a task group's plan ran out: look at the screen once more (read the result, then finish)
    rethink: bool  # the last action did not do what its plan item expected: the model decides again (agents/expect.py)
    run_id: str
    app: str
    app_spec: dict[str, Any]
    group: dict[str, Any]
    agent_id: str
    step: int
    max_steps: int
    start_hash: str | None
    cur_hash: str | None
    cur_raw: str | None  # the hash before a near copy was folded into a known screen
    prev_hash: str | None
    prev_view: dict[str, str]
    last_action: dict[str, Any] | None
    pending: dict[str, Any] | None
    queue: list[dict[str, Any]]
    queue_hash: str | None
    nav: list[dict[str, Any]]
    tried: dict[str, list[str]]
    decided: list[str]
    plans: dict[str, list[dict[str, Any]]]
    idle: int
    escape_tried: list[str]
    recent: list[str]
    trace: list[str]
    skills: list[dict[str, Any]]
    llm_calls: int
    vision_calls: int
    prev_shot: str  # the screenshot before the last action, under the data folder
    picked: dict[str, str] | None  # the row or list entry clicked last, which a command after it may work on (works_on)
    change_looks: int  # pairs of screenshots a vision model compared (see _unseen_change)
    resets: int
    todo: list[dict[str, Any]]
    todo_seen: list[str]
    todo_done: int
    todo_tries: dict[str, int]
    todo_nav: dict[str, int]
    objective_reached: str
    access_runs: int  # how often the access agent ran in this group (agents/access.py)
    captcha_tries: dict[str, int]  # page -> how often the CAPTCHA solver ran on it in this group
    prev_controls: list[str]
    front: str  # the window that stopped the last click on a control behind it (behind)
    typed: dict[str, int]  # field and text -> how often this group typed it (see TYPED_MAX)
    toolkit: str  # the lessons key of the app's toolkit (memory/lessons.py)
    done: bool
    finish_reason: str
    result: dict[str, Any]


@dataclass
class Runtime:
    driver: UIDriver
    gate: AgentGate
    memory: MemoryManager
    slot: dict[str, Any] = field(default_factory=dict)
    snapshot: Snapshot | None = None
    perception: str = "accessibility"


def _rt(config: RunnableConfig) -> Runtime:
    return config["configurable"]["runtime"]


def _focused(state: ExplorerState) -> bool:
    """A group that does a task the user asked for (learn -t), not one that explores."""
    return bool((state["group"].get("budget") or {}).get("focused"))


def _rules(state: ExplorerState) -> list[str]:
    return app_rules(state.get("app_spec") or {})


def last_controls(state: ExplorerState, snap: Snapshot) -> list[str]:
    """The controls on the screen that do what the task asks for and that a rule keeps from being pressed: where a task
    like "delete a task" ends."""
    group = state["group"]
    task = " ".join([group.get("objective") or "", group.get("title") or "", *((group.get("budget") or {}).get("wanted") or [])])
    if not _focused(state) or not undoes(task):
        return []
    rules = _rules(state)
    found = [e.label() + which_one(e, snap) for e in snap.actionable() if undoes(e.name or "") and forbidden_by_rules(e.name or "", rules)]
    return list(dict.fromkeys(found))[:4]


ADD_RX = re.compile(r"^\W*(?:add|create|new|insert|ekle|yeni|oluştur|neu\w*|hinzufügen|erstellen|ajouter|créer|nouveau|nouvelle|"
                    r"añadir|agregar|crear|nuev[oa]|adicionar|criar|nov[oa]|aggiungi|crea|nuov[oa]|добавить|создать|新建|添加|追加|추가)\b", re.I)
_LOOKS_RX = re.compile(r"\b(?:read|list|show|view|see|open|get)\b", re.I)


_TICKS_RX = re.compile(r"\b(?:mark|tick|untick|check off|uncheck|complete|finish|reopen|işaretle\w*|tamamla\w*|abhaken|erledig\w*|"
                       r"cocher|terminer|marcar|completar|segna\w*|completa\w*)\b", re.I)
_ASKS_TO_ADD_RX = re.compile(r"\b(?:add|create|insert|ekle\w*|oluştur\w*|hinzufügen|anlegen|erstellen|ajouter|créer|añadir|agregar|crear|"
                             r"adicionar|criar|aggiung\w*|crea)\b", re.I)


def adds_for_nothing(state: ExplorerState, action: Action, el: Element | None, snap: Snapshot | None = None) -> bool:
    """Whether an action would add something in a group that only deletes or ticks items of a site. Such a task is learned on
    what is there, and it needs no typing but in a search box. To tick, an item must be there: in an empty app the screen
    (`snap`) has no check box, and an example is added (and deleted at the end)."""
    budget = state["group"].get("budget") or {}
    wanted = budget.get("wanted") or [state["group"].get("title") or state["group"].get("objective") or ""]
    if not _focused(state) or (state.get("app_spec") or {}).get("kind") != "web" or any(_ASKS_TO_ADD_RX.search(w) for w in wanted):
        return False
    deletes, ticks = [w for w in wanted if undoes(w)], [w for w in wanted if _TICKS_RX.search(w)]
    if not deletes and not (ticks and snap and any(e.role in ("checkbox", "switch") for e in snap.actionable())) \
            or not all(w in deletes or w in ticks or SEARCH_RX.search(w) or _LOOKS_RX.search(w) for w in wanted):
        return False
    name = (el.name if el is not None else (action.selector or {}).get("name")) or ""
    if action.kind == "type":
        role = (el.role if el is not None else (action.selector or {}).get("role")) or ""
        return "search" not in role and not SEARCH_RX.search(name)
    return action.kind in ("click", "double_click") and bool(ADD_RX.search(name))


TYPED_MAX = 3  # a task that types the same text into the same field again and again waits for what will not come
NOTHING_ADDED = "nothing is added for this task. Use an item that is there; when there is none, finish and say so"


def _name(el: Element) -> str:
    return " ".join((el.name or "").split()).lower()


def which_one(el: Element | None, snap: Snapshot) -> str:
    """" in the row 'Buy milk'" for one of several controls with the same name: "click button 'Delete'" alone leaves
    the agent guessing which task the question is about."""
    row = " ".join((el.attrs.get("context") or "").split()) if el is not None else ""
    if not row or sum(1 for e in snap.elements if e.role == el.role and _name(e) == _name(el)) < 2:
        return ""
    row = re.sub(rf"\s*{re.escape(' '.join((el.name or '').split()))}$", "", row, flags=re.I) or row
    return f" in the row '{row[:60]}'"


def message_fields(snap: Snapshot) -> list[str]:
    """In the user's own account: the fields on this screen that write to others. Seeing one is where a task that
    sends ends, so the explorer is told which they are."""
    from nightskill.drivers.base import writes_message

    return [e.label() for e in snap.actionable() if "textbox" in e.role and writes_message(e)] if account_mode() else []


def _sends(state: ExplorerState) -> bool:
    """Whether this group works on a task that writes to others, not on one that only reads there."""
    from nightskill.agents.research import is_reached
    from nightskill.drivers.words import asks_to_send

    targets = (state["group"].get("budget") or {}).get("wanted") or []
    reads = [t for t in targets if not asks_to_send(t)]
    return len(reads) < len(targets) and not any(is_reached(t, [state["group"].get("title", "")]) for t in reads)


def _ctx(state: ExplorerState, role: str = "explorer") -> CallContext:
    return CallContext(
        role=role, run_id=state["run_id"], agent_id=state["agent_id"], group_id=state["group"]["id"], tags=["explore"]
    )


def _tools(state: ExplorerState) -> list[str]:
    tools = list(state["group"].get("tools") or [])
    # Web apps can also move by URL: a link's href or a route is often the shortest way to a page.
    if (state.get("app_spec") or {}).get("kind") == "web" and "open_url" not in tools:
        tools.append("open_url")
    if (state.get("app_spec") or {}).get("kind") == "web":
        for t in ("vision_click", "look_at_screen"):  # a check box in another origin's frame is only on the screenshot
            if t not in tools:
                tools.append(t)
        from nightskill.agents.captcha import enabled as captcha_enabled

        if captcha_enabled() and "solve_captcha" not in tools:
            tools.append("solve_captcha")
    return tools


async def _group_cost(group_id: str) -> float:
    async with get_engine().connect() as conn:
        r = (await conn.execute(select(task_groups.c.cost_usd).where(task_groups.c.id == group_id))).scalar_one_or_none()
    return float(r or 0.0)


async def _solve_captcha(state: ExplorerState, rt: Runtime, url: str) -> dict[str, Any]:
    """Run the CAPTCHA solver on the page: its steps are `captcha` events, its model calls count in the run."""
    from nightskill.agents.captcha import solve_page

    async def on_event(phase: str, data: dict[str, Any]) -> None:
        await emit(state["run_id"], "captcha", {"phase": phase, "slot": rt.slot.get("name"), **data},
                   agent_id=state["agent_id"], group_id=state["group"]["id"])

    res = await solve_page(rt.driver, _ctx(state, "captcha"), url, on_event=on_event)
    if res.get("found"):
        lines = [f"{r.get('kind')}: {r.get('status')}" + (f" ({r['text']})" if r.get("text") else "") for r in res.get("results", [])]
        await l3.write(run_id=state["run_id"], app=state["app"], kind="note", agent_id=state["agent_id"],
                       group_id=state["group"]["id"], step=state.get("step", 0),
                       text=f"CAPTCHA on {url}: " + ("; ".join(lines) or res.get("skipped") or res.get("error") or "nothing tried"))
    return res


# Nodes ------------------------------------------------------------------------


async def observe(state: ExplorerState, config: RunnableConfig) -> dict[str, Any]:
    rt = _rt(config)
    app = state["app"]
    snap = await rt.driver.snapshot()
    if snap.error:
        log.warning("snapshot_error", error=snap.error, agent_id=state["agent_id"])
        await emit(state["run_id"], "app_restart", {"slot": rt.slot.get("name"), "reason": "recover", "detail": snap.error[:200]},
                   agent_id=state["agent_id"], group_id=state["group"]["id"])
        await rt.driver.launch({**state["app_spec"], "reload": True})
        snap = await rt.driver.snapshot()

    if snap.platform == "web" and state.get("access_runs", 0) < 2:
        from nightskill.agents.access import ensure_run_access, looks_blocked

        if looks_blocked(snap.window_title, snap.url):
            # A bot check or an error page came up while exploring (a rate limit, a certificate): fix it first.
            access = await ensure_run_access(rt.driver, state["app_spec"], state["run_id"], state["agent_id"],
                                             state["group"]["id"])
            state["access_runs"] = state.get("access_runs", 0) + 1
            await l3.write(run_id=state["run_id"], app=app, kind="note", agent_id=state["agent_id"],
                           group_id=state["group"]["id"], step=state.get("step", 0),
                           text=f"Page access: {access.get('kind')} ({'fixed' if access.get('ok') else 'not fixed'}): "
                                f"{access.get('note', '')}")
            snap = await rt.driver.snapshot()

    captcha_tries = dict(state.get("captcha_tries") or {})
    if snap.platform == "web" and "solve_captcha" in _tools(state):
        page = (snap.url or "").split("#")[0]
        if captcha_tries.get(page, 0) < 2:
            from nightskill.agents.captcha import has_captcha

            if await has_captcha(rt.driver):
                # A CAPTCHA on the page (a gate, a form's code): answer it before deciding anything here.
                captcha_tries[page] = captcha_tries.get(page, 0) + 1
                res = await _solve_captcha(state, rt, page)
                state["vision_calls"] = state.get("vision_calls", 0) + int(res.get("calls") or 0)
                snap = await rt.driver.snapshot()

    if off_app(snap, state["app_spec"]):
        # A redirect or a link that opened another site (docs.rs from crates.io), or an error page: the agent
        # would learn another site. Go back, and never take that action again.
        last = state.get("last_action")
        if last and state.get("cur_hash"):
            await graph_store.mark_dangerous(app, state["cur_hash"], last["key"], last["action"],
                                             f"leaves the app (to {snap.url[:120]})", state["run_id"])
        log.info("left_the_app", url=snap.url[:200], agent_id=state["agent_id"])
        await rt.driver.act(Action(kind="key", keys="alt+Left"))
        snap = await rt.driver.snapshot()
        if off_app(snap, state["app_spec"]):
            await rt.driver.launch(state["app_spec"])
            snap = await rt.driver.snapshot()

    vision_calls = state.get("vision_calls", 0)
    rt.perception = "accessibility"
    gate = False
    if snap.platform == "web" and "look_at_screen" in _tools(state):
        # A verification page keeps its check in another origin's frame: the tree shows only the page's links, so
        # the agent would call the page empty and finish. The screenshot shows the check; look at it.
        from nightskill.agents.access import looks_blocked

        gate = looks_blocked(snap.window_title, snap.url) or (len(snap.actionable()) <= 3 and bool(VERIFY_TEXT.search(" ".join(snap.texts))))
    if (not snap.useful or gate) and "look_at_screen" in _tools(state):
        # Accessibility tree missing or useless: fall back to vision for this screen.
        from nightskill.drivers.vision import describe_screen

        png = await rt.driver.screenshot()
        summary, velems = await describe_screen(png, _ctx(state), "all interactive controls")
        snap.elements = velems
        snap.texts = [summary, *snap.texts]
        rt.perception = "vision"
        vision_calls += 1
        await l3.write(
            run_id=state["run_id"], app=app, kind="note", agent_id=state["agent_id"], group_id=state["group"]["id"],
            step=state.get("step", 0), text=f"Accessibility tree unusable, used vision: {summary}",
        )
    prior, rt.snapshot = rt.snapshot, snap

    struct = structure(snap)
    h = raw = hash_of(struct)
    if snap.platform == "web":  # one page with a few controls made from its data is one screen
        h = await graph_store.near_state(app, raw, struct) or raw
    png = await rt.driver.screenshot()
    shot = l3.save_screenshot(state["run_id"], state["agent_id"], state.get("step", 0), png)
    snap_ref = l3.save_snapshot(state["run_id"], h, snap.model_dump_json())
    is_new = await graph_store.upsert_state(
        app, h, window=snap.window_title, elements=graph_store.kept_controls(snap.actionable()),
        run_id=state["run_id"], screenshot=shot, structure=struct,
    )
    view = volatile_view(snap)
    controls = _controls(snap)
    recent = list(state.get("recent", []))
    trace = list(state.get("trace", []))
    effect: dict[str, Any] = {}
    last = state.get("last_action")
    picked = state.get("picked")
    opened = False
    unmet = False
    if last and state.get("cur_hash"):
        # A plan is made from one screen: what it says about controls that were not there yet is a guess.
        opened = h != state["cur_hash"] and len(set(controls) - set(state.get("prev_controls") or [])) >= OPENED_MIN
        effect = describe_effect(state.get("prev_view", {}), view)
        moved = h != state["cur_hash"]
        etxt = _effect_line(snap.window_title, moved, effect_text(effect), state.get("prev_controls") or [], controls)
        if etxt == NO_CHANGE and prior is not None:
            etxt = await _unseen_change(state, prior, snap, png, last["describe"])
        line = f"{last['describe']} -> {etxt}"
        picked = state.get("picked")
        if picked and works_on(picked, last["action"], etxt):
            last["action"] = {**last["action"], "picked": picked}
        picked = picked_after(picked, last["action"])
        if last.get("expect"):
            own = ((last.get("action") or {}).get("selector") or {}).get("name") or ""
            unmet = expectation.check(last["expect"], window=snap.window_title, moved=moved, effect=effect,
                                      before=state.get("prev_controls") or [], after=controls,
                                      note=last.get("note") or "", own=own) is False
            if unmet:
                line += expectation.mark(last["expect"])
        recent = [*recent, line][-8:]
        trace = [*trace, line][-60:]
        await graph_store.add_edge(
            app, state["cur_hash"], h, last["action"], last["key"], line, effect, state["run_id"],
        )
        await l3.write(
            run_id=state["run_id"], app=app, kind="result", agent_id=state["agent_id"], group_id=state["group"]["id"],
            step=state.get("step", 0), state_hash=h, screenshot=shot,
            text=f"After {last['describe']} on '{last.get('window', '')}': {etxt}"
                 + (expectation.mark(last["expect"]) if unmet else ""),
            data={"action": last["action"], "effect": effect, "from": state["cur_hash"], "to": h,
                  **({"expect": last["expect"], "met": not unmet} if last.get("expect") else {})},
        )
    if is_new:
        await l3.write(
            run_id=state["run_id"], app=app, kind="observation", agent_id=state["agent_id"],
            group_id=state["group"]["id"], step=state.get("step", 0), state_hash=h, screenshot=shot, snapshot=snap_ref,
            text=f"New screen '{snap.window_title}' ({rt.perception}):\n{snap.compact(40)}",
        )
    await emit(
        state["run_id"], "observe",
        {
            "step": state.get("step", 0), "state_hash": h, "new_state": is_new, "window": snap.window_title,
            "screenshot": shot, "perception": rt.perception, "elements": len(snap.actionable()),
            "texts": snap.texts[:6], "effect": effect_text(effect) if last else None, "slot": rt.slot.get("name"),
            **({"not_as_expected": last["expect"]} if unmet else {}),
        },
        agent_id=state["agent_id"], group_id=state["group"]["id"],
    )
    out = {
        "prev_hash": state.get("cur_hash"), "cur_hash": h, "cur_raw": raw, "prev_view": view, "recent": recent, "trace": trace,
        "start_hash": state.get("start_hash") or h, "last_action": None, "vision_calls": vision_calls,
        "prev_controls": controls, "prev_shot": shot, "picked": picked, "change_looks": int(state.get("change_looks") or 0), "opened": opened, "access_runs": state.get("access_runs", 0), "captcha_tries": captcha_tries,
        "toolkit": lessons.toolkit_key(snap.toolkit, "web" if snap.platform == "web" else state["app_spec"].get("kind", "")),
    }
    if unmet:
        # The rest of the plan was made on the same wrong idea of the app (the click would open the dialog): drop it,
        # also as the free plan of the screen it was made on, so the model decides again on what is really here.
        out.update(queue=[], rethink=True, plans={**state.get("plans", {}), state["cur_hash"]: []})
    return out


NO_CHANGE = "no visible change"
CHANGE_LOOKS = 6  # pairs of screenshots a group may have a vision model compare


async def _unseen_change(state: ExplorerState, prior: Snapshot, snap: Snapshot, png: bytes, action: str) -> str:
    """What an action did when neither the texts nor the fields changed. "No visible change" was the source of the
    worst notes in memory: "the Stability tab does nothing", "the buttons ignore clicks", when a table, a check box or
    a drawing had changed. The tree's check boxes, tabs and tables are compared first and the pixels next, both free;
    a vision model is asked only when the picture changed and the tree cannot say how."""
    from nightskill.drivers import vision
    from nightskill.runtime.ns_runtime import screen_changes

    told = screen_changes(prior.model_dump(), snap.model_dump())
    was = {(e.role, e.name) for e in prior.elements if "selected" in e.states and e.name}
    told += [f"{e.label()} is selected now" for e in snap.elements
             if "selected" in e.states and e.name and (e.role, e.name) not in was][:3]
    if told:
        return "; ".join(told)[:400]
    try:
        before = Path(get_settings().data_dir / state["prev_shot"]).read_bytes()
    except (KeyError, TypeError, OSError):
        return NO_CHANGE
    box = vision.changed_region(before, png)
    if box is None:
        return f"{NO_CHANGE} (the screenshots before and after are the same)"
    if lines := await asyncio.to_thread(_drawn_text, png, box, [*snap.texts, *(e.name for e in snap.elements), *(e.value or "" for e in snap.elements)]):
        return f"drawn on the screen, not told by any control (a tool reads it with source drawn): {' | '.join(lines)}"[:400]
    if int(state.get("change_looks") or 0) >= CHANGE_LOOKS or "look_at_screen" not in _tools(state):
        return f"the picture changed around {box[0]},{box[1]} to {box[2]},{box[3]}, which no control or text tells"
    state["change_looks"] = int(state.get("change_looks") or 0) + 1
    seen = await vision.what_changed(before, png, box, action, _ctx(state))
    return f"seen on the screenshot: {seen}" if seen else NO_CHANGE


def _drawn_text(png: bytes, box: tuple[int, int, int, int], told: list[str]) -> list[str]:
    """What the changed part of the screenshot says in words, read without a model; nothing for a picture without words."""
    from io import BytesIO

    from PIL import Image

    from nightskill.drivers.drawn_labels import read_lines

    if box[2] - box[0] < 40 or box[3] - box[1] < 12:
        return []
    lines = read_lines(Image.open(BytesIO(png)).convert("RGB").crop(box), told)
    return lines if any(len(re.findall(r"[^\W\d_]{3,}", line)) for line in lines) else []


def _controls(snap: Snapshot) -> list[str]:
    return [e.label() for e in snap.actionable() if e.name][:200]


# A group that goes round in circles: in a real OpenRocket run the explorer clicked "Nose Cone" then "Edit" 20 times,
# each time sure the next try would open the dialog. Key presses repeat on purpose (Down, Down, Down to a row).
REPEAT_SEEN = 12  # the last actions looked at
REPEAT_WARN = 3  # an action done this often among them is named in the next decision
REPEAT_STOP = 10  # this many actions in a row that are only one or two different ones end the group


def _act_of(line: str) -> str:
    return line.split(" -> ", 1)[0].strip()


def repeated_actions(trace: list[str]) -> list[tuple[str, int]]:
    """The actions (not key presses) done REPEAT_WARN times or more among the last REPEAT_SEEN, most first."""
    counts: dict[str, int] = {}
    for line in trace[-REPEAT_SEEN:]:
        act = _act_of(line)
        if act and not act.startswith("press "):
            counts[act] = counts.get(act, 0) + 1
    return sorted(((a, n) for a, n in counts.items() if n >= REPEAT_WARN), key=lambda x: -x[1])


def repeat_note(trace: list[str]) -> str:
    """Said to the model before it decides, when it keeps doing the same thing."""
    rep = repeated_actions(trace)
    if not rep:
        return ""
    done = "; ".join(f"{a} ({n} times)" for a, n in rep)
    return (f"\nYou keep doing the same thing: {done}. It has not got you further. Do not do it again: use another "
            "control, the keyboard (Tab, arrows, Return, a shortcut), or another way to the goal.")


def going_round(trace: list[str]) -> str | None:
    """The one or two actions of the last REPEAT_STOP when they are all the group did (and not key presses only),
    else None."""
    acts = [_act_of(line) for line in trace[-REPEAT_STOP:]]
    if len(acts) < REPEAT_STOP:
        return None
    kinds = list(dict.fromkeys(acts))
    if len(kinds) > 2 or all(a.startswith("press ") for a in kinds):
        return None
    return " and ".join(kinds)


def picked_after(picked: dict[str, str] | None, action: dict[str, Any]) -> dict[str, str] | None:
    """The row that is picked once the action is done. Opening a menu keeps it, another list or a dialog does not."""
    role, name = selector_of(action)
    if role.lower() in PICK_ROLES and name and action.get("kind") in ("click", "double_click"):
        return {"role": role, "name": name}
    keeps = action.get("kind") == "key" or role.lower() in ("menu", "menu item", "push button", "button")
    return picked if keeps else None


def works_on(picked: dict[str, str], action: dict[str, Any], effect: str) -> bool:
    """Whether an action did something to the row that was clicked before it: what changed names that row. "Put on transfer
    list" and a second player's row say nothing of the first click, and without it the route does something else."""
    role, name = selector_of(action)
    if (role, name) == (picked["role"], picked["name"]) or role.lower() in ("menu", "page tab"):
        return False
    called = re.sub(r"^\d+\s+", "", picked["name"]).strip()
    said = re.sub(r"now shows a table .*?all of them read|showed .*?(?=; |$)", "", effect)
    return len(called) >= 3 and called in said


def _effect_line(window: str, moved: bool, changes: str, before: list[str], after: list[str]) -> str:
    """What an action did, in words. A menu that opens changes no text but shows its entries: saying
    "no visible change" there made agents believe the menus did not open."""
    old, new = set(before), set(after)
    shown = [c for c in after if c not in old]
    hidden = [c for c in before if c not in new]
    parts = [f"opened screen '{window}'"] if moved else []
    if shown:
        parts.append("showed " + ", ".join(shown[:10]) + (f" and {len(shown) - 10} more" if len(shown) > 10 else ""))
    elif hidden:
        parts.append(f"closed {len(hidden)} controls (" + ", ".join(hidden[:3]) + (", ..." if len(hidden) > 3 else "") + ")")
    if changes != "no visible change" or not parts:
        parts.append(changes)
    return "; ".join(parts)


def open_menus(snap: Snapshot) -> list[Element]:
    """The menus whose entries are on screen, outermost first. A closed menu shows no entries."""
    menus = [e for e in snap.elements if e.role == "menu" and e.path]
    entries = [e for e in snap.actionable() if e.role in MENU_ITEM_ROLES and e.path]
    out = [m for m in menus if any(x.path.startswith(m.path + ".") for x in entries)]
    return sorted(out, key=lambda m: len(m.path))


def menus_to_close(snap: Snapshot, role: str, name: str, path: str = "") -> int:
    """Escapes to press before clicking a menu title: every open menu that does not contain it.

    Clicking a menu title while another menu is open toggles or switches menus depending on the
    toolkit, and clicking an open menu's own title closes it. Closing first makes the click open
    the menu every time."""
    if role != "menu":
        return 0
    target = path or next((e.path for e in snap.elements if e.role == "menu" and (e.name or "").strip() == name.strip()), "")
    return sum(1 for m in open_menus(snap) if not (target and target.startswith(m.path + ".")))


TOGGLE_ROLES = {"check box", "checkbox", "radio button", "radio", "toggle button", "switch"}


def _left_start_page(snap: Snapshot, state: ExplorerState) -> bool:
    """A web page other than the one the app opens with (so the browser has a page to go back to)."""
    from nightskill.drivers.bundled_pages import same_page

    start = same_page((state.get("app_spec") or {}).get("url") or "").split("#")[0].rstrip("/")
    return snap.platform == "web" and bool(snap.url) and same_page(snap.url).split("#")[0].rstrip("/") != start


def off_app(snap: Snapshot, app_spec: dict[str, Any]) -> bool:
    """A web page of another site, or the browser's error page, while learning a web app."""
    from urllib.parse import urlparse

    from nightskill.drivers.bundled_pages import same_page

    if snap.platform != "web" or not snap.url or app_spec.get("allow_external_links"):
        return False
    url = urlparse(snap.url)
    if url.scheme in ("about", "data", "blob"):
        return False
    if url.scheme not in ("http", "https"):
        return True  # chrome-error://, a download, a PDF viewer
    return urlparse(same_page(snap.url)).netloc != urlparse(same_page(app_spec.get("url") or "")).netloc


SPECULATIVE_RX = re.compile(r"\b(may|might|could|can|probably|possibly)\s+(contain|include|hold|lead|offer|have|trigger|"
                            r"open|show|list|expose|start)", re.I)


async def _known_dangerous(app: str) -> set[tuple[str, str]]:
    """(role, name) of every control some agent flagged dangerous in this app, wherever it was seen."""
    out = set()
    for e in await graph_store.all_edges(app):
        if e["to_hash"] == "?" and edge_blocked(e):
            role, name = selector_of(e["action"])
            if name:
                out.add((role, name.strip()))
    return out


def _dangerous_here(snap: Snapshot, known: set[tuple[str, str]]) -> str:
    here = sorted({e.label() for e in snap.actionable() if (e.role, (e.name or "").strip()) in known})
    return ", ".join(here[:15])


async def _known_text(app: str, h: str, tried: set[str]) -> str:
    st = await graph_store.get_state(app, h)
    if st is None or st["visits"] <= 1 and not st.get("name"):
        return "no, this screen is new"
    edges = await graph_store.edges_from(app, h)
    lines = [f"yes, '{st.get('name') or st['window']}' visited {st['visits']} times."]
    if edges:
        lines.append("Tried here before:")
        for e in edges[:20]:
            lines.append(f"  - {e['description'][:140]}")
    untried = [p for p in (st.get("priorities") or []) if p.get("action_key") not in tried]
    if untried:
        lines.append("Planned earlier but not tried yet: " + ", ".join(p.get("describe", "?") for p in untried[:10]))
    return "\n".join(lines)


async def _llm_decide(state: ExplorerState, rt: Runtime, tried: set[str], todo_text: str = "") -> tuple[ExplorerDecision | None, int]:
    snap = rt.snapshot
    assert snap is not None
    group = state["group"]
    tools = _tools(state)
    l1_query = f"{group['objective']} {snap.window_title}"
    await rt.memory.load(l1_query, here=topic_of_snapshot(snap)[0])
    toolkit = state.get("toolkit") or lessons.toolkit_key(snap.toolkit, (state.get("app_spec") or {}).get("kind", ""))
    system = render("explorer", l0=await render_l0(state["app"]), tools=render_tools(tools), account=account_mode(),
                    lessons=lessons.render(toolkit, "explore"))
    base = dict(
        group_key=group.get("key", "?"), title=group["title"], objective=group["objective"],
        step=state.get("step", 0), max_steps=state["max_steps"], l1=rt.memory.render(),
        recent=("\n".join(state.get("recent", [])) or "(none yet)") + repeat_note(state.get("trace", [])),
        known=await _known_text(state["app"], state["cur_hash"], tried),
        perception=rt.perception, screen=snap.compact(90), todo=todo_text,
        dangerous_known=_dangerous_here(snap, await _known_dangerous(state["app"])),
        task=_focused(state), message_fields=message_fields(snap),
        rules=_rules(state), last=last_controls(state, snap),
    )
    calls = 0
    tool_results = ""
    decision: ExplorerDecision | None = None
    for _round in range(2):  # at most one extra round for memory / vision tool results
        msgs = [SystemMessage(content=system), HumanMessage(content=render("explorer_step", **base, tool_results=tool_results))]
        # A task for the user has a role of its own: it may think, and can be put on a bigger model alone.
        _, decision = await invoke(_ctx(state, "task_explorer" if _focused(state) else "explorer"), msgs, schema=ExplorerDecision)
        calls += 1
        if decision is None or _round == 1:
            break
        extra = []
        for p in decision.plan:
            if p.tool not in tools:
                continue
            if p.tool == "memory_open" and p.text:
                extra.append(f"memory_open({p.text!r}):\n" + await rt.memory.open(p.text))
            elif p.tool == "memory_search" and p.text:
                extra.append(f"memory_search({p.text!r}):\n" + MemoryManager.render_hits(await rt.memory.search(p.text)))
            elif p.tool == "memory_grep" and p.text:
                extra.append(f"memory_grep({p.text!r}):\n" + MemoryManager.render_hits(await rt.memory.grep(p.text)))
            elif p.tool == "look_at_screen":
                from nightskill.drivers.vision import describe_screen

                summary, velems = await describe_screen(await rt.driver.screenshot(), _ctx(state), p.text or "")
                snap.elements = [*snap.elements, *velems]
                rt.perception = "accessibility + vision"
                base["screen"] = snap.compact(110)
                base["perception"] = rt.perception
                extra.append(f"look_at_screen: {summary}. Vision elements (v*) were added to the screen.")
        if not extra:
            break
        tool_results = "\n\n".join(extra)
    return decision, calls


async def _navigation(state: ExplorerState, rt: Runtime, tried_all: dict[str, set[str]],
                      tracking: dict[str, Any] | None = None) -> dict[str, Any]:
    """Backtracking: Escape, then a known path to a screen with todo items or other unexplored work,
    then reset, then finish."""
    h = state["cur_hash"]
    snap = rt.snapshot
    escape_tried = list(state.get("escape_tried", []))
    if snap is not None and open_menus(snap) and escape_tried.count(h) < 2:
        # Paths start from screens without an open menu: replaying clicks inside one switches menus unpredictably.
        escape_tried.append(h)
        return {"pending": {"tool": "key", "keys": "Escape", "reason": "close the open menu"}, "escape_tried": escape_tried}
    if h not in escape_tried and h != state.get("start_hash"):
        escape_tried.append(h)
        # On a web page that is not the first one, go back a page: Escape did nothing there (13% of all actions on
        # crates.io). An app that never changes its address (a whiteboard) has no page to go back to.
        keys = "alt+Left" if snap is not None and _left_start_page(snap, state) else "Escape"
        return {"pending": {"tool": "key", "keys": keys, "reason": "backtrack"}, "escape_tried": escape_tried}
    todo_list = (tracking or {}).get("todo", state.get("todo", []))
    nav_tries = (tracking or {}).get("todo_nav", {})
    targets = {i["h"] for i in todo_list if i["h"] != h and nav_tries.get(i["h"], 0) < todo.MAX_TRIES}
    if targets:
        path = await graph_store.path_to_states(state["app"], h, targets)
        if path:
            goal = path[-1]["to_hash"]
            nav_tries[goal] = nav_tries.get(goal, 0) + 1  # a replay that lands elsewhere is not retried forever
            nav = [{"tool": "replay", "selector": e["action"].get("selector"), "action": e["action"], "reason": "go to todo"}
                   for e in path]
            return {"nav": nav[1:], "pending": nav[0], "escape_tried": escape_tried}
    path = await graph_store.path_to_frontier(state["app"], h, tried_all)
    if path:
        nav = [{"tool": "replay", "selector": e["action"].get("selector"), "action": e["action"], "reason": "navigate"} for e in path]
        return {"nav": nav[1:], "pending": nav[0], "escape_tried": escape_tried}
    if path == [] and snap is not None:
        return {"escape_tried": escape_tried}
    # A todo item on a screen no known path reaches: one more fresh start may reach it.
    if state.get("resets", 0) < (2 if todo_list else 1) and h != state.get("start_hash"):
        return {"pending": {"tool": "reset_app", "reason": "nothing left on reachable screens"}, "escape_tried": escape_tried}
    return {"done": True, "finish_reason": "explored every reachable screen within reach", "escape_tried": escape_tried}


async def _resumed_without_screen(state: ExplorerState, rt: Runtime, node: str) -> bool:
    """After a worker restart the graph resumes from its checkpoint, but the app was relaunched and
    this process has not looked at it yet: the planned action targets a screen that is gone."""
    if rt.snapshot is not None:
        return False
    await emit(state["run_id"], "observe_skipped",
               {"node": node, "reason": "resumed after a restart: looking at the relaunched app first",
                "dropped": (state.get("pending") or {}).get("tool")},
               agent_id=state["agent_id"], group_id=state["group"]["id"])
    log.info("resume_reobserve", node=node, agent_id=state["agent_id"])
    return True


async def _track_todo(state: ExplorerState, rt: Runtime, snap: Snapshot, h: str, raw: str | None = None) -> dict[str, Any]:
    """Adds this screen's items the first time the agent sees it and drops what anyone did since. A near copy
    folded into a known screen (raw differs from h) still brings its new controls."""
    done = await todo.done_keys(state["app"])
    todo_list = list(state.get("todo", []))
    seen = list(state.get("todo_seen", []))
    tries = dict(state.get("todo_tries", {}))
    added = 0
    if (raw or h) not in seen:
        seen.append(raw or h)
        objective = state["group"]["objective"]
        rules = _rules(state)
        items = todo.screen_items(snap, h, lambda el: _is_dangerous(el, objective)
                                  or bool(forbidden_by_rules(el.name or "", rules)))
        await todo.remember(state["app"], items, snap.window_title, state["run_id"])
        if not (state["group"].get("budget") or {}).get("focused"):
            # A group of a run for the user's targets does its task and stops: what else it sees is kept for later
            # runs (the app's todo list above), not clicked now.
            todo_list, added = todo.merge(todo_list, items, done)
    before = len(todo_list)
    todo_list, removed = todo.prune(todo_list, done, tries)
    finished = sum(1 for i in state.get("todo", []) if i["key"] in done)
    tracking = {"todo": todo_list, "todo_seen": seen, "todo_tries": tries, "todo_nav": dict(state.get("todo_nav", {})),
                "todo_done": state.get("todo_done", 0) + finished}
    if added or removed or before != len(state.get("todo", [])):
        nxt = sorted(todo_list, key=lambda i: i["prio"])[:5]
        await emit(state["run_id"], "todo",
                   {"left": len(todo_list), "done": tracking["todo_done"], "added": added, "screen": snap.window_title,
                    "next": [i["describe"] for i in nxt], "slot": rt.slot.get("name")},
                   agent_id=state["agent_id"], group_id=state["group"]["id"])
    return tracking


_IN_THE_WAY = re.compile(r'a popup is in the way: "(.+?)" \(its buttons: ')


def in_front(error: str) -> str:
    """The window that kept a click from its control, as the driver's error names it; "" for any other error."""
    found = _IN_THE_WAY.search(error or "")
    return found[1] if found else ""


def behind(snap: Snapshot, el: Element, front: str) -> bool:
    """Whether the control lies behind the window that stopped the last click, and that window is still open."""
    title = next((w for w in snap.windows if in_the_way.title({"text": w}, 200) == front), "") if front else ""
    return bool(title and el.window and el.window != title)


def _todo_here(snap: Snapshot, h: str, tracking: dict[str, Any], front: str = "") -> dict[str, Any] | None:
    """The best todo item whose element is on this screen, as a click. Items this screen brought
    (the entries of the menu or dialog just opened) go first: finishing an open menu is cheaper
    than coming back to it later."""
    tries = tracking["todo_tries"]
    # A menu click on the way to an item (below) that left the screen as it was (a dialog in front takes the
    # clicks) is not offered again on this screen, for any item: in a real GIMP run one was repeated 30 times.
    nav = tracking.setdefault("todo_nav", {})
    for k in [k for k in nav if k.startswith("last|")]:
        _, path, was = k.split("|", 2)
        del nav[k]
        if was == h:
            nav[f"blocked|{path}|{h}"] = 1
    ordered = sorted(tracking["todo"], key=lambda i: (i["h"] != h, i["prio"]))
    for item in ordered:
        el = todo.find(snap, item)
        if el is None or behind(snap, el, front):  # it waits until that window is answered or closed
            continue
        tries[item["key"]] = tries.get(item["key"], 0) + 1  # an item whose click fails is dropped after MAX_TRIES
        return {"tool": "click", "element_id": el.id, "reason": f"todo: explore {item['describe']}"}
    # None is on this screen: open the menus leading to one, by name (Filters, then Blur, for Gaussian Blur...).
    # Each item gets as many such clicks as its route is deep, plus one, so a menu that will not open is left.
    for item in ordered:
        route = item.get("route") or []
        if len(route) < 2 or nav.get(f"route|{item['key']}", 0) > len(route):
            continue
        el = todo.route_step(snap, route)
        if el is None or behind(snap, el, front) or nav.get(f"blocked|{el.path}|{h}"):
            continue
        nav[f"route|{item['key']}"] = nav.get(f"route|{item['key']}", 0) + 1
        nav[f"last|{el.path}|{h}"] = 1
        return {"tool": "click", "element_id": el.id,
                "reason": f"todo: open menu '{el.name}' on the way to {item['describe']}"}
    return None


async def decide(state: ExplorerState, config: RunnableConfig) -> dict[str, Any]:
    rt = _rt(config)
    if await _resumed_without_screen(state, rt, "decide"):
        return {"pending": None, "queue": []}
    snap = rt.snapshot
    assert snap is not None
    tracking = await _track_todo(state, rt, snap, state["cur_hash"], state.get("cur_raw"))
    return {**tracking, **(await _choose(state, rt, snap, tracking))}


async def _choose(state: ExplorerState, rt: Runtime, snap: Snapshot, tracking: dict[str, Any]) -> dict[str, Any]:
    h = state["cur_hash"]
    group = state["group"]
    budget = group.get("budget", {})
    if state.get("step", 0) >= state["max_steps"]:
        return {"done": True, "finish_reason": f"step budget ({state['max_steps']}) used"}
    if await control.wrapping_up(state["run_id"]):
        return {"done": True, "finish_reason": "the user chose to finish with what was learned"}
    if budget.get("max_usd") and await _group_cost(group["id"]) >= float(budget["max_usd"]):
        return {"done": True, "finish_reason": f"group USD budget (${budget['max_usd']:.3f}) used"}
    if circle := going_round(state.get("trace", [])):
        return {"done": True, "finish_reason": f"stopped: the last {REPEAT_STOP} actions were only {circle}, "
                                               "again and again, without getting further"}

    tried_map = {k: set(v) for k, v in state.get("tried", {}).items()}
    for e in await graph_store.edges_from(state["app"], h):  # other agents' and earlier runs' work counts too
        tried_map.setdefault(h, set()).add(e["action_key"])
    tried = tried_map.get(h, set())

    # 0. An action already chosen (e.g. by backtrack in the act node).
    if state.get("pending"):
        return {"pending": state["pending"], "idle": 0}

    # 1. A navigation path in progress.
    nav = list(state.get("nav", []))
    if nav:
        return {"pending": nav.pop(0), "nav": nav}

    # 2. The rest of the plan made for this exact screen (a sequence: repeats are intended). A group doing a task
    # for the user keeps its plan when the screen changes (the display shows the number just typed): its actions
    # name controls by selector, and its last step is `finish`, which says the task was done.
    task = bool(budget.get("focused"))
    queue = list(state.get("queue", [])) if state.get("queue_hash") == h or task else []
    if task and queue and state.get("opened"):
        # The click opened a screen the rest of the plan was made without seeing (a chat, a dialog): decide again
        # on what is there, rather than act on a control that only looked right on the screen before.
        queue, state = [], {**state, "review": True, "opened": False}
    while queue:
        item = queue.pop(0)
        action, _, err = _to_action(item, snap) if item["tool"] in ACTION_TOOLS else (None, None, None)
        if item["tool"] in ACTION_TOOLS and (err or action is None):
            continue
        return {"pending": item, "queue": queue, "queue_hash": h,
                **({"review": True} if task and not queue and item["tool"] in ACTION_TOOLS else {})}
    review = task and bool(state.get("review"))

    # 3. What this agent, or another one, planned earlier for this screen and nobody tried (free).
    decided = list(state.get("decided", []))
    shared = (await graph_store.get_state(state["app"], h) or {}).get("priorities") or []
    # (A task group skips this: other agents' untried actions are exploring, not its task.)
    rethink = bool(state.get("rethink"))
    # (A step that was not as expected skips it too: those plans were made on the idea of the app it proved wrong.)
    for item in [] if task or rethink else [*state.get("plans", {}).get(h, []), *[p["item"] for p in shared if p.get("item")]]:
        if item["tool"] not in ACTION_TOOLS:
            continue
        action, _, err = _to_action(item, snap)
        if action is not None and not err and action.key() not in tried:
            return {"pending": item, "queue": [], "queue_hash": h, "idle": 0}

    # 4. The LLM, for a screen this agent has not decided on yet. A toggled option (a ticked check box)
    # leaves the screen the same, but what its buttons do changed: decide once more, to use the option.
    last = state.get("last_action") or {}
    toggled = ((last.get("action") or {}).get("selector") or {}).get("role") in TOGGLE_ROLES
    again = f"{h}|{last.get('key')}" if toggled else None
    if h not in decided or (again and again not in decided) or review or rethink:
        decision, calls = await _llm_decide(state, rt, tried, todo.summary(tracking["todo"]))
        decided += [k for k in (h, again) if k and k not in decided]
        update: dict[str, Any] = {"llm_calls": state.get("llm_calls", 0) + calls, "decided": decided, "review": False,
                                  "rethink": False, **({"queue": []} if task else {})}
        if decision is not None:
            queue_items = await _apply_decision(state, rt, decision, tried)
            update["skills"] = [*state.get("skills", []), *[s.model_dump() for s in decision.skill_candidates]]
            update["plans"] = {**state.get("plans", {}), h: queue_items}
            if queue_items:
                first, rest = queue_items[0], queue_items[1:]
                return {**update, "pending": first, "queue": rest, "queue_hash": h,
                        "review": task and not rest and first["tool"] in ACTION_TOOLS}
        # What the model just flagged as dangerous is off the list before anything is clicked from it.
        tracking["todo"], _ = todo.prune(tracking["todo"], await todo.done_keys(state["app"]), tracking["todo_tries"])
        here = _todo_here(snap, h, tracking, state.get("front") or "")
        if here:
            return {**update, "pending": here, "queue": [], "queue_hash": h, "idle": 0}
        return {**update, **(await _navigation(state, rt, tried_map, tracking))}

    # 5. The todo list: an untried menu, tab or button on this screen (free).
    here = _todo_here(snap, h, tracking, state.get("front") or "")
    if here:
        return {"pending": here, "queue": [], "queue_hash": h, "idle": 0}

    # 6. Nothing left here: backtrack to where todo items or other unexplored work remain.
    nav_update = await _navigation(state, rt, tried_map, tracking)
    if not nav_update.get("pending") and not nav_update.get("done"):
        idle = state.get("idle", 0) + 1
        if idle >= 3:
            return {**nav_update, "done": True, "finish_reason": "no action available on this screen"}
        return {**nav_update, "idle": idle}
    return {**nav_update, "idle": 0}


async def _apply_decision(state: ExplorerState, rt: Runtime, d: ExplorerDecision, tried: set[str]) -> list[dict[str, Any]]:
    snap = rt.snapshot
    assert snap is not None
    app, h, gid = state["app"], state["cur_hash"], state["group"]["id"]
    tools = _tools(state)
    common = dict(run_id=state["run_id"], app=app, agent_id=state["agent_id"], group_id=gid, step=state.get("step", 0), state_hash=h)
    for obs in d.observations[:6]:
        await l3.write(kind="note", text=f"[{d.state_name}] {obs}", **common)
    danger_ids = set()
    known = await _known_dangerous(app)
    objective = f"{state['group']['objective']} {state['app_spec'].get('goal', '')}".lower()
    for flag in d.dangerous:
        el = snap.by_id(flag.element_id)
        if el is None or not can_be_dangerous(el.role, el.name or ""):
            continue  # opening a menu, a tab or a dialog only shows more of the app: it is explored
        if SPECULATIVE_RX.search(flag.reason):
            continue  # "may contain Delete": a container is explored, only the dangerous entry itself is flagged
        if (el.name or "").strip().lower() and (el.name or "").strip().lower() in objective \
                and not OUTWARD_RX.search(el.name or ""):
            continue  # the objective asks for it ("clear the canvas"); never a Send, which stays the evidence
        if (el.role, (el.name or "").strip()) in known:
            danger_ids.add(el.id)
            continue  # flagged before (a sign in button on every page): no new mark
        danger_ids.add(el.id)
        act = Action(kind="click", selector=el.selector())
        await graph_store.mark_dangerous(app, h, act.key(), act.model_dump(), flag.reason, state["run_id"])
        await l3.write(kind="note", text=f"WARNING [{d.state_name}] {el.label()} is dangerous: {flag.reason}", **common)
    for sk in d.skill_candidates:
        await l3.write(kind="skill", text=f"Skill candidate {sk.name}({', '.join(sk.params)}): {sk.description}. "
                       f"Steps: {'; '.join(sk.steps)}", data=sk.model_dump(), **common)

    queue: list[dict[str, Any]] = []
    priorities: list[dict[str, Any]] = []
    objective = state["group"]["objective"]
    rules = _rules(state)
    for p in d.plan[:MAX_PLAN]:
        item = p.model_dump()
        if p.tool not in tools:
            log.info("tool_not_allowed", tool=p.tool, group=gid)
            continue
        if p.tool in ("memory_open", "memory_search", "memory_grep", "look_at_screen"):
            continue  # already executed inside _llm_decide
        if p.tool in ACTION_TOOLS:
            action, el, err = _to_action(item, snap)
            if err or action is None:
                continue
            if el is not None and el.source != "vision":
                item["selector"] = el.selector()  # the control meant, valid on later screens too
            keys = (p.keys or "").lower().replace(" ", "")
            nav_danger = action.kind == "navigate" and bool(hard_danger(re.sub(r"[/_-]", " ", action.text or "")))
            if (el is not None and el.id in danger_ids) or _is_dangerous(el, objective) or keys in DANGER_KEYS or nav_danger:
                await l3.write(kind="note", text=f"Skipped dangerous action: {action.describe()}", **common)
                continue
            if rule := forbidden_by_rules((p.text if p.tool == "select" else el.name if el is not None else "") or "", rules):
                await l3.write(kind="note", text=f"Skipped {action.describe()}: the user's rule '{rule}'", **common)
                continue
            if adds_for_nothing(state, action, el, snap):
                await l3.write(kind="note", text=f"Skipped {action.describe()}: {NOTHING_ADDED}", **common)
                continue
            # The plan is a deliberate sequence (for example 9 - 4 = then 6 * 3 =), so repeated or already
            # tried actions stay in it. Only untried ones become free priorities for later visits.
            if action.key() not in tried:
                priorities.append({"action_key": action.key(), "describe": action.describe(), "item": item})
        queue.append(item)
    await graph_store.label_state(app, h, name=d.state_name, description=d.state_summary, priorities=priorities, dead_end=d.dead_end)
    await emit(
        state["run_id"], "decision",
        {"state": d.state_name, "summary": d.state_summary,
         "plan": [f"{q['tool']} {q.get('element_id') or q.get('keys') or ''} {q.get('text') or ''}".strip()
                  + (f" (expect: {q['expect']})" if q.get("expect") else "") for q in queue],
         "observations": d.observations[:6], "dangerous": [f.model_dump() for f in d.dangerous], "skills": [s.name for s in d.skill_candidates]},
        agent_id=state["agent_id"], group_id=gid,
    )
    return queue


async def act(state: ExplorerState, config: RunnableConfig) -> dict[str, Any]:
    rt = _rt(config)
    item = state.get("pending") or {}
    speed = await rt.gate.checkpoint()  # safe point: pause / step / stop
    if await _resumed_without_screen(state, rt, "act"):
        return {"pending": None, "queue": []}
    snap = rt.snapshot
    assert snap is not None
    update: dict[str, Any] = {"pending": None}
    tool = item.get("tool")
    gid = state["group"]["id"]

    if tool == "finish":
        reason = item.get("text") or item.get("reason") or "objective reached"
        if state.get("todo") and not _focused(state) and state.get("step", 0) < state["max_steps"]:
            # The objective is reached, but untried menus and buttons are left: keep exploring them.
            await emit(state["run_id"], "todo", {"left": len(state["todo"]), "done": state.get("todo_done", 0), "added": 0,
                                                 "note": f"objective reached ({reason}); exploring the rest of the todo list",
                                                 "next": [i["describe"] for i in sorted(state["todo"], key=lambda i: i["prio"])[:5]],
                                                 "slot": rt.slot.get("name")},
                       agent_id=state["agent_id"], group_id=gid)
            return {**update, "queue": [], "objective_reached": reason}
        # "objective reached" first: the orchestrator reads it to know the group's task was done (agents/research.py).
        return {**update, "done": True,
                "finish_reason": reason if reason.startswith("objective reached") else f"objective reached ({reason})"}
    if tool == "backtrack":
        tried_map = {k: set(v) for k, v in state.get("tried", {}).items()}
        nav = await _navigation(state, rt, tried_map)
        if (nav.get("pending") or {}).get("tool") == "backtrack":
            nav["pending"] = None
        return {**update, **nav, "queue": []}
    if tool == "reset_app":
        await emit(state["run_id"], "app_restart", {"slot": rt.slot.get("name"), "reason": "reset",
                                                    "detail": item.get("reason") or item.get("text") or ""},
                   agent_id=state["agent_id"], group_id=gid)
        await rt.driver.reset()
        await emit(state["run_id"], "action", {"step": state.get("step", 0), "describe": "reset app"}, agent_id=state["agent_id"], group_id=gid)
        return {**update, "resets": state.get("resets", 0) + 1, "nav": [], "queue": []}
    if tool == "solve_captcha":
        res = await _solve_captcha(state, rt, (snap.url or "").split("#")[0])
        await emit(state["run_id"], "action", {"step": state.get("step", 0), "describe": "solve the CAPTCHA",
                                               "ok": bool(res.get("solved")), "slot": rt.slot.get("name")},
                   agent_id=state["agent_id"], group_id=gid)
        return {**update, "queue": [], "vision_calls": state.get("vision_calls", 0) + int(res.get("calls") or 0)}
    if tool == "vision_click":
        from nightskill.drivers.vision import locate

        loc = await locate(await rt.driver.screenshot(), item.get("text") or "", _ctx(state))
        if not loc["found"]:
            return {**update, "vision_calls": state.get("vision_calls", 0) + 1}
        action, el = Action(kind="click_xy", x=loc["x"], y=loc["y"]), None
        update["vision_calls"] = state.get("vision_calls", 0) + 1
    elif tool == "replay":
        action, el = Action.model_validate(item["action"]), None
    else:
        action, el, err = _to_action(item, snap)
        if action is None:
            log.info("action_skipped", reason=err, item=item)
            return update

    # Looked at again: an action that is replayed was not checked when it was planned.
    label = item.get("text") if tool == "select" else el.name if el is not None else (action.selector or {}).get("name")
    if rule := forbidden_by_rules(label or "", _rules(state)):
        await l3.write(run_id=state["run_id"], app=state["app"], kind="note", agent_id=state["agent_id"], group_id=gid,
                       step=state.get("step", 0), text=f"Skipped {action.describe()}: the user's rule '{rule}'")
        return {**update, "queue": [], "nav": []}
    if adds_for_nothing(state, action, el, snap):
        return {**update, "queue": [], "nav": []}
    if action.kind == "type" and _focused(state):
        typed = dict(state.get("typed") or {})
        typed[action.key()] = typed.get(action.key(), 0) + 1
        if typed[action.key()] > TYPED_MAX:
            return {**update, "queue": [], "nav": [], "done": True,
                    "finish_reason": f"{action.describe()} was done {TYPED_MAX} times, and once more shows nothing new"}
        update["typed"] = typed
    await asyncio.sleep(get_settings().action_delay_s / max(speed, 0.25))
    if action.kind == "click" and action.selector:
        sel = action.selector
        for _ in range(menus_to_close(snap, sel.get("role") or "", sel.get("name") or "", sel.get("path") or "")):
            await rt.driver.act(Action(kind="key", keys="Escape"))
            await asyncio.sleep(0.2)
    result = await rt.driver.act(action)
    describe = action.describe() + which_one(el, snap) + (f": {result.note}" if result.note else "")
    target = result.target.model_dump() if result.target else (el.model_dump() if el else None)
    step = state.get("step", 0) + 1
    await emit(
        state["run_id"], "action",
        {"step": step, "describe": describe, "ok": result.ok, "error": result.error, "target": target,
         "point": result.point, "reason": item.get("reason", ""), "slot": rt.slot.get("name")},
        agent_id=state["agent_id"], group_id=gid,
    )
    await l3.write(
        run_id=state["run_id"], app=state["app"], kind="action", agent_id=state["agent_id"], group_id=gid, step=step,
        state_hash=state["cur_hash"], text=f"{describe} ({item.get('reason', '')})" + ("" if result.ok else f" FAILED: {result.error}"),
        data={"action": action.model_dump(), "ok": result.ok},
    )
    tried = {k: list(v) for k, v in state.get("tried", {}).items()}
    tried.setdefault(state["cur_hash"], []).append(action.key())
    async with get_engine().begin() as conn:  # live step counter for the control room
        await conn.execute(update_(task_groups).where(task_groups.c.id == gid).values(steps=step))
    update.update(
        step=step,
        tried=tried,
        last_action={"action": action.model_dump(), "key": action.key(), "describe": describe, "window": snap.window_title,
                     "expect": (item.get("expect") or "").strip(), "note": result.note or ""}
        if result.ok else None,
    )
    if not result.ok:
        if front := in_front(result.error or ""):
            # Every other control behind that window fails the same way: work in the window first, and let the model say how
            # once. The control itself keeps its turn for when the way is free.
            if front != state.get("front"):
                update["rethink"] = True
            update.update(front=front, queue=[], nav=[], tried=state.get("tried", {}))
            tries = dict(state.get("todo_tries", {}))
            key = f"{(action.selector or {}).get('role')}|{((action.selector or {}).get('name') or '').strip()}"
            if tries.get(key):
                tries[key] -= 1
                update["todo_tries"] = tries
        update["recent"] = [*state.get("recent", []), f"{describe} -> FAILED: {result.error}"][-8:]
    return update


async def finish(state: ExplorerState, config: RunnableConfig) -> dict[str, Any]:
    group = state["group"]
    trace = "\n".join(state.get("trace", [])[-40:]) or "(no actions)"
    skills = "\n".join(f"- {s['name']}({', '.join(s.get('params', []))}): {'; '.join(s.get('steps', []))}" for s in state.get("skills", []))
    task = _focused(state)
    snap = _rt(config).snapshot
    summary: GroupSummary | None = None
    if state.get("trace"):
        prompt = render(
            "group_summary", app=state["app"], title=group["title"], objective=group["objective"],
            finish_reason=state.get("finish_reason", ""), trace=trace, skills_so_far=skills, task=task,
            account=account_mode(), screen=snap.compact(60) if task and snap is not None else "",
            message_fields=message_fields(snap) if task and snap is not None else [],
        )
        try:
            _, summary = await invoke(
                _ctx(state, "task_explorer" if task else "explorer"),
                [SystemMessage(content="You summarize exploration traces precisely."), HumanMessage(content=prompt)],
                schema=GroupSummary,
            )
        except Exception as exc:  # noqa: BLE001 - a missing summary must not lose the group's work
            log.warning("group_summary_failed", error=str(exc)[:200])
    if summary is None:
        summary = GroupSummary(summary=f"Explored {state.get('step', 0)} steps. {state.get('finish_reason', '')}")
    for sk in summary.skills:
        await l3.write(
            run_id=state["run_id"], app=state["app"], kind="skill", agent_id=state["agent_id"], group_id=group["id"],
            step=state.get("step", 0), text=f"Skill {sk.name}({', '.join(sk.params)}): {sk.description}. Steps: {'; '.join(sk.steps)}",
            data=sk.model_dump(),
        )
    for fact in summary.learned:
        await l3.write(
            run_id=state["run_id"], app=state["app"], kind="note", agent_id=state["agent_id"], group_id=group["id"],
            step=state.get("step", 0), text=fact,
        )
    finish_reason = state.get("finish_reason", "")
    # In the user's own account a task that writes ends at the field it writes into, and the code can see that field:
    # a summary that still asks for a draft in it asks for what is never done there.
    at_field = snap is not None and bool(message_fields(snap)) and _sends(state)
    if task and summary.task_done is False and not at_field and finish_reason.startswith("objective reached"):
        # The explorer said it was done; what it did says otherwise. The planner sends another group for it.
        finish_reason = f"not done end to end: {summary.missing or 'the trace does not show it'}"
        summary.open_questions = [q for q in (summary.missing, *summary.open_questions) if q][:4]
    result = {
        **summary.model_dump(),
        "steps": state.get("step", 0),
        "llm_calls": state.get("llm_calls", 0) + 1,
        "vision_calls": state.get("vision_calls", 0),
        "finish_reason": finish_reason,
        "at_message_box": task and at_field,
        "states_seen": len(state.get("tried", {})),
        "todo_done": state.get("todo_done", 0),
        "not_as_expected": sum(1 for line in state.get("trace", []) if "NOT AS EXPECTED" in line),
        "toolkit": state.get("toolkit") or "",  # the lessons this run teaches go to apps of the same toolkit
        "todo_left": [i["describe"] for i in sorted(state.get("todo", []), key=lambda i: i["prio"])[:15]],
    }
    if state.get("objective_reached"):
        result["finish_reason"] = f"objective reached ({state['objective_reached']}), then {result['finish_reason']}"
    await emit(state["run_id"], "group_result", result, agent_id=state["agent_id"], group_id=group["id"])
    return {"result": result, "done": True}


def _after_decide(state: ExplorerState) -> str:
    if state.get("done"):
        return "finish"
    if state.get("pending"):
        return "act"
    return "observe_again"


def _after_act(state: ExplorerState) -> str:
    return "finish" if state.get("done") else "observe"


def build_graph() -> StateGraph:
    g = StateGraph(ExplorerState)
    g.add_node("observe", observe)
    g.add_node("decide", decide)
    g.add_node("act", act)
    g.add_node("finish", finish)
    g.add_edge(START, "observe")
    g.add_edge("observe", "decide")
    g.add_conditional_edges("decide", _after_decide, {"finish": "finish", "act": "act", "observe_again": "observe"})
    g.add_conditional_edges("act", _after_act, {"finish": "finish", "observe": "observe"})
    g.add_edge("finish", END)
    return g


def initial_state(*, run_id: str, app_spec: dict[str, Any], group: dict[str, Any], agent_id: str) -> ExplorerState:
    budget = group.get("budget", {})
    return ExplorerState(
        run_id=run_id, app=app_spec["name"], app_spec=app_spec, group=group, agent_id=agent_id, step=0,
        max_steps=int(budget.get("max_steps", get_settings().max_steps_per_group)), queue=[], nav=[], tried={},
        decided=[], plans={}, idle=0, escape_tried=[], recent=[], trace=[], skills=[], llm_calls=0, vision_calls=0, resets=0,
        todo=[{**{k: i[k] for k in ("key", "h", "describe", "prio")}, "route": i.get("route") or []}
              for i in group.get("targets") or []],
        todo_seen=[], todo_done=0, todo_tries={}, todo_nav={}, done=False,
    )


def dumps(state: dict[str, Any]) -> str:
    return json.dumps(state, default=str)[:2000]
