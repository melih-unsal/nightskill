"""The explorer's todo list: what is still worth trying on the screens an agent has seen.

When an agent sees a screen for the first time, the menus, tabs, menu items, named buttons and
links on it go on its todo list. An item is done once any agent, in this run or an earlier one,
has clicked it (the app graph has the edge), so the list shrinks as the agents work and grows
whenever a menu, a submenu or a dialog shows new items. The language model still decides what
to do on each new screen; the todo list is what the agent does when that plan runs out, so
exploration covers the whole app instead of only the first path to the objective.

An item is identified by role and name, not by its position in the tree: the same "Edit" menu
seen with and without an open menu above it is one item.

Every item an agent sees also goes on the app's todo list (table app_todo), shared by all
groups and runs. The orchestrator keeps planning task groups while that list has open items
and the budget allows, and hands each group a share of them, so a run does not end while
parts of the app nobody opened are still in sight.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from sqlalchemy import and_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from nightskill.agents import graph_store
from nightskill.agents.safety import edge_blocked, is_hard_danger
from nightskill.db.engine import get_engine
from nightskill.db.tables import app_todo
from nightskill.drivers.base import Element, Snapshot

# Lower is tried first: menus show the most per click, plain buttons the least.
PRIORITY = {"menu": 0, "page tab": 1, "tab": 1, "menu item": 2, "menuitem": 2, "push button": 3, "button": 3,
            "link": 3, "toggle button": 4, "check box": 5, "radio button": 5}
# Buttons that only close or confirm a dialog are navigation, not something to learn. Closing a
# window, opening another one or printing leaves the screen the agent works on.
SKIP_NAME = re.compile(r"^(ok|cancel|close|help|apply|yes|no|done|accept)$|\b(close|new window|print|remote)\b", re.I)
# Web: selling the product, accounts and feedback that only lasts a moment ("Copied") teach nothing about the app.
WEB_SKIP_NAME = re.compile(r"\b(pro|premium|upgrade|pricing|enterprise|sponsor|donate|subscribe|sign ?up|sign ?in|log ?in|"
                           r"create (an )?account|advertis\w*|allow ads|cookie\w*)\b|^(copied|saved|done)!?$", re.I)
MAX_PER_SCREEN = 30
MAX_TRIES = 2
MAX_GROUP_TRIES = 2  # task groups sent to an item that came back without clicking it


def key(role: str, name: str) -> str:
    return f"{role}|{name.strip()}"


def action_key(action: dict[str, Any]) -> str | None:
    """The todo key an action performed (clicks on a named element), or None."""
    sel = action.get("selector") or {}
    if action.get("kind") not in ("click", "double_click") or not sel.get("name"):
        return None
    return key(sel.get("role", ""), sel["name"])


def screen_items(snap: Snapshot, h: str, dangerous: Callable[[Element], bool]) -> list[dict[str, Any]]:
    """Todo items for one screen, best first."""
    seen: set[str] = set()
    lists: set[str] = set()
    items: list[dict[str, Any]] = []
    menu_paths = [e.path for e in snap.elements if e.role == "menu" and e.path]
    for el in snap.actionable():
        prio = PRIORITY.get(el.role)
        if el.role == "menu" and any(el.path.startswith(p + ".") for p in menu_paths):
            prio = PRIORITY["menu item"]  # a submenu is an entry of its menu, not a top level menu
        name = (el.name or "").strip()
        if prio is None or not name or len(name) > 60 or el.source == "vision":
            continue
        if SKIP_NAME.search(name) or el.attrs.get("external") or dangerous(el):
            continue
        if snap.platform == "web" and WEB_SKIP_NAME.search(name):
            continue
        if el.attrs.get("repeat"):  # one entry of a content list shows what all of them do
            parent = el.path.rpartition("/")[0]
            if parent in lists:
                continue
            lists.add(parent)
        k = key(el.role, name)
        if k in seen:
            continue
        seen.add(k)
        items.append({"key": k, "h": h, "describe": el.label(), "prio": prio})
    items.sort(key=lambda i: i["prio"])
    return items[:MAX_PER_SCREEN]


async def done_keys(app: str) -> set[str]:
    """Keys of every item some agent clicked or decided not to click (marked dangerous)."""
    done: set[str] = set()
    for e in await graph_store.all_edges(app):
        if e["to_hash"] == "?" and not edge_blocked(e):
            continue  # a stale "dangerous" flag on something that only opens a menu or a dialog
        k = action_key(e["action"] or {})
        if k:
            done.add(k)
    return done


def find(snap: Snapshot, item: dict[str, Any]) -> Element | None:
    """The element of a todo item on the current screen, if it is there."""
    role, _, name = item["key"].partition("|")
    for el in snap.actionable():
        if el.role == role and (el.name or "").strip() == name:
            return el
    return None


def merge(todo: list[dict[str, Any]], new: list[dict[str, Any]], done: set[str]) -> tuple[list[dict[str, Any]], int]:
    """Adds the new items that are neither done nor already listed. Returns (todo, added)."""
    have = {i["key"] for i in todo}
    added = [i for i in new if i["key"] not in have and i["key"] not in done]
    return [*todo, *added], len(added)


def prune(todo: list[dict[str, Any]], done: set[str], tries: dict[str, int]) -> tuple[list[dict[str, Any]], int]:
    """Drops what was done (by anyone) or tried too often. Returns (todo, finished_here)."""
    left = [i for i in todo if i["key"] not in done and tries.get(i["key"], 0) < MAX_TRIES]
    return left, len(todo) - len(left)


def summary(todo: list[dict[str, Any]], limit: int = 12) -> str:
    """The todo list as the explorer's prompt shows it."""
    if not todo:
        return ""
    head = sorted(todo, key=lambda i: i["prio"])[:limit]
    more = f"\n  ... and {len(todo) - limit} more" if len(todo) > limit else ""
    return "\n".join(f"  - {i['describe']}" for i in head) + more


# The app's todo list (shared by every group and run) -----------------------------------------------


async def remember(app: str, items: list[dict[str, Any]], window: str, run_id: str) -> None:
    """Adds the items of a screen to the app's todo list (items already listed stay as they are)."""
    if not items:
        return
    rows = [{"app": app, "key": i["key"], "h": i["h"], "describe": i["describe"], "window": window[:200],
             "prio": i["prio"], "first_run": run_id} for i in items]
    async with get_engine().begin() as conn:
        await conn.execute(pg_insert(app_todo).values(rows).on_conflict_do_nothing())


async def open_items(app: str) -> list[dict[str, Any]]:
    """Items nobody clicked yet that are still worth a task group, best first."""
    done = await done_keys(app)
    async with get_engine().connect() as conn:
        rows = await conn.execute(select(app_todo).where(and_(app_todo.c.app == app, app_todo.c.tries < MAX_GROUP_TRIES)))
        items = [dict(r._mapping) for r in rows]
    left = [i for i in items if i["key"] not in done and not is_hard_danger(i["key"].partition("|")[2])]
    left.sort(key=lambda i: (i["prio"], i["window"], i["key"]))
    return [{"key": i["key"], "h": i["h"], "describe": i["describe"], "prio": i["prio"], "window": i["window"]}
            for i in left]


async def count_tries(app: str, keys: list[str]) -> None:
    """A task group was sent to these items and came back without clicking them."""
    if not keys:
        return
    async with get_engine().begin() as conn:
        await conn.execute(update(app_todo).where(and_(app_todo.c.app == app, app_todo.c.key.in_(keys)))
                           .values(tries=app_todo.c.tries + 1))


def split(items: list[dict[str, Any]], n: int) -> list[list[dict[str, Any]]]:
    """Shares the items among n groups, keeping each screen's items together (one trip per screen)."""
    by_screen: dict[str, list[dict[str, Any]]] = {}
    for i in items:
        by_screen.setdefault(i["h"], []).append(i)
    buckets: list[list[dict[str, Any]]] = [[] for _ in range(max(1, n))]
    for screen in sorted(by_screen.values(), key=lambda s: (-len(s), s[0]["prio"])):
        min(buckets, key=len).extend(screen)
    return [b for b in buckets if b]


def preview(items: list[dict[str, Any]], limit: int = 6) -> str:
    """The first items as text, for titles and prompts: "menu 'File', menu item 'Save As...' and 9 more"."""
    head = ", ".join(i["describe"] for i in items[:limit])
    return head + (f" and {len(items) - limit} more" if len(items) > limit else "")
