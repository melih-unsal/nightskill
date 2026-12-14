"""The skill hub: apps that were already learned, ready to install without running anything.

Every app under `outputs/` in the nightskill repository is a finished learning run: its MCP server, its
Agent Skills, the tests that verified them and the run report. `outputs/hub.json` lists them. A checkout
of the repository installs them from disk; a pip install downloads the files of one app from GitHub.

    nightskill hub                       list the apps
    nightskill install gimp              copy the skills, then register the MCP server (asks first)
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from nightskill.config import get_settings

RAW = "https://raw.githubusercontent.com/melih-unsal/nightskill/main/outputs"
INDEX = "hub.json"
_SKIP = {"__pycache__", ".pytest_cache"}


def repo_outputs() -> Path | None:
    """outputs/ of the nightskill checkout this package runs from, if it is one."""
    here = Path(__file__).resolve().parent.parent / "outputs"
    return here if (here / INDEX).exists() else None


def _files(app_dir: Path) -> list[str]:
    return sorted(
        str(p.relative_to(app_dir)) for p in app_dir.rglob("*")
        if p.is_file() and not (set(p.relative_to(app_dir).parts) & _SKIP) and p.suffix != ".pyc"
    )


def _report_numbers(report: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if m := re.search(r"Run cost: \$([\d.]+)", report):
        out["cost_usd"] = float(m.group(1))
    if m := re.search(r"App graph: (\d+) screens, (\d+) actions tried", report):
        out["screens"], out["actions"] = int(m.group(1)), int(m.group(2))
    if m := re.search(r"Run: `([^`]+)`", report):
        out["run_id"] = m.group(1)
    if m := re.search(r"Generated: (\S+)", report):
        out["learned_at"] = m.group(1)[:10]
    return out


def build_index(outputs: Path, apps: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    """The hub index of every learned app in `outputs`: what it is, its verified tools, what the run cost."""
    entries = []
    for d in sorted(p for p in outputs.iterdir() if (p / "mcp_server" / "tool_specs.json").exists()):
        specs = json.loads((d / "mcp_server" / "tool_specs.json").read_text())
        server = (d / "mcp_server" / "server.py").read_text()
        app = json.loads(json.loads(m.group(1))) if (m := re.search(r"^APP = json\.loads\((\".*\")\)$", server, re.M)) else {}
        app = {**(apps or {}).get(d.name, {}), **app}
        report = (d / "report.md").read_text() if (d / "report.md").exists() else ""
        entries.append({
            "name": d.name,
            "title": app.get("title", d.name),
            "kind": app.get("kind", "desktop"),
            "platform": "web" if app.get("kind") == "web" else app.get("platform", "linux"),
            "launch": app.get("url") or app.get("launch", ""),
            "tools": [{"name": s["name"], "description": s["description"]} for s in specs.values()],
            **_report_numbers(report),
            "files": _files(d),
        })
    return {"generated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "apps": entries}


def load_index() -> dict[str, Any]:
    local = repo_outputs()
    if local is not None:
        return json.loads((local / INDEX).read_text())
    r = httpx.get(f"{RAW}/{INDEX}", timeout=30, follow_redirects=True)
    r.raise_for_status()
    return r.json()


def entry(name: str, index: dict[str, Any] | None = None) -> dict[str, Any]:
    index = index or load_index()
    for e in index["apps"]:
        if e["name"] == name:
            return e
    known = ", ".join(e["name"] for e in index["apps"])
    raise KeyError(f"{name!r} is not in the hub. Learned apps: {known}")


def fetch(name: str, dest_root: Path | None = None) -> Path:
    """The folder of a hub app on this machine: the checkout's own, or downloaded into the outputs dir."""
    e = entry(name)
    local = repo_outputs()
    if local is not None and (local / name).exists():
        return local / name
    dest = (dest_root or get_settings().outputs_dir) / name
    with httpx.Client(timeout=60, follow_redirects=True) as c:
        for rel in e["files"]:
            r = c.get(f"{RAW}/{name}/{rel}")
            r.raise_for_status()
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            (dest / rel).write_bytes(r.content)
    return dest
