"""The explorer's todo list: what is still worth trying on the screens an agent has seen.

When an agent sees a screen for the first time, the menus, tabs, menu items, named buttons and
links on it go on its todo list. An item is done once any agent, in this run or an earlier one,
has clicked it (the app graph has the edge), so the list shrinks as the agents work and grows
whenever a menu, a submenu or a dialog shows new items. The language model still decides what
to do on each new screen; the todo list is what the agent does when that plan runs out, so
exploration covers the whole app instead of only the first path to the objective.

An item is identified by role and name, not by its position in the tree: the same "Edit" menu
seen with and without an open menu above it is one item.

Web pages show data as controls: the versions of a crate, its keywords, commits, files, search results.
Each page of an app's template (every crate page) brings new ones, and clicking them one by one teaches
nothing new: on crates.io and GitLab half of all steps went there. On the web an entry of such a list is
identified by the list (its place in the page template), and a control named after data ("0 Tags",
"1.0.10, published Jul 3, 2023", "# cli") by the shape of its name: one click covers them all.

Every item an agent sees also goes on the app's todo list (table app_todo), shared by all
groups and runs. The orchestrator keeps planning task groups while that list has open items
and the budget allows, and hands each group a share of them, so a run does not end while
parts of the app nobody opened are still in sight.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from sqlalchemy import and_, func, select, update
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
# Web controls named after data: numbers (versions, counts, dates), tags, hashes, mentions, file names.
DATA_NAME = re.compile(r"\d|^#\s*\S|@|^[0-9a-f]{4,}$|\.[a-z0-9]{1,5}$", re.I)
NOT_LIST_ROLES = {"menu", "menu item", "menuitem", "tab", "page tab", "radio button", "check box", "textbox", "combobox"}
LIST_MIN = 3  # siblings of one kind that make a list
MONTHS = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", re.I)
MAX_PER_SCREEN = 30
MAX_TRIES = 2
MAX_GROUP_TRIES = 2  # task groups sent to an item that came back without clicking it


def key(role: str, name: str) -> str:
    return f"{role}|{name.strip()}"


INVISIBLE = re.compile("[\u200b-\u200f\u2060\ufeff]")  # GitLab breaks file names with them: 'CHANGE\u200eLOG.md\u200e'
LIST_TAGS = re.compile(r"\b(li|tr|td|article|dd|dt|option)\d+")


def _stem(path: str) -> str:
    """A path in the page template: positions inside lists (list items, table rows, the last two steps)
    left out, so the entries of one list, and the same list on every page of a template, share it."""
    parts = LIST_TAGS.sub(r"\1", path).split("/")
    return "/".join([*parts[:-2], *(re.sub(r"\d+", "", p) for p in parts[-2:])])


def _clean(name: str) -> str:
    return INVISIBLE.sub("", name or "").strip()


def shape(name: str) -> str:
    """The shape of a name made from data: '1.0.10, published Jul 3, 2023' -> '9.9.9, published mon 9, 9'."""
    s = name.strip().lower()
    s = re.sub(r"\b(?=[0-9a-f]*\d)[0-9a-f]{6,}\b", "h", s)  # commit hashes
    s = re.sub(r"\d+", "9", s)
    s = MONTHS.sub("mon", s)
    s = re.sub(r"^#\s*\S+", "#tag", s)
    s = re.sub(r"@\S+", "@x", s)
    return re.sub(r"[\w.-]+\.[a-z0-9]{1,5}$", "file.ext", s)


def list_key(role: str, path: str) -> str:
    return key(role, f"list:{_stem(path)}")


def data_key(role: str, name: str) -> str:
    return key(role, f"data:{shape(_clean(name))}")


def action_keys(action: dict[str, Any]) -> set[str]:
    """Every todo key an action covers (clicks on a named element): its own, and on the web the list it is an
    entry of and the shape of its name."""
    sel = action.get("selector") or {}
    if action.get("kind") not in ("click", "double_click") or not sel.get("name"):
        return set()
    role, name, path = sel.get("role", ""), sel["name"], sel.get("path") or ""
    keys = {key(role, name)}
    if path:
        keys.add(list_key(role, path))
        if DATA_NAME.search(_clean(name)):
            keys.add(data_key(role, name))
    return keys


def action_key(action: dict[str, Any]) -> str | None:
    """The todo key an action performed (clicks on a named element), or None."""
    sel = action.get("selector") or {}
    if action.get("kind") not in ("click", "double_click") or not sel.get("name"):
        return None
    return key(sel.get("role", ""), sel["name"])


def list_parents(snap: Snapshot) -> set[str]:
    """Web: the template paths (see _stem) whose entries are data, not controls (3 or more siblings of one kind with long or
    data made names, or marked as a repeated content list by the driver)."""
    if snap.platform != "web":
        return set()
    groups: dict[tuple[str, str], list[Element]] = {}
    for el in snap.actionable():
        if el.role in NOT_LIST_ROLES or not el.path:
            continue
        groups.setdefault((_stem(el.path), el.role), []).append(el)
    lists = set()
    for (stem, _), els in groups.items():
        if len(els) < LIST_MIN:
            continue
        names = [_clean(e.name) for e in els]
        data = sum(1 for n in names if DATA_NAME.search(n))
        if any(e.attrs.get("repeat") for e in els) or data * 2 >= len(els) or sum(map(len, names)) / len(names) >= 16:
            lists.add(stem)
    return lists


def item_key(el: Element, lists: set[str], web: bool) -> str:
    name = (el.name or "").strip()
    if web and el.path:
        if _stem(el.path) in lists:
            return list_key(el.role, el.path)
        if el.role not in NOT_LIST_ROLES and DATA_NAME.search(_clean(name)):
            return data_key(el.role, name)
    return key(el.role, name)


def screen_items(snap: Snapshot, h: str, dangerous: Callable[[Element], bool]) -> list[dict[str, Any]]:
    """Todo items for one screen, best first."""
    seen: set[str] = set()
    lists = list_parents(snap)
    web = snap.platform == "web"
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
        k = item_key(el, lists, web)  # one entry of a content list shows what all of them do
        if k in seen:
            continue
        seen.add(k)
        kind = "list" if "|list:" in k else "data" if "|data:" in k else ""
        route = menu_route(snap, el)
        describe = el.label() + (" (an entry of a list)" if kind == "list" else "")
        if len(route) > 1:
            describe += f" in {' > '.join(route[:-1])}"
        # Data shows what the app holds, not what it can do: after the controls.
        items.append({"key": k, "h": h, "describe": describe, "prio": prio + (2 if kind else 0), "route": route})
    items.sort(key=lambda i: i["prio"])
    return items[:MAX_PER_SCREEN]


MENU_ENTRY_ROLES = {"menu", "menu item", "menuitem", "check menu item", "radio menu item"}


def menu_route(snap: Snapshot, el: Element) -> list[str]:
    """The labels from the menu bar to a menu entry: ['Filters', 'Blur', 'Gaussian Blur...']; [] for anything
    that is not in a menu. An explorer opens these by name from any screen (route_step), where a path between two
    screen hashes breaks as soon as the window title changes (GIMP's title holds the image's layer count)."""
    if el.role not in MENU_ENTRY_ROLES or not el.path:
        return []
    above = sorted((e for e in snap.elements if e.role == "menu" and e.path and el.path.startswith(e.path + ".")
                    and (e.name or "").strip()), key=lambda e: len(e.path))
    return [*(e.name.strip() for e in above), (el.name or "").strip()] if above or el.role == "menu" else []


def _menu_named(snap: Snapshot, name: str, inside: str) -> Element | None:
    from nightskill.agents.survey import bare

    menus = [e for e in snap.actionable() if e.role == "menu" and (not inside or e.path.startswith(inside + "."))]
    return (next((e for e in menus if (e.name or "").strip() == name), None)
            or next((e for e in menus if bare(e.name) == bare(name)), None))


def route_step(snap: Snapshot, route: list[str]) -> Element | None:
    """The menu to click next on the way to the last entry of `route`: the deepest menu of the route that is on
    screen and whose next label is not, so each click opens one more level. None when the route's first menu is
    not on screen (a dialog is open) or the entry itself is already showing."""
    from nightskill.agents.survey import bare

    if len(route) < 2:
        return None
    found: list[Element | None] = []
    inside = ""
    for name in route[:-1]:
        el = _menu_named(snap, name, inside)
        found.append(el)
        if el is None:
            break
        inside = el.path
    for i in range(len(found) - 1, -1, -1):
        el = found[i]
        if el is None:
            continue
        nxt = route[i + 1]
        shown = any(bare((e.name or "").strip()) == bare(nxt) and e.path.startswith(el.path + ".") for e in snap.actionable())
        if not shown and any(e.path.startswith(el.path + ".") for e in snap.elements):
            return None  # the menu is open and the next entry is not in it (greyed out): clicking would close it
        return None if shown and i == len(route) - 2 else el if not shown else None
    return None


async def done_keys(app: str) -> set[str]:
    """Keys of every item some agent clicked or decided not to click (marked dangerous)."""
    done: set[str] = set()
    for e in await graph_store.all_edges(app):
        if e["to_hash"] == "?" and not edge_blocked(e):
            continue  # a stale "dangerous" flag on something that only opens a menu or a dialog
        done |= action_keys(e["action"] or {})
    return done


def find(snap: Snapshot, item: dict[str, Any]) -> Element | None:
    """The element of a todo item on the current screen, if it is there."""
    role, _, name = item["key"].partition("|")
    lists, web = list_parents(snap), snap.platform == "web"
    for el in snap.actionable():
        if el.role == role and ((el.name or "").strip() == name or item_key(el, lists, web) == item["key"]):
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
             "prio": i["prio"], "first_run": run_id, "route": i.get("route") or []} for i in items]
    async with get_engine().begin() as conn:
        for chunk in range(0, len(rows), 500):
            stmt = pg_insert(app_todo).values(rows[chunk:chunk + 500])
            # An item listed before without its route gets it, and its tries start again: groups sent to a menu entry
            # they could not find (no path between two screen hashes) can now open its menus by name.
            stmt = stmt.on_conflict_do_update(
                index_elements=[app_todo.c.app, app_todo.c.key],
                set_={"route": stmt.excluded.route, "describe": stmt.excluded.describe, "tries": 0},
                where=and_(func.jsonb_array_length(app_todo.c.route) == 0,
                           func.jsonb_array_length(stmt.excluded.route) > 1))
            await conn.execute(stmt)


async def open_items(app: str) -> list[dict[str, Any]]:
    """Items nobody clicked yet that are still worth a task group, best first."""
    done = await done_keys(app)
    async with get_engine().connect() as conn:
        rows = await conn.execute(select(app_todo).where(and_(app_todo.c.app == app, app_todo.c.tries < MAX_GROUP_TRIES)))
        items = [dict(r._mapping) for r in rows]
    left = [i for i in items if i["key"] not in done and not is_hard_danger(i["key"].partition("|")[2])]
    left.sort(key=lambda i: (i["prio"], i["window"], i["key"]))
    return [{"key": i["key"], "h": i["h"], "describe": i["describe"], "prio": i["prio"], "window": i["window"],
             "route": i.get("route") or []} for i in left]


async def count_tries(app: str, keys: list[str]) -> None:
    """A task group was sent to these items and came back without clicking them."""
    if not keys:
        return
    async with get_engine().begin() as conn:
        await conn.execute(update(app_todo).where(and_(app_todo.c.app == app, app_todo.c.key.in_(keys)))
                           .values(tries=app_todo.c.tries + 1))


async def finish(app: str, keys: list[str]) -> None:
    """Task items a group did end to end: off the list (no click marks a task done, as it does a menu)."""
    if not keys:
        return
    async with get_engine().begin() as conn:
        await conn.execute(update(app_todo).where(and_(app_todo.c.app == app, app_todo.c.key.in_(keys)))
                           .values(tries=MAX_GROUP_TRIES))


def is_task(item: dict[str, Any]) -> bool:
    return str(item.get("key", "")).startswith("task|")


def task_name(item: dict[str, Any]) -> str:
    """'crop the image with the Crop tool' for the task item of that name."""
    return str(item.get("key", "")).partition("|")[2]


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
