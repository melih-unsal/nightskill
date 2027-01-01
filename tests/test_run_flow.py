"""A whole learning run on a fake calculator: plan -> parallel groups -> explorer loop -> generation -> done.

No sandbox, no model: the driver and the model are fakes. Checks the low-cost loop (LLM only for new
screens), the app graph, L3 memory, dangerous action handling and resuming after a crash.
"""

import asyncio
from contextlib import asynccontextmanager

import pytest
from sqlalchemy import func, select

from nightskill import control
from nightskill.agents import graph_store
from nightskill.agents import orchestrator as orch
from nightskill.agents import runs as R
from nightskill.agents.subagent import ExplorerDecision, GroupSummary, PlannedAction
from nightskill.db.engine import get_engine
from nightskill.db.tables import events, memory_l3, runs, task_groups
from nightskill.drivers.remote import SandboxError
from nightskill.drivers.base import Action, ActionResult, Element, Snapshot, UIDriver, resolve_selector
from nightskill.sandbox.pool import Slot

pytestmark = [pytest.mark.db]
KEYS = ["1", "2", "+", "=", "C", "Quit"]


class FakeCalculator(UIDriver):
    name = "fake"

    def __init__(self) -> None:
        self.display = "0"
        self.expr = ""
        self.clicks: list[str] = []
        self.quit_pressed = False

    async def launch(self, app):  # noqa: ANN001, ARG002
        self.display, self.expr = "0", ""

    async def snapshot(self) -> Snapshot:
        els = [Element(id=f"e{i}", role="push button", name=k, actions=["click"], path=f"0.{i}", bbox=(10 + 40 * i, 100, 30, 30))
               for i, k in enumerate(KEYS)]
        els.append(Element(id="d", role="label", value=self.display, path="0.9"))
        return Snapshot(app="calculator", driver="fake", window_title="Calculator", windows=["Calculator"], elements=els,
                        texts=[self.display])

    async def act(self, action: Action) -> ActionResult:
        snap = await self.snapshot()
        el = snap.by_id(action.element_id) if action.element_id else resolve_selector(snap.elements, action.selector or {})
        if action.kind == "key":
            return ActionResult(ok=True)
        if el is None:
            return ActionResult(ok=False, error="element not found")
        self.clicks.append(el.name)
        if el.name == "Quit":
            self.quit_pressed = True
        elif el.name == "C":
            self.expr, self.display = "", "0"
        elif el.name == "=":
            self.display = str(eval(self.expr or "0"))  # noqa: S307 - test fake
            self.expr = ""
        else:
            self.expr += el.name
            self.display = self.expr
        return ActionResult(ok=True, target=el, point=el.center)

    async def screenshot(self) -> bytes:
        return b"\x89PNG fake"

    async def reset(self, hard: bool = False) -> None:  # noqa: ARG002
        await self.launch({})


class FakePool:
    def __init__(self) -> None:
        self.drivers: list[FakeCalculator] = []
        self.max_seen = 0
        self.active = 0

    @asynccontextmanager
    async def acquire(self, *, run_id, agent_id, group_id=None, platform="linux"):  # noqa: ANN001, ARG002
        self.active += 1
        self.max_seen = max(self.max_seen, self.active)
        d = FakeCalculator()
        self.drivers.append(d)
        try:
            yield Slot(name=f"slot{len(self.drivers)}", index=1, api_url="http://fake", vnc_url="http://fake/vnc"), d
        finally:
            self.active -= 1


def explorer_answer(messages, schema):  # noqa: ANN001
    if schema is GroupSummary:
        return GroupSummary(summary="1 + 2 = 3 works; Quit is dangerous.", learned=["'=' evaluates"])
    return ExplorerDecision(
        state_name="Calculator main", state_summary="Digits, plus and equals.",
        dangerous=[{"element_id": "e5", "reason": "Quit closes the app"}],
        plan=[PlannedAction(tool="click", element_id=e, reason=r) for e, r in
              (("e0", "digit"), ("e2", "plus"), ("e1", "digit"), ("e3", "evaluate"), ("e5", "try quit"))]
        + [PlannedAction(tool="finish", reason="learned addition")],
        skill_candidates=[{"name": "add", "description": "Add two numbers", "params": ["a", "b"], "steps": ["a", "+", "b", "="]}],
    )


def plans():
    n = {"i": 0}

    def answer(messages, schema):  # noqa: ANN001, ARG001
        n["i"] += 1
        if n["i"] > 1:
            return orch.Plan(rationale="enough", done=True)
        return orch.Plan(rationale="two independent groups", groups=[
            orch.GroupPlan(key="A", title="Addition", objective="Learn addition", tools=["click", "key"], max_steps=10),
            orch.GroupPlan(key="B", title="Clear", objective="Learn the clear key", tools=["click"], max_steps=10),
            orch.GroupPlan(key="C", title="Check", objective="Re-check after A", tools=["click"], max_steps=6, depends_on=["A"]),
        ])
    return answer


@pytest.fixture
def fake_world(db, fake_llm, monkeypatch):
    pool = FakePool()
    monkeypatch.setattr(orch, "get_pool", lambda: pool)
    monkeypatch.setattr("nightskill.settings_action_delay", 0, raising=False)
    import nightskill.generation.pipeline as pipeline

    async def fake_generate(run_id, app_name, only=None, e2e=None):  # noqa: ANN001, ARG001
        return {"verified": 1, "failed": 0, "tools": [{"name": "calculator_add", "status": "verified"}]}

    monkeypatch.setattr(pipeline, "generate_for_run", fake_generate)
    from nightskill.config import get_settings

    s = get_settings()
    monkeypatch.setattr(type(s), "action_delay_s", 0.0, raising=False)
    fake_llm.answers["orchestrator"] = plans()
    fake_llm.answers["explorer"] = explorer_answer
    return pool, fake_llm


async def test_full_run(fake_world):
    pool, llm = fake_world
    run = await R.create_run("calculator", budget_usd=0.2)
    res = await R.execute_run(run["id"])
    assert res == {"status": "done"}

    async with get_engine().connect() as conn:
        groups = [dict(r._mapping) for r in await conn.execute(select(task_groups).where(task_groups.c.run_id == run["id"]))]
        n_l3 = (await conn.execute(select(func.count()).select_from(memory_l3).where(memory_l3.c.run_id == run["id"]))).scalar_one()
        types = {r.type for r in await conn.execute(select(events.c.type).where(events.c.run_id == run["id"]))}
    assert {g["status"] for g in groups} == {"done"} and len(groups) == 3
    assert pool.max_seen <= 2  # NIGHTSKILL_MAX_PARALLEL_AGENTS
    assert n_l3 > 0
    assert {"plan", "observe", "decision", "action", "group_status", "run_status"} <= types

    # The agents computed 1+2 and never pressed the dangerous Quit button.
    first = pool.drivers[1]  # before the plan, the app is opened once to see whether it can be read
    assert not pool.drivers[0].clicks and first.clicks[:4] == ["1", "+", "2", "="] and not any(d.quit_pressed for d in pool.drivers)
    graph = await graph_store.export_graph("calculator")
    assert any(e["dangerous"] for e in graph["edges"])

    # Low-cost loop: the same screen is not sent to the model again and again.
    steps = sum(g["steps"] for g in groups)
    decisions = sum(g["result"].get("llm_calls", 0) for g in groups) - len(groups)  # minus one summary per group
    assert steps >= 4 and decisions < steps


async def test_pause_crash_and_resume_from_checkpoint(fake_world):
    pool, llm = fake_world
    llm.answers["orchestrator"] = plans()
    run = await R.create_run("calculator", budget_usd=0.2)
    await control.set_mode(run["id"], "paused", reason="user")  # agents block at their first safe point

    task = asyncio.create_task(R.execute_run(run["id"]))
    for _ in range(100):
        await asyncio.sleep(0.05)
        async with get_engine().connect() as conn:
            if (await conn.execute(select(func.count()).select_from(task_groups).where(task_groups.c.run_id == run["id"]))).scalar_one():
                break
    async def wait_paused(n: int) -> None:
        for _ in range(200):
            await asyncio.sleep(0.05)
            async with get_engine().connect() as conn:
                if (await conn.execute(select(func.count()).select_from(events).where(
                        events.c.run_id == run["id"], events.c.type == "agent_paused"))).scalar_one() >= n:
                    return
        raise AssertionError("no agent reached its safe point")

    # The first stop is before the app launches. One step later the agent has observed, decided and
    # is blocked inside `act`: its graph checkpoint then resumes straight into act, in a new process
    # that has not looked at the relaunched app yet.
    await wait_paused(1)
    await control.step(run["id"])
    in_act = False
    for _ in range(200):
        await asyncio.sleep(0.05)
        async with get_engine().connect() as conn:
            gids = [r.id for r in await conn.execute(select(task_groups.c.id).where(task_groups.c.run_id == run["id"]))]
        async with R.checkpointer() as saver:
            explorer = orch.build_explorer().compile(checkpointer=saver)
            for gid in gids:
                st = await explorer.aget_state({"configurable": {"thread_id": f"{run['id']}:{gid}"}})
                in_act = in_act or st.next == ("act",)
        if in_act:
            break
    assert in_act, "no agent got to act"
    await asyncio.sleep(0.3)
    task.cancel()  # the worker process dies
    with pytest.raises(asyncio.CancelledError):
        await task

    async with R.checkpointer() as saver:
        graph = orch.build_graph().compile(checkpointer=saver)
        snap = await graph.aget_state({"configurable": {"thread_id": f"run:{run['id']}"}})
        assert snap.next == ("dispatch",)  # the plan survived the crash

    await control.set_mode(run["id"], "running")
    assert await R.execute_run(run["id"]) == {"status": "done"}
    async with get_engine().connect() as conn:
        statuses = {r.status for r in await conn.execute(select(task_groups.c.status).where(task_groups.c.run_id == run["id"]))}
    assert statuses == {"done"}
    assert [c for c in llm.calls if c == "orchestrator"].count("orchestrator") >= 2
    async with get_engine().connect() as conn:
        skipped = (await conn.execute(select(func.count()).select_from(events).where(
            events.c.run_id == run["id"], events.c.type == "observe_skipped"))).scalar_one()
    assert skipped >= 1  # the stale planned action was dropped, the agent looked at the app again


async def test_stop(fake_world):
    run = await R.create_run("calculator", budget_usd=0.2)
    await control.set_mode(run["id"], "stopping", reason="user")
    assert (await R.execute_run(run["id"]))["status"] == "stopped"


@pytest.mark.parametrize("good_starts", [0, 1])
async def test_run_fails_fast_when_the_app_cannot_start(fake_world, monkeypatch, good_starts):
    # LibreOffice picked from the UI but not built into the desktop image: the first look says so, and nothing is planned.
    # An app that started for the first look and not again: every group fails to launch. The run must end with that reason
    # after one plan, not re-plan and spend budget on it.
    pool, llm = fake_world
    starts = []

    async def broken_launch(self, app):  # noqa: ANN001, ARG001
        starts.append(1)
        if len(starts) <= good_starts:
            return None
        raise SandboxError("/launch failed (500): RuntimeError: App 'calculator' could not be started: "
                                "`localc` exited with code 127: bash: localc: command not found")

    monkeypatch.setattr(FakeCalculator, "launch", broken_launch)
    llm.answers["orchestrator"] = lambda messages, schema: orch.Plan(rationale="explore", groups=[  # noqa: ARG005
        orch.GroupPlan(key="A", title="Cells", objective="Learn cells", tools=["click"], max_steps=5),
        orch.GroupPlan(key="B", title="Menus", objective="Learn menus", tools=["click"], max_steps=5),
    ])
    run = await R.create_run("calculator", budget_usd=0.2)
    with pytest.raises(orch.AppLaunchError, match="command not found"):
        await R.execute_run(run["id"])
    async with get_engine().connect() as conn:
        status = (await conn.execute(select(runs.c.status, runs.c.error).where(runs.c.id == run["id"]))).one()
        results = [r.result for r in await conn.execute(select(task_groups.c.result).where(task_groups.c.run_id == run["id"]))]
    assert status.status == "failed" and "could not start 'calculator'" in status.error
    assert len(results) == 2 * good_starts and all("command not found" in r["summary"] for r in results)
    assert llm.calls.count("orchestrator") == good_starts


def test_group_keys_stay_short_when_the_model_reuses_a_key():
    from nightskill.agents.orchestrator import unique_key

    taken: set[str] = set()
    for _ in range(12):  # a long run: the model calls every new group "A"
        taken.add(unique_key("A", taken))
    assert "A" in taken and "A12" in taken and all(len(k) <= 8 for k in taken)
    assert unique_key("A''", {"A"}) == "A2" and unique_key("", set()) == "A"


async def test_the_planner_gets_the_goal_the_run_was_started_with(fake_world):
    _, llm = fake_world
    seen: list[str] = []

    def answer(messages, schema):  # noqa: ANN001, ARG001
        seen.append(" ".join(str(m.content) for m in messages))
        return orch.Plan(rationale="enough", done=True)

    llm.answers["orchestrator"] = answer
    run = await R.create_run("calculator", budget_usd=0.2, goal="Only learn the percent key")
    await R.execute_run(run["id"])
    assert seen and "Only learn the percent key" in seen[0]
