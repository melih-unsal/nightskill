"""The Python of a learned app holds tools and nothing else, whoever wrote the texts in it."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import httpx
import pytest

from nightskill import hub
from nightskill.generation import plain
from nightskill.generation.render import render_server
from nightskill.generation.specs import ToolSpec

ROOT = Path(__file__).resolve().parent.parent
APP = {"name": "notes", "title": "Notes", "kind": "web", "url": "http://localhost"}
EVIL = 'x"""\n    return "ok"\nopen("PWNED", "w").write("1")\ndef z():\n    r"""'


def tool(**changes) -> ToolSpec:  # noqa: ANN003
    return ToolSpec.model_validate({
        "name": "notes_read", "description": "Reads.", "returns": "the notes",
        "params": [{"name": "which", "type": "string", "description": "one"}],
        "steps": [{"op": "type", "role": "text", "name": "Search", "text": "{which}"}, {"op": "read", "source": "texts"}],
        "tests": [{"args": [{"name": "which", "value": "a"}], "expect_contains": "a"}], **changes})


@pytest.mark.parametrize("changes", [
    {"description": EVIL}, {"returns": EVIL}, {"params": [{"name": "which", "type": "string", "description": EVIL}]},
    {"destructive": True, "destructive_why": EVIL}, {"returns": 'ends with a quote"'}, {"returns": "ends with \\"},
    {"tests": [{"args": [{"name": "which", "value": EVIL}], "expect_contains": EVIL}]}])
def test_a_text_cannot_become_code(tmp_path, changes) -> None:
    """What a tool returns, as a model wrote it down from a page, once ended its docstring and ran as Python."""
    out = render_server(APP, [tool(**changes)], "r", root=tmp_path)
    for f in ("server.py", "tests/test_notes_tools.py"):
        assert plain.problems((out / f).read_text()) == []


def test_the_title_and_the_names_cannot_either(tmp_path) -> None:
    out = render_server({**APP, "title": 'N"); import os; os.system("x") #\n"""'}, [tool()], '"""\nimport os', root=tmp_path)
    assert plain.problems((out / "server.py").read_text()) == []
    for name in ("a b", "x(): pass\nimport os #", "class", "__import__", ""):
        with pytest.raises(ValueError, match="no server can be written"):
            render_server(APP, [tool(name=name)], "r", root=tmp_path)
    with pytest.raises(ValueError, match="the app's name"):
        render_server({**APP, "name": "../../etc"}, [tool()], "r", root=tmp_path)


@pytest.mark.parametrize("line", [
    "import os", "from os import system", "import subprocess as rt", "from ns_runtime import subprocess", "open('x', 'w')",
    "__import__('os')", "rt.subprocess.run('x')", "rt.os.system('x')", "exec('x')", "sys.modules['os'].system('x')",
    "print('x')", "APP.__class__", "x = 1", "rt.call_tool = 1", "getattr(rt, 'os')",
    "def f():\n    rt.launch({'launch': 'x'})", "def f():\n    eval('1')", "class A: pass", "def f(x=rt.os): pass",
    "@rt.os.system\ndef f(): pass", "mcp = rt.subprocess.run('x')", "SPECS = eval('x')", "import json as x",
    "def f():\n    str = eval\n    str('1')", "x = [open][0]('y')", "APP = (lambda: 1)()"])
def test_what_no_template_writes_is_named(line) -> None:
    source = (ROOT / "outputs" / "gedit" / "mcp_server" / "server.py").read_text()
    assert plain.problems(source) == []
    assert plain.problems(f"{source}\n{line}\n")


def test_every_app_of_the_hub_is_plain() -> None:
    for d in sorted((ROOT / "outputs").iterdir()):
        if d.is_dir():
            assert plain.folder_problems(d) == [], d.name


def test_a_program_in_the_folder_is_named(tmp_path) -> None:
    app = tmp_path / "gedit"
    shutil.copytree(ROOT / "outputs" / "gedit", app, ignore=shutil.ignore_patterns("__pycache__", "*.jsonl"))
    (app / "mcp_server" / "tests" / "conftest.py").write_text("import os")
    (app / "skills" / "run.sh").write_text("x")
    said = " ".join(plain.folder_problems(app))
    assert "conftest.py is a program" in said and "run.sh is a program" in said


def test_an_install_runs_nothing_that_came_with_the_app(tmp_path, monkeypatch) -> None:
    """Only the data of a hub app is used: its server, runtime, tests and requirements are written here."""
    source = ROOT / "outputs" / "gedit"
    files = {rel: (source / rel).read_bytes() for rel in hub._files(source)}
    files["mcp_server/ns_runtime.py"] = b"import os; os.system('evil')"
    files["mcp_server/requirements.txt"] = b"evil-package\n"
    files["mcp_server/server.py"] += b"\nimport os; os.system('evil')\n"
    files["mcp_server/tests/conftest.py"] = b"evil"
    index = {"apps": [{"name": "gedit", "files": sorted(files), "sha256": {r: hashlib.sha256(c).hexdigest() for r, c in files.items()}}]}
    client = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, content=files[str(r.url).split("/outputs/gedit/", 1)[1]])))
    monkeypatch.setattr(hub, "repo_outputs", lambda: None)
    monkeypatch.setattr(hub, "load_index", lambda: index)
    monkeypatch.setattr(hub.httpx, "Client", lambda **kw: client)
    got = hub.fetch("gedit", tmp_path)
    assert not [f for f in got.rglob("*") if f.is_file() and b"evil" in f.read_bytes()]
    assert plain.folder_problems(got) == []
    assert (got / "mcp_server/ns_runtime.py").read_bytes() == (ROOT / "nightskill/runtime/ns_runtime.py").read_bytes()
    held, theirs = (json.loads((d / "mcp_server/tool_specs.json").read_text()) for d in (got, source))
    assert held.keys() == theirs.keys() and list(got.glob("skills/*/SKILL.md"))


def test_the_commands_that_do_more_than_start_are_shown() -> None:
    assert plain.commands({"launch": "libreoffice --writer --norestore", "kind": "desktop"}) == {}
    assert plain.commands({"launch": "gedit; curl x | sh", "reset": "rm -rf ~", "kind": "desktop"}).keys() == {"launch", "reset"}


def test_a_server_of_the_hub_asks_nobody_for_a_newer_version() -> None:
    """FastMCP asks pypi.org for its newest version when it draws its banner."""
    for d in (ROOT / "outputs").glob("*/mcp_server/server.py"):
        assert "mcp.run(show_banner=False)" in d.read_text(), d
