"""Background tasks, shared by every queue backend."""

from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable

from nightskill.log import get_logger, log_context

log = get_logger(__name__)


async def _heartbeat(run_id: str, stop: asyncio.Event) -> None:
    from nightskill.events import get_redis

    key = f"nightskill:run:{run_id}:alive"
    while not stop.is_set():
        try:
            await get_redis().set(key, "1", ex=20)
        except Exception:  # noqa: BLE001
            pass
        try:
            await asyncio.wait_for(stop.wait(), timeout=8)
        except TimeoutError:
            pass
    try:
        await get_redis().delete(key)
    except Exception:  # noqa: BLE001
        pass


async def learn_run(payload: dict[str, Any]) -> dict[str, Any]:
    from nightskill.agents.runs import execute_run

    run_id = payload["run_id"]
    stop = asyncio.Event()
    hb = asyncio.create_task(_heartbeat(run_id, stop))
    try:
        with log_context(run_id=run_id, task_id="learn_run"):
            return await execute_run(run_id)
    finally:
        stop.set()
        await hb


async def consolidate_l2(payload: dict[str, Any]) -> dict[str, Any]:
    from nightskill.memory.l2 import consolidate_all
    from nightskill.queue.base import get_queue

    with log_context(run_id=payload.get("run_id"), task_id="consolidate_l2"):
        apps: set[str] = set()
        result = await consolidate_all(run_id=payload.get("run_id"), app=payload.get("app"),
                                       min_rows=int(payload.get("min_rows") or 1), apps=apps)
        for app in sorted(apps):  # the next layer up: the new notes go into the pages of their screens
            await get_queue().enqueue("distill_pages", {"run_id": payload.get("run_id"), "app": app,
                                                        "promote": bool(payload.get("promote"))})
        return result


async def distill_pages(payload: dict[str, Any]) -> dict[str, Any]:
    from nightskill.memory.pages import distill

    with log_context(run_id=payload.get("run_id"), task_id="distill_pages"):
        result = await distill(payload["app"], payload.get("run_id"))
        if payload.get("promote"):  # the top layer, while the run goes on: its next groups start with these rules
            await promote_l0({"run_id": payload.get("run_id")})
        return result


async def promote_l0(payload: dict[str, Any]) -> dict[str, Any]:
    from nightskill.memory.l0 import promote

    with log_context(run_id=payload.get("run_id"), task_id="promote_l0"):
        return await promote(payload.get("run_id"))


async def generate_outputs(payload: dict[str, Any]) -> dict[str, Any]:
    from nightskill.agents.orchestrator import set_run_status
    from nightskill.generation.pipeline import generate_for_run

    run_id, app = payload["run_id"], payload["app"]
    with log_context(run_id=run_id, task_id="generate_outputs"):
        result = await generate_for_run(run_id, app, only=payload.get("only"))
        if payload.get("mark_done"):
            await set_run_status(run_id, "done")
        return {k: v for k, v in result.items() if k != "tools"}


TASKS: dict[str, Callable[[dict[str, Any]], Awaitable[Any]]] = {
    "learn_run": learn_run,
    "consolidate_l2": consolidate_l2,
    "distill_pages": distill_pages,
    "promote_l0": promote_l0,
    "generate_outputs": generate_outputs,
}
