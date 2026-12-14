"""Run events: persisted in Postgres (for the replay timeline) and fanned out
over Redis pub/sub (for the live WebSocket feed)."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

import redis.asyncio as aioredis
from sqlalchemy import insert

from nightskill.config import get_settings
from nightskill.db.engine import get_engine
from nightskill.db.tables import events
from nightskill.log import get_logger

log = get_logger(__name__)

_redis: dict[int, aioredis.Redis] = {}
_local_listeners: list[Callable[[dict[str, Any]], Awaitable[None] | None]] = []


def channel(run_id: str) -> str:
    return f"nightskill:run:{run_id}:events"


GLOBAL_CHANNEL = "nightskill:events"


# One in-memory server for every `fakeredis://` client of this process (lite mode, see nightskill/lite.py):
# the clients are per event loop, the data and the pub/sub channels are shared.
_fake_server = None


def make_redis(url: str) -> aioredis.Redis:
    """A Redis client for `url`. `fakeredis://` is an in-process Redis (pip install "nightskill[lite]")."""
    if url.startswith("fakeredis://"):
        global _fake_server
        try:
            import fakeredis
        except ImportError as exc:  # pragma: no cover - depends on the install
            raise RuntimeError('NIGHTSKILL_REDIS_URL=fakeredis:// needs fakeredis: pip install "nightskill[lite]"') from exc
        if _fake_server is None:
            _fake_server = fakeredis.FakeServer()
        return fakeredis.FakeAsyncRedis(server=_fake_server, decode_responses=True)
    return aioredis.from_url(url, decode_responses=True)


def get_redis() -> aioredis.Redis:
    loop_id = id(asyncio.get_running_loop())
    if loop_id not in _redis:
        _redis[loop_id] = make_redis(get_settings().redis_url)
    return _redis[loop_id]


def add_local_listener(fn: Callable[[dict[str, Any]], Awaitable[None] | None]) -> None:
    """In-process listeners, used by tests and the inline queue backend."""
    _local_listeners.append(fn)


def remove_local_listener(fn: Callable[[dict[str, Any]], Awaitable[None] | None]) -> None:
    if fn in _local_listeners:
        _local_listeners.remove(fn)


# Event types that are useful live but too chatty to store forever.
EPHEMERAL = {"heartbeat"}


async def emit(
    run_id: str | None,
    type: str,
    payload: dict[str, Any] | None = None,
    *,
    agent_id: str | None = None,
    group_id: str | None = None,
    persist: bool = True,
) -> dict[str, Any]:
    # Make the payload plain JSON (datetimes, Decimals ...) so it persists and replays the same way.
    payload = json.loads(json.dumps(payload or {}, default=str))
    event = {
        "run_id": run_id,
        "type": type,
        "agent_id": agent_id,
        "group_id": group_id,
        "payload": payload,
        "ts": datetime.now(timezone.utc).isoformat(),
    }
    if persist and type not in EPHEMERAL:
        try:
            async with get_engine().begin() as conn:
                res = await conn.execute(
                    insert(events)
                    .values(run_id=run_id, type=type, agent_id=agent_id, group_id=group_id, payload=payload)
                    .returning(events.c.id)
                )
                event["id"] = res.scalar_one()
        except Exception as exc:  # noqa: BLE001 - never let telemetry kill an agent
            log.warning("event_persist_failed", error=str(exc), type=type)
    try:
        data = json.dumps(event, default=str)
        r = get_redis()
        if run_id:
            await r.publish(channel(run_id), data)
        await r.publish(GLOBAL_CHANNEL, data)
    except Exception as exc:  # noqa: BLE001
        log.debug("event_publish_failed", error=str(exc))
    for fn in list(_local_listeners):
        try:
            res = fn(event)
            if asyncio.iscoroutine(res):
                await res
        except Exception:  # noqa: BLE001
            pass
    return event
