"""Celery backend (alternative): Redis broker, thread pool, one event loop per task."""

from __future__ import annotations

import asyncio
from typing import Any

from nightskill.config import get_settings
from nightskill.log import get_logger
from nightskill.queue.base import TaskQueue

log = get_logger(__name__)


class CeleryQueue(TaskQueue):
    name = "celery"

    def __init__(self) -> None:
        from celery import Celery

        url = get_settings().redis_url
        self.app = Celery("nightskill", broker=url, backend=url)
        self.app.conf.update(
            task_acks_late=True,
            worker_prefetch_multiplier=1,
            task_time_limit=12 * 3600,
            broker_connection_retry_on_startup=True,
        )
        from nightskill.queue.tasks import TASKS

        for task_name, fn in TASKS.items():
            self._register(task_name, fn)

    def _register(self, task_name: str, fn: Any) -> None:
        @self.app.task(name=f"nightskill.{task_name}")
        def _task(payload: dict[str, Any]) -> Any:
            return asyncio.run(fn(payload))

    async def enqueue(self, task: str, payload: dict[str, Any]) -> str:
        res = await asyncio.to_thread(self.app.send_task, f"nightskill.{task}", args=[payload])
        log.info("task_enqueued", backend="celery", task=task, task_run=res.id)
        return res.id

    def run_worker(self) -> None:
        self.app.worker_main(["worker", "--loglevel=INFO", "--pool=threads", "--concurrency=8", "-n", "nightskill@%h"])
