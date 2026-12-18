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
    NIGHTSKILL_POLICY_FILE   the policy that decides which tools run, which wait for your approval and which never
                             run (default: policy.json next to this file; see `nightskill policy`)
    NIGHTSKILL_POLICY=off    no policy, no approvals, no audit log (nightskill's own tool checks use it)
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import secrets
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
    """Launch the app once per process (or again when force=True: a clean state).

    The first launch of a process goes on with a web app that is open in the slot already, so its data stays:
    an agent's next session (a new MCP server process) sees the task the last one added, even in an app that
    keeps it in the browser's local storage. force=True starts clean (a test)."""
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
        r = c.post("/launch", json={"app": app, "keep": not force})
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
    # Pages that draw themselves after they load (single page apps) show a control a moment after the click
    # that opened them: a control not found yet is looked for again, for a few seconds.
    deadline = time.monotonic() + float(os.environ.get("NIGHTSKILL_FIND_WAIT", "6"))
    while True:
        with _client() as c:
            r = c.post("/act", json=action)
            r.raise_for_status()
            res = r.json()
        if res.get("ok"):
            return res
        if not (action.get("selector") and "not found" in str(res.get("error"))) or time.monotonic() > deadline:
            raise ToolError(f"{action.get('kind')} failed: {res.get('error')}")
        time.sleep(0.5)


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
    deadline = time.monotonic() + float(os.environ.get("NIGHTSKILL_FIND_WAIT", "6"))
    while not (snap.get("elements") or snap.get("texts")) and time.monotonic() < deadline:
        time.sleep(0.5)  # a page still loading after the last click: nothing to read yet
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
        fields = _fields(snap)
        if any(v not in ("", None, False) for v in fields.values()):
            return _json(fields)
        # A detail page shows its values as text next to their labels, not in fields (a comment box is all
        # that holds a value): what the page says is the record.
        return _json({**({"fields": fields} if fields else {}), "text": _content_texts(snap)})
    if source == "page":
        return _json(_page(snap))
    if source == "state":
        # A toggle (Align Center, Bold, a check box): whether it is on now.
        el = _find(snap, _selector(step, params))
        if el is None:
            raise ToolError(f"element {_selector(step, params)} not found to read its state")
        return "checked" if "checked" in (el.get("states") or []) else "unchecked"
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
            if want["role"] == "table cell":
                return value or ""  # a cell's name is its address: an empty cell holds ""
            return value if value is not None else (e.get("name") or "")
        if want["role"] == "table cell" and want["name"]:
            return ""  # a sheet lists the cells that hold a value: one not listed is empty
        raise ToolError(f"element {want} not found to read")
    raise ToolError(f"unknown read source {source}")


def _find(snap: dict[str, Any], want: dict[str, Any]) -> dict[str, Any] | None:
    same = [e for e in snap.get("elements", []) if e["role"] == want["role"]]
    return next((e for e in same if e["name"] == want["name"]), None) \
        or next((e for e in same if (e.get("name") or "").strip().lower() == want["name"].strip().lower()), None)


def _is_on(step: dict[str, Any], params: dict[str, Any]) -> bool | None:
    """Whether the toggle a step clicks is on now, or None when it is not on the screen yet."""
    el = _find(snapshot(), _selector(step, params))
    return None if el is None else "checked" in (el.get("states") or [])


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


def _content_texts(snap: dict[str, Any], limit: int = 40) -> list[str]:
    """The page's texts without its menus: a text that is only the name of a link, a button or a menu entry
    (Home, Accounts, Log Out) is navigation."""
    nav = {(e.get("name") or "").strip() for e in snap.get("elements", [])
           if e.get("role") in ("link", "button", "menuitem", "menu item", "tab", "page tab")}
    return [t for t in snap.get("texts") or [] if t.strip() and t.strip() not in nav][:limit]


def _page(snap: dict[str, Any]) -> dict[str, Any]:
    """What a page shows, as data: its confirmations, its fields and its table rows. Empty parts are left out."""
    out: dict[str, Any] = {"title": snap.get("window_title", "")}
    if snap.get("messages"):
        out["messages"] = snap["messages"]
    records = _records(snap)
    fields = _fields(snap) if not records or not snap.get("messages") else {}
    if fields and any(v not in ("", None, False) for v in fields.values()):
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
    if not (out.get("fields") or records or items or status or snap.get("messages")):
        out["text"] = _content_texts(snap, 20) or (snap.get("texts") or [])[:20]
    return out


def run_steps(steps: list[dict[str, Any]], params: dict[str, Any]) -> str:
    output = "ok"
    for step in steps:
        op = step["op"]
        if op == "click" and step.get("state") in ("on", "off") and _is_on(step, params) == (step["state"] == "on"):
            pass  # the toggle is already as the tool wants it: a click would turn it back
        elif op in ("click", "double_click", "select", "drag"):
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


FAILURES = Path(__file__).resolve().parent / "failures.jsonl"


def record_failure(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any], error: str) -> None:
    """Notes a tool that no longer works on the app (a control it uses is gone or renamed), for
    `nightskill repair`. Not during the generated tests: a failing test is not the app changing."""
    if os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get("NIGHTSKILL_NO_FAILURE_LOG"):
        return
    try:
        with FAILURES.open("a") as f:
            f.write(json.dumps({"app": app.get("name"), "tool": spec.get("name"), "params": params,
                                "error": error[:500], "at": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")
    except OSError:
        pass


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


# Safety: the policy, approvals and the audit log -----------------------------------------------------------------

HERE = Path(__file__).resolve().parent
MODES = ("ask-destructive", "ask-writes", "read-only", "allow")
DEFAULT_POLICY: dict[str, Any] = {"mode": "ask-destructive", "allow": [], "ask": [], "deny": [], "audit": True}
APPROVAL_TTL = 15 * 60  # an approval is for one call, within this many seconds


def _off() -> bool:
    return bool(os.environ.get("PYTEST_CURRENT_TEST")) or \
        os.environ.get("NIGHTSKILL_POLICY", "").lower() in ("off", "0", "false", "no")


def policy_path() -> Path:
    return Path(os.environ.get("NIGHTSKILL_POLICY_FILE") or HERE / "policy.json")


def load_policy() -> dict[str, Any]:
    try:
        data = json.loads(policy_path().read_text())
    except (OSError, ValueError):
        data = {}
    out = {**DEFAULT_POLICY, **{k: v for k, v in data.items() if k in DEFAULT_POLICY}}
    if out["mode"] not in MODES:
        out["mode"] = DEFAULT_POLICY["mode"]
    return out


# Tools learned before nightskill marked them: their name and the controls they click tell what they do.
_DESTROY_RX = re.compile(
    r"(?<![a-z])(delete|remove|clear|erase|purge|wipe|trash|discard|drop|destroy|bulk|reset|empty|uninstall|"
    r"cancel (order|subscription|account)|log ?out|sign ?out)(?![a-z])", re.I)
_LOOKUP_RX = re.compile(r"^[a-z0-9]+_(list|show|get|find|search|read|view|count|lookup|check)(_|$)")


def hints(spec: dict[str, Any]) -> tuple[bool, bool, str]:
    """(read_only, destructive, why) of a tool, from its tool_specs.json entry. A tool without the marks (learned by
    an older nightskill) is destructive when its name or a control it clicks says it removes data, and read-only
    only when its name says it is a lookup."""
    name = spec.get("name") or ""
    destructive, why = spec.get("destructive"), spec.get("destructive_why") or ""
    if destructive is None:
        clicks = [st.get("name") or "" for st in spec.get("steps") or []
                  if st.get("op") in ("click", "double_click", "select")]
        hit = next((c for c in clicks if _DESTROY_RX.search(c)), None)
        if hit:
            destructive, why = True, f"clicks '{hit}'"
        elif _DESTROY_RX.search(name.replace("_", " ")):
            destructive, why = True, f"its name says it removes data ({name})"
        else:
            destructive = False
    read_only = spec.get("read_only")
    if read_only is None:
        read_only = not destructive and bool(_LOOKUP_RX.match(name))
    return bool(read_only), bool(destructive), why


def decide(spec: dict[str, Any], policy: dict[str, Any] | None = None) -> tuple[str, str]:
    """("allow" | "ask" | "deny", why) for one tool. Named rules first (deny, then allow, then ask), then the mode:

    ask-destructive  tools that delete or overwrite data wait for your approval (the default)
    ask-writes       every tool that changes the app waits for your approval
    read-only        only tools that only read run
    allow            every tool runs
    """
    p = policy or load_policy()
    name = spec.get("name") or ""

    def hit(key: str) -> bool:
        return any(fnmatch.fnmatchcase(name, pat) for pat in p.get(key) or [])

    if hit("deny"):
        return "deny", "the policy denies this tool"
    if hit("allow"):
        return "allow", "the policy allows this tool"
    if hit("ask"):
        return "ask", "the policy asks for your approval for this tool"
    read_only, destructive, why = hints(spec)
    if p["mode"] == "read-only" and not read_only:
        return "deny", "the policy is read-only and this tool changes the app"
    if p["mode"] == "ask-writes" and not read_only:
        return "ask", "the policy asks for your approval before a tool changes the app"
    if p["mode"] == "ask-destructive" and destructive:
        return "ask", f"this tool is destructive ({why or 'it deletes or overwrites data'})"
    return "allow", ""


def approvals_path() -> Path:
    return HERE / "approvals.json"


def _approvals() -> dict[str, dict[str, Any]]:
    try:
        return json.loads(approvals_path().read_text())
    except (OSError, ValueError):
        return {}


def _save_approvals(data: dict[str, dict[str, Any]]) -> None:
    now = time.time()
    keep = {k: v for k, v in data.items() if now - float(v.get("created", now)) < 7 * 24 * 3600}
    approvals_path().write_text(json.dumps(keep, indent=2))


def call_key(tool: str, params: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps([tool, params], sort_keys=True, default=str).encode()).hexdigest()[:16]


def gate(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any]) -> str:
    """Raises ToolError when the policy stops the call: denied, or waiting for the user's approval. An approved call
    runs once: the same tool with the same arguments, within 15 minutes of the approval."""
    if _off():
        return "allow"
    verdict, why = decide(spec)
    if verdict == "allow":
        return "allow"
    tool = spec.get("name") or "tool"
    if verdict == "deny":
        raise ToolError(f"{tool} did not run: {why}. To change that, the user runs `nightskill policy "
                        f"{app.get('name')}`.")
    key, now = call_key(tool, params), time.time()
    data = _approvals()
    for aid, a in data.items():
        if a.get("key") != key:
            continue
        if a.get("status") == "approved" and now - float(a.get("decided", 0)) < APPROVAL_TTL:
            a["status"], a["used"] = "used", now
            _save_approvals(data)
            return "approved"
        if a.get("status") == "pending":
            raise ToolError(f"{tool} is still waiting for the user's approval (request {aid}). Ask the user to run "
                            f"`nightskill approve {aid}`, then call it again with the same arguments.")
        if a.get("status") == "denied" and now - float(a.get("decided", 0)) < APPROVAL_TTL:
            raise ToolError(f"The user denied {tool} with these arguments (request {aid}). Do not call it again.")
    aid = secrets.token_hex(3)
    data[aid] = {"key": key, "app": app.get("name"), "tool": tool, "params": params, "why": why,
                 "status": "pending", "created": now}
    _save_approvals(data)
    raise ToolError(f"{tool} needs the user's approval before it runs: {why}. Ask the user to approve request {aid} "
                    f"(`nightskill approve {aid}`), then call it again with "
                    "the same arguments.")


def audit(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any], verdict: str, ok: bool, error: str,
          seconds: float) -> None:
    """One line per call in audit.jsonl next to this file: what ran, with what, and how it went."""
    if _off() or not load_policy().get("audit", True):
        return
    short = {k: (v if len(str(v)) <= 200 else str(v)[:200] + "...") for k, v in params.items()}
    try:
        with (HERE / "audit.jsonl").open("a") as f:
            f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "app": app.get("name"),
                                "tool": spec.get("name"), "params": short, "decision": verdict, "ok": ok,
                                "error": error[:300], "seconds": round(seconds, 2)}, default=str) + "\n")
    except OSError:
        pass


def run_tool(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any]) -> str:
    started = time.monotonic()
    try:
        verdict = gate(app, spec, params)
    except ToolError as exc:
        audit(app, spec, params, "denied" if "did not run" in str(exc) else "waiting", False, str(exc), 0)
        raise
    try:
        launch(app)
    except Exception as exc:  # the sandbox is down, the app did not start: the audit log still has the call
        audit(app, spec, params, verdict, False, str(exc), time.monotonic() - started)
        raise
    try:
        out = run_steps(spec["steps"], params)
    except ToolError as exc:
        # The sandbox answered, the app did not do what the tool expects: the app may have changed.
        record_failure(app, spec, params, str(exc))
        audit(app, spec, params, verdict, False, str(exc), time.monotonic() - started)
        raise ToolError(f"{exc}. If the app changed, `nightskill repair {app.get('name')}` relearns this tool "
                        "and tests it again.") from exc
    except Exception as exc:  # the sandbox is down, a timeout: the audit log still says the call was tried
        audit(app, spec, params, verdict, False, str(exc), time.monotonic() - started)
        raise
    audit(app, spec, params, verdict, True, "", time.monotonic() - started)
    return out
