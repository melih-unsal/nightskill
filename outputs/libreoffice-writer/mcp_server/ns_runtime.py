"""nightskill runtime for generated MCP servers.

This single file is copied next to every generated `server.py`, so a generated
server only needs `fastmcp` and `httpx`. It drives the app through the same
sandbox daemon (and therefore the same UIDriver layer) used during exploration.

Environment:
    NIGHTSKILL_SANDBOX_URL   sandbox slot daemon, default http://localhost:7001
    NIGHTSKILL_DATA_DIR      nightskill's data folder, for the saved logins of web apps (by default the data
                             folder of the nightskill checkout this server was generated in)
    NIGHTSKILL_BROWSER_SESSIONS=0   open web apps without the saved login
    NIGHTSKILL_EFFECTS_FILE  where generated tests note a tool that made rows disappear (set by nightskill)
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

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


def _sessions_dirs() -> list[Path]:
    dirs = []
    if os.environ.get("NIGHTSKILL_DATA_DIR"):
        dirs.append(Path(os.environ["NIGHTSKILL_DATA_DIR"]).expanduser() / "sessions")
    here = Path(__file__).resolve()
    if len(here.parents) > 3:  # <checkout>/outputs/<app>/mcp_server/ns_runtime.py
        dirs.append(here.parents[3] / "data" / "sessions")
    return dirs


def saved_session(url: str) -> dict[str, Any] | None:
    """The login nightskill saved for this site (after a run logged in, with its 2FA): cookies and storage.

    It is sent with the launch, so the tools start logged in and the site does not ask for a code again.
    """
    if os.environ.get("NIGHTSKILL_BROWSER_SESSIONS", "1").lower() in ("0", "false", "no", "off"):
        return None
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    parts = host.split(".") if host else []
    for d in _sessions_dirs():
        for i in range(max(len(parts) - 1, 1) if parts else 0):
            path = d / f"{'.'.join(parts[i:])}.json"
            if path.is_file():
                try:
                    return json.loads(path.read_text())
                except (OSError, ValueError):
                    return None
    return None


def launch(app: dict[str, Any], force: bool = False) -> None:
    """Launch the app once per process (or again when force=True: a clean state)."""
    if app["name"] in _launched and not force:
        return
    url = os.environ.get("NIGHTSKILL_APP_URL")
    if url and app.get("kind") == "web":
        app = {**app, "url": url}  # the app runs somewhere else than where it was learned
    if app.get("kind") == "web" and "storage_state" not in app:
        state = saved_session(app.get("url", ""))
        if state:
            app = {**app, "storage_state": state}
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
    # A busy app redraws a moment late: a control it has not shown yet gets two more looks before the step fails.
    for wait in (0.6, 1.5, None):
        with _client() as c:
            r = c.post("/act", json=action)
            r.raise_for_status()
            res = r.json()
        if res.get("ok") or wait is None or not action.get("selector") or "not found" not in str(res.get("error")):
            break
        time.sleep(wait)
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
    if source in ("items", "rows"):
        records = _records(snap)
        if records is not None:
            return _json(records)
        return _json(_items(snap))
    if source == "fields":
        return _json(_fields(snap))
    if source == "page":
        return _json(_page(snap))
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


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _items(snap: dict[str, Any]) -> list[str]:
    found = [e for e in snap.get("elements", [])
             if e["role"] in ("listitem", "list item", "table cell", "tree item") or (e.get("attrs") or {}).get("repeat")]
    # Filters and menus in a <nav> are not the content: a search result is the rows, not the filter links.
    content = [e for e in found if not re.search(r"(^|/)nav\d+(/|$)", e.get("path") or "")]
    # The delete mark at the end of a row ("Buy milk ×") is a button's label, not part of the entry.
    return [re.sub(r"\s+[^\w\s]{1,2}$", "", e["name"]) for e in (content or found)]


def _key(column: str, i: int, seen: set[str]) -> str:
    key = re.sub(r"[^0-9a-z]+", "_", column.lower()).strip("_") or f"col{i + 1}"
    while key in seen:
        key += "_"
    seen.add(key)
    return key


def _records(snap: dict[str, Any]) -> list[dict[str, str]] | None:
    """The rows of the page's main data table as records keyed by its column headers, or None without one.
    A column with no header (the row's select box) says nothing and is left out."""
    tables = [t for t in snap.get("tables") or [] if t.get("columns")]
    if not tables:
        return None
    table = max(tables, key=lambda t: len(t.get("rows") or []))
    cols, seen = table["columns"], set()
    keys = [_key(c, i, seen) if c.strip() else None for i, c in enumerate(cols)]
    out = []
    for row in table.get("rows") or []:
        rec = {k: (v or "").strip() for k, v in zip(keys, row) if k}
        if any(rec.values()):
            out.append(rec)
    return out


FIELD_ROLES = ("textbox", "text", "entry", "combobox", "combo box", "spinbutton", "spin button", "checkbox",
               "check box", "switch", "slider", "password text")


def _fields(snap: dict[str, Any]) -> dict[str, Any]:
    """The labeled fields on screen and what they hold: a form or a detail page as one record."""
    out: dict[str, Any] = {}
    for e in snap.get("elements", []):
        name = (e.get("name") or "").strip().rstrip(":").strip()
        path = e.get("path") or ""
        # A field in a table row belongs to that row (rows reads it); a nav field is the site's search box; a
        # name with no word in it ("orders-0-total", "------") is no label.
        if (e["role"] not in FIELD_ROLES or not name or name in out or re.search(r"(^|/)(nav|tr|thead|tbody|li)\d+(/|$)", path)
                or (" " not in name and re.search(r"[-_\d]", name)) or name.startswith("--")):
            continue
        if e["role"] in ("checkbox", "check box", "switch"):
            out[name] = "checked" in (e.get("states") or [])
        else:
            out[name] = e.get("value") if e.get("value") is not None else ""
    return out


def _page(snap: dict[str, Any]) -> dict[str, Any]:
    """What a page shows, as data: its confirmations, its fields and its table rows. Empty parts are left out."""
    out: dict[str, Any] = {"title": snap.get("window_title", "")}
    if snap.get("messages"):
        out["messages"] = snap["messages"]
    records = _records(snap)
    fields = _fields(snap) if not records or not snap.get("messages") else {}
    if fields:
        out["fields"] = fields
    items = [] if records else _items(snap)
    if records:
        out["rows"] = records
    elif items:
        out["items"] = items
    # Counters and totals ("2 items left", "3 results (10 total)"): short texts with a number in them that are
    # not already a row or an entry. A page's other text is its header and menus.
    shown = set(items) | {v for r in records or [] for v in r.values()}
    status = [t for t in snap.get("texts") or [] if re.search(r"\d", t) and len(t) <= 80 and t not in shown
              and t not in (snap.get("messages") or [])][:8]
    if status:
        out["status"] = status
    if not (fields or records or items or status or snap.get("messages")):
        out["text"] = (snap.get("texts") or [])[:20]
    return out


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


def rows_now() -> tuple[str, list[str]] | None:
    """The window title and the rows or entries the screen shows now, or None when it cannot be read."""
    try:
        snap = snapshot()
    except Exception:  # noqa: BLE001 - only an observation, never a failure
        return None
    records = _records(snap)
    rows = [_json(r) for r in records] if records is not None else _items(snap)
    return snap.get("window_title", ""), rows


def note_removed(tool: str, before: tuple[str, list[str]] | None, after: tuple[str, list[str]] | None) -> bool:
    """Whether rows that were on the screen before the tool ran are gone after it, on the same screen. When they
    are, the tool is written to NIGHTSKILL_EFFECTS_FILE: nightskill then marks it destructive."""
    if not before or not after or before[0] != after[0] or not before[1]:
        return False
    gone = [r for r in before[1] if r not in after[1]]
    if not gone or len(after[1]) >= len(before[1]):
        return False  # an edit changes a row, it does not take one away
    path = os.environ.get("NIGHTSKILL_EFFECTS_FILE")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"tool": tool, "removed": len(before[1]) - len(after[1]), "example": gone[0][:200]}) + "\n")
    return True


def run_tool(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any]) -> str:
    launch(app)
    return run_steps(spec["steps"], params)
