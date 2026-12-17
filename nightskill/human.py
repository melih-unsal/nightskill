"""Questions a run asks you while it runs: a site's login, a 2FA code.

    answer = await ask(run_id, "otp", {"host": "app.example", "prompt": "We sent a code to your phone"})

`ask` emits an `input_needed` event (the control room shows a dialog, lite mode asks in the terminal), marks the
run as paused for input, and waits for `answer`, which the API calls when you reply. It returns your answer, or
None when you chose to skip, the wait ran out, or the run was stopped (StopRequested).

Answers can hold secrets (a password, a code). They are kept only until the run reads them: in Redis for at most
ten minutes (the API and the worker are separate processes), or in this process when there is no Redis. Events
say a question was answered, never what the answer was.
"""

from __future__ import annotations

import asyncio
import json
import secrets
import time
from typing import Any

from nightskill.events import emit, get_redis
from nightskill.log import get_logger

log = get_logger(__name__)

ANSWER_TTL_S = 600
_pending: dict[str, dict[str, Any]] = {}  # run_id -> the open question (no Redis)
_answers: dict[str, dict[str, Any]] = {}  # request_id -> the answer (no Redis)


def _qkey(run_id: str) -> str:
    return f"nightskill:run:{run_id}:input"


def _akey(request_id: str) -> str:
    return f"nightskill:input:{request_id}"


async def pending(run_id: str) -> dict[str, Any] | None:
    """The question the run waits on, if any (the control room shows it again after a reload)."""
    try:
        raw = await get_redis().get(_qkey(run_id))
        if raw:
            return json.loads(raw)
    except Exception:  # noqa: BLE001
        pass
    return _pending.get(run_id)


async def answer(run_id: str, request_id: str, data: dict[str, Any]) -> bool:
    """Your reply to the open question. False when there is no such question (answered already, or gone)."""
    q = await pending(run_id)
    if not q or q.get("request_id") != request_id:
        return False
    _answers[request_id] = data
    try:
        await get_redis().set(_akey(request_id), json.dumps(data), ex=ANSWER_TTL_S)
    except Exception:  # noqa: BLE001
        pass
    return True


async def _take(request_id: str) -> dict[str, Any] | None:
    data = _answers.pop(request_id, None)
    try:
        r = get_redis()
        raw = await r.get(_akey(request_id))
        if raw:
            await r.delete(_akey(request_id))
            data = json.loads(raw)
    except Exception:  # noqa: BLE001
        pass
    return data


async def _clear(run_id: str) -> None:
    _pending.pop(run_id, None)
    try:
        await get_redis().delete(_qkey(run_id))
    except Exception:  # noqa: BLE001
        pass


async def ask(run_id: str, kind: str, payload: dict[str, Any], timeout_s: float = 900.0,
              agent_id: str | None = None) -> dict[str, Any] | None:
    from nightskill import control
    from nightskill.agents.orchestrator import set_run_status

    request_id = secrets.token_hex(8)
    q = {"request_id": request_id, "kind": kind, "asked_at": time.time(), **payload}
    _pending[run_id] = q
    try:
        await get_redis().set(_qkey(run_id), json.dumps(q), ex=int(timeout_s) + 60)
    except Exception:  # noqa: BLE001
        pass
    try:
        await set_run_status(run_id, "paused", pause_reason=kind)
    except Exception:  # noqa: BLE001 - no run row (a test, a command without the API)
        pass
    await emit(run_id, "input_needed", q, agent_id=agent_id)
    log.info("input_needed", run_id=run_id, kind=kind)
    got: dict[str, Any] | None = None
    try:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            got = await _take(request_id)
            if got is not None:
                break
            if (await control.get_state(run_id)).mode == "stopping":
                raise control.StopRequested()
            await asyncio.sleep(0.5)
    finally:
        await _clear(run_id)
        try:
            await set_run_status(run_id, "running", pause_reason=None)
        except Exception:  # noqa: BLE001
            pass
    action = (got or {}).get("action")
    await emit(run_id, "input_answered", {"request_id": request_id, "kind": kind,
                                          "answer": action or "no answer"}, agent_id=agent_id)
    if not got or action in (None, "skip"):
        return None
    return got
