"""The user's side of the safety layer: policies, approvals and the audit log of the generated MCP servers.

Each server keeps them next to itself (outputs/<app>/mcp_server/): policy.json says which tools run, which wait for
an approval and which never run; approvals.json holds the calls waiting for one; audit.jsonl has a line per call.
The runtime (runtime/ns_runtime.py) reads and writes the same files.

    nightskill policy todo --mode read-only      only tools that read run
    nightskill approvals                         calls waiting for your approval, in every app
    nightskill approve 3fa9c1                    let that one call run (once, within 15 minutes)
    nightskill audit todo                        what ran, with what, and how it went
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from nightskill.runtime.ns_runtime import APPROVAL_TTL, DEFAULT_POLICY, MODES, servers_file


def server_dirs() -> list[Path]:
    """The mcp_server folders of every learned app on this machine (the outputs dir, and the hub checkout's)."""
    from nightskill.config import get_settings
    from nightskill.hub import repo_outputs

    roots = [Path(get_settings().outputs_dir)]
    if (r := repo_outputs()) is not None and r.resolve() != roots[0].resolve():
        roots.append(r)
    found = [d / "mcp_server" for root in roots if root.is_dir() for d in sorted(root.iterdir())
             if (d / "mcp_server" / "server.py").exists()]
    # Servers learned in another folder that asked for an approval: you approve from wherever your agent runs.
    try:
        noted = [Path(p) for p in json.loads(servers_file().read_text())]
    except (OSError, ValueError, TypeError):
        noted = []
    have = {d.resolve() for d in found}
    return found + [d for d in noted if d.resolve() not in have and (d / "server.py").exists()]


def server_dir(app: str) -> Path:
    for d in server_dirs():
        if d.parent.name == app:
            return d
    raise FileNotFoundError(f"no learned app {app!r} on this machine")


# policy --------------------------------------------------------------------------------------------------------


def get_policy(app: str) -> dict[str, Any]:
    path = server_dir(app) / "policy.json"
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        data = {}
    return {**DEFAULT_POLICY, **{k: v for k, v in data.items() if k in DEFAULT_POLICY}}


def set_policy(app: str, mode: str | None = None, allow: list[str] | None = None, ask: list[str] | None = None,
               deny: list[str] | None = None, audit: bool | None = None, reset: bool = False) -> dict[str, Any]:
    if mode is not None and mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}: use one of {', '.join(MODES)}")
    p = dict(DEFAULT_POLICY) if reset else get_policy(app)
    p = {k: (list(v) if isinstance(v, list) else v) for k, v in p.items()}
    if mode is not None:
        p["mode"] = mode
    for key, more in (("allow", allow), ("ask", ask), ("deny", deny)):
        for pattern in more or []:
            for other in ("allow", "ask", "deny"):  # one pattern, one rule
                if pattern in p[other]:
                    p[other].remove(pattern)
            p[key].append(pattern)
    if audit is not None:
        p["audit"] = audit
    (server_dir(app) / "policy.json").write_text(json.dumps(p, indent=2) + "\n")
    return p


def explain(app: str) -> list[tuple[str, str, str]]:
    """[(tool, verdict, why)] for every tool of the app under its policy now."""
    from nightskill.runtime.ns_runtime import decide

    d = server_dir(app)
    specs = json.loads((d / "tool_specs.json").read_text())
    pol = get_policy(app)
    return [(name, *decide(spec, pol)) for name, spec in specs.items()]


# approvals ------------------------------------------------------------------------------------------------------


def _read(d: Path) -> dict[str, dict[str, Any]]:
    try:
        return json.loads((d / "approvals.json").read_text())
    except (OSError, ValueError):
        return {}


def requests(status: str | None = "pending") -> list[dict[str, Any]]:
    """Approval requests on this machine, newest first: {id, app, tool, params, why, status, created}."""
    out = []
    for d in server_dirs():
        for aid, a in _read(d).items():
            if status is None or a.get("status") == status:
                out.append({"id": aid, **a, "app": a.get("app") or d.parent.name})
    return sorted(out, key=lambda a: -float(a.get("created", 0)))


def decide_request(aid: str, approve: bool) -> dict[str, Any]:
    """Approves (or denies) a waiting call. The agent then calls the tool again and it runs, once."""
    for d in server_dirs():
        data = _read(d)
        if aid in data:
            a = data[aid]
            if a.get("status") != "pending":
                raise ValueError(f"request {aid} is already {a.get('status')}")
            a["status"], a["decided"] = ("approved" if approve else "denied"), time.time()
            (d / "approvals.json").write_text(json.dumps(data, indent=2))
            return {"id": aid, **a, "valid_minutes": APPROVAL_TTL // 60}
    raise KeyError(f"no approval request {aid!r}")


# audit ------------------------------------------------------------------------------------------------------------


def audit_log(app: str, limit: int = 20) -> list[dict[str, Any]]:
    path = server_dir(app) / "audit.jsonl"
    if not path.exists():
        return []
    rows = []
    for line in path.read_text().splitlines()[-limit:]:
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows
