"""From what a model or an agent asks for ("click e12") to the action of the driver, and which controls it may not press.

Apart from agents/subagent.py, which loads the whole learning stack: `nightskill teach` needs these two while someone
looks at the page that has just opened, and that stack took a second there, and several on the first run."""

from __future__ import annotations

from typing import Any

from nightskill.agents.safety import hard_danger
from nightskill.drivers.base import Action, Element, Snapshot, resolve_selector
from nightskill.drivers.words import OUTWARD_RX


def _is_dangerous(el: Element | None, objective: str) -> bool:
    if el is None:
        return False
    # On the web the link target says what a vague label hides ("Account" -> /logout).
    href = el.attrs.get("href", "").replace("/", " ").replace("-", " ").replace("_", " ")
    label = f"{el.name} {el.value or ''} {href}"
    m = hard_danger(label)
    # The objective may ask for Quit or Delete all, never for a real Send or Buy: those are learned up to the
    # last control and built as tools that ship untested (generation/pipeline.py).
    return bool(m) and (OUTWARD_RX.search(m.group(0)) is not None or m.group(0).lower() not in objective.lower())


def _to_action(item: dict[str, Any], snap: Snapshot) -> tuple[Action | None, Element | None, str | None]:
    tool = item.get("tool")
    if tool == "key":
        keys = (item.get("keys") or item.get("text") or "").strip()
        return (Action(kind="key", keys=keys), None, None) if keys else (None, None, "key needs keys")
    if tool == "scroll":
        return Action(kind="scroll", delta=-3 if (item.get("text") or "").lower() == "up" else 3), None, None
    if tool == "draw":
        points = (item.get("text") or "").strip()
        mode = (item.get("keys") or "drag").strip().lower()
        if not points:
            return None, None, "draw needs points in text: 'x,y x,y'"
        return Action(kind="draw", text=points, mode="clicks" if mode.startswith("click") else "drag"), None, None
    if tool == "open_url":
        target = (item.get("text") or "").strip()
        return (Action(kind="navigate", text=target), None, None) if target else (None, None, "open_url needs a path")
    # An id is only valid for the screen it was read from: on a web page that grew a few controls the same id
    # is another control. A plan item keeps the control it meant (role, name, path), found again here.
    el = None
    if item.get("selector"):
        el = resolve_selector(snap.elements, item["selector"])
    if el is None and item.get("element_id") and not item.get("selector"):
        el = snap.by_id(item["element_id"])
    if el is None:
        return None, None, f"element {item.get('element_id')} is not on this screen"
    if el.source == "vision":
        c = el.center or (0, 0)
        if tool == "type":
            return Action(kind="type", x=c[0], y=c[1], text=item.get("text") or ""), el, None
        return Action(kind="click_xy", x=c[0], y=c[1]), el, None
    kind = {"click": "click", "double_click": "double_click", "type": "type", "select": "select", "drag": "drag",
            "upload": "upload"}.get(tool or "")
    if kind is None:
        return None, el, f"unknown action tool {tool}"
    # A one-line web field that holds text gets the new text in its place, as a person would type it: a second search
    # is not added to the first one ("AdaAda Yilmaz" finds nobody). A document keeps what it has.
    clear = kind == "type" and snap.platform == "web" and bool(el.value) and not el.attrs.get("editor")
    return Action(kind=kind, selector=el.selector(), element_id=el.id, text=item.get("text"), clear=clear), el, None
