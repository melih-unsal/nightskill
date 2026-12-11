"""L3: raw, append-only memory. Every observation, action and result.

Stored in Postgres (`memory_l3`) and mirrored as JSONL on disk
(`<data>/runs/<run>/l3.jsonl`). Screenshots and accessibility snapshots are
files referenced by path.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import and_, func, insert, select

from nightskill.config import get_settings
from nightskill.db.engine import get_engine
from nightskill.db.tables import memory_l3


def run_dir(run_id: str) -> Path:
    d = get_settings().runs_dir / run_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_screenshot(run_id: str, agent_id: str, step: int, png: bytes) -> str:
    d = run_dir(run_id) / "shots"
    d.mkdir(exist_ok=True)
    name = f"{agent_id}-{step:04d}.png"
    (d / name).write_bytes(png)
    return f"runs/{run_id}/shots/{name}"


def save_snapshot(run_id: str, state_hash: str, snapshot_json: str) -> str:
    d = run_dir(run_id) / "snapshots"
    d.mkdir(exist_ok=True)
    path = d / f"{state_hash}.json"
    if not path.exists():
        path.write_text(snapshot_json)
    return f"runs/{run_id}/snapshots/{state_hash}.json"


async def write(
    *,
    run_id: str,
    app: str,
    kind: str,
    text: str,
    agent_id: str | None = None,
    group_id: str | None = None,
    step: int | None = None,
    data: dict[str, Any] | None = None,
    state_hash: str | None = None,
    screenshot: str | None = None,
    snapshot: str | None = None,
) -> int:
    values = {
        "run_id": run_id,
        "app": app,
        "agent_id": agent_id,
        "group_id": group_id,
        "step": step,
        "kind": kind,
        "text": text[:4000],
        "data": data or {},
        "state_hash": state_hash,
        "screenshot": screenshot,
        "snapshot": snapshot,
    }
    async with get_engine().begin() as conn:
        l3_id = (await conn.execute(insert(memory_l3).values(**values).returning(memory_l3.c.id))).scalar_one()
    line = {"id": l3_id, "ts": datetime.now(timezone.utc).isoformat(), **values}
    with (run_dir(run_id) / "l3.jsonl").open("a") as fh:
        fh.write(json.dumps(line, default=str) + "\n")
    return l3_id


async def unconsolidated_count(run_id: str | None = None) -> int:
    q = select(func.count()).select_from(memory_l3).where(and_(memory_l3.c.consolidated.is_(False), memory_l3.c.kind != "action"))
    if run_id:
        q = q.where(memory_l3.c.run_id == run_id)
    async with get_engine().connect() as conn:
        return int((await conn.execute(q)).scalar_one())
