"""The capability catalog: what every path of the app graph is good for.

Explorers click every menu, tab and button (see todo.py). Each click is an edge of the app graph, and the
edges from the app's first screen form paths: Format > Character... > Position. A path on its own is only
navigation; what a user can do with it is a capability ("rotate the selected text by an angle", with the
argument `angle`, one of 0, 90 or 270 degrees).

For every new path the language model reads the route, what the last action showed or changed, and the
controls of the screen it opened, and says either what a user can do there and with which arguments, or
that the path is only navigation or does nothing worth a tool. Paths are sent in batches, one batch per
screen, so the cost stays low on an app with a thousand edges; every path still gets its own verdict.

A capability that repeats an earlier one is found by similarity: its embedding is compared with the
catalog. Near copies are dropped at once, and the close calls go to the model, which says whether they are
the same thing. What is left is the list the planner sends task groups to (do it end to end, with data) and
codegen builds tools from (with the exact route and the arguments it was described with).
"""

from __future__ import annotations

import re
from collections import deque
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from sqlalchemy import and_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from nightskill.agents import graph_store
from nightskill.agents.safety import edge_blocked, selector_of
from nightskill.db.engine import get_engine
from nightskill.db.tables import app_capabilities
from nightskill.events import emit
from nightskill.log import get_logger
from nightskill.models.llm import CallContext, invoke
from nightskill.prompts import render

log = get_logger(__name__)

BATCH = 14  # paths per model call
DUPLICATE_SIM = 0.93  # this close to a capability already in the catalog: the same one, no question asked
ASK_SIM = 0.6  # from here up to DUPLICATE_SIM the model decides
KNOWN_SHOWN = 300  # capabilities the cataloger sees, so it can name a copy itself
# Actions that only move around: their paths are described through the screens they lead to.
NAV_ROLES = {"menu", "menu bar", "page tab list", "scroll bar", "panel", "filler"}
NAV_NAME = re.compile(r"^(ok|cancel|close|back|next|previous|help|yes|no|done|apply|finish|more|less|"
                      r"show more|show less|collapse|expand)$", re.I)
NAV_KEYS = {"escape", "tab", "shift+tab", "return", "up", "down", "left", "right", "home", "end", "page_up",
            "page_down", "alt", "f10"}
LINE = re.compile(r"^e\d+\s+(.+?)(?:\s+'(.*)')?(?:\s+\[[^\]]*\])?\s*$")


class Param(BaseModel):
    name: str = Field(description="snake_case name of the argument")
    type: str = Field(default="string", description="string, number or integer")
    description: str = ""
    example: str = Field(default="", description="a value that works, from the screen when it shows one")
    options: list[str] = Field(default_factory=list, description="the values the screen offers, when it offers a list")


class PathVerdict(BaseModel):
    id: str = Field(description="the path id, e.g. P3")
    verdict: str = Field(description="capability, option, navigation or nothing")
    title: str = Field(default="", description="what a user can do, as a short imperative: 'Make the selected text bold'")
    description: str = Field(default="", description="when to use it and what it returns or changes")
    params: list[Param] = Field(default_factory=list)
    same_as: str = Field(default="", description="for a capability the catalog already has: its id, e.g. C12")


class Verdicts(BaseModel):
    paths: list[PathVerdict] = Field(default_factory=list)


class SameAnswer(BaseModel):
    duplicates: list[str] = Field(default_factory=list, description="ids of the pairs (Q1, Q2 ...) that are the same capability")


def parse_line(line: str) -> tuple[str, str]:
    """('push button', 'Save') from an element line of a state: "e12 push button 'Save' [focused]"."""
    m = LINE.match(line.strip())
    if not m:
        return "", ""
    return m.group(1).strip(), (m.group(2) or "").strip()


def action_key(edge: dict[str, Any]) -> str:
    action = edge.get("action") or {}
    if action.get("kind") == "key":
        return f"key|{(action.get('keys') or '').lower()}"
    role, name = selector_of(action)
    return f"{role}|{name.strip()}"


def step_of(edge: dict[str, Any]) -> dict[str, Any]:
    """An edge's action in the tool step language."""
    action = edge.get("action") or {}
    role, name = selector_of(action)
    kind = action.get("kind") or "click"
    step: dict[str, Any] = {"op": kind if kind in ("click", "double_click", "type", "key", "select", "drag", "navigate") else "click"}
    if role or name:
        step.update(role=role, name=name)
    if action.get("text") is not None:
        step["text"] = action["text"]
    if action.get("keys"):
        step["keys"] = action["keys"]
    return step


def is_navigation(edge: dict[str, Any]) -> bool:
    action = edge.get("action") or {}
    if action.get("kind") == "key":
        return (action.get("keys") or "").lower() in NAV_KEYS
    role, name = selector_of(action)
    return role.lower() in NAV_ROLES or bool(NAV_NAME.match(name.strip())) or not (role or name)


def routes(states: list[dict[str, Any]], edges: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """The shortest recorded route from the app's first screen to every screen it reaches."""
    usable = [e for e in edges if e["to_hash"] not in ("?", e["from_hash"]) and not edge_blocked(e)]
    if not usable:
        return {}
    root = states[0]["hash"] if states else usable[0]["from_hash"]
    adj: dict[str, list[dict[str, Any]]] = {}
    for e in usable:
        adj.setdefault(e["from_hash"], []).append(e)
    out = {root: []}
    queue = deque([root])
    while queue:
        h = queue.popleft()
        for e in adj.get(h, []):
            if e["to_hash"] not in out:
                out[e["to_hash"]] = [*out[h], e]
                queue.append(e["to_hash"])
    return out


def controls_of(state: dict[str, Any] | None, limit: int = 40, before: dict[str, Any] | None = None) -> list[str]:
    """The controls of a screen a user fills in or chooses from: fields, boxes, lists, tabs, buttons. With the
    screen `before` the action, the controls the action brought up come first: a dialog lists its fields after
    the whole main window behind it (Insert Table: Rows, Columns and Insert after 80 toolbar buttons)."""
    def lines(st: dict[str, Any] | None) -> list[str]:
        out = []
        for line in (st or {}).get("elements") or []:
            role, _ = parse_line(line)
            if role and role not in ("menu", "menu bar", "filler", "panel"):
                out.append(line.split(" ", 1)[1] if re.match(r"e\d+ ", line) else line)
        return out

    now = lines(state)
    if before is not None:
        was = {re.sub(r" value='[^']*'| \[[^\]]*\]", "", x) for x in lines(before)}
        new = [x for x in now if re.sub(r" value='[^']*'| \[[^\]]*\]", "", x) not in was]
        now = new + [x for x in now if x not in new]
    return now[:limit]


def candidate_paths(states: list[dict[str, Any]], edges: list[dict[str, Any]], known: set[str]) -> list[dict[str, Any]]:
    """One path per action not in the catalog yet: the shortest route to the screen it was done on, then it.
    The same toolbar button seen on every screen is one path."""
    by_hash = {s["hash"]: s for s in states}
    route = routes(states, edges)
    best: dict[str, dict[str, Any]] = {}
    for e in edges:
        if e["to_hash"] == "?" or edge_blocked(e) or is_navigation(e):
            continue
        k = action_key(e)
        if not k or k.endswith("|") or k in known:
            continue
        before = route.get(e["from_hash"])
        length = len(before) if before is not None else 99
        if k in best and best[k]["length"] <= length:
            continue
        best[k] = {
            "key": k, "length": length, "edge": e,
            "path": [step_of(x) for x in (before or [])] + [step_of(e)],
            "screen": by_hash.get(e["to_hash"], {}).get("window") or by_hash.get(e["from_hash"], {}).get("window", ""),
            "controls": controls_of(by_hash.get(e["to_hash"]), before=by_hash.get(e["from_hash"]))
            if e["to_hash"] != e["from_hash"] else [],
            "from_screen": (by_hash.get(e["from_hash"]) or {}).get("name") or (by_hash.get(e["from_hash"]) or {}).get("window", ""),
            "effect": e.get("description") or "",
        }
    # The shortest route is often the emptiest screen: Page Break on an empty document shows "no visible change",
    # on a page with text "Page 1 of 1 -> Pages 1 and 2 of 2". The effect that says the most is kept.
    for e in edges:
        k = action_key(e)
        if k in best:
            said = e.get("description") or ""
            if _informative(said) > _informative(best[k]["effect"]):
                best[k]["effect"] = said
    return sorted(best.values(), key=lambda p: (p["from_screen"], p["length"]))


def _informative(effect: str) -> int:
    return 0 if not effect or "no visible change" in effect else len(effect)


def path_text(pid: str, p: dict[str, Any]) -> str:
    def say(st: dict[str, Any]) -> str:
        if st["op"] == "key":
            return f"press {st.get('keys')}"
        what = f"{st.get('role')} '{st.get('name')}'"
        return f"type {st.get('text')!r} into {what}" if st["op"] == "type" else f"{st['op']} {what}"
    route = " > ".join(say(s) for s in p["path"])
    effect = re.sub(r"\s+", " ", p["effect"])[:420]
    controls = "; ".join(p["controls"][:30])
    return (f"{pid}: {route}\n    result: {effect}" + (f"\n    the screen it opened has: {controls}" if controls else ""))


async def _ask_paths(app: str, title: str, goal: str, run_id: str | None, batch: list[dict[str, Any]],
                     known: list[dict[str, Any]] | None = None) -> dict[str, PathVerdict]:
    ids = {f"P{i + 1}": p for i, p in enumerate(batch)}
    have = "\n".join(f"C{c['id']}: {c['title']}" for c in (known or [])[-KNOWN_SHOWN:])
    prompt = render("catalog", app=title or app, goal=goal, known=have,
                    paths="\n".join(path_text(k, p) for k, p in ids.items()))
    _, parsed = await invoke(
        CallContext(role="cataloger", run_id=run_id, agent_id="catalog", tags=["catalog"]),
        [SystemMessage(content="You read recorded paths through an application and say what each is good for."),
         HumanMessage(content=prompt)],
        schema=Verdicts,
    )
    out: dict[str, PathVerdict] = {}
    for v in (parsed.paths if parsed else []):
        pid = v.id.strip().upper()
        if pid in ids:
            out[ids[pid]["key"]] = v
    return out


async def _nearest(conn: Any, app: str, vec: list[float]) -> tuple[dict[str, Any] | None, float]:
    dist = app_capabilities.c.embedding.cosine_distance(vec)
    r = (await conn.execute(
        select(app_capabilities, dist.label("dist"))
        .where(and_(app_capabilities.c.app == app, app_capabilities.c.verdict == "capability",
                    app_capabilities.c.embedding.is_not(None)))
        .order_by(dist).limit(1))).first()
    if r is None:
        return None, 0.0
    return dict(r._mapping), 1.0 - float(r.dist)


async def _same(run_id: str | None, pairs: list[tuple[str, str]]) -> set[int]:
    """Which of the (new, existing) pairs the model calls the same capability."""
    if not pairs:
        return set()
    lines = "\n".join(f"Q{i + 1}: A = {a} | B = {b}" for i, (a, b) in enumerate(pairs))
    _, parsed = await invoke(
        CallContext(role="cataloger", run_id=run_id, agent_id="catalog", tags=["catalog", "dedupe"]),
        [SystemMessage(content="You compare capabilities of one application."),
         HumanMessage(content="Each line pairs a new capability A with one already in the catalog B. Return the ids of "
                              "the pairs where A does the same thing as B (one tool would cover both, maybe with "
                              "another argument value). The same effect reached another way (a menu item, a toolbar "
                              "button, a keyboard shortcut) is the same capability. Different settings, different "
                              "effects or different targets are different capabilities.\n" + lines)],
        schema=SameAnswer,
    )
    return {int(q[1:]) - 1 for q in (parsed.duplicates if parsed else []) if re.fullmatch(r"Q\d+", q.strip().upper())}


async def known_keys(app: str) -> set[str]:
    async with get_engine().connect() as conn:
        return {r.key for r in await conn.execute(select(app_capabilities.c.key).where(app_capabilities.c.app == app))}


async def update_catalog(app: str, run_id: str | None = None, *, title: str = "", goal: str = "",
                         max_paths: int = 600) -> dict[str, int]:
    """Describe every path of the app graph that is not in the catalog yet. Returns counts by verdict."""
    from nightskill.memory.embeddings import embed_documents

    states = await graph_store.all_states(app)
    edges = await graph_store.all_edges(app)
    every = candidate_paths(states, edges, set())
    known = await known_keys(app)
    await _refresh(app, [p for p in every if p["key"] in known])
    paths = [p for p in every if p["key"] not in known][:max_paths]
    counts = {"capability": 0, "duplicate": 0, "option": 0, "navigation": 0, "nothing": 0}
    if not paths:
        return counts
    if run_id:
        await emit(run_id, "catalog", {"phase": "describing", "paths": len(paths)}, agent_id="catalog")
    for start in range(0, len(paths), BATCH):
        batch = paths[start:start + BATCH]
        known = await capabilities(app, limit=KNOWN_SHOWN)
        verdicts = await _ask_paths(app, title, goal, run_id, batch, known)
        missed = [p for p in batch if p["key"] not in verdicts]
        if missed:
            # A model that skips ids has not judged them: ask once more for those alone.
            verdicts.update(await _ask_paths(app, title, goal, run_id, missed, known))
        known_ids = {c["id"] for c in known}
        useful = [(p, verdicts[p["key"]]) for p in batch if p["key"] in verdicts
                  and verdicts[p["key"]].verdict.strip().lower() == "capability" and verdicts[p["key"]].title.strip()]
        vecs = await embed_documents([f"{v.title}. {v.description}" for _, v in useful]) if useful else []
        rows: list[dict[str, Any]] = []
        asks: list[tuple[int, int]] = []  # (row index, existing id)
        pairs: list[tuple[str, str]] = []
        async with get_engine().connect() as conn:
            for (p, v), vec in zip(useful, vecs):
                near, sim = await _nearest(conn, app, vec)
                # A capability of this batch is not in the table yet: compare with those too.
                for r in rows:
                    if r["verdict"] == "capability" and r.get("_vec") is not None:
                        s = sum(a * b for a, b in zip(vec, r["_vec"]))
                        if s > sim:
                            near, sim = {"id": None, "title": r["title"], "description": r["description"], "_row": r}, s
                row = _row(app, run_id, p, v, vec)
                said = re.fullmatch(r"([CP])(\d+)", v.same_as.strip().upper())
                if said and said.group(1) == "C" and int(said.group(2)) in known_ids:
                    # The model saw the catalog and called it a copy (Bold by its button, its menu item, ctrl+b).
                    row.update(verdict="duplicate", duplicate_of=int(said.group(2)))
                elif said and said.group(1) == "P" and batch.index(p) != int(said.group(2)) - 1 \
                        and 0 < int(said.group(2)) <= len(batch):
                    row.update(verdict="duplicate")  # a copy of another path of this batch
                elif near is not None and sim >= DUPLICATE_SIM:
                    row.update(verdict="duplicate", duplicate_of=near.get("id"))
                elif near is not None and sim >= ASK_SIM and near.get("id") is not None:
                    asks.append((len(rows), near["id"]))
                    pairs.append((f"{v.title}: {v.description}"[:240], f"{near['title']}: {near['description']}"[:240]))
                rows.append(row)
        for i in await _same(run_id, pairs):
            if 0 <= i < len(asks):
                idx, existing = asks[i]
                rows[idx].update(verdict="duplicate", duplicate_of=existing)
        for p in batch:
            v = verdicts.get(p["key"])
            if v is None:
                continue  # still unjudged: left out of the table, so the next update asks again
            if v.verdict.strip().lower() != "capability" or not v.title.strip():
                said = (v.verdict.strip().lower() if v else "") or "nothing"
                rows.append({**_row(app, run_id, p, v, None),
                             "verdict": said if said in ("option", "navigation", "nothing") else "nothing"})
        async with get_engine().begin() as conn:
            for r in rows:
                r.pop("_vec", None)
                await conn.execute(pg_insert(app_capabilities).values(**r).on_conflict_do_nothing(
                    index_elements=[app_capabilities.c.app, app_capabilities.c.key]))
                counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    log.info("catalog_updated", app=app, run_id=run_id, **counts)
    if run_id:
        await emit(run_id, "catalog", {"phase": "done", **counts}, agent_id="catalog")
    return counts


async def _refresh(app: str, paths: list[dict[str, Any]]) -> None:
    """Paths found again since they were described: a shorter route or a screen seen in full replaces the old."""
    if not paths:
        return
    async with get_engine().begin() as conn:
        rows = {r.key: r for r in await conn.execute(
            select(app_capabilities.c.key, app_capabilities.c.path, app_capabilities.c.controls,
                   app_capabilities.c.effect).where(app_capabilities.c.app == app))}
        for p in paths:
            r = rows.get(p["key"])
            path, controls, effect = p["path"][:12], p["controls"][:40], p["effect"][:1000]
            if r is not None and (r.path != path or (controls and r.controls != controls)
                                  or _informative(effect) > _informative(r.effect or "")):
                await conn.execute(update(app_capabilities)
                                   .where(and_(app_capabilities.c.app == app, app_capabilities.c.key == p["key"]))
                                   .values(path=path, controls=controls or r.controls,
                                           effect=effect if _informative(effect) > _informative(r.effect or "")
                                           else r.effect))


def _row(app: str, run_id: str | None, p: dict[str, Any], v: PathVerdict | None, vec: list[float] | None) -> dict[str, Any]:
    return {
        "app": app, "key": p["key"], "verdict": "capability", "run_id": run_id,
        "title": (v.title if v else "")[:300], "description": (v.description if v else "")[:1000],
        "params": [x.model_dump() for x in (v.params if v else [])][:8], "path": p["path"][:12],
        "screen": p["screen"][:300], "controls": p["controls"][:40], "effect": p["effect"][:1000],
        "embedding": vec, "_vec": vec,
    }


async def capabilities(app: str, *, untried: bool = False, limit: int = 500) -> list[dict[str, Any]]:
    """The catalog's capabilities (no duplicates, nothing-paths left out), the least tried first."""
    where = and_(app_capabilities.c.app == app, app_capabilities.c.verdict == "capability")
    if untried:
        where = and_(where, app_capabilities.c.tries == 0, app_capabilities.c.tool.is_(None))
    async with get_engine().connect() as conn:
        rows = await conn.execute(select(app_capabilities).where(where)
                                  .order_by(app_capabilities.c.tries, app_capabilities.c.id).limit(limit))
        return [{k: v for k, v in dict(r._mapping).items() if k != "embedding"} for r in rows]


async def copies(app: str) -> dict[int, list[dict[str, Any]]]:
    """The paths dropped as copies of each capability: other routes to it, often the one that shows its dialog
    (Table > Insert Table... opens the dialog, the toolbar's Table button only a grid)."""
    out: dict[int, list[dict[str, Any]]] = {}
    async with get_engine().connect() as conn:
        rows = await conn.execute(select(app_capabilities.c.duplicate_of, app_capabilities.c.path,
                                         app_capabilities.c.controls, app_capabilities.c.effect)
                                  .where(and_(app_capabilities.c.app == app, app_capabilities.c.verdict == "duplicate",
                                              app_capabilities.c.duplicate_of.is_not(None)))
                                  .order_by(app_capabilities.c.id))
        for r in rows:
            out.setdefault(r.duplicate_of, []).append({"path": r.path, "controls": r.controls, "effect": r.effect})
    return out


async def mark_tried(ids: list[int]) -> None:
    if ids:
        async with get_engine().begin() as conn:
            await conn.execute(update(app_capabilities).where(app_capabilities.c.id.in_(ids))
                               .values(tries=app_capabilities.c.tries + 1))


async def mark_tool(app: str, cap_id: int, tool: str) -> None:
    async with get_engine().begin() as conn:
        await conn.execute(update(app_capabilities).where(and_(app_capabilities.c.app == app, app_capabilities.c.id == cap_id))
                           .values(tool=tool))


def describe(cap: dict[str, Any], with_route: bool = True) -> str:
    """One capability for a prompt: id, title, arguments, and how the exploration reached it."""
    params = ", ".join(
        f"{p['name']}: {p.get('type', 'string')}" + (f" (e.g. {p['example']!r})" if p.get("example") else "")
        + (f" one of {p['options'][:12]}" if p.get("options") else "") for p in cap.get("params") or [])
    out = f"C#{cap['id']} {cap['title']}" + (f" [args: {params}]" if params else "")
    if with_route:
        out += f"\n    route: {' > '.join(step_text(s) for s in cap.get('path') or [])}"
    return out


def step_text(s: dict[str, Any]) -> str:
    """One recorded step as a route shows it: "press ctrl+h", "click menu item 'Insert Table...'"."""
    return f"press {s.get('keys')}" if s["op"] == "key" else f"{s['op']} {s.get('role')} '{s.get('name')}'"
