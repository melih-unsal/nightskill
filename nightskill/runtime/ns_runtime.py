"""nightskill runtime for generated MCP servers.

This single file is copied next to every generated `server.py`, so a generated
server only needs `fastmcp` and `httpx`. It drives the app through the same
sandbox daemon (and therefore the same UIDriver layer) used during exploration.

Environment:
    NIGHTSKILL_SANDBOX_URL   sandbox slot daemon, default http://localhost:7001
"""

from __future__ import annotations

import os
import re
import time
from typing import Any

import httpx

SANDBOX_URL = os.environ.get("NIGHTSKILL_SANDBOX_URL", "http://localhost:7001").rstrip("/")
_launched: set[str] = set()


class ToolError(RuntimeError):
    pass


def _client() -> httpx.Client:
    token = os.environ.get("NIGHTSKILL_DAEMON_TOKEN", "")
    return httpx.Client(
        base_url=os.environ.get("NIGHTSKILL_SANDBOX_URL", SANDBOX_URL),
        timeout=60,
        headers={"X-Nightskill-Token": token} if token else None,
    )


def launch(app: dict[str, Any], force: bool = False) -> None:
    """Launch the app once per process (or again when force=True: a clean state)."""
    if app["name"] in _launched and not force:
        return
    url = os.environ.get("NIGHTSKILL_APP_URL")
    if url and app.get("kind") == "web":
        app = {**app, "url": url}  # the app runs somewhere else than where it was learned
    with _client() as c:
        r = c.post("/launch", json={"app": app})
        if r.status_code >= 400:
            raise ToolError(f"could not launch {app['name']}: {r.text[:200]}")
    _launched.add(app["name"])
    time.sleep(0.5)


def reset_app(app: dict[str, Any]) -> None:
    launch(app, force=True)


def snapshot() -> dict[str, Any]:
    with _client() as c:
        r = c.get("/snapshot")
        r.raise_for_status()
        return r.json()


def _act(action: dict[str, Any]) -> dict[str, Any]:
    with _client() as c:
        r = c.post("/act", json=action)
        r.raise_for_status()
        res = r.json()
    if not res.get("ok"):
        raise ToolError(f"{action.get('kind')} failed: {res.get('error')}")
    return res


def _fill(template: str | None, params: dict[str, Any]) -> str | None:
    if template is None:
        return None
    return re.sub(r"\{(\w+)\}", lambda m: _fmt(params.get(m.group(1), m.group(0))), template)


def _fmt(value: Any) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _selector(step: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    sel = {"role": step.get("role"), "name": _fill(step.get("name"), params) or ""}
    if step.get("css"):  # web: stable selector, survives re-renders and renamed labels
        sel["css"] = _fill(step["css"], params)
    return sel


def _read(step: dict[str, Any], params: dict[str, Any]) -> str:
    # Counters and labels update a moment after the input that changed them (search results, totals).
    time.sleep(float(os.environ.get("NIGHTSKILL_READ_SETTLE", "0.4")))
    snap = snapshot()
    source = step.get("source") or "text0"
    if source == "text0":
        return (snap.get("texts") or [""])[0]
    if source == "texts":
        return " | ".join(snap.get("texts") or [])
    if source == "window":
        return snap.get("window_title", "")
    if source == "items":
        found = [e for e in snap.get("elements", [])
                 if e["role"] in ("listitem", "list item", "table cell", "tree item") or (e.get("attrs") or {}).get("repeat")]
        # Filters and menus in a <nav> are not the content: a search result is the rows, not the filter links.
        content = [e for e in found if not re.search(r"(^|/)nav\d+(/|$)", e.get("path") or "")]
        return " | ".join(e["name"] for e in (content or found))
    if source == "element":
        want = _selector(step, params)
        same = [e for e in snap.get("elements", []) if e["role"] == want["role"]]
        found = [e for e in same if not want["name"] or e["name"] == want["name"]]
        label = re.match(r"^([^:]{2,40}):\s+\S", want["name"])
        if not found and label:  # "Flavor: PCRE2" now says "Flavor: Python": the same control, by its label
            found = [e for e in same if (e.get("name") or "").startswith(label.group(1) + ":")]
        for e in found:
            # An empty field reads as "", not as its name: "Replacement" is not what a cleared box holds.
            value = e.get("value")
            return value if value is not None else (e.get("name") or "")
        raise ToolError(f"element {want} not found to read")
    raise ToolError(f"unknown read source {source}")


def run_steps(steps: list[dict[str, Any]], params: dict[str, Any]) -> str:
    output = "ok"
    for step in steps:
        op = step["op"]
        if op in ("click", "double_click", "select", "drag"):
            _act({"kind": op, "selector": _selector(step, params), "text": _fill(step.get("text"), params)})
        elif op == "type":
            _act({"kind": "type", "selector": _selector(step, params), "text": _fill(step.get("text"), params),
                  "clear": bool(step.get("clear"))})
        elif op == "key":
            _act({"kind": "key", "keys": _fill(step.get("keys"), params)})
        elif op == "navigate":  # web: open a page of the app by its path ("/docs/api/{module}.html")
            _act({"kind": "navigate", "text": _fill(step.get("text"), params)})
        elif op == "click_each_char":
            value = _fmt(params[step["param"]])
            for ch in value:
                _act({"kind": "click", "selector": {"role": step.get("role"), "name": ch}})
        elif op == "wait":
            time.sleep(min(float(step.get("seconds") or 0.5), 5))
        elif op == "read":
            output = _read(step, params)
        else:
            raise ToolError(f"unknown step op {op}")
        time.sleep(float(os.environ.get("NIGHTSKILL_STEP_DELAY", "0.15")))
    return output


def read_before(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any]) -> str | None:
    """What the tool's last read shows before the tool acts, or None when it cannot be read yet (a dialog the
    tool opens). A test uses it to tell a tool that did something from one whose result was there already."""
    launch(app)
    reads = [st for st in spec["steps"] if st["op"] == "read"]
    if not reads:
        return None
    try:
        return _read(reads[-1], params)
    except Exception:  # noqa: BLE001 - the control appears only after the tool acts
        return None


def run_tool(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any]) -> str:
    launch(app)
    return run_steps(spec["steps"], params)
