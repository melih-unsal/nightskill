"""The user's side of the safety layer: the policies and the audit log of the generated MCP servers.

Each server keeps them next to itself (outputs/<app>/mcp_server/): policy.json says which tools run and which never do;
audit.jsonl has a line per call. The runtime (runtime/ns_runtime.py) reads and writes the same files.

    nightskill policy todo --mode read-only      only tools that read run
    nightskill audit todo                        what ran, with what, and how it went
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from nightskill.runtime.ns_runtime import DEFAULT_POLICY, MODES, read_policy


def server_dirs() -> list[Path]:
    """The mcp_server folders of every learned app on this machine (the outputs dir, and the hub checkout's)."""
    from nightskill.config import get_settings
    from nightskill.hub import repo_outputs

    roots = [Path(get_settings().outputs_dir)]
    if (r := repo_outputs()) is not None and r.resolve() != roots[0].resolve():
        roots.append(r)
    return [d / "mcp_server" for root in roots if root.is_dir() for d in sorted(root.iterdir())
             if (d / "mcp_server" / "server.py").exists()]


def server_dir(app: str) -> Path:
    for d in server_dirs():
        if d.parent.name == app:
            return d
    raise FileNotFoundError(f"no learned app {app!r} on this machine")


# policy --------------------------------------------------------------------------------------------------------


def get_policy(app: str) -> dict[str, Any]:
    return read_policy(server_dir(app) / "policy.json")


def set_policy(app: str, mode: str | None = None, allow: list[str] | None = None, deny: list[str] | None = None, audit: bool | None = None, reset: bool = False) -> dict[str, Any]:
    if mode is not None and mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}: use one of {', '.join(MODES)}")
    p = dict(DEFAULT_POLICY) if reset else get_policy(app)
    p = {k: (list(v) if isinstance(v, list) else v) for k, v in p.items()}
    if mode is not None:
        p["mode"] = mode
        p.pop("ask", None)
    for key, more in (("allow", allow), ("deny", deny)):
        for pattern in more or []:
            for other in ("allow", "deny"):  # one pattern, one rule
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
