"""App graph: states are nodes, actions are edges. Persisted in Postgres and
shared by every run and sub-agent, so knowledge from one run is reused by the next."""

from __future__ import annotations

from collections import deque
from typing import Any

from sqlalchemy import and_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from nightskill.agents.safety import edge_blocked
from nightskill.db.engine import get_engine
from nightskill.db.tables import app_edges, app_states


KEPT_CONTROLS = 150  # of one screen
DATA = ("table cell", "table row", "list item", "tree item")


def kept_controls(elements: list[Any]) -> list[str]:
    """The lines of a screen's controls that are kept, in their order. When there are too many, the cells and rows of
    its tables go first: behind a table of 200 cells the OK button of the open dialog was cut off, and a tool can only
    press what the screens show."""
    over = len(elements) - KEPT_CONTROLS
    out = []
    for e in reversed(elements):
        if over > 0 and e.role in DATA:
            over -= 1
            continue
        out.append(e.short())
    return out[::-1][:KEPT_CONTROLS]


async def get_state(app: str, h: str) -> dict[str, Any] | None:
    async with get_engine().connect() as conn:
        r = (await conn.execute(select(app_states).where(and_(app_states.c.app == app, app_states.c.hash == h)))).first()
    return dict(r._mapping) if r else None


async def upsert_state(app: str, h: str, *, window: str, elements: list[dict], run_id: str, screenshot: str | None,
                       structure: dict | None = None) -> bool:
    """Insert a state if new. Returns True when the state was never seen before."""
    stmt = (
        pg_insert(app_states)
        .values(app=app, hash=h, window=window, elements=elements, first_run=run_id, screenshot=screenshot, visits=1,
                structure=structure or {})
        .on_conflict_do_update(
            index_elements=[app_states.c.app, app_states.c.hash],
            set_={"visits": app_states.c.visits + 1},
        )
        .returning(app_states.c.visits)
    )
    async with get_engine().begin() as conn:
        visits = (await conn.execute(stmt)).scalar_one()
    return visits == 1


async def near_state(app: str, h: str, struct: dict) -> str | None:
    """A known screen that is the same place as this new one (web: same page, a few data made controls apart)."""
    from nightskill.drivers.statehash import near_same

    if await get_state(app, h) is not None:
        return None
    async with get_engine().connect() as conn:
        rows = await conn.execute(
            select(app_states.c.hash, app_states.c.structure)
            .where(app_states.c.app == app)
            .order_by(app_states.c.created_at)
        )
        for row in rows:
            if near_same(struct, row.structure or {}):
                return row.hash
    return None


async def label_state(
    app: str, h: str, *, name: str, description: str, priorities: list[dict] | None = None, dead_end: bool | None = None
) -> None:
    values: dict[str, Any] = {"name": name[:200], "description": description[:2000]}
    if priorities is not None:
        # Union with what other agents planned for this screen (used for frontier navigation).
        current = await get_state(app, h)
        merged = {p["action_key"]: p for p in (current or {}).get("priorities") or []}
        for p in priorities:
            merged.setdefault(p["action_key"], p)
        values["priorities"] = list(merged.values())[:80]
    if dead_end is not None:
        values["dead_end"] = dead_end
    async with get_engine().begin() as conn:
        await conn.execute(update(app_states).where(and_(app_states.c.app == app, app_states.c.hash == h)).values(**values))


async def add_edge(
    app: str,
    from_hash: str,
    to_hash: str,
    action: dict[str, Any],
    action_key: str,
    description: str,
    effect: dict[str, Any],
    run_id: str,
    dangerous: bool = False,
) -> None:
    stmt = (
        pg_insert(app_edges)
        .values(
            app=app,
            from_hash=from_hash,
            to_hash=to_hash,
            action_key=action_key,
            action=action,
            description=description[:500],
            effect=effect,
            dangerous=dangerous,
            last_run=run_id,
        )
        .on_conflict_do_update(
            index_elements=[app_edges.c.app, app_edges.c.from_hash, app_edges.c.action_key],
            set_={
                "count": app_edges.c.count + 1,
                **({"action": action} if action.get("picked") else {}),
                "to_hash": to_hash,
                "effect": effect,
                "description": description[:500],
                "last_run": run_id,
            },
        )
    )
    async with get_engine().begin() as conn:
        await conn.execute(stmt)


async def mark_dangerous(app: str, from_hash: str, action_key: str, action: dict[str, Any], reason: str, run_id: str) -> None:
    """Record a dangerous action without performing it (to_hash = '?')."""
    stmt = (
        pg_insert(app_edges)
        .values(
            app=app,
            from_hash=from_hash,
            to_hash="?",
            action_key=action_key,
            action=action,
            description=f"DANGEROUS, not performed: {reason}"[:500],
            effect={},
            dangerous=True,
            last_run=run_id,
            count=0,
        )
        .on_conflict_do_update(
            index_elements=[app_edges.c.app, app_edges.c.from_hash, app_edges.c.action_key],
            set_={"dangerous": True},
            # An action some agent already performed keeps its real description and effect.
            where=app_edges.c.to_hash == "?",
        )
    )
    async with get_engine().begin() as conn:
        await conn.execute(stmt)


async def edges_from(app: str, h: str) -> list[dict[str, Any]]:
    async with get_engine().connect() as conn:
        rows = await conn.execute(select(app_edges).where(and_(app_edges.c.app == app, app_edges.c.from_hash == h)))
        return [dict(r._mapping) for r in rows]


async def all_states(app: str) -> list[dict[str, Any]]:
    async with get_engine().connect() as conn:
        rows = await conn.execute(select(app_states).where(app_states.c.app == app).order_by(app_states.c.created_at))
        return [dict(r._mapping) for r in rows]


async def all_edges(app: str) -> list[dict[str, Any]]:
    async with get_engine().connect() as conn:
        rows = await conn.execute(select(app_edges).where(app_edges.c.app == app).order_by(app_edges.c.id))
        return [dict(r._mapping) for r in rows]


async def path_to_frontier(app: str, start: str, tried: dict[str, set[str]]) -> list[dict[str, Any]] | None:
    """Shortest known path from `start` to a state that still has untried prioritized actions.

    Returns the list of edges to replay, [] if `start` itself has work, None if nothing is left.
    """
    states = {s["hash"]: s for s in await all_states(app)}
    edges = [e for e in await all_edges(app) if not edge_blocked(e) and e["to_hash"] != "?"]
    adj: dict[str, list[dict[str, Any]]] = {}
    for e in edges:
        if e["from_hash"] != e["to_hash"]:
            adj.setdefault(e["from_hash"], []).append(e)

    # An action counts as done wherever it was tried: a button that stays visible under an open
    # menu has the same key on both screens, and is not a reason to navigate back to that menu.
    done_anywhere = {e["action_key"] for e in await all_edges(app)}
    for keys in tried.values():
        done_anywhere |= set(keys)

    def has_work(h: str) -> bool:
        s = states.get(h)
        if not s:
            return False
        return any(p.get("action_key") not in done_anywhere for p in (s.get("priorities") or []))

    queue: deque[tuple[str, list[dict[str, Any]]]] = deque([(start, [])])
    seen = {start}
    while queue:
        h, path = queue.popleft()
        if has_work(h):
            return path
        for e in adj.get(h, []):
            if e["to_hash"] not in seen:
                seen.add(e["to_hash"])
                queue.append((e["to_hash"], [*path, e]))
    return None


async def path_to_states(app: str, start: str, targets: set[str]) -> list[dict[str, Any]] | None:
    """Shortest known path from `start` to any of `targets`: [] if `start` is one, None if none is reachable."""
    if start in targets:
        return []
    adj: dict[str, list[dict[str, Any]]] = {}
    for e in await all_edges(app):
        if not edge_blocked(e) and e["to_hash"] not in ("?", e["from_hash"]):
            adj.setdefault(e["from_hash"], []).append(e)
    queue: deque[tuple[str, list[dict[str, Any]]]] = deque([(start, [])])
    seen = {start}
    while queue:
        h, path = queue.popleft()
        for e in adj.get(h, []):
            if e["to_hash"] in seen:
                continue
            if e["to_hash"] in targets:
                return [*path, e]
            seen.add(e["to_hash"])
            queue.append((e["to_hash"], [*path, e]))
    return None


async def export_graph(app: str) -> dict[str, Any]:
    states = await all_states(app)
    edges = await all_edges(app)
    return {
        "app": app,
        "states": [
            {
                "id": s["hash"],
                "name": s["name"],
                "description": s["description"],
                "window": s["window"],
                "visits": s["visits"],
                "dead_end": s["dead_end"],
                "elements": s["elements"],
            }
            for s in states
        ],
        "edges": [
            {
                "from": e["from_hash"],
                "to": e["to_hash"],
                "action": e["action"],
                "description": e["description"],
                "effect": e["effect"],
                "dangerous": e["dangerous"],
                "count": e["count"],
            }
            for e in edges
        ],
    }
