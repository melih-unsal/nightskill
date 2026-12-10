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


def normalize_text(text: str) -> str:
    text = _DIGITS.sub("#", text or "")
    text = _SPACES.sub(" ", text).strip().lower()
    return text[:40]


def normalize_title(title: str) -> str:
    title = (title or "").lstrip("*").strip()
    # Editors put the document name first: "notes.txt - Mousepad" -> "- mousepad".
    if " - " in title:
        title = "- " + title.rsplit(" - ", 1)[-1]
    return normalize_text(title)


def _bucket(n: int) -> str:
    return "0" if n == 0 else ("1" if n == 1 else "many")


def structure(snapshot: Snapshot) -> dict:
    item_paths = [e.path for e in snapshot.elements if e.role in ITEM_ROLES]

    def inside_item(e: Element) -> bool:
        return any(e.path != p and e.path.startswith(p + ".") for p in item_paths) or (
            e.source == "accessibility" and "/li" in e.path and e.role in ("checkbox", "button")
        )

    sig: list[str] = []
    item_count = 0
    for e in snapshot.actionable():
        if e.role in ITEM_ROLES:
            item_count += 1
            continue
        if inside_item(e):
            continue
        sig.append(f"{e.role}:{normalize_text(e.name)}")
    windows = sorted(normalize_title(w) for w in snapshot.windows)
    out = {
        "window": normalize_title(snapshot.window_title),
        "windows": windows,
        "elements": sorted(set(sig)),
        "items": _bucket(item_count),
    }
    if snapshot.url:
        out["route"] = normalize_route(snapshot.url)
    return out


def normalize_route(url: str) -> str:
    """Web screens are also told apart by route: path and #fragment, ids folded, query dropped."""
    from urllib.parse import urlparse

    u = urlparse(url)
    return _DIGITS.sub("#", (u.path or "/") + (f"#{u.fragment}" if u.fragment else "")).lower()


def state_hash(snapshot: Snapshot) -> str:
    data = json.dumps(structure(snapshot), sort_keys=True)
    return hashlib.sha1(data.encode()).hexdigest()[:16]


def volatile_view(snapshot: Snapshot) -> dict[str, str]:
    """The content that the hash ignores: used to describe the effect of an action."""
    view: dict[str, str] = {}
    for i, t in enumerate(snapshot.texts[:12]):
        view[f"text{i}"] = t[:120]
    for e in snapshot.elements:
        if e.value and e.role in ("text", "textbox", "entry", "spin button", "combo box", "label"):
            view[f"{e.role}:{e.name or e.path}"] = e.value[:200]
    items = [e.name for e in snapshot.elements if e.role in ITEM_ROLES and e.name]
    if items:
        view["items"] = " | ".join(items[:10])[:300]
    return view


def describe_effect(before: dict[str, str], after: dict[str, str]) -> dict:
    changed = {k: {"from": before.get(k), "to": v} for k, v in after.items() if before.get(k) != v}
    removed = [k for k in before if k not in after]
    return {"changed": changed, "removed": removed}


def effect_text(effect: dict) -> str:
    parts = []
    for k, v in list(effect.get("changed", {}).items())[:4]:
        label = "display/text" if k.startswith("text") else k
        parts.append(f"{label}: {v['from']!r} -> {v['to']!r}")
    return "; ".join(parts) if parts else "no visible change"
