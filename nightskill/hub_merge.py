"""Combine two learned copies of the same app into one, for the hub.

Two runs of the same app rarely ship the same tools: one finds "add a task" and "list tasks", the next also
"mark done", and names the list tool "todo_list_all". When an app that is already in the hub is published again,
the hub keeps the tools of both, once each:

* same steps, any name    one tool: the hub's name stays, the tests and evidence of both are kept
* new steps, new name     added
* same name, other steps  the newer tool wins (it was verified on the app as it is now); the summary says so

The combined server, its tests and skills are rendered again from the combined tool specs, so they stay in step.
"""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from nightskill.generation.specs import ToolSpec, same_steps

SPECS = Path("mcp_server") / "tool_specs.json"


def load_specs(app_dir: Path) -> dict[str, ToolSpec]:
    raw = json.loads((app_dir / SPECS).read_text())
    return {name: ToolSpec.model_validate(spec) for name, spec in raw.items()}


def app_spec(app_dir: Path) -> dict[str, Any]:
    """The app's runtime spec, as the generated server.py holds it (APP = json.loads("..."))."""
    server = (app_dir / "mcp_server" / "server.py").read_text()
    m = re.search(r"^APP = json\.loads\((\".*\")\)$", server, re.M)
    if not m:
        raise ValueError(f"{app_dir.name}: server.py has no APP line")
    return json.loads(json.loads(m.group(1)))


def _run_id(app_dir: Path) -> str:
    report = app_dir / "report.md"
    m = re.search(r"Run: `([^`]+)`", report.read_text()) if report.exists() else None
    return m.group(1) if m else app_dir.name


def _key(case: Any) -> str:
    return json.dumps(case.model_dump(), sort_keys=True)


def combine_specs(hub: dict[str, ToolSpec], new: dict[str, ToolSpec]) -> dict[str, Any]:
    """The combined tool list and what happened to each new tool. Pure: touches no file.

    Returns {"tools": {name: ToolSpec}, "added": [...], "same": {new name: hub name}, "replaced": [...],
    "credit": [names in the combined list that the new copy gave]}."""
    tools = {n: t.model_copy(deep=True) for n, t in hub.items()}
    by_steps = {same_steps(t): n for n, t in tools.items()}
    added, replaced, credit = [], [], []
    same: dict[str, str] = {}
    for name, t in new.items():
        sig = same_steps(t)
        if sig in by_steps:
            keep = tools[by_steps[sig]]
            seen = {_key(c) for c in keep.tests}
            keep.tests += [c for c in t.tests if _key(c) not in seen]
            keep.evidence = sorted(set(keep.evidence) | set(t.evidence))
            keep.confidence = max(keep.confidence, t.confidence)
            same[name] = keep.name
            credit.append(keep.name)
        elif name in tools:
            old_sig = same_steps(tools[name])
            by_steps.pop(old_sig, None)
            tools[name] = t.model_copy(deep=True)
            by_steps[sig] = name
            replaced.append(name)
            credit.append(name)
        else:
            tools[name] = t.model_copy(deep=True)
            by_steps[sig] = name
            added.append(name)
            credit.append(name)
    # A test that sets up or checks with a tool the hub knows by another name calls it by that name; a test whose
    # setup or check tool is gone is dropped (the tool keeps its other tests).
    for t in tools.values():
        kept = []
        for case in t.tests:
            calls = [*case.setup, *([case.check] if case.check else [])]
            for call in calls:
                call.tool = same.get(call.tool, call.tool)
            if all(call.tool in tools and call.tool != t.name for call in calls):
                kept.append(case)
        t.tests = kept
    return {"tools": tools, "added": added, "same": same, "replaced": replaced, "credit": sorted(set(credit))}


def summary(res: dict[str, Any]) -> str:
    parts = []
    if res["added"]:
        parts.append(f"{len(res['added'])} new ({', '.join(res['added'])})")
    if res["same"]:
        parts.append(f"{len(res['same'])} already in the hub (" +
                     ", ".join(f"{a} = {b}" if a != b else a for a, b in res["same"].items()) + ")")
    if res["replaced"]:
        parts.append(f"{len(res['replaced'])} replaced by the newer version ({', '.join(res['replaced'])})")
    return "; ".join(parts) or "nothing new"


def combine(hub_dir: Path, new_dir: Path) -> dict[str, Any]:
    """Combines the learned app in `new_dir` into the hub's copy in `hub_dir`, in place, and renders the server,
    its tests and the skills again. Returns what combine_specs() returns plus "summary"."""
    from nightskill.generation.render import render_server, render_skills

    res = combine_specs(load_specs(hub_dir), load_specs(new_dir))
    app = app_spec(hub_dir)
    tools = list(res["tools"].values())
    run_id = f"{_run_id(hub_dir)}+{_run_id(new_dir)}"
    render_server(app, tools, run_id, root=hub_dir)
    render_skills(app, tools, {t.name: "verified" for t in tools}, run_id, [], root_dir=hub_dir)
    graph = new_dir / "app_graph.json"
    if graph.exists() and not (hub_dir / "app_graph.json").exists():
        shutil.copy2(graph, hub_dir / "app_graph.json")
    res["summary"] = summary(res)
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    report = hub_dir / "report.md"
    text = report.read_text() if report.exists() else f"# nightskill report: {app.get('title', app['name'])}\n"
    report.write_text(text.rstrip() + f"\n\n## Combined in the hub ({date})\n\nRun `{_run_id(new_dir)}`: {res['summary']}. "
                      f"The hub now has {len(tools)} verified tools.\n")
    return res
