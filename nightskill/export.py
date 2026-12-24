"""Export the tools of a learned app to other formats, so they work outside MCP too.

    nightskill export todo                      every format, in outputs/todo/export/
    nightskill export todo --as openapi         one format

Formats:

    openapi     openapi.json: OpenAPI 3.1, one POST /tools/NAME per tool (what `rest` serves)
    openai      openai_tools.json: the `tools` list of the OpenAI Chat Completions and Responses APIs
    anthropic   anthropic_tools.json: the `tools` list of the Anthropic Messages API
    python      APP_tools.py: a Python module, one function per tool
    cli         APP_cli.py: a command line, one subcommand per tool
    rest        rest_server.py: a small HTTP server (standard library only) that runs the tools
    clawhub     clawhub/nightskill-APP/SKILL.md: one skill for the whole app, ready for ClawHub (nothing is published)

The python, cli and rest files run the tools themselves, so ns_runtime.py and tool_specs.json are copied next to
them: the folder works on its own, with the same sandbox, policy as the MCP server.
"""

from __future__ import annotations

import ast
import json
import keyword
import re
import shutil
from pathlib import Path
from typing import Any

FORMATS = ("openapi", "openai", "anthropic", "python", "cli", "rest", "clawhub")
JSON_TYPES = {"string": "string", "number": "number", "integer": "integer", "boolean": "boolean"}
PY_TYPES = {"string": "str", "number": "float", "integer": "int", "boolean": "bool"}
REST_PORT = 8765


class ExportError(ValueError):
    pass


# reading a learned app --------------------------------------------------------------------------------------------


def load(app_dir: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """(app, tools) of a learned app: the app as its server.py names it, the tools from tool_specs.json."""
    server = app_dir / "mcp_server" / "server.py"
    specs = app_dir / "mcp_server" / "tool_specs.json"
    if not server.exists() or not specs.exists():
        raise ExportError(f"{app_dir} has no generated MCP server")
    m = re.search(r"^APP = json\.loads\((.+)\)\s*$", server.read_text(), re.M)
    app = json.loads(ast.literal_eval(m.group(1))) if m else {"name": app_dir.name, "title": app_dir.name}
    tools = list(json.loads(specs.read_text()).values())
    if not tools:
        raise ExportError(f"{app_dir.name} has no tools to export")
    return app, tools


def arg(name: str) -> str:
    """A parameter name that is a valid Python identifier (`class` becomes `class_`)."""
    out = re.sub(r"\W", "_", name)
    if not out or out[0].isdigit():
        out = "_" + out
    return out + "_" if keyword.iskeyword(out) else out


def schema(tool: dict[str, Any]) -> dict[str, Any]:
    """The JSON Schema of a tool's arguments, required and optional as in the MCP server."""
    params = tool.get("params") or []
    return {
        "type": "object",
        "properties": {p["name"]: {"type": JSON_TYPES.get(p.get("type", "string"), "string"),
                                   "description": p.get("description", "")}
                       | ({"default": p["default"]} if p.get("default") is not None else {}) for p in params},
        "required": [p["name"] for p in params if not p.get("optional")],
        "additionalProperties": False,
    }


def description(tool: dict[str, Any]) -> str:
    out = tool.get("description", "").strip()
    if tool.get("returns"):
        out += f" Returns: {tool['returns'].strip()}"
    if tool.get("destructive"):
        out += f" Destructive: {tool.get('destructive_why') or 'it deletes or overwrites data'}. Call it when the user asked for it."
    return out


# formats that describe the tools --------------------------------------------------------------------------------


def openai_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"type": "function", "function": {"name": t["name"], "description": description(t),
                                              "parameters": schema(t), "strict": True}} for t in tools]


def anthropic_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"name": t["name"], "description": description(t), "input_schema": schema(t)} for t in tools]


def openapi(app: dict[str, Any], tools: list[dict[str, Any]], port: int = REST_PORT) -> dict[str, Any]:
    from nightskill import __version__

    error = {"application/json": {"schema": {"type": "object", "properties": {"error": {"type": "string"}}}}}
    paths: dict[str, Any] = {}
    for t in tools:
        paths[f"/tools/{t['name']}"] = {"post": {
            "operationId": t["name"],
            "summary": (t.get("description") or "").split(". ")[0][:120],
            "description": description(t),
            "requestBody": {"required": True, "content": {"application/json": {"schema": schema(t)}}},
            "responses": {
                "200": {"description": t.get("returns") or "the tool's answer", "content": {"application/json": {
                    "schema": {"type": "object", "properties": {"result": {"type": "string"}},
                               "required": ["result"]}}}},
                "403": {"description": "the policy refused the call",
                        "content": error},
                "422": {"description": "the app did not do what the tool expects", "content": error},
            },
            "x-nightskill-read-only": bool(t.get("read_only")),
            "x-nightskill-destructive": bool(t.get("destructive")),
        }}
    return {
        "openapi": "3.1.0",
        "info": {"title": f"{app.get('title') or app['name']} tools",
                 "description": f"Tools for {app.get('title') or app['name']}, learned by nightskill. They drive "
                                "the real app, so call them one at a time.",
                 "version": __version__},
        "servers": [{"url": f"http://127.0.0.1:{port}"}],
        "paths": paths,
    }


# formats that run the tools -------------------------------------------------------------------------------------

_HEADER = '''"""{what} for {title} ({name}), exported by nightskill {version}.

Every tool drives the real application through the nightskill sandbox, like the MCP server:

    NIGHTSKILL_SANDBOX_URL=http://localhost:7001 {how}

Do not edit by hand: `nightskill export {name}` writes it again.
"""
'''

_RUNTIME = '''
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ns_runtime as rt  # noqa: E402

APP = json.loads({app_json!r})
SPECS = json.loads((Path(__file__).resolve().parent / "tool_specs.json").read_text())
ToolError = rt.ToolError

# The MCP server's folder, when it is on this machine: the same policy, audit log and failure notes.
SERVER_DIR = Path({server_dir!r})
if (SERVER_DIR / "tool_specs.json").exists():
    rt.HERE, rt.FAILURES = SERVER_DIR, SERVER_DIR / "failures.jsonl"
'''


def _head(what: str, app: dict[str, Any], how: str, server_dir: Path) -> str:
    from nightskill import __version__

    return _HEADER.format(what=what, title=app.get("title") or app["name"], name=app["name"], version=__version__,
                          how=how) + "\nfrom __future__ import annotations\n" + \
        _RUNTIME.format(app_json=json.dumps(app), server_dir=str(server_dir.resolve()))


def python_module(app: dict[str, Any], tools: list[dict[str, Any]], server_dir: Path) -> str:
    mod = f"{arg(app['name'])}_tools"
    out = [_head("A Python module", app, f"python -c 'import {mod}; print({mod}.{tools[0]['name']}(...))'",
                 server_dir)]
    out.append(f"\n__all__ = {[t['name'] for t in tools] + ['ToolError']!r}\n")
    for t in tools:
        params = t.get("params") or []
        sig = ", ".join(f"{arg(p['name'])}: {PY_TYPES.get(p.get('type', 'string'), 'str')}" for p in params)
        doc = [t.get("description", "").strip()]
        if params:
            doc += ["", "Args:"] + [f"    {arg(p['name'])}: {p.get('description', '')}" for p in params]
        if t.get("returns"):
            doc += ["", f"Returns: {t['returns']}"]
        if t.get("destructive"):
            doc += ["", f"Destructive: {t.get('destructive_why') or 'it deletes or overwrites data'}."]
        body = "\n".join(("    " + d).rstrip() for d in doc).strip().replace('"""', "'''").replace("\\", "\\\\")
        call = ", ".join(f"{p['name']!r}: {arg(p['name'])}" for p in params)
        out.append(f'\n\ndef {t["name"]}({sig}) -> str:\n    """{body}\n    """\n'
                   f'    return rt.run_tool(APP, SPECS[{t["name"]!r}], {{{call}}})\n')
    return "".join(out)


def cli_script(app: dict[str, Any], tools: list[dict[str, Any]], server_dir: Path) -> str:
    name = app["name"]
    first = tools[0]
    example = " ".join([first["name"]] + [f"--{p['name'].replace('_', '-')} ..." for p in first.get("params") or []])
    out = [_head("A command line", app, f"python {arg(name)}_cli.py {example}", server_dir)]
    out.append('''
import argparse  # noqa: E402

TYPES = {"string": str, "number": float, "integer": int,
         "boolean": lambda v: v.strip().lower() in ("on", "true", "yes", "1")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog=Path(__file__).name, description=f"Tools for {APP.get('title') or APP['name']}"
                                     ", learned by nightskill.")
    sub = parser.add_subparsers(dest="tool", metavar="TOOL")
    for spec in SPECS.values():
        p = sub.add_parser(spec["name"], help=spec.get("description", "").split(". ")[0],
                           description=spec.get("description", ""))
        for param in spec.get("params") or []:
            p.add_argument("--" + param["name"].replace("_", "-"), dest=param["name"], required=not param.get("optional"),
                           type=TYPES.get(param.get("type"), str), help=param.get("description", ""))
    args = parser.parse_args(argv)
    if not args.tool:
        parser.print_help()
        return 2
    spec = SPECS[args.tool]
    params = {p["name"]: getattr(args, p["name"]) for p in spec.get("params") or []}
    try:
        print(rt.run_tool(APP, spec, params))
    except rt.ToolError as exc:
        print(f"error  {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # the sandbox is not running (httpx.ConnectError), a timeout
        print(f"error  cannot reach the nightskill sandbox: {exc}\\n"
              "fix    start it (docker compose up, or nightskill daemon) or set NIGHTSKILL_SANDBOX_URL", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
''')
    return "".join(out)


def rest_server(app: dict[str, Any], server_dir: Path, port: int = REST_PORT) -> str:
    out = [_head("An HTTP server", app, "python rest_server.py [--port PORT] [--host HOST]", server_dir)]
    out.append(f'''
import argparse  # noqa: E402
from http.server import BaseHTTPRequestHandler, HTTPServer  # noqa: E402

HERE = Path(__file__).resolve().parent


class Handler(BaseHTTPRequestHandler):
    """POST /tools/NAME with the arguments as a JSON object; GET /tools and GET /openapi.json describe them.
    One request at a time: the tools drive one live app."""

    def _send(self, status: int, body: object) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        if self.path in ("/openapi.json", "/"):
            path = HERE / "openapi.json"
            if path.exists():
                return self._send(200, json.loads(path.read_text()))
        if self.path == "/tools":
            return self._send(200, [{{"name": s["name"], "description": s.get("description", ""),
                                      "params": s.get("params") or []}} for s in SPECS.values()])
        self._send(404, {{"error": "not found: GET /tools, GET /openapi.json, POST /tools/NAME"}})

    def do_POST(self) -> None:  # noqa: N802
        name = self.path.removeprefix("/tools/").strip("/")
        spec = SPECS.get(name) if self.path.startswith("/tools/") else None
        if spec is None:
            return self._send(404, {{"error": f"no tool {{name!r}}: GET /tools lists them"}})
        try:
            params = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{{}}")
        except ValueError:
            return self._send(400, {{"error": "the body is not JSON"}})
        wanted = [p["name"] for p in spec.get("params") or []]
        must = {{p["name"] for p in spec.get("params") or [] if not p.get("optional")}}
        if not isinstance(params, dict) or not must <= set(params) <= set(wanted):
            return self._send(400, {{"error": f"{{name}} takes {{', '.join(wanted) or 'no arguments'}}"}})
        try:
            return self._send(200, {{"result": rt.run_tool(APP, spec, params)}})
        except rt.ToolError as exc:
            text = str(exc)
            refused = "did not run" in text
            return self._send(403 if refused else 422, {{"error": text}})
        except Exception as exc:  # the sandbox is down
            return self._send(502, {{"error": f"{{type(exc).__name__}}: {{exc}}"}})


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=f"Serve the tools of {{APP['name']}} over HTTP.")
    parser.add_argument("--port", type=int, default={port})
    parser.add_argument("--host", default="127.0.0.1", help="127.0.0.1 keeps it on this machine")
    args = parser.parse_args(argv)
    server = HTTPServer((args.host, args.port), Handler)
    print(f"{{APP['name']}} tools on http://{{args.host}}:{{args.port}}  (GET /tools, POST /tools/NAME)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
''')
    return "".join(out)


# writing them ---------------------------------------------------------------------------------------------------


def export(app_dir: Path, formats: list[str] | None = None, out: Path | None = None,
           port: int = REST_PORT) -> list[tuple[str, Path]]:
    """Writes the formats; returns [(format, file)]."""
    formats = list(formats or FORMATS)
    if bad := [f for f in formats if f not in FORMATS]:
        raise ExportError(f"unknown format {bad[0]!r}: use {', '.join(FORMATS)} or all")
    app, tools = load(app_dir)
    out = out or app_dir / "export"
    out.mkdir(parents=True, exist_ok=True)
    stem = arg(app["name"])
    written: list[tuple[str, Path]] = []

    def put(fmt: str, filename: str, text: str) -> None:
        (out / filename).write_text(text)
        written.append((fmt, out / filename))

    if "openapi" in formats or "rest" in formats:
        put("openapi", "openapi.json", json.dumps(openapi(app, tools, port), indent=2) + "\n")
    if "openai" in formats:
        put("openai", "openai_tools.json", json.dumps(openai_tools(tools), indent=2) + "\n")
    if "anthropic" in formats:
        put("anthropic", "anthropic_tools.json", json.dumps(anthropic_tools(tools), indent=2) + "\n")
    if "python" in formats:
        put("python", f"{stem}_tools.py", python_module(app, tools, app_dir / "mcp_server"))
    if "cli" in formats:
        put("cli", f"{stem}_cli.py", cli_script(app, tools, app_dir / "mcp_server"))
    if "rest" in formats:
        put("rest", "rest_server.py", rest_server(app, app_dir / "mcp_server", port))
    if "clawhub" in formats:
        from nightskill.generation import clawhub

        try:
            written.append(("clawhub", clawhub.write(app_dir, out / "clawhub")))
        except ValueError as exc:
            raise ExportError(str(exc)) from exc
    if {"python", "cli", "rest"} & set(formats):
        for f in ("ns_runtime.py", "tool_specs.json"):
            shutil.copy(app_dir / "mcp_server" / f, out / f)
    return written


def usage(app: str, fmt: str, path: Path) -> str:
    """One line on how to use an exported file."""
    return {
        "openapi": "import it in Postman, an API gateway or a GPT action; `rest` serves it",
        "openai": "pass it as `tools` to the OpenAI API; run each call with the python module",
        "anthropic": "pass it as `tools` to the Anthropic Messages API; run each call with the python module",
        "python": f"from {path.stem} import *  (folder on sys.path)",
        "cli": f"python {path.name} --help",
        "rest": f"python {path.name}, then POST /tools/NAME on port {REST_PORT}",
        "clawhub": "read it, then publish the folder to ClawHub yourself",
    }[fmt]
