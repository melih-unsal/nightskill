"""Orchestrator: a task list agent in the style of deep research (not a ReAct loop).

    plan -> dispatch (parallel sub-agents) -> plan (re-plan) ... -> generate -> verify
         -> [repair: plan focused groups for failed tools -> dispatch -> generate] -> finalize

Like open_deep_research's supervisor, `dispatch` runs one sub-agent graph per
ready task group with asyncio.gather, each on its own sandbox slot and with its
own checkpointed thread. Like deepagents, the plan is an explicit, visible task
list (stored in `task_groups`) and sub-agents only get a narrow context.

Durability: every graph uses the Postgres checkpointer. After a crash or a
restart, `resume_run` invokes the graphs with `None` and they continue from the
last checkpoint; finished groups are read back from the database.
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Any, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field
from sqlalchemy import insert, select, update

from nightskill import control
from nightskill.agents import graph_store
from nightskill.agents.subagent import Runtime, build_graph as build_explorer, initial_state
from nightskill.agents.tools import DEFAULT_TOOLS, catalog, validate
from nightskill.config import get_app, get_settings
from nightskill.db.engine import get_engine
from nightskill.db.tables import runs, task_groups
from nightskill.events import emit
from nightskill.log import get_logger, log_context
from nightskill.memory.l0 import render_l0
from nightskill.memory.l1 import MemoryManager
from nightskill.models.llm import CallContext, invoke
from nightskill.prompts import render
from nightskill.sandbox.pool import app_platform, get_pool

log = get_logger(__name__)
RECURSION_LIMIT = 2000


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
    generation: dict[str, Any]
    status: str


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


async def plan(state: RunState, config: RunnableConfig) -> dict[str, Any]:
    run_id, app_name = state["run_id"], state["app"]
    settings = get_settings()
    app = get_app(app_name)
    row = await _run_row(run_id)
    remaining = max(row["budget_usd"] - row["cost_usd"], 0.0)
    iteration = state.get("iteration", 0) + 1
    repairing = bool(state.get("failed_tools")) and state.get("repairs", 0) > 0
    if not repairing and iteration > settings.max_replans + 1:
        return {"plan_done": True, "iteration": iteration, "pending_groups": []}

    mm = MemoryManager(app_name, run_id, "orchestrator", budget_tokens=settings.l1_max_tokens)
    await mm.load(f"{app['goal']} {app.get('tool_hint', '')}")
    history = "\n".join(
        f"- Group {h['key']} '{h['title']}' ({h['status']}): {h.get('summary', '')[:400]}"
        + (f" Open questions: {'; '.join(h.get('open_questions', [])[:3])}" if h.get("open_questions") else "")
        + (f" Not explored yet: {', '.join(h['todo_left'][:10])}" if h.get("todo_left") else "")
        for h in state.get("history", [])
    )
    repair = "\n".join(f"- {f['name']}: {f.get('reason', '')[:300]}" for f in state.get("failed_tools", [])) if repairing else ""
    prompt = render(
        "orchestrator", app=app_name, goal=app["goal"], tool_hint=app.get("tool_hint", ""), l0=await render_l0(app_name),
        l1=mm.render(), graph=await _graph_summary(app_name), history=history, repair=repair,
        remaining_usd=remaining, max_groups=4 if iteration == 1 else 3, tools=catalog(), iteration=iteration,
    )
    _, parsed = await invoke(
        CallContext(role="orchestrator", run_id=run_id, agent_id="orchestrator", tags=["plan"]),
        [SystemMessage(content="You plan autonomous exploration of software. Answer with the plan only."), HumanMessage(content=prompt)],
        schema=Plan,
    )
    if parsed is None:
        parsed = Plan(rationale="fallback plan (planner output unreadable)", groups=[
            GroupPlan(key="A", title=f"Explore {app_name}", objective=app["goal"], tools=DEFAULT_TOOLS, max_steps=20)
        ]) if iteration == 1 else Plan(rationale="planner output unreadable", done=True)
    if repairing and not parsed.groups:
        parsed.done = True

    new_ids: list[str] = []
    if parsed.groups and not (parsed.done and not repairing):
        n = len(parsed.groups)
        per_group_usd = round(max(remaining * 0.75 / max(n, 1), 0.005), 4)
        keys_taken = {g["key"] for g in await groups_of(run_id)}
        key_map: dict[str, str] = {}
        rows = []
        for g in parsed.groups[:4]:
            key = g.key.strip()[:3] or "A"
            while key in keys_taken:
                key = key + "'"
            keys_taken.add(key)
            key_map[g.key] = key
            gid = f"{run_id}-{key.replace(chr(39), 'p')}-{uuid.uuid4().hex[:4]}"
            rows.append({
                "id": gid, "run_id": run_id, "key": key, "title": g.title[:200], "objective": g.objective[:1500],
                "tools": validate(g.tools or DEFAULT_TOOLS), "depends_on": g.depends_on, "status": "pending",
                "budget": {"max_steps": max(5, min(int(g.max_steps or 15), settings.max_steps_per_group)), "max_usd": per_group_usd},
                "plan_version": iteration,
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
        {"iteration": iteration, "rationale": parsed.rationale, "done": parsed.done, "groups": await groups_of(run_id)},
        agent_id="orchestrator",
    )
    log.info("plan_ready", run_id=run_id, iteration=iteration, groups=len(new_ids), done=parsed.done)
    return {
        "iteration": iteration,
        "plan_done": (parsed.done or not new_ids) and not repairing,
        "pending_groups": new_ids,
        "repairs": state.get("repairs", 0) - (1 if repairing else 0),
        "failed_tools": [] if repairing else state.get("failed_tools", []),
        "repair_targets": [f["name"] for f in state.get("failed_tools", [])] if repairing else state.get("repair_targets", []),
    }


class AppLaunchError(RuntimeError):
    """The app could not be started in a slot. Planning again cannot fix that, so the run ends."""


def error_text(exc: BaseException) -> str:
    """A readable error: some exceptions (httpx timeouts) have an empty message."""
    return str(exc) or type(exc).__name__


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
            try:
                await driver.launch(app_spec)
            except Exception as exc:  # noqa: BLE001
                raise AppLaunchError(f"could not start '{app_spec['name']}' in {slot.name}: {error_text(exc)}") from exc
            rt = Runtime(driver=driver, gate=gate, memory=MemoryManager(app_spec["name"], run_id, agent_id),
                         slot={"name": slot.name, "vnc_url": slot.vnc_url})
            config = {"configurable": {**thread["configurable"], "runtime": rt}, "recursion_limit": RECURSION_LIMIT}
            snapshot = await graph.aget_state(thread) if checkpointer else None
            if snapshot is not None and snapshot.next:
                log.info("group_resumed", group=group["id"], next=list(snapshot.next))
                final = await graph.ainvoke(None, config)
            else:
                final = await graph.ainvoke(initial_state(run_id=run_id, app_spec=app_spec, group=group, agent_id=agent_id), config)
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
            try:  # dreaming: consolidate this group's raw memory in the background
                await get_queue().enqueue("consolidate_l2", {"run_id": run_id})
            except Exception as exc:  # noqa: BLE001
                log.warning("enqueue_consolidation_failed", error=str(exc))

    while True:
        if (await control.get_state(run_id)).mode == "stopping":
            break
        groups = {g["id"]: g for g in await groups_of(run_id)}
        by_key = {g["key"]: g for g in groups.values()}
        todo = [g for g in groups.values() if g["status"] in ("pending", "running", "paused")]
        if not todo:
            break
        ready = [
            g for g in todo
            if all(by_key.get(d, {}).get("status") in ("done", "failed", "stopped", None) for d in g["depends_on"])
        ]
        if not ready:  # dependency cycle or unknown key: run them anyway
            ready = todo
        launch_errors.clear()
        await asyncio.gather(*(one(g) for g in ready))
        if launch_errors and len(launch_errors) == len(ready):
            # No group of this round could even start the app (not installed, wrong launch command):
            # every further plan would fail the same way and only spend budget.
            raise AppLaunchError(
                f"{launch_errors[0]}. Check that the app is installed in the sandbox and that its "
                "`launch` command in config/apps.yaml works."
            )
    for g in await groups_of(run_id):
        if g["id"] in state.get("pending_groups", []):
            history.append({"key": g["key"], "title": g["title"], "status": g["status"], **(g["result"] or {})})
    if (await control.get_state(run_id)).mode == "stopping":
        raise control.StopRequested()
    return {"history": history, "pending_groups": []}


async def generate(state: RunState, config: RunnableConfig) -> dict[str, Any]:
    from nightskill.generation.pipeline import generate_for_run

    await set_run_status(state["run_id"], "generating")
    targets = state.get("repair_targets") or None
    result = await generate_for_run(state["run_id"], state["app"], only=targets)
    if targets and state.get("generation"):  # merge the repaired tools into the earlier result
        previous = {t["name"]: t for t in state["generation"].get("tools", [])}
        previous.update({t["name"]: t for t in result.get("tools", [])})
        result = {**result, "tools": list(previous.values())}
    failed = [t for t in result.get("tools", []) if t["status"] == "failed"]
    return {"generation": result, "failed_tools": failed, "repair_targets": []}


async def finalize(state: RunState, config: RunnableConfig) -> dict[str, Any]:
    from nightskill.queue.base import get_queue

    run_id = state["run_id"]
    row = await _run_row(run_id)
    summary = {
        "groups": len(await groups_of(run_id)),
        "generation": {k: v for k, v in (state.get("generation") or {}).items() if k != "tools"},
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
    g.add_node("plan", plan)
    g.add_node("dispatch", dispatch)
    g.add_node("generate", generate)
    g.add_node("finalize", finalize)
    g.add_edge(START, "plan")
    g.add_conditional_edges("plan", _after_plan, {"dispatch": "dispatch", "generate": "generate"})
    g.add_edge("dispatch", "plan")
    g.add_conditional_edges("generate", _after_generate, {"plan": "plan", "finalize": "finalize"})
    g.add_edge("finalize", END)
    return g
