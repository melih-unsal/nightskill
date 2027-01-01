"""Render tool specs into the output layout (deterministic templates, no LLM)."""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from nightskill import __version__
from nightskill.config import get_settings
from nightskill.generation import plain
from nightskill.generation.specs import ToolSpec, mcp_annotations, py_type, signature

TEMPLATES = Path(__file__).parent / "templates"
_env = Environment(loader=FileSystemLoader(TEMPLATES), undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True,
                   keep_trailing_newline=True)
_env.filters["doc"], _env.filters["title"] = plain.text, plain.title
_env.filters["py"] = repr  # Python literals in generated code (None, not JSON null)


def out_dir(app: str, root: Path | None = None) -> Path:
    """The app's output folder: <outputs dir>/<app>, or `root` itself when given (the hub renders a combined app
    straight into its own folder)."""
    d = Path(root) if root is not None else get_settings().outputs_dir / app
    d.mkdir(parents=True, exist_ok=True)
    return d


def app_runtime_spec(app: dict[str, Any]) -> dict[str, Any]:
    # The version goes with each failure the server notes: which version of the app broke the tool.
    keys = ("name", "title", "kind", "launch", "process", "atspi_name", "wm_class", "url", "reset", "startup_timeout",
            "prepare", "version")
    from nightskill.drivers.base import account_mode

    spec = {k: app[k] for k in keys if k in app and app[k] not in (None, "")}
    # Learned signed in as you: the tools open it in the window that keeps the sign-in, never in an empty one.
    return {**spec, "account": True} if account_mode() and app.get("kind") == "web" else spec


def step_text(step: dict[str, Any]) -> str:
    op = step["op"]
    target = f"{step['role']} '{step['name']}'" if step.get("role") and step.get("name") else step.get("role") or ""
    if op == "click" and step.get("param"):
        return f"Turn {target} on or off, as `{step['param']}` says"
    if op == "read" and step.get("source") == "form":
        return "Read every field of the open form, tab by tab"
    if op == "type":
        return f"Type `{step.get('text')}` into {target}" + (" (replacing its content)" if step.get("clear") else "")
    if op == "key":
        return f"Press `{step.get('keys')}`"
    if op == "click_each_char":
        return f"For each character of `{step.get('param')}`, click the {step.get('role')} with that character"
    if op == "read":
        return f"Read the result ({step.get('source') or 'text0'}{' of ' + target if target else ''})"
    if op == "wait":
        return f"Wait {step.get('seconds') or 0.5} s"
    if op == "navigate":
        return f"Open the page `{step.get('text')}` of the app"
    if op == "draw":
        how = "Click each point" if step.get("mode") == "clicks" else "Drag through the points"
        return f"{how} `{step.get('text')}` on the canvas (image pixels)"
    if op == "upload":
        return f"Upload the file `{step.get('text')}` with {target}"
    if op == "select":
        return f"Choose `{step.get('text')}` in {target}"
    if op == "click" and step.get("optional"):
        return f"Click {target} if it shows"
    if op == "click" and step.get("any_row"):
        return f"Click {target}, or the first {step.get('role')} when there is none of that name"
    if op == "click" and step.get("state_from"):
        return f"Turn {target} on or off, as {{{step['state_from']}}} says"
    if op == "click" and step.get("state"):
        return f"Turn {target} {step['state']} (click it unless it is {step['state']} already)"
    return f"{op.replace('_', ' ').capitalize()} {target}"


NAV_ROLES = {"link", "tab", "page tab", "menuitem", "menu item"}


def acts(t: ToolSpec) -> bool:
    """A tool that acts and then reads: its test also checks that the read changed, or it proves nothing. Opening
    a page by fixed links or tabs only goes somewhere: the page it reads may be the one the app starts on (a help
    desk opens on its ticket queue), and that is the right answer, not a tool that did nothing."""
    if not any(st.op == "read" for st in t.steps):
        return False
    # Escape only closes what another tool left open, and so does emptying the search box: a tool that does nothing
    # else is a lookup.
    moves = [st for st in t.steps if st.op not in ("read", "wait")
             and not (st.op == "key" and (st.keys or "").strip().lower() == "escape")
             and not (st.op == "type" and not st.text and not st.param)]
    navigation = all(st.op == "navigate" or (st.op == "click" and (st.role or "").lower() in NAV_ROLES
                                             and "{" not in (st.name or "")) for st in moves)
    return bool(moves) and not navigation


def answer_tool(app: dict[str, Any], tools: list[ToolSpec]) -> str:
    """The name of the tool that answers a question a desktop app asks in the middle of a call, "" when there is none."""
    name = re.sub(r"[^a-z0-9]+", "_", app["name"].lower()).strip("_") + "_answer_question"
    changes = any(not mcp_annotations(t)["readOnlyHint"] for t in tools)
    return name if app.get("kind") != "web" and changes and name.isidentifier() and name not in {t.name for t in tools} else ""


def try_tool(app: dict[str, Any], tools: list[ToolSpec]) -> str:
    """The name of the tool that tries a setting at several values, "" when the app has nothing to try: that needs a tool
    that sets a number, and one without inputs that says what came of it as rows or fields."""
    safe = [t for t in tools if not t.untested and not t.destructive]
    sets = [t for t in safe if not t.read_only and any(p.type == "number" for p in t.params)]
    says = [t for t in safe if not any(not p.optional and p.default is None for p in t.params)
            and any(st.op == "read" and st.source in ("rows", "fields") for st in t.steps)]
    if app.get("kind") == "web" or not sets or not says:
        return ""
    return re.sub(r"[^a-z0-9]+", "_", app["name"].lower()).strip("_") + "_try_values"


def render_server(app: dict[str, Any], tools: list[ToolSpec], run_id: str, root: Path | None = None) -> Path:
    if wrong := plain.names_problem(app, tools):
        raise ValueError(f"no server can be written with {wrong}")
    d = (Path(root) if root is not None else out_dir(app["name"])) / "mcp_server"
    (d / "tests").mkdir(parents=True, exist_ok=True)
    annotations = {t.name: mcp_annotations(t) for t in tools}
    spec_map = {t.name: t.model_dump() for t in tools}
    text = json.dumps(spec_map, indent=2)
    from nightskill.heal import snapshot  # the tools as they were, for `nightskill diff`

    snapshot(d, text)
    (d / "tool_specs.json").write_text(text)
    from nightskill.badge import write as write_badge  # "learned by nightskill: N tools"

    write_badge(d.parent)
    shutil.copy(Path(__file__).resolve().parent.parent / "runtime" / "ns_runtime.py", d / "ns_runtime.py")
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    server = _env.get_template("server.py.j2").render(
        app=app, app_json=json.dumps(app_runtime_spec(app)), tools=tools, py_type=py_type, signature=signature,
        run_id=run_id,
        literal=any(p.options for t in tools for p in t.params),
        date=date, version=__version__, annotations=annotations, answer_tool=answer_tool(app, tools), try_tool=try_tool(app, tools),
    )
    if found := plain.problems(server):
        raise ValueError(f"the server of {app['name']} would hold more than its tools: {'; '.join(found[:3])}")
    (d / "server.py").write_text(server)
    (d / "requirements.txt").write_text("fastmcp>=2.10\nhttpx>=0.27\npytest>=8\npytest-asyncio>=0.23\n")
    cases = []
    untested = {t.name for t in tools if t.untested}
    for t in tools:
        if t.untested:
            continue  # it acts for real (sends, posts, deletes in your account): its test would do it
        for i, case in enumerate(t.tests[:2]):
            from nightskill.generation.specs import TestCase, test_args

            calls = [*case.setup, *([case.check] if case.check else [])]
            if untested & {c.tool for c in calls}:
                continue  # a setup that would send or post for real is never run
            by_name = {x.name: x for x in tools}
            missing = [c.tool for c in calls if c.tool not in by_name]
            if missing:
                raise ValueError(f"test of {t.name} sets up or checks with {missing}, which are not in this server")
            setup = [{"tool": c.tool, "args": test_args(by_name[c.tool], TestCase(args=c.args))} for c in case.setup]
            # A read tool called after this one: its answer shows the effect the tool's own read may not.
            check = {"tool": case.check.tool, "args": test_args(by_name[case.check.tool], TestCase(args=case.check.args)),
                     "contains": case.check.expect_contains} if case.check else None
            cases.append({
                "test_name": f"{t.name}_{i + 1}", "tool": t.name, "args": test_args(t, case), "setup": setup, "check": check,
                "contains": case.expect_contains, "equals": case.expect_equals,
                # A tool that acts and then reads: its test also checks that the read changed, or it proves nothing.
                # With a check, the read tool's answer before and after is that proof instead.
                "acts": acts(t) and check is None and t.form != "read",
                # A tool that needs no setup is called a second time: it must reach its start state itself. Not one that
                # removes: what it was told to delete is gone, and its second call failed the tools that worked.
                "repeat": not setup and not t.form and not t.destructive and any(st.op not in ("read", "wait") for st in t.steps),
                # A test that fails says where the screen shows what the tool did. A page of a site is too large to read that often.
                "where": app.get("kind") != "web" and not t.read_only and t.form != "read" and any(st.op not in ("read", "wait") for st in t.steps),
                # A lookup is also called with another input the app offers: the same answer means it ignores it.
                "contrast": test_args(t, TestCase(args=case.contrast)) if case.contrast else None,
                # ... and, for an option, its list of records must not hold a record of the other option only.
                "options": case.options, "done": case.done, "drawn": case.drawn,
                "fresh": case.fresh, "again": t.again,
                # A writing tool not known to be destructive: its test watches whether rows disappear.
                "watch": not t.read_only and not t.destructive,
            })
    tests = _env.get_template("test_tools.py.j2").render(app=app, cases=cases)
    if found := plain.problems(tests):
        raise ValueError(f"the tests of {app['name']} would hold more than calls of its tools: {'; '.join(found[:3])}")
    (d / "tests" / f"test_{app['name'].replace('-', '_')}_tools.py").write_text(tests)
    (d / "tests" / "pytest.ini").write_text("[pytest]\nasyncio_mode = auto\nasyncio_default_test_loop_scope = session\n")
    return d


def unship(server_dir: Path) -> None:
    """Removes the tools of a server that was rendered for its tests and passed none: its tool list, the server
    and their tests (the history snapshots stay, for `nightskill diff`)."""
    d = Path(server_dir)
    for f in [d / "tool_specs.json", d / "server.py", *d.glob("tests/test_*_tools.py")]:
        f.unlink(missing_ok=True)


NO_REASON = "it no longer works on the app"  # a tool named by hand (`nightskill repair --tool`)


def failures(app_name: str) -> dict[str, dict[str, Any]]:
    """The tools of a shipped server that failed when used (written by ns_runtime.record_failure): the latest
    failure of each."""
    path = out_dir(app_name) / "mcp_server" / "failures.jsonl"
    out: dict[str, dict[str, Any]] = {}
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                f = json.loads(line)
            except ValueError:
                continue
            if f.get("tool"):
                out[f["tool"]] = f
    return out


def forget_failures(app_name: str, tools: list[str]) -> None:
    """Repaired tools: their old failures no longer apply."""
    from nightskill.heal import forget_noted  # the data folder's count of recent failures too

    forget_noted(app_name, tools)
    path = out_dir(app_name) / "mcp_server" / "failures.jsonl"
    if not tools or not path.exists():
        return
    keep = [ln for ln in path.read_text().splitlines() if ln.strip() and _tool_of(ln) not in tools]
    path.write_text("".join(f"{ln}\n" for ln in keep))


def _tool_of(line: str) -> str | None:
    try:
        return json.loads(line).get("tool")
    except ValueError:
        return None


def skill_dir_name(tool_name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", tool_name.lower()).strip("-")[:64]


def render_skills(app: dict[str, Any], tools: list[ToolSpec], status: dict[str, str], run_id: str,
                  warnings: list[str], root_dir: Path | None = None) -> list[Path]:
    root = (Path(root_dir) if root_dir is not None else out_dir(app["name"])) / "skills"
    if root.exists():
        shutil.rmtree(root)
    paths = []
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    from nightskill.generation.workflows import for_tool, workflows

    flows = workflows(tools, status)  # chains of verified tools their passing tests ran
    for t in tools:
        name = skill_dir_name(t.name)
        d = root / name
        d.mkdir(parents=True, exist_ok=True)
        desc = f"{t.description.rstrip('.')}. Works on {app.get('title', app['name'])}; returns {t.returns.rstrip('.')}."
        content = _env.get_template("SKILL.md.j2").render(
            skill_name=name, description=desc.replace("\n", " ")[:1000], title=t.name.replace("_", " ").title(), t=t,
            app=app, run_id=run_id, date=date, status=status.get(t.name, "candidate"),
            steps=[step_text(s.model_dump()) + (f": {why}" if why else "")
                   for s, why in zip(t.steps, [*(t.plan or []), *[""] * len(t.steps)])], evidence=", ".join(f"L2#{e}" for e in t.evidence) or "-",
            warnings=warnings[:3], workflows=for_tool(flows, t.name),
        )
        (d / "SKILL.md").write_text(content)
        paths.append(d)
    from nightskill.record import write_described  # skills described by hand stay when the tools change

    return paths + write_described(root.parent, root)
