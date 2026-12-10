"""TaskQueue: one interface for background work, three backends.

* `hatchet` (default): durable tasks and fan-out on Hatchet (lite in compose).
* `celery`: the alternative, with Redis as broker.
* `inline`: asyncio tasks in the current process (tests, single process dev).

Select with NIGHTSKILL_QUEUE_BACKEND. Every task is an async function that
takes a JSON payload; they are registered in `nightskill.queue.tasks`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from nightskill.config import get_settings


class TaskQueue(ABC):
    name = "base"

    @abstractmethod
    async def enqueue(self, task: str, payload: dict[str, Any]) -> str:
        """Schedule a task, return an id. Never waits for the task."""

    @abstractmethod
    def run_worker(self) -> None:
        """Block and execute tasks (the `nightskill worker` process)."""


_queue: TaskQueue | None = None


def get_queue(backend: str | None = None) -> TaskQueue:
    global _queue
    backend = backend or get_settings().queue_backend
    if _queue is not None and _queue.name == backend:
        return _queue
    if backend == "hatchet":
        from nightskill.queue.hatchet_backend import HatchetQueue

        _queue = HatchetQueue()
    elif backend == "celery":
        from nightskill.queue.celery_backend import CeleryQueue

        _queue = CeleryQueue()
    elif backend == "inline":
        from nightskill.queue.inline import InlineQueue

        _queue = InlineQueue()
    else:
        raise ValueError(f"Unknown queue backend '{backend}' (hatchet | celery | inline)")
    return _queue


def set_queue(queue: TaskQueue | None) -> None:
    global _queue
    _queue = queue
