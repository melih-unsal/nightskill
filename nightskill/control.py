"""Player-style run control: pause, resume, step, stop and speed.

State lives in Redis so the API (which receives button clicks) and the worker
(which runs agents) share it. Every sub-agent calls `checkpoint()` between
actions; that is the "safe point" where pause, step and stop take effect.
If Redis is not reachable (unit tests, inline mode) an in-process dict is used.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import asdict, dataclass
from typing import Any

from nightskill.events import emit, get_redis
from nightskill.log import get_logger

log = get_logger(__name__)

MODES = ("running", "paused", "stopping")
_memory: dict[str, dict[str, Any]] = {}


class StopRequested(Exception):
    """Raised at a safe point when the user pressed stop."""


@dataclass
class ControlState:
    mode: str = "running"
    step_seq: int = 0  # incremented each time the user presses "step"
    speed: float = 1.0  # 0.25 .. 4, scales the delay between actions
    reason: str | None = None
    wrap_up: bool = False  # the user chose to stop exploring: agents finish, then the tools are generated


def _key(run_id: str) -> str:
    return f"nightskill:run:{run_id}:control"


async def get_state(run_id: str) -> ControlState:
    try:
        raw = await get_redis().get(_key(run_id))
        if raw:
            return ControlState(**json.loads(raw))
        return ControlState()
    except Exception:  # noqa: BLE001
        return ControlState(**_memory.get(run_id, {}))


async def _save(run_id: str, state: ControlState) -> None:
    _memory[run_id] = asdict(state)
    try:
        await get_redis().set(_key(run_id), json.dumps(asdict(state)), ex=7 * 24 * 3600)
    except Exception:  # noqa: BLE001
        pass


async def set_mode(run_id: str, mode: str, reason: str | None = None) -> ControlState:
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    state = await get_state(run_id)
    state.mode, state.reason = mode, reason
    await _save(run_id, state)
    await emit(run_id, "control", {"mode": mode, "reason": reason, "speed": state.speed})
    log.info("run_control", run_id=run_id, mode=mode, reason=reason)
    return state


async def step(run_id: str) -> ControlState:
    """Let every paused agent perform exactly one action, then pause again."""
    state = await get_state(run_id)
    state.mode = "paused"
    state.step_seq += 1
    state.reason = "step"
    await _save(run_id, state)
    await emit(run_id, "control", {"mode": "paused", "reason": "step", "step_seq": state.step_seq})
    return state


async def set_speed(run_id: str, speed: float) -> ControlState:
    state = await get_state(run_id)
    state.speed = max(0.25, min(float(speed), 4.0))
    await _save(run_id, state)
    await emit(run_id, "control", {"mode": state.mode, "speed": state.speed})
    return state


async def wrap_up(run_id: str) -> ControlState:
    """Stop exploring, keep what was learned: agents finish their groups and the run generates its tools."""
    state = await get_state(run_id)
    state.mode, state.reason, state.wrap_up = "running", "wrap_up", True
    await _save(run_id, state)
    await emit(run_id, "control", {"mode": "running", "reason": "wrap_up", "speed": state.speed})
    log.info("run_control", run_id=run_id, mode="running", reason="wrap_up")
    return state


async def wrapping_up(run_id: str) -> bool:
    return (await get_state(run_id)).wrap_up


async def reset(run_id: str) -> None:
    await _save(run_id, ControlState())


class AgentGate:
    """Per-agent view of the control state. Remembers which steps it consumed."""

    def __init__(self, run_id: str, agent_id: str, poll_s: float = 0.4) -> None:
        self.run_id = run_id
        self.agent_id = agent_id
        self.poll_s = poll_s
        self._seen_step: int | None = None
        self._announced_pause = False

    async def checkpoint(self) -> float:
        """Block while paused. Returns the speed multiplier. Raises StopRequested."""
        while True:
            state = await get_state(self.run_id)
            if self._seen_step is None:
                self._seen_step = state.step_seq
            if state.mode == "stopping":
                raise StopRequested()
            if state.mode == "running":
                self._seen_step = state.step_seq
                self._announced_pause = False
                return state.speed
            # Paused. A new step press lets exactly one action through.
            if state.step_seq > self._seen_step:
                self._seen_step = state.step_seq
                return state.speed
            if not self._announced_pause:
                self._announced_pause = True
                await emit(self.run_id, "agent_paused", {"reason": state.reason}, agent_id=self.agent_id)
            await asyncio.sleep(self.poll_s)
