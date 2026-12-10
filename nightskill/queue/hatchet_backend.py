"""Hatchet backend (default): durable background tasks with parallel fan-out."""

from __future__ import annotations

import os
from datetime import timedelta
from typing import Any

from pydantic import BaseModel

from nightskill.log import get_logger
from nightskill.queue.base import TaskQueue

log = get_logger(__name__)

# Long tasks (a learning run) must not hit Hatchet's 60 s default timeout.
TIMEOUTS = {"learn_run": timedelta(hours=12), "generate_outputs": timedelta(hours=2)}


class Payload(BaseModel):
    data: dict[str, Any] = {}


def _load_token() -> None:
    if os.environ.get("HATCHET_CLIENT_TOKEN"):
        return
    path = os.environ.get("HATCHET_CLIENT_TOKEN_FILE")
    if path and os.path.exists(path):
        os.environ["HATCHET_CLIENT_TOKEN"] = open(path).read().strip()
    os.environ.setdefault("HATCHET_CLIENT_TLS_STRATEGY", "none")


class HatchetQueue(TaskQueue):
    name = "hatchet"

    def __init__(self) -> None:
        _load_token()
        from hatchet_sdk import Hatchet

        self.hatchet = Hatchet()
        self.tasks: dict[str, Any] = {}
        from nightskill.queue.tasks import TASKS

        for task_name, fn in TASKS.items():
            self.tasks[task_name] = self._register(task_name, fn)

    def _register(self, task_name: str, fn: Any) -> Any:
        async def handler(input: Payload, ctx: Any) -> dict[str, Any]:  # noqa: A002 - Hatchet's signature
            result = await fn(input.data)
            return {"result": result if isinstance(result, dict) else {"value": str(result)}}

        handler.__name__ = task_name
        return self.hatchet.task(
            name=f"nightskill_{task_name}",
            input_validator=Payload,
            execution_timeout=TIMEOUTS.get(task_name, timedelta(minutes=20)),
            schedule_timeout=timedelta(hours=1),
            retries=0,
        )(handler)

    async def enqueue(self, task: str, payload: dict[str, Any]) -> str:
        ref = await self.tasks[task].aio_run(Payload(data=payload), wait_for_result=False)
        run_id = getattr(ref, "workflow_run_id", None) or getattr(ref, "run_id", None) or str(ref)
        log.info("task_enqueued", backend="hatchet", task=task, task_run=str(run_id))
        return str(run_id)

    def run_worker(self) -> None:
        worker = self.hatchet.worker("nightskill-worker", slots=32, workflows=list(self.tasks.values()))
        worker.start()
