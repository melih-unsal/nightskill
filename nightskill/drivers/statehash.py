"""State hashing: two screens get the same hash when they are the same "place"
in the app, even if volatile content differs (numbers on a calculator display,
the text typed in an editor, the titles of todo items).

Only genuinely new states cost an LLM call, so this function is the main
cost lever of the exploration loop.
"""

from __future__ import annotations

import hashlib
import json
import re

from nightskill.drivers.base import Element, Snapshot

# Content containers: the names of their items are user data, not structure.
ITEM_ROLES = {"list item", "listitem", "table cell", "tree item", "treeitem", "row", "option", "icon"}
_DIGITS = re.compile(r"\d+")
_SPACES = re.compile(r"\s+")
_ADDRESS = re.compile(r"^[A-Z]{1,3}[1-9]\d{0,6}$")


def normalize_text(text: str) -> str:
    text = _DIGITS.sub("#", text or "")
    text = _SPACES.sub(" ", text).strip().lower()
    return text[:40]


# Menu entries named after the last thing done: GIMP's Repeat "Gaussian Blur", Re-Show "Gaussian Blur" and Undo
# Gaussian Blur, LibreOffice's Undo: Typing. The entry is the same place whatever was done last.
_LAST_ACTION = re.compile(r"^(undo|redo|repeat|re-?show|re-?apply|reapply|fade)\b", re.I)
# A state some apps show in a menu's label: GIMP's Zoom (100%) and Flip & Rotate (0 degrees) with an image open.
_LABEL_STATE = re.compile(r"\s*\([^()]*\)$")


def stable_label(role: str, name: str) -> str:
    if role in ("menu", "menu item", "menuitem", "check menu item", "radio menu item"):
        m = _LAST_ACTION.match((name or "").strip())
        if m:
            return m.group(1)
        if role == "menu":
            return _LABEL_STATE.sub("", name or "")
    return name


def normalize_title(title: str) -> str:
    title = (title or "").lstrip("*").strip()
    # Editors put the document name first: "notes.txt - Mousepad" -> "- mousepad". GIMP uses an en dash, and the
    # name holds the layer count and size ("[photo] (imported)-1.0 (RGB color 8-bit, 2 layers) 640x400 \u2013 GIMP"):
    # without this every edit would be a new screen.
    for sep in (" - ", " \u2013 ", " \u2014 "):
        if sep in title:
            title = "- " + title.rsplit(sep, 1)[-1]
            break
    return normalize_text(title)


def _bucket(n: int) -> str:
    return "0" if n == 0 else ("1" if n == 1 else "many")


_LABEL_VALUE = re.compile(r"^([^:]{2,40}):\s+\S")


def label_only(name: str) -> str:
    """'Flavor: Python', 'Language: PHP', 'Sort: Newest': a control that shows its current value. The value is
    content (choosing another one leaves the screen where it was), so the screen is identified by the label."""
    m = _LABEL_VALUE.match(name or "")
    return m.group(1) + ":" if m else name


def is_item(e: Element) -> bool:
    """An entry of a list: a list item, a row, or (web) one of a list of alike content entries."""
    return e.role in ITEM_ROLES or bool(e.attrs.get("repeat"))


def structure(snapshot: Snapshot) -> dict:
    item_paths = [e.path for e in snapshot.elements if is_item(e)]

    def inside_item(e: Element) -> bool:
        # Desktop paths join with ".", web (DOM) paths with "/".
        return any(e.path != p and (e.path.startswith(p + ".") or e.path.startswith(p + "/")) for p in item_paths) or (
            e.source == "accessibility" and "/li" in e.path and e.role in ("checkbox", "button")
        )

    sig: list[str] = []
    item_count = 0
    web = snapshot.platform == "web"
    for e in snapshot.actionable():
        if is_item(e):
            item_count += 1
            continue
        if inside_item(e) or e.attrs.get("live"):  # a list's rows, a notification: content, not the place
            continue
        sig.append(f"{e.role}:{normalize_text(label_only(e.name) if web else stable_label(e.role, e.name))}")
    windows = sorted(normalize_title(w) for w in snapshot.windows)
    out = {
        "window": normalize_title(snapshot.window_title),
        "windows": windows,
        "elements": sorted(set(sig)),
        "items": _bucket(item_count),
    }
    if snapshot.url:
        out["route"] = normalize_route(snapshot.url)
    if snapshot.frames:  # a frameset keeps its address: the page in its content frame is the place
        out["frames"] = sorted(normalize_route(u) for u in snapshot.frames)
    return out


def normalize_route(url: str) -> str:
    """Web screens are also told apart by route: path and #fragment, ids folded, query dropped."""
    from urllib.parse import urlparse

    u = urlparse(url)
    return _DIGITS.sub("#", (u.path or "/") + (f"#{u.fragment}" if u.fragment else "")).lower()


def state_hash(snapshot: Snapshot) -> str:
    return hash_of(structure(snapshot))


def hash_of(struct: dict) -> str:
    data = json.dumps(struct, sort_keys=True)
    return hashlib.sha1(data.encode()).hexdigest()[:16]


# A web page shows controls made from its data: the explanation of the regex just typed ("a digit",
# "at least once"), "Match 1". Two screens of one page that differ in only a few such controls are one
# place in the app; opening a dialog, a popover or another page changes far more.
NEAR_MAX_DIFF = 8
NEAR_MAX_SHARE = 0.15


def near_same(a: dict, b: dict) -> bool:
    """True when two web screens are one place: same page and window, nearly the same controls."""
    if not a or not b or any(a.get(k) != b.get(k) for k in ("window", "windows", "route", "frames")):
        return False
    ea, eb = set(a.get("elements", [])), set(b.get("elements", []))
    diff = len(ea ^ eb)
    return diff <= NEAR_MAX_DIFF and diff <= NEAR_MAX_SHARE * max(1, len(ea | eb))


MAX_CELLS_VIEWED = 40


def volatile_view(snapshot: Snapshot) -> dict[str, str]:
    """The content that the hash ignores: used to describe the effect of an action."""
    view: dict[str, str] = {}
    for i, t in enumerate(snapshot.texts[:20]):
        view[f"text{i}"] = t[:120]
    for e in snapshot.elements:
        if e.value and e.role in ("text", "textbox", "entry", "spin button", "combo box", "label"):
            view[f"{e.role}:{e.name or e.path}"] = e.value[:200]
    # A spreadsheet's cells: a value that appears in a cell is what an action did ("table cell:A3" = "12").
    # A list view's cells are named by what they hold: its rows below say the same, in order.
    tables = [t for t in snapshot.tables if t.get("rows")][:4] if snapshot.platform != "web" else []
    cells = [e for e in snapshot.elements if e.role == "table cell" and e.value and e.name and not (tables and e.name == e.value)]
    for e in cells[:MAX_CELLS_VIEWED]:
        view[f"table cell:{e.name}"] = e.value[:200]
    # A spreadsheet names its cells by address (A1): that they are listed is not content, their values are.
    for t in tables:
        columns = " | ".join(str(c or "") for c in t.get("columns") or []) if any(t.get("columns") or []) else ""
        view[f"table:{columns or t['rows'][0][0]}"] = "\n".join(" | ".join(str(c or "") for c in r)[:160] for r in t["rows"][:60])
    items = [e.name for e in snapshot.elements if is_item(e) and e.name and not (e.role == "table cell" and _ADDRESS.match(e.name))]
    if items:
        view["items"] = " | ".join(items[:10])[:300]
    return view


def describe_effect(before: dict[str, str], after: dict[str, str]) -> dict:
    # A line of text that only moved (a tooltip came or went above it) did not change.
    shown = {v for k, v in before.items() if k.startswith("text")}
    changed = {k: {"from": before.get(k), "to": v} for k, v in after.items()
               if before.get(k) != v and not (k.startswith("text") and k[4:].isdigit() and v in shown)}
    removed = [k for k in before if k not in after]
    return {"changed": changed, "removed": removed}


def _row_name(cells: list[str]) -> str:
    """What a person calls the row: its first cell with words, else its first cell."""
    return next((c for c in cells if sum(ch.isalpha() for ch in c) > 2), cells[0] if cells else "")


def _table_change(columns: str, before: str | None, after: str) -> str:
    """What an action did to a table: it came, or some of its rows are others now, or stand in other places."""
    heads = columns.split(" | ")
    title = " | ".join(h for h in heads if h)
    new = after.split("\n")
    if before is None:
        more = f"; and {len(new) - 3} more rows, all of them read" if len(new) > 3 else ""
        return f"now shows a table [{title[:120]}] with {len(new)} rows: " + "; ".join(new[:3]) + more
    old = before.split("\n")
    if len(old) != len(new):
        gone, came = [r for r in old if r not in new], [r for r in new if r not in old]
        return (f"the table [{title[:80]}] went from {len(old)} to {len(new)} rows"
                + (f", new: {came[0]!r}" if came else "") + (f", gone: {gone[0]!r}" if gone else ""))
    was, now = [r.split(" | ") for r in old], [r.split(" | ") for r in new]
    names, names_now = [_row_name(r) for r in was], [_row_name(r) for r in now]
    moved = [i for i, (x, y) in enumerate(zip(names, names_now, strict=True)) if x != y]
    if moved and sorted(names) == sorted(names_now):
        # Two players that changed places: told cell by cell, it read as two rows with other numbers.
        if len(moved) == 2:
            i, j = moved
            return f"in the table [{title[:80]}] {names[i]!r} (row {i + 1}) and {names[j]!r} (row {j + 1}) changed places"
        return f"the table [{title[:80]}] is in another order, now first: " + ", ".join(names_now[:4])
    rows = []
    for i, (x, y) in enumerate(zip(was, now, strict=True)):
        if x == y:
            continue
        if len(x) == len(y) == len(heads) and names[i] == names_now[i]:
            cells = [f"{h or 'cell'} {c!r} -> {d!r}" for h, c, d in zip(heads, x, y, strict=True) if c != d]
            rows.append(f"row {i + 1} {names[i]!r}: " + ", ".join(cells[:4]))
        else:
            rows.append(f"row {i + 1}: {old[i]!r} -> {new[i]!r}")
    return f"in the table [{title[:80]}] {len(rows)} row{'s' * (len(rows) != 1)} changed, " + "; ".join(rows[:3])


def effect_text(effect: dict) -> str:
    parts = []
    # A table that came first: it is the most that an action can show.
    for k, v in sorted(effect.get("changed", {}).items(), key=lambda kv: not kv[0].startswith("table:"))[:4]:
        label = "display/text" if k.startswith("text") else k
        if k.startswith("table:"):
            parts.append(_table_change(k[6:], v["from"], v["to"]))
        else:
            parts.append(f"{label}: {v['from']!r} -> {v['to']!r}")
    return "; ".join(parts) if parts else "no visible change"
