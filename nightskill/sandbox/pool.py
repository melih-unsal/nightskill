"""Sandbox pool: one isolated desktop slot per running sub-agent.

Slots are the X displays of the desktop container (see docker/desktop). The
pool hands out a healthy, free slot, records who holds it (shown in the UI so
you can watch the right screen) and takes it back when the agent finishes.
"""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass
from typing import Any, AsyncIterator

import httpx

from nightskill.config import get_settings
from nightskill.drivers.remote import RemoteDriver
from nightskill.events import emit, get_redis
from nightskill.log import get_logger

log = get_logger(__name__)
REDIS_KEY = "nightskill:slots"


@dataclass
class Slot:
    name: str
    index: int
    api_url: str
    vnc_url: str


def configured_slots() -> list[Slot]:
    s = get_settings()
    out = []
    for i in range(1, s.desktop_slots + 1):
        vnc = (
            f"http://{s.public_host}:{s.sandbox_vnc_base_port + i}/vnc.html?autoconnect=true&resize=scale"
            "&view_only=true&reconnect=true&reconnect_delay=1000&show_dot=true"
        )
        out.append(Slot(f"slot{i}", i, f"http://{s.sandbox_host}:{s.sandbox_api_base_port + i}", vnc))
    return out


async def slot_health(slot: Slot) -> bool:
    try:
        async with httpx.AsyncClient(timeout=2) as c:
            r = await c.get(slot.api_url + "/health")
            return r.status_code == 200
    except Exception:  # noqa: BLE001
        return False


class SandboxPool:
    def __init__(self, slots: list[Slot] | None = None) -> None:
        self.slots = slots or configured_slots()
        self._free = list(self.slots)
        self._cond = asyncio.Condition()
        self.holders: dict[str, dict[str, Any]] = {}

    async def _publish(self) -> None:
        try:
            r = get_redis()
            await r.delete(REDIS_KEY)
            if self.holders:
                await r.hset(REDIS_KEY, mapping={k: json.dumps(v) for k, v in self.holders.items()})
        except Exception:  # noqa: BLE001
            pass

    @asynccontextmanager
    async def acquire(self, *, run_id: str, agent_id: str, group_id: str | None = None) -> AsyncIterator[tuple[Slot, RemoteDriver]]:
        slot = await self._take()
        info = {"run_id": run_id, "agent_id": agent_id, "group_id": group_id, **asdict(slot)}
        self.holders[slot.name] = info
        await self._publish()
        await emit(run_id, "slot", {"action": "acquire", **info}, agent_id=agent_id, group_id=group_id)
        driver = RemoteDriver(slot.api_url)
        try:
            yield slot, driver
        finally:
            await driver.close()
            self.holders.pop(slot.name, None)
            await self._publish()
            await emit(run_id, "slot", {"action": "release", **info}, agent_id=agent_id, group_id=group_id)
            async with self._cond:
                self._free.append(slot)
                self._cond.notify_all()

    async def _take(self) -> Slot:
        async with self._cond:
            while True:
                for slot in list(self._free):
                    if await slot_health(slot):
                        self._free.remove(slot)
                        return slot
                    log.warning("sandbox_slot_unhealthy", slot=slot.name, url=slot.api_url)
                try:  # wait for a release, or re-check health of free but unhealthy slots
                    await asyncio.wait_for(self._cond.wait(), timeout=3)
                except TimeoutError:
                    pass


_pool: SandboxPool | None = None


def get_pool() -> SandboxPool:
    global _pool
    if _pool is None:
        _pool = SandboxPool()
    return _pool


async def current_holders() -> dict[str, Any]:
    try:
        raw = await get_redis().hgetall(REDIS_KEY)
        return {k: json.loads(v) for k, v in raw.items()}
    except Exception:  # noqa: BLE001
        return {}
