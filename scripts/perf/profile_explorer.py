"""Profile one explorer group on a real app and say where the time goes.

Runs nightskill's real explorer graph (sandbox driver, state hashing, app graph, todo list,
L3 memory, events, Postgres checkpoints) for one task group and times every operation on
the way. Two modes:

    --llm real   the configured model is called, as in a normal run (needs a provider key)
    --llm stub   the model call returns an empty decision at once, so the agent works through
                 its todo list. Everything else is real. Use it to measure the machinery around
                 the model; the prompt each call would have sent is measured and reported.

Needs Postgres, Redis and the desktop sandbox (`docker compose up -d postgres redis desktop`)
and the app in config/apps.yaml or data/apps.user.yaml.

    python scripts/perf/profile_explorer.py drawio --steps 60 --llm stub --fresh --out perf/drawio.json
"""

from __future__ import annotations

import argparse
import asyncio
import functools
import json
import statistics
import time
import uuid
from collections import defaultdict
from pathlib import Path
from typing import Any

from sqlalchemy import insert

SAMPLES: list[dict[str, Any]] = []
PROMPTS: list[dict[str, Any]] = []
_t0 = time.perf_counter()


def _record(name: str, start: float, extra: dict[str, Any] | None = None) -> None:
    SAMPLES.append({"op": name, "t": round(start - _t0, 4), "ms": round((time.perf_counter() - start) * 1000, 2), **(extra or {})})


def timed(name: str, fn: Any) -> Any:
    if asyncio.iscoroutinefunction(fn):
        @functools.wraps(fn)
        async def wrapper(*a: Any, **kw: Any) -> Any:
            start = time.perf_counter()
            try:
                return await fn(*a, **kw)
            finally:
                _record(name, start)
    else:
        @functools.wraps(fn)
        def wrapper(*a: Any, **kw: Any) -> Any:
            start = time.perf_counter()
            try:
                return fn(*a, **kw)
            finally:
                _record(name, start)
    return wrapper


def patch(obj: Any, attr: str, name: str) -> None:
    setattr(obj, attr, timed(name, getattr(obj, attr)))


def instrument(llm_mode: str) -> None:
    from langchain_core.messages import AIMessage
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

    from nightskill.agents import graph_store, subagent, todo
    from nightskill.drivers.remote import RemoteDriver
    from nightskill.memory import l3
    from nightskill.memory.l1 import MemoryManager

    for m in ("snapshot", "screenshot", "act", "launch", "reset"):
        patch(RemoteDriver, m, f"driver.{m}")
    for m in ("get_state", "upsert_state", "near_state", "add_edge", "edges_from", "label_state",
              "mark_dangerous", "path_to_frontier", "path_to_states", "all_states", "all_edges"):
        patch(graph_store, m, f"graph.{m}")
    for m in ("done_keys", "remember"):
        patch(todo, m, f"todo.{m}")
    for m in ("write", "save_screenshot", "save_snapshot"):
        patch(l3, m, f"l3.{m}")
    for m in ("structure", "hash_of", "volatile_view", "emit", "render_l0", "_known_text", "_group_cost"):
        patch(subagent, m, f"agent.{m}")
    patch(MemoryManager, "load", "memory.l1_load")
    patch(AsyncPostgresSaver, "aput", "checkpoint.aput")
    patch(AsyncPostgresSaver, "aput_writes", "checkpoint.aput_writes")
    for node in ("observe", "decide", "act", "finish"):
        patch(subagent, node, f"node.{node}")

    class _Sleep:  # the pacing delay before every action (settings.action_delay_s)
        def __getattr__(self, item: str) -> Any:
            return getattr(asyncio, item)

        @staticmethod
        async def sleep(s: float) -> None:
            start = time.perf_counter()
            await asyncio.sleep(s)
            _record("act.pacing_sleep", start)

    subagent.asyncio = _Sleep()

    real_invoke = subagent.invoke

    async def invoke(ctx: Any, messages: Any, **kw: Any) -> Any:
        chars = sum(len(str(m.content)) for m in messages)
        start = time.perf_counter()
        if llm_mode == "real":
            try:
                return await real_invoke(ctx, messages, **kw)
            finally:
                _record("llm.invoke", start, {"chars": chars})
                PROMPTS.append({"role": ctx.role, "chars": chars, "ms": SAMPLES[-1]["ms"]})
        _record("llm.stub", start, {"chars": chars})
        PROMPTS.append({"role": ctx.role, "chars": chars, "ms": 0})
        schema = kw.get("schema")
        if schema is subagent.ExplorerDecision:
            return AIMessage(content=""), subagent.ExplorerDecision(state_name="(stub)", state_summary="", plan=[])
        return AIMessage(content=""), None

    subagent.invoke = invoke


async def main(args: argparse.Namespace) -> dict[str, Any]:
    from nightskill.agents import orchestrator, runs
    from nightskill.agents.tools import DEFAULT_TOOLS
    from nightskill.config import get_app
    from nightskill.db.engine import get_engine, init_db
    from nightskill.db.tables import task_groups

    instrument(args.llm)
    await init_db()
    if args.fresh:  # forget the app graph and todo list of earlier runs: measure a first visit
        from sqlalchemy import delete

        from nightskill.db.tables import app_edges, app_states, app_todo

        async with get_engine().begin() as conn:
            for t in (app_edges, app_states, app_todo):
                await conn.execute(delete(t).where(t.c.app == args.app))
    spec = get_app(args.app)
    run = await runs.create_run(args.app, budget_usd=args.budget)
    group = {
        "id": f"{run['id']}-g{uuid.uuid4().hex[:4]}", "key": "A", "title": "Profile",
        "objective": args.objective or spec["goal"].strip(), "tools": list(DEFAULT_TOOLS),
        "budget": {"max_steps": args.steps, "max_usd": args.budget}, "depends_on": [], "targets": [],
    }
    async with get_engine().begin() as conn:
        await conn.execute(insert(task_groups).values(run_id=run["id"], status="pending", **group))
    started = time.perf_counter()
    async with runs.checkpointer() as saver:
        result = await orchestrator._run_group(run["id"], spec, group, saver)
    wall = time.perf_counter() - started
    return {"app": args.app, "run_id": run["id"], "llm": args.llm, "steps": result.get("steps"),
            "finish_reason": result.get("finish_reason"), "states_seen": result.get("states_seen"),
            "todo_done": result.get("todo_done"), "wall_s": round(wall, 2)}


def summarize(meta: dict[str, Any]) -> dict[str, Any]:
    by: dict[str, list[float]] = defaultdict(list)
    for s in SAMPLES:
        by[s["op"]].append(s["ms"])
    wall_ms = meta["wall_s"] * 1000
    table = []
    for op, xs in sorted(by.items(), key=lambda kv: -sum(kv[1])):
        xs_sorted = sorted(xs)
        table.append({
            "op": op, "n": len(xs), "total_s": round(sum(xs) / 1000, 2), "share": round(sum(xs) / wall_ms, 3),
            "mean_ms": round(statistics.fmean(xs), 1), "p50_ms": round(xs_sorted[len(xs) // 2], 1),
            "p95_ms": round(xs_sorted[min(len(xs) - 1, int(len(xs) * 0.95))], 1), "max_ms": round(max(xs), 1),
        })
    steps = max(1, meta.get("steps") or 1)
    explorer = [p for p in PROMPTS if p["role"] == "explorer"]
    return {**meta, "ms_per_step": round(wall_ms / steps, 1), "ops": table,
            "llm_calls": len(PROMPTS), "explorer_prompt_chars": [p["chars"] for p in explorer]}


def cli() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("app")
    ap.add_argument("--steps", type=int, default=60)
    ap.add_argument("--budget", type=float, default=0.25)
    ap.add_argument("--llm", choices=["stub", "real"], default="stub")
    ap.add_argument("--objective", default="")
    ap.add_argument("--fresh", action="store_true", help="clear the app graph and todo list of earlier runs first")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    meta = asyncio.run(main(args))
    report = summarize(meta)
    print(json.dumps({k: v for k, v in report.items() if k != "ops"}, indent=1))
    print(f"\n{'operation':28} {'n':>5} {'total s':>8} {'share':>6} {'mean':>8} {'p50':>8} {'p95':>8} {'max':>8}")
    for r in report["ops"]:
        print(f"{r['op']:28} {r['n']:5} {r['total_s']:8.2f} {r['share']:6.1%} {r['mean_ms']:8.1f} {r['p50_ms']:8.1f} "
              f"{r['p95_ms']:8.1f} {r['max_ms']:8.1f}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps({**report, "samples": SAMPLES, "prompts": PROMPTS}, indent=1))


if __name__ == "__main__":
    cli()
