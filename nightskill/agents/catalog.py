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
from nightskill.drivers import in_the_way
from nightskill.drivers.base import parse_short
from nightskill.events import emit
from nightskill.log import get_logger
from nightskill.models.llm import CallContext, invoke
from nightskill.prompts import render

log = get_logger(__name__)

BATCH = 14  # paths per model call
CHECK_BATCH = 12  # capabilities per second look
CHECK_MAX = 120  # capabilities read again per catalog update
DUPLICATE_SIM = 0.93  # this close to a capability already in the catalog: the same one, no question asked
ASK_SIM = 0.6  # from here up to DUPLICATE_SIM the model decides
KNOWN_SHOWN = 300  # capabilities the cataloger sees, so it can name a copy itself
# Actions that only move around: their paths are described through the screens they lead to.
NAV_ROLES = {"menu", "menu bar", "page tab list", "scroll bar", "panel", "filler"}
NAV_NAME = re.compile(r"^(ok|cancel|close|back|next|previous|help|yes|no|done|apply|finish|more|less|"
                      r"show more|show less|collapse|expand)$", re.I)
NAV_KEYS = {"escape", "tab", "shift+tab", "return", "up", "down", "left", "right", "home", "end", "page_up",
            "page_down", "alt", "f10"}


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


class Check(BaseModel):
    id: str = Field(description="the capability id, e.g. C12")
    verdict: str = Field(description="ok, fix or wrong")
    title: str = Field(default="", description="for fix: the title that fits the route")
    description: str = Field(default="", description="for fix: when to use it and what it changes or returns")
    params: list[Param] = Field(default_factory=list, description="for fix: the arguments that fit the route")


class Checks(BaseModel):
    capabilities: list[Check] = Field(default_factory=list)


class SameAnswer(BaseModel):
    duplicates: list[str] = Field(default_factory=list, description="ids of the pairs (Q1, Q2 ...) that are the same capability")


def parse_line(line: str) -> tuple[str, str]:
    """('push button', 'Save') from an element line of a state: "e12 push button 'Save' [focused]"."""
    if not re.match(r"^e\d+\s", line.strip()):
        return "", ""
    role, name, _ = parse_short(line)
    return role, name.strip()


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
    step: dict[str, Any] = {"op": kind if kind in ("click", "double_click", "type", "key", "select", "drag", "draw", "navigate") else "click"}
    if kind == "draw":
        step["mode"] = action.get("mode") or "drag"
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
    """The shortest recorded route from the app's first screen to every screen it reaches. A part of the graph the
    first screen does not reach (the survey's dialogs, read with a picture open in GIMP) gets its routes from its
    own first screen: one no recorded action leads to."""
    usable = [e for e in edges if e["to_hash"] not in ("?", e["from_hash"]) and not edge_blocked(e)]
    if not usable:
        return {}
    root = states[0]["hash"] if states else usable[0]["from_hash"]
    adj: dict[str, list[dict[str, Any]]] = {}
    for e in usable:
        adj.setdefault(e["from_hash"], []).append(e)
    reached = {e["to_hash"] for e in usable}
    order = [root, *(s["hash"] for s in states if s["hash"] not in reached),
             *dict.fromkeys(e["from_hash"] for e in usable)]
    out: dict[str, list[dict[str, Any]]] = {}
    for start in order:
        if start in out or start not in adj and start != root:
            continue
        out[start] = []
        queue = deque([start])
        while queue:
            h = queue.popleft()
            for e in adj.get(h, []):
                if e["to_hash"] not in out:
                    out[e["to_hash"]] = [*out[h], e]
                    queue.append(e["to_hash"])
    return out


# Clicks that pick content (a cell, a row) matter to what comes after them even when the window stays the same.
ITEM_ROLES = {"table cell", "table row", "list item", "listitem", "tree item", "treeitem", "row", "option", "icon"}
PICK_ROLES = ITEM_ROLES - {"option"}


def _window(state: dict[str, Any] | None) -> str | None:
    return None if state is None else (state.get("window") or "")


def _skippable(edge: dict[str, Any]) -> bool:
    """A step a route can leave out when a later one is already in reach: a click or a key that typed and picked
    nothing (opening a dialog and closing it again with Escape is a detour, typing data is not)."""
    action = edge.get("action") or {}
    if action.get("kind") not in ("click", "key", "double_click"):
        return False
    role, _ = selector_of(action)
    return role.lower() not in ITEM_ROLES


def _on_item(edge: dict[str, Any]) -> bool:
    """Whether a step works on a row or an entry: it clicks one, or one was picked for it."""
    action = edge.get("action") or {}
    return bool(action.get("picked")) or selector_of(action)[0].lower() in ITEM_ROLES


def _tab_of_items(edge: dict[str, Any], rest: list[dict[str, Any]]) -> bool:
    """A tab before a click on a row stays: the same row can be on the screen under another tab, where the click does
    something else."""
    return selector_of(edge.get("action"))[0].lower() == "page tab" and any(_on_item(e) for e in rest)


def tab_of(state: dict[str, Any] | None, role: str, name: str) -> str:
    """The tab a row or an entry is under, when there is another one: "Player list 1" next to "Player list 2"."""
    tab = ""
    for line in (state or {}).get("elements") or []:
        r, n = parse_line(line)
        if r == "page tab":
            tab = n if line.rstrip().endswith("]") and "selected" in line.rsplit("[", 1)[-1] else ""
        elif (r, n) == (role, name):
            others = any(parse_line(x)[0] == "page tab" and parse_line(x)[1] != tab for x in state["elements"])
            return tab if others and not re.fullmatch(r"[A-Z]{1,3}\d+", name) else ""
    return ""


def on_its_tab(steps: list[dict[str, Any]], state: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The route with the tab of its row opened first. While exploring it was open already, and another tool may leave
    another one open: there the same click does something else."""
    if any(st.get("role") == "page tab" for st in steps):
        return steps
    at = next((i for i, st in enumerate(steps) if (st.get("role") or "").lower() in PICK_ROLES), None)
    tab = tab_of(state, steps[at]["role"], steps[at].get("name") or "") if at is not None else ""
    return [*steps[:at], {"op": "click", "role": "page tab", "name": tab}, *steps[at:]] if tab else steps


def with_pick(chain: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The route in tool steps, with the row its last action worked on clicked before it, and before the menus the action
    is in: the shortest way to a command knows nothing of the click that said what the command is about."""
    steps = [step_of(e) for e in chain]
    picked = (chain[-1].get("action") or {}).get("picked") if chain else None
    if not picked or any(st.get("role") == picked["role"] and st.get("name") == picked["name"] for st in steps[:-1]):
        return steps
    at = len(steps) - 1
    while at and steps[at - 1].get("role") in ("menu", "menu item"):
        at -= 1
    return [*steps[:at], {"op": "click", "role": picked["role"], "name": picked["name"]}, *steps[at:]]


def _in_reach(edge: dict[str, Any], here: dict[str, Any] | None, by_hash: dict[str, dict[str, Any]]) -> bool:
    """Whether the edge's action can be done on the screen `here`: it was done in the same window, and its control
    is on this screen (a shortcut needs only the window)."""
    if here is None or _window(by_hash.get(edge["from_hash"])) != _window(here):
        return False
    action = edge.get("action") or {}
    if action.get("kind") == "key":
        return True
    target = selector_of(action)
    return bool(target[0] or target[1]) and target in {parse_line(x) for x in here.get("elements") or []}


def refine(chain: list[dict[str, Any]], root: str, by_hash: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """The route without the detours of the exploration. The shortest recorded route to a screen often passes
    through steps that do not matter ("click Font Color" before Align Right, Spelling opened and closed with Escape
    before Sort): a step is left out when a later step's control is already on the screen, in the same window, and
    every step in between only clicked or pressed keys. Typing and picking a cell or a row are kept: what comes
    after works on them. The last step, the capability itself, is always kept."""
    kept: list[dict[str, Any]] = []
    here = by_hash.get(root)
    i = 0
    while i < len(chain):
        j = i
        for k in range(i + 1, len(chain)):
            if not _skippable(chain[k - 1]) or _tab_of_items(chain[k - 1], chain[k:]):
                break
            if _in_reach(chain[k], here, by_hash):
                j = k
        kept.append(chain[j])
        here = by_hash.get(chain[j]["to_hash"])
        i = j + 1
    return kept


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


def pops_up_alone(edges: list[dict[str, Any]], by_hash: dict[str, dict[str, Any]]) -> set[str]:
    """Windows that came up after different actions, and not each time after the same one (the news of PDF Studio Viewer, a tip
    of the day). Closing one is no part of a route: next time it comes up elsewhere, or not at all, and a tool closes it by
    itself. A dialog that a button opens every time is not one of them."""
    after: dict[str, set[str]] = {}
    led_to: dict[str, set[str]] = {}
    for e in edges:
        was, now = _window(by_hash.get(e["from_hash"])), _window(by_hash.get(e["to_hash"]))
        if now and was:
            led_to.setdefault(action_key(e), set()).add(now)
            if now != was:
                after.setdefault(now, set()).add(action_key(e))
    closed = {_window(by_hash.get(e["from_hash"])) for e in edges if _way_out(e) and by_hash.get(e["from_hash"])}
    return {w for w, keys in after.items() if len(keys) > 1 and w in closed and any(led_to[k] - {w} for k in keys)}


def _way_out(edge: dict[str, Any]) -> bool:
    role, name = selector_of(edge.get("action") or {})
    return (role or "") in ("push button", "button") and bool(in_the_way.CLOSE.fullmatch(name or "") or in_the_way.NOTED.fullmatch(name or ""))


def _closes(edge: dict[str, Any], news: set[str], by_hash: dict[str, dict[str, Any]]) -> bool:
    return _way_out(edge) and _window(by_hash.get(edge["from_hash"])) in news


FILLED_IN = {"text", "entry", "spin button", "password text", "textbox", "searchbox", "spinbutton"}


def candidate_paths(states: list[dict[str, Any]], edges: list[dict[str, Any]], known: set[str]) -> list[dict[str, Any]]:
    """One path per action not in the catalog yet: the shortest route to the screen it was done on, then it,
    without the exploration's detours (see refine). The same toolbar button seen on every screen is one path."""
    by_hash = {s["hash"]: s for s in states}
    route = routes(states, edges)
    root = states[0]["hash"] if states else ""
    best: dict[str, dict[str, Any]] = {}
    news = pops_up_alone(edges, by_hash)
    for e in edges:
        if e["to_hash"] == "?" or edge_blocked(e) or is_navigation(e) or _closes(e, news, by_hash):
            continue
        k = action_key(e)
        if not k or k.endswith("|") or k in known:
            continue
        before = route.get(e["from_hash"])
        # The same button clicked on many screens: the one whose cleaned route is shortest. Sort clicked while a
        # spell check question was open has a longer cleaned route than Sort clicked on the sheet.
        start = (before[0]["from_hash"] if before else e["from_hash"]) if before is not None else root
        chain = refine([*(before or []), e], start, by_hash) if before is not None else [e]
        chain = [x for x in chain if not _closes(x, news, by_hash)]
        length = len(chain) if before is not None else 99
        # Equal routes: the one whose action showed something (Sort that opened its dialog, not Sort clicked
        # behind a message box with no visible change).
        # Before both: one that worked on a picked row, since the command does nothing without it.
        # Before the length too: a field that was filled in, not the click into it, which shows nothing.
        rank = (not (e.get("action") or {}).get("picked"), _only_clicked_into(e), length, not _informative(e.get("description") or ""))
        if k in best and best[k]["rank"] <= rank:
            continue
        best[k] = {
            "key": k, "length": length, "rank": rank, "edge": e,
            "path": on_its_tab(with_pick(chain), by_hash.get(e["from_hash"])),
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


def _only_clicked_into(e: dict[str, Any]) -> bool:
    a = e.get("action") or {}
    return a.get("kind") == "click" and ((a.get("selector") or {}).get("role") or "").lower() in FILLED_IN


def said_nothing(v: PathVerdict, effect: str) -> bool:
    """A path called useless although it has a name for what a user gets and the screen showed that it does something: a
    game's button for the next week, called nothing beside another path with the same name. Its test decides."""
    return (v.verdict.strip().lower() not in ("capability", "option", "navigation") and bool(v.title.strip())
            and _informative(effect) > 0)


def _informative(effect: str) -> int:
    if not effect or "no visible change" in effect:
        return 0
    return 1 if "which no control or text tells" in effect else len(effect)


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
        await recheck(app, run_id, title=title)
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
        for p in batch:
            if (v := verdicts.get(p["key"])) and said_nothing(v, p["effect"]):
                v.verdict = "capability"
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
    await recheck(app, run_id, title=title)
    log.info("catalog_updated", app=app, run_id=run_id, **counts)
    if run_id:
        await emit(run_id, "catalog", {"phase": "done", **counts}, agent_id="catalog")
    return counts


ACTING_ROLES = {"push button", "button", "toggle button", "menu item", "menuitem", "check menu item", "radio menu item",
                "check box", "checkbox"}
LEAVING_NAMES = re.compile(r"^(close|cancel|ok|help|exit|quit|back|next|previous|more|less)\b", re.I)


def acts_unseen(cap: dict[str, Any]) -> bool:
    """A route that ends by pressing a button, a menu command or a shortcut, with no visible change: the command did
    something the screen does not show (Freeze Panes, Copy, Increase Decimals on an empty sheet). A checker that calls
    it wrong judges the empty screen, not the command."""
    path = cap.get("path") or []
    last = path[-1] if path else {}
    if "no visible change" not in (cap.get("effect") or ""):
        return False
    if last.get("op") == "key":
        return (last.get("keys") or "").lower() not in ("escape", "return", "tab", "up", "down", "left", "right")
    return (last.get("op") in ("click", "double_click") and (last.get("role") or "").lower() in ACTING_ROLES
            and not LEAVING_NAMES.match((last.get("name") or "").strip()))


def check_text(cap: dict[str, Any]) -> str:
    params = "; ".join(f"{p['name']} ({p.get('type', 'string')})" + (f" one of {p['options'][:10]}" if p.get("options") else "")
                       for p in cap.get("params") or []) or "none"
    effect = re.sub(r"\s+", " ", cap.get("effect") or "")[:300]
    controls = "; ".join((cap.get("controls") or [])[:25])
    return (f"C{cap['id']}: {cap['title']} - {cap.get('description', '')[:200]}\n    arguments: {params}"
            f"\n    route: {' > '.join(step_text(x) for x in cap.get('path') or [])}\n    result: {effect}"
            + (f"\n    the screen it opened has: {controls}" if controls else ""))


async def _ask_checks(run_id: str | None, title: str, caps: list[dict[str, Any]]) -> dict[int, Check]:
    prompt = render("catalog_check", app=title, capabilities="\n".join(check_text(c) for c in caps))
    _, parsed = await invoke(
        CallContext(role="cataloger", run_id=run_id, agent_id="catalog", tags=["catalog", "check"]),
        [SystemMessage(content="You check that each capability of an application matches the route that does it."),
         HumanMessage(content=prompt)],
        schema=Checks,
    )
    ids = {c["id"] for c in caps}
    out: dict[int, Check] = {}
    for c in (parsed.capabilities if parsed else []):
        m = re.fullmatch(r"C#?(\d+)", c.id.strip().upper())
        if m and int(m.group(1)) in ids:
            out[int(m.group(1))] = c
    return out


async def recheck(app: str, run_id: str | None = None, *, title: str = "", limit: int = CHECK_MAX) -> dict[str, int]:
    """A second look at capabilities whose route is new or was cleaned: the model reads the title next to the
    route and keeps it, fixes it (title, description, arguments) or drops it when the route does nothing a user
    would ask for. A capability the model skipped stays unchecked and is asked about at the next update."""
    from nightskill.memory.embeddings import embed_documents

    async with get_engine().connect() as conn:
        rows = await conn.execute(select(app_capabilities).where(and_(
            app_capabilities.c.app == app, app_capabilities.c.verdict == "capability",
            app_capabilities.c.checked.is_(False))).order_by(app_capabilities.c.id).limit(limit))
        caps = [{k: v for k, v in dict(r._mapping).items() if k != "embedding"} for r in rows]
    counts = {"ok": 0, "fix": 0, "wrong": 0}
    for start in range(0, len(caps), CHECK_BATCH):
        batch = caps[start:start + CHECK_BATCH]
        answers = await _ask_checks(run_id, title or app, batch)
        by_id = {c["id"]: c for c in batch}
        fixes = [(i, a) for i, a in answers.items() if a.verdict.strip().lower() == "fix" and a.title.strip()]
        vecs = await embed_documents([f"{a.title}. {a.description}" for _, a in fixes]) if fixes else []
        new_vec = {i: v for (i, _), v in zip(fixes, vecs)}
        async with get_engine().begin() as conn:
            for cap_id, a in answers.items():
                said = a.verdict.strip().lower()
                values: dict[str, Any] = {"checked": True}
                if said == "fix" and cap_id in new_vec:
                    values.update(title=a.title[:300], description=a.description[:1000],
                                  params=[x.model_dump() for x in a.params][:8], embedding=new_vec[cap_id])
                elif said == "wrong" and acts_unseen(by_id.get(cap_id, {})):
                    # Freeze Panes, Cut, Clear on an empty sheet show nothing: what they did is not on the screen,
                    # not proof they do nothing. The test of the tool built from it decides.
                    said = "ok"
                elif said == "wrong":
                    values.update(verdict="nothing")
                else:
                    said = "ok"
                counts[said] += 1
                await conn.execute(update(app_capabilities).where(app_capabilities.c.id == cap_id).values(**values))
    if caps:
        log.info("catalog_rechecked", app=app, run_id=run_id, **counts)
        if run_id:
            await emit(run_id, "catalog", {"phase": "rechecked", **counts}, agent_id="catalog")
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
                                           # a new route: whether the title fits it is asked again
                                           **({"checked": False} if r.path != path else {}),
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
