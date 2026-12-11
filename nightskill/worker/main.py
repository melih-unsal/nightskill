"""The worker process: executes queue tasks (runs, dreaming jobs, generation).

Besides the queue worker it runs a small maintenance loop in a background
thread: a liveness file for the docker healthcheck, periodic L2 consolidation
of active runs (long runs dream while they work) and periodic L0 promotion.
"""

from __future__ import annotations

import asyncio
import threading
import time
from pathlib import Path

from nightskill.config import get_settings
from nightskill.log import configure_logging, get_logger

log = get_logger(__name__)
ALIVE = Path("/tmp/nightskill-worker.alive")
CONSOLIDATE_EVERY_S = 45
PROMOTE_EVERY_S = 600


async def _maintenance() -> None:
    from sqlalchemy import select

    from nightskill.agents.runs import recover_interrupted_runs
    from nightskill.db.engine import get_engine, init_db
    from nightskill.db.tables import runs
    from nightskill.memory.embeddings import get_embedder
    from nightskill.memory.l0 import seed_if_empty
    from nightskill.memory.l3 import unconsolidated_count
    from nightskill.queue.base import get_queue

    await init_db()
    await seed_if_empty()
    await recover_interrupted_runs()
    await asyncio.to_thread(get_embedder)  # download / load the embedding model once, early
    last_promote = time.time()
    while True:
        ALIVE.touch()
        try:
            async with get_engine().connect() as conn:
                active = [r.id for r in await conn.execute(select(runs.c.id).where(runs.c.status == "running"))]
            for run_id in active:
                if await unconsolidated_count(run_id) >= get_settings().l2_batch_size:
                    await get_queue().enqueue("consolidate_l2", {"run_id": run_id, "min_rows": get_settings().l2_batch_size})
            if time.time() - last_promote > PROMOTE_EVERY_S:
                last_promote = time.time()
                await get_queue().enqueue("promote_l0", {})
        except Exception as exc:  # noqa: BLE001
            log.warning("maintenance_error", error=str(exc)[:300])
        await asyncio.sleep(CONSOLIDATE_EVERY_S)


def _maintenance_thread() -> None:
    while True:
        try:
            asyncio.run(_maintenance())
        except Exception as exc:  # noqa: BLE001
            log.error("maintenance_crashed", error=str(exc)[:300])
            time.sleep(5)


def main() -> None:
    configure_logging("worker")
    from nightskill.queue.base import get_queue

    ALIVE.touch()
    threading.Thread(target=_maintenance_thread, name="maintenance", daemon=True).start()
    queue = get_queue()
    log.info("worker_started", backend=queue.name, parallel_agents=get_settings().max_parallel_agents)
    queue.run_worker()


if __name__ == "__main__":
    main()
