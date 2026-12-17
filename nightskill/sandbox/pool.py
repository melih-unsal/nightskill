"""Sandbox pool: one isolated desktop slot per running sub-agent.

Slots are the X displays of the Linux desktop container (see docker/desktop),
plus any extra daemons listed in NIGHTSKILL_EXTRA_SLOTS, for example a Windows
VM or a Mac running `nightskill daemon`. Every daemon reports its platform. The
pool hands out a healthy, free slot of the app's platform, records who holds it
(shown in the UI so you can watch the right screen) and takes it back when the
agent finishes.
"""

from __future__ import annotations

import asyncio
import json
import time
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


NO_SLOT_TIMEOUT_S = 30.0


class NoSlotError(RuntimeError):
    pass


@dataclass
class Slot:
    name: str
    index: int
    api_url: str
    vnc_url: str  # empty for host daemons: the UI shows their screenshots instead
    platform: str = "linux"


def parse_extra_slots(spec: str, start: int = 100) -> list[Slot]:
    """'win1=http://host:7101,mac1=http://mac.local:7101' -> slots (platform comes from /health)."""
    out = []
    for i, item in enumerate(x.strip() for x in (spec or "").split(",") if x.strip()):
        name, _, url = item.partition("=")
        if not url:
            name, url = f"host{i + 1}", name
        out.append(Slot(name.strip(), start + i, url.strip().rstrip("/"), "", "unknown"))
    return out


def configured_slots() -> list[Slot]:
    s = get_settings()
    out = []
    for i in range(1, s.desktop_slots + 1):
        vnc = (
            f"http://{s.public_host}:{s.sandbox_vnc_base_port + i}/vnc.html?autoconnect=true&resize=scale"
            "&view_only=true&reconnect=true&reconnect_delay=1000&show_dot=true"
        )
        out.append(Slot(f"slot{i}", i, f"http://{s.sandbox_host}:{s.sandbox_api_base_port + i}", vnc))
    return out + parse_extra_slots(s.extra_slots)


async def slot_info(slot: Slot) -> dict[str, Any] | None:
    """The daemon's /health answer, or None when it is down. Updates `slot.platform`."""
    token = get_settings().daemon_token
    try:
        async with httpx.AsyncClient(timeout=2, headers={"X-Nightskill-Token": token} if token else None) as c:
            r = await c.get(slot.api_url + "/health")
            if r.status_code != 200:
                return None
            info = r.json()
            slot.platform = info.get("platform") or "linux"
            return info
    except Exception:  # noqa: BLE001
        return None


async def slot_health(slot: Slot) -> bool:
    return await slot_info(slot) is not None


def app_platform(app: dict[str, Any] | None) -> str:
    """"web" for web apps (a browser slot or the Linux desktop's browser runs them); desktop apps declare
    their platform (default linux)."""
    if not app:
        return "linux"
    if app.get("kind") == "web":
        return "web"
    return app.get("platform") or "linux"


def slot_serves(slot_platform: str, want: str) -> bool:
    """Can a slot that reports `slot_platform` run an app of platform `want`?

    A "web" slot (`nightskill daemon --web-only`, the lite mode's browser) runs web apps only. The
    Linux desktop slots run Linux apps and web apps (in their browser)."""
    return slot_platform == want or (want == "web" and slot_platform == "linux")


async def apps_availability(apps: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """For every app: can a connected slot of its platform start it? {name: {available, reason}}.

    Asks one healthy slot per platform (POST /check, which looks for the launch command's programs).
    The UI offers only available apps, and the API refuses runs of the others.
    """
    slots = configured_slots()
    infos = await asyncio.gather(*(slot_info(sl) for sl in slots))
    healthy = [sl for sl, info in zip(slots, infos) if info is not None]
    token = get_settings().daemon_token
    headers = {"X-Nightskill-Token": token} if token else None

    async def one(name: str, app: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        platform = app_platform(app)
        slot = next((sl for sl in healthy if slot_serves(sl.platform, platform)), None)
        if slot is None:
            hint = ("" if platform in ("linux", "web") else
                    f": run `nightskill daemon` on a {platform} machine and add it to NIGHTSKILL_EXTRA_SLOTS")
            what = "browser" if platform == "web" else platform
            return name, {"available": False, "reason": f"no {what} sandbox slot is running{hint}"}
        try:
            async with httpx.AsyncClient(timeout=5, headers=headers) as c:
                r = await c.post(slot.api_url + "/check", json={"app": {"name": name, **app}})
            if r.status_code == 404:  # an older daemon without /check: let the launch decide
                return name, {"available": True, "reason": ""}
            r.raise_for_status()
            res = r.json()
        except Exception as exc:  # noqa: BLE001
            return name, {"available": False, "reason": f"slot {slot.name} did not answer: {type(exc).__name__}"}
        if not res.get("available") and app.get("install_hint"):
            res["reason"] = f"{res['reason']}; {app['install_hint']}"
        return name, res

    return dict(await asyncio.gather(*(one(n, a) for n, a in apps.items())))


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
    async def acquire(
        self, *, run_id: str, agent_id: str, group_id: str | None = None, platform: str = "linux"
    ) -> AsyncIterator[tuple[Slot, RemoteDriver]]:
        slot = await self._take(platform)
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

    def has_free(self, platform: str = "linux") -> bool:
        """Whether a slot for `platform` is free now (acquire would not wait)."""
        return any(slot_serves(s.platform, platform) for s in self._free)

    async def _take(self, platform: str = "linux") -> Slot:
        started = time.monotonic()
        async with self._cond:
            while True:
                for slot in list(self._free):
                    if await slot_health(slot):
                        if not slot_serves(slot.platform, platform):
                            continue
                        self._free.remove(slot)
                        return slot
                    log.warning("sandbox_slot_unhealthy", slot=slot.name, url=slot.api_url)
                busy = any(slot_serves(s.platform, platform) for s in self.slots if s not in self._free)
                if not busy and time.monotonic() - started > NO_SLOT_TIMEOUT_S:
                    if platform == "web":
                        msg = ("no healthy slot for web apps: is the desktop service up (docker compose ps desktop), "
                               "or the lite mode's browser (nightskill learn URL --lite)?")
                    elif platform != "linux":
                        msg = (f"no healthy {platform} slot. Start `nightskill daemon` on a {platform} machine and add "
                               "it to NIGHTSKILL_EXTRA_SLOTS (see README, Operating systems).")
                    else:
                        msg = "no healthy Linux desktop slot: is the desktop service up? (docker compose ps desktop)"
                    raise NoSlotError(msg)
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
