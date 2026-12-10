"""Inline backend: runs tasks as asyncio tasks in the current event loop."""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

from nightskill.log import get_logger
from nightskill.queue.base import TaskQueue

log = get_logger(__name__)


class InlineQueue(TaskQueue):
    name = "inline"

    def __init__(self) -> None:
        self.tasks: dict[str, asyncio.Task] = {}

    async def enqueue(self, task: str, payload: dict[str, Any]) -> str:
        from nightskill.queue.tasks import TASKS

        tid = f"inline-{uuid.uuid4().hex[:10]}"
        fn = TASKS[task]

        async def runner() -> Any:
            try:
                return await fn(payload)
            except Exception as exc:  # noqa: BLE001
                log.exception("inline_task_failed", task=task, error=str(exc))
                return None
            finally:
                self.tasks.pop(tid, None)

        self.tasks[tid] = asyncio.create_task(runner(), name=f"{task}:{tid}")
        return tid

    async def drain(self, timeout: float = 300) -> None:
        """Wait for every queued task (tests)."""
        end = asyncio.get_running_loop().time() + timeout
        while self.tasks and asyncio.get_running_loop().time() < end:
            await asyncio.wait(list(self.tasks.values()), timeout=1)

    def run_worker(self) -> None:
        raise RuntimeError("The inline queue runs tasks inside the API process; no worker is needed.")
