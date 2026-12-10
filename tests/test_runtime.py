"""Pause / resume / step / stop gate and the queue."""

import asyncio

import pytest

from nightskill import control
from nightskill.queue.base import get_queue, set_queue


async def test_gate_pause_step_resume_stop():
    run = "run-gate"
    await control.reset(run)
    gate = control.AgentGate(run, "a1", poll_s=0.02)
    assert await gate.checkpoint() == 1.0  # running: passes

    await control.set_mode(run, "paused", reason="user")
    blocked = asyncio.create_task(gate.checkpoint())
    await asyncio.sleep(0.1)
    assert not blocked.done()

    await control.step(run)  # exactly one action passes
    await asyncio.wait_for(blocked, 1)
    again = asyncio.create_task(gate.checkpoint())
    await asyncio.sleep(0.1)
    assert not again.done()

    await control.set_speed(run, 2.0)
    await control.set_mode(run, "running")
    assert await asyncio.wait_for(again, 1) == 2.0

    await control.set_mode(run, "stopping")
    with pytest.raises(control.StopRequested):
        await gate.checkpoint()
    with pytest.raises(ValueError):
        await control.set_mode(run, "flying")


async def test_inline_queue_runs_registered_tasks(monkeypatch):
    import nightskill.queue.tasks as tasks

    done = []

    async def fake(payload):
        done.append(payload)
        return {"ok": True}

    monkeypatch.setitem(tasks.TASKS, "promote_l0", fake)
    set_queue(None)
    q = get_queue("inline")
    tid = await q.enqueue("promote_l0", {"x": 1})
    assert tid.startswith("inline-")
    await q.drain()
    assert done == [{"x": 1}]
    set_queue(None)


def test_queue_backends_are_selectable():
    from nightskill.queue.celery_backend import CeleryQueue
    from nightskill.queue.hatchet_backend import HatchetQueue

    assert CeleryQueue.name == "celery" and HatchetQueue.name == "hatchet"
    with pytest.raises(ValueError):
        get_queue("kafka")
    from nightskill.queue.tasks import TASKS

    assert {"learn_run", "consolidate_l2", "promote_l0", "generate_outputs"} <= set(TASKS)
