"""The Python of a learned app holds tools and nothing else.

A server and its tests are written by templates, from texts that come from a model, a web page, or a stranger's app in the
hub. One of those texts could try to be code. So the finished file is read here (never run) and refused when it has
anything a template does not write: another import, a call to anything but the runtime, a statement that is no tool.
"""

from __future__ import annotations

import ast
import json
import keyword
import re
from pathlib import Path
from typing import Any

APP_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
IMPORTS = {"__future__", "asyncio", "json", "sys", "pathlib", "typing", "pytest", "fastmcp", "ns_runtime", "server"}
RUNTIME = {"call_tool", "answer_question", "try_values", "run_tool", "reset_app", "read_before", "note_removed", "rows_now", "picture", "drew", "newly_said", "picture_note", "everywhere", "shown_note", "took", "refused_twice", "renamed",
           "CHECK_FAILED", "REFUSED"}
CALLS = {"FastMCP", "Client", "Path", "str", "float", "abs", "bool", "len", "any", "set", "next", "iter", "isinstance",
         "AssertionError", "said", "records", "leaked", "check", "values"}
METHODS = {"call_tool", "strip", "lower", "replace", "values", "loads", "tool", "run", "insert", "resolve", "read_text"}
OWN = {"APP", "SPECS", "mcp", "rt", "server", "json", "sys", "Path", "client"}


def text(value: Any) -> str:
    """A text for a docstring: it cannot end the docstring it is in."""
    return str(value if value is not None else "").replace('"""', "'''").replace("\x00", "")


def title(value: Any) -> str:
    """A text for a string in one line."""
    return re.sub(r'["\\\x00-\x1f]+', " ", str(value or "")).strip()[:200]


def names_problem(app: dict[str, Any], tools: list[Any]) -> str | None:
    """A name that could not be the name of a function, an argument or a folder."""
    if not APP_NAME.fullmatch(str(app.get("name") or "")):
        return f"the app's name {app.get('name')!r}"
    for t in tools:
        for name in (t.name, *(p.name for p in t.params)):
            if not (name.isascii() and name.isidentifier()) or keyword.iskeyword(name) or name.startswith("__"):
                return f"the name {name!r} in {t.name!r}"
    return None


def problems(source: str) -> list[str]:
    """What a server or its tests hold that a template does not write, [] when there is nothing."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError) as exc:
        return [f"it is not Python: {exc}"]
    found: list[str] = []

    def bad(node: ast.AST, what: str) -> None:
        found.append(f"line {getattr(node, 'lineno', '?')}: {what}")

    for n, node in enumerate(tree.body):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and n == 0:
            continue
        if ast.unparse(node) in ("sys.path.insert(0, str(Path(__file__).parent))",
                                 "sys.path.insert(0, str(Path(__file__).resolve().parent.parent))",
                                 "if __name__ == '__main__':\n    mcp.run()",
                                 "if __name__ == '__main__':\n    mcp.run(show_banner=False)"):
            continue
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id in ("APP", "SPECS", "mcp"):
            continue
        bad(node, f"{type(node).__name__} outside of a tool")
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [node.module or ""] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]
            if any(name.split(".")[0] not in IMPORTS for name in names):
                bad(node, f"import of {', '.join(names)}")
            if isinstance(node, ast.ImportFrom) and node.module in ("sys", "ns_runtime", "server", "asyncio", "json"):
                bad(node, f"import from {node.module}")
            if any(a.asname not in (None, "rt") for a in node.names):
                bad(node, "an import under another name")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("_"):
                bad(node, f"the attribute {node.attr}")
            elif isinstance(node.value, ast.Name) and node.value.id == "rt" and node.attr not in RUNTIME:
                bad(node, f"rt.{node.attr}")
            elif isinstance(node.value, ast.Name) and node.value.id == "server" and node.attr not in ("APP", "SPECS", "mcp"):
                bad(node, f"server.{node.attr}")
            elif isinstance(node.value, ast.Name) and node.value.id == "sys" and node.attr != "path":
                bad(node, f"sys.{node.attr}")
            elif not isinstance(node.ctx, ast.Load):
                bad(node, f"it changes {ast.unparse(node)}")
        elif isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name):
                if f.id not in CALLS:
                    bad(node, f"a call of {f.id}")
            elif not (isinstance(f, ast.Attribute) and (f.attr in METHODS or (isinstance(f.value, ast.Name) and f.value.id == "rt"))):
                bad(node, f"a call of {ast.unparse(f)[:60]}")
        elif isinstance(node, ast.Name):
            if node.id.startswith("__") and node.id not in ("__file__", "__name__"):
                bad(node, f"the name {node.id}")
            if isinstance(node.ctx, ast.Store) and node.id in (OWN - {"client", "APP", "SPECS", "mcp"}) | CALLS | {"open", "print"}:
                bad(node, f"it changes {node.id}")
        elif isinstance(node, ast.ClassDef | ast.Lambda | ast.Global | ast.Nonlocal | ast.Delete | ast.While | ast.Match):
            bad(node, type(node).__name__)
    return list(dict.fromkeys(found))


# What an app is started and cleaned with is a shell command: the only part of a learned app that can do anything.
PLAIN_START = re.compile(r"[\w./+-]+( +--?[\w=./+-]+)*")


def commands(app: dict[str, Any]) -> dict[str, str]:
    """The shell commands of an app that do more than to start a program."""
    return {k: app[k] for k in ("launch", "prepare", "reset")
            if app.get(k) and app.get("kind") != "web" and not PLAIN_START.fullmatch(str(app[k]).strip())}


def folder_problems(app_dir: Path) -> list[str]:
    """What keeps the Python of an app's folder from being plain tools. Nothing of it is run."""
    from nightskill.hub_merge import app_spec, load_specs

    server_dir = Path(app_dir) / "mcp_server"
    try:
        app, specs = app_spec(Path(app_dir)), load_specs(Path(app_dir))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return [f"mcp_server cannot be read: {str(exc)[:300]}"]
    out = [f"{wrong} is not a name" for wrong in [names_problem(app, list(specs.values()))] if wrong]
    if app.get("name") != Path(app_dir).name:
        out.append(f"server.py is of {app.get('name')!r} and not of {Path(app_dir).name!r}")
    known = {server_dir / "server.py", server_dir / "ns_runtime.py", *(server_dir / "tests").glob("test_*_tools.py")}
    for f in sorted(p for p in Path(app_dir).rglob("*") if p.is_file() and p.suffix != ".pyc" and "history" not in p.parts):
        rel = f.relative_to(app_dir)
        if f.is_symlink():
            out.append(f"{rel} is a link")
        elif f in known and f.name != "ns_runtime.py":
            out += [f"{rel}, {p}" for p in problems(f.read_text(encoding="utf-8", errors="replace"))]
        elif f not in known and (f.suffix.lower() in (".py", ".pth", ".so", ".sh", ".js", ".exe", ".dll", ".bat", ".cmd", ".ps1")
                                 or f.name in ("conftest.py", "pyproject.toml", "setup.cfg", "tox.ini")):
            out.append(f"{rel} is a program: an app holds only its server and its tests")
    return out
