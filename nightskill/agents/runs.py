"""Run lifecycle: create, execute (as a queue task), resume after a restart."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncIterator

from sqlalchemy import insert, select, update

from nightskill import control
from nightskill.agents.orchestrator import RECURSION_LIMIT, build_graph, set_run_status
from nightskill.config import get_app, get_settings
from nightskill.db.engine import checkpointer_dsn, get_engine
from nightskill.db.tables import runs, task_groups
from nightskill.events import emit
from nightskill.log import get_logger, log_context
from nightskill.models.llm import BudgetExceeded
from nightskill.models.router import get_router
from nightskill.observability import langfuse_client

log = get_logger(__name__)


def new_run_id(app: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%m%d%H%M")
    return f"{app[:12]}-{stamp}-{uuid.uuid4().hex[:4]}"


async def create_run(app: str, budget_usd: float | None = None, goal: str | None = None,
                     repair: dict[str, str] | None = None, targets: list[str] | None = None,
                     research: bool = True) -> dict[str, Any]:
    """A learning run. With `repair` ({tool: why it fails}), a repair run: it explores only what those tools need
    and regenerates only them; the other shipped tools stay as they are. With `targets` (tasks the user wants),
    the run learns those tasks only and ends when they are reached."""
    from nightskill.agents.research import targets_goal

    spec = get_app(app)  # raises KeyError for unknown apps
    settings = get_settings()
    run_id = new_run_id(app)
    targets = [t.strip() for t in targets or [] if t and t.strip()][:30]
    row = {
        "id": run_id,
        "app": app,
        "goal": goal or (targets_goal(spec, targets) if targets else spec["goal"].strip()),
        "status": "queued",
        "budget_usd": float(budget_usd if budget_usd is not None else settings.max_run_usd),
        "cost_usd": 0.0,
        "settings": {
            "max_parallel_agents": settings.max_parallel_agents,
            "max_steps_per_group": settings.max_steps_per_group,
            "roles": {r["role"]: r.get("alias") for r in get_router(reload=True).role_table()},
            **({"repair": repair} if repair else {}),
            **({"targets": targets} if targets else {}),
            **({"research": False} if not research else {}),
        },
        "summary": {},
    }
    async with get_engine().begin() as conn:
        await conn.execute(insert(runs).values(**row))
    await control.reset(run_id)
    await emit(run_id, "run_created", {"app": app, "budget_usd": row["budget_usd"], "targets": targets})
    return row


def initial_state(run: dict[str, Any]) -> dict[str, Any]:
    state: dict[str, Any] = {"run_id": run["id"], "app": run["app"], "goal": run["goal"], "iteration": 0, "repairs": 1,
                             "history": []}
    if (run.get("settings") or {}).get("research") is False:
        state["no_research"] = True
    if (run.get("settings") or {}).get("targets"):
        state["targets"] = list(run["settings"]["targets"])
    repair = (run.get("settings") or {}).get("repair")
    if repair:  # start where a normal run's repair round starts: with the tools that fail and why
        state["failed_tools"] = [{"name": n, "reason": why, "status": "failed", "needs_knowledge": True}
                                 for n, why in repair.items()]
        state["repair_only"] = True
    return state


@asynccontextmanager
async def checkpointer() -> AsyncIterator[Any]:
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

    async with AsyncPostgresSaver.from_conn_string(checkpointer_dsn()) as saver:
        await saver.setup()
        yield saver


async def execute_run(run_id: str) -> dict[str, Any]:
    """The `learn_run` task. Starts a new run or continues one from its last checkpoint."""
    async with get_engine().connect() as conn:
        row = (await conn.execute(select(runs).where(runs.c.id == run_id))).first()
    if row is None:
        raise KeyError(run_id)
    run = dict(row._mapping)
    if run["status"] in ("done", "stopped"):
        return {"status": run["status"]}
    get_router(reload=True)  # pick up edits of config/models.yaml
    with log_context(run_id=run_id, app=run["app"]):
        async with checkpointer() as saver:
            graph = build_graph().compile(checkpointer=saver)
            config = {
                "configurable": {"thread_id": f"run:{run_id}", "checkpointer": saver},
                "recursion_limit": RECURSION_LIMIT,
            }
            existing = await graph.aget_state(config)
            state = await control.get_state(run_id)
            if state.mode == "stopping":  # stopped while it waited in the queue
                await set_run_status(run_id, "stopped")
                await _close_groups(run_id, "stopped")
                return {"status": "stopped"}
            await set_run_status(run_id, "running", pause_reason=None)
            if state.mode != "paused":
                await control.set_mode(run_id, "running")
            try:
                if existing is not None and existing.next:
                    log.info("run_resumed", next=list(existing.next))
                    await emit(run_id, "run_resumed", {"next": list(existing.next)})
                    await graph.ainvoke(None, config)
                else:
                    await graph.ainvoke(initial_state(run), config)
            except control.StopRequested:
                await set_run_status(run_id, "stopped")
                await _close_groups(run_id, "stopped")
                return {"status": "stopped"}
            except BudgetExceeded as exc:
                await set_run_status(run_id, "paused", pause_reason=f"global budget: {exc}")
                return {"status": "paused"}
            except Exception as exc:
                log.exception("run_failed", error=str(exc))
                await set_run_status(run_id, "failed", error=str(exc)[:2000])
                raise
            finally:
                langfuse_client.flush()
    return {"status": "done"}


async def _close_groups(run_id: str, status: str) -> None:
    async with get_engine().begin() as conn:
        await conn.execute(
            update(task_groups)
            .where(task_groups.c.run_id == run_id, task_groups.c.status.in_(["pending", "running", "paused"]))
            .values(status=status)
        )


async def recover_interrupted_runs() -> list[str]:
    """Called when the worker starts: runs that were 'running' lost their process.

    They are marked paused, so the user can resume them from the UI; the graphs
    continue from their last Postgres checkpoint.
    """
    async with get_engine().begin() as conn:
        rows = await conn.execute(
            update(runs)
            .where(runs.c.status.in_(["running", "researching", "generating", "queued"]))
            .values(status="paused", pause_reason="worker restarted: resume to continue from the last checkpoint")
            .returning(runs.c.id)
        )
        ids = [r.id for r in rows]
        await conn.execute(
            update(task_groups).where(task_groups.c.run_id.in_(ids), task_groups.c.status == "running").values(status="paused")
        )
    for rid in ids:
        await control.set_mode(rid, "paused", reason="worker restarted")
    if ids:
        log.warning("runs_recovered_as_paused", runs=ids)
    return ids
