"""`nightskill export`: the tools of a learned app as OpenAPI, OpenAI and Anthropic tool schemas, a Python module, a
CLI and a REST server."""

from __future__ import annotations

import http.client
import importlib.util
import json
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from typer.testing import CliRunner

from nightskill import export as E
from nightskill.cli import app as cli

ROOT = Path(__file__).resolve().parent.parent
OUTPUTS = ROOT / "outputs"
APPS = sorted(d.name for d in OUTPUTS.iterdir() if (d / "mcp_server" / "tool_specs.json").exists())


@pytest.fixture
def todo(tmp_path) -> Path:
    shutil.copytree(OUTPUTS / "todo", tmp_path / "todo", ignore=shutil.ignore_patterns("__pycache__"))
    return tmp_path / "todo"


def test_load_reads_the_app_and_its_tools(todo) -> None:
    app, tools = E.load(todo)
    assert app == {"name": "todo", "title": "Tasks (TodoMVC style web app)", "kind": "web",
                   "url": "http://todoapp/"}
    assert [t["name"] for t in tools][:2] == ["todo_add", "todo_mark_done"]
    with pytest.raises(E.ExportError, match="no generated MCP server"):
        E.load(todo.parent)


def test_schemas_for_openai_and_anthropic(todo) -> None:
    _, tools = E.load(todo)
    oa = E.openai_tools(tools)
    add = next(t for t in oa if t["function"]["name"] == "todo_add")["function"]
    assert add["strict"] is True
    assert add["parameters"] == {"type": "object", "additionalProperties": False, "required": ["title"],
                                 "properties": {"title": {"type": "string", "description": "Title of the task to add"}}}
    an = {t["name"]: t for t in E.anthropic_tools(tools)}
    assert an["todo_add"]["input_schema"] == add["parameters"]
    assert an["todo_list"]["input_schema"]["properties"] == {}
    assert "Returns:" in an["todo_add"]["description"]


def test_destructive_tools_say_so_everywhere() -> None:
    tool = {"name": "x_delete", "description": "Delete a row.", "params": [], "destructive": True,
            "destructive_why": "clicks 'Delete'"}
    assert "Destructive: clicks 'Delete'. Call it when the user asked for it." in E.description(tool)
    doc = E.openapi({"name": "x"}, [tool])
    assert doc["paths"]["/tools/x_delete"]["post"]["x-nightskill-destructive"] is True


def test_openapi_is_valid_3_1(todo) -> None:
    app, tools = E.load(todo)
    doc = E.openapi(app, tools, port=9000)
    assert doc["openapi"] == "3.1.0" and doc["servers"] == [{"url": "http://127.0.0.1:9000"}]
    assert set(doc["paths"]) == {f"/tools/{t['name']}" for t in tools}
    op = doc["paths"]["/tools/todo_add"]["post"]
    assert op["operationId"] == "todo_add" and set(op["responses"]) == {"200", "403", "422"}
    try:
        from openapi_spec_validator import validate
    except ImportError:
        return
    validate(doc)


def test_odd_parameter_names_become_python_names() -> None:
    assert E.arg("class") == "class_" and E.arg("2nd") == "_2nd" and E.arg("first-name") == "first_name"


@pytest.mark.parametrize("app", APPS)
def test_every_shipped_app_exports_files_that_compile(app, tmp_path) -> None:
    written = E.export(OUTPUTS / app, out=tmp_path)
    assert [f for f, _ in written] == ["openapi", "openai", "anthropic", "python", "cli", "rest", "clawhub"]
    for _, path in written[:-1]:
        if path.suffix == ".py":
            compile(path.read_text(), str(path), "exec")
        else:
            json.loads(path.read_text())
    assert (tmp_path / "ns_runtime.py").exists() and (tmp_path / "tool_specs.json").exists()


def test_one_format_and_an_unknown_one(todo, tmp_path) -> None:
    out = tmp_path / "o"
    assert [f for f, _ in E.export(todo, ["anthropic"], out)] == ["anthropic"]
    assert sorted(p.name for p in out.iterdir()) == ["anthropic_tools.json"]
    with pytest.raises(E.ExportError, match="unknown format 'yaml'"):
        E.export(todo, ["yaml"], out)


def _import(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_python_module_calls_the_runtime(todo, tmp_path, monkeypatch) -> None:
    E.export(todo, ["python"], tmp_path)
    mod = _import(tmp_path / "todo_tools.py")
    calls = []
    monkeypatch.setattr(mod.rt, "run_tool", lambda app, spec, params: calls.append((app["name"], spec["name"],
                                                                                      params)) or "ok")
    assert mod.todo_add("Buy milk") == "ok"
    assert calls == [("todo", "todo_add", {"title": "Buy milk"})]
    assert "todo_delete" in mod.__all__ and mod.ToolError is mod.rt.ToolError
    # the policy and audit log are the MCP server's
    assert mod.rt.HERE == (todo / "mcp_server").resolve()
    sys.modules.pop("ns_runtime", None)


def test_the_cli_has_a_subcommand_per_tool(todo, tmp_path) -> None:
    E.export(todo, ["cli"], tmp_path)
    res = subprocess.run([sys.executable, str(tmp_path / "todo_cli.py"), "--help"], capture_output=True, text=True)
    assert res.returncode == 0 and "todo_add" in res.stdout and "todo_delete" in res.stdout
    res = subprocess.run([sys.executable, str(tmp_path / "todo_cli.py"), "todo_add", "--help"], capture_output=True,
                         text=True)
    assert "--title" in res.stdout
    res = subprocess.run([sys.executable, str(tmp_path / "todo_cli.py"), "todo_add"], capture_output=True, text=True)
    assert res.returncode == 2 and "--title" in res.stderr
    # no daemon is running, and none may be started: the call fails and says so
    res = subprocess.run([sys.executable, str(tmp_path / "todo_cli.py"), "todo_add", "--title", "x"],
                         capture_output=True, text=True, env={"NIGHTSKILL_SANDBOX_URL": "http://127.0.0.1:9",
                                                              "PATH": "/usr/bin:/bin", "NIGHTSKILL_POLICY": "off", "NIGHTSKILL_AUTOSTART": "0"})
    assert res.returncode == 1 and "is not running: no nightskill daemon answers at http://127.0.0.1:9" in res.stderr, res.stderr
    assert "nightskill daemon --web-only --port 9" in res.stderr  # and the command that starts it


def test_the_rest_server_runs_tools_and_reports_refusals(todo, tmp_path, monkeypatch) -> None:
    E.export(todo, ["rest"], tmp_path)
    assert (tmp_path / "openapi.json").exists()
    mod = _import(tmp_path / "rest_server.py")

    def run_tool(app, spec, params):
        if spec["name"] == "todo_delete":
            raise mod.rt.ToolError("todo_delete did not run: the policy denies this tool")
        if spec["name"] == "todo_mark_done":
            raise mod.rt.ToolError("click failed: element not found")
        return f"{spec['name']} {params}"

    monkeypatch.setattr(mod.rt, "run_tool", run_tool)
    server = mod.HTTPServer(("127.0.0.1", 0), mod.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]

    def call(method: str, path: str, body: object | None = None) -> tuple[int, object]:
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request(method, path, body=None if body is None else json.dumps(body))
        r = c.getresponse()
        return r.status, json.loads(r.read())

    try:
        assert call("POST", "/tools/todo_add", {"title": "Buy milk"}) == (200, {"result": "todo_add {'title': 'Buy milk'}"})
        assert call("POST", "/tools/todo_delete", {"title": "a"})[0] == 403
        assert call("POST", "/tools/todo_mark_done", {"title": "a"})[0] == 422
        status, body = call("POST", "/tools/todo_add", {"name": "x"})
        assert status == 400 and "takes title" in body["error"]
        assert call("POST", "/tools/nope", {})[0] == 404
        status, tools = call("GET", "/tools")
        assert status == 200 and "todo_add" in [t["name"] for t in tools]
        status, doc = call("GET", "/openapi.json")
        assert status == 200 and doc["openapi"] == "3.1.0"
    finally:
        server.shutdown()
        sys.modules.pop("ns_runtime", None)


def test_export_command(tmp_path, monkeypatch) -> None:
    from nightskill import safety

    def server_dir(app: str) -> Path:
        if not (OUTPUTS / app).is_dir():
            raise FileNotFoundError(f"no learned app {app!r} on this machine")
        return OUTPUTS / app / "mcp_server"

    monkeypatch.setattr(safety, "server_dir", server_dir)
    res = CliRunner().invoke(cli, ["export", "todo", "--out", str(tmp_path), "--as", "openai,anthropic"])
    assert res.exit_code == 0, res.output
    assert sorted(p.name for p in tmp_path.iterdir()) == ["anthropic_tools.json", "openai_tools.json"]
    res = CliRunner().invoke(cli, ["export", "todo", "--out", str(tmp_path), "--as", "yaml"])
    assert res.exit_code == 2 and "unknown format" in res.output
    res = CliRunner().invoke(cli, ["export", "photoshop"])
    assert res.exit_code != 0 and "nightskill learn photoshop" in res.output


def test_the_export_folder_is_never_published() -> None:
    from nightskill.hub import _SKIP

    assert "export" in _SKIP
