"""Smoke test of an installed nightskill wheel, run from outside the checkout (CI, .github/workflows/ci.yml).

    python -I scripts/wheel_smoke.py demo       # needs nightskill[demo]: the Acme CRM, its browser slot, its tools
    python -I scripts/wheel_smoke.py web-only   # needs nightskill[lite]: `daemon --web-only` with no DISPLAY

`demo` starts `nightskill demo`, then calls one read and one write tool of the CRM through MCP. `web-only` starts
`nightskill daemon --web-only` with no screen and no NIGHTSKILL_BROWSER_HEADLESS, then adds and lists a task of the
example todo app (served by the slot itself, outside Docker Compose) through its MCP server. No API key is used.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx


def wait(url: str, proc: subprocess.Popen, log: Path, timeout: float = 240) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if proc.poll() is not None:
            raise SystemExit(f"{proc.args} stopped:\n{log.read_text()[-3000:]}")
        try:
            if httpx.get(url, timeout=3).status_code < 400:
                return
        except httpx.HTTPError:
            pass
        time.sleep(1)
    raise SystemExit(f"{url} did not answer in {timeout:.0f}s:\n{log.read_text()[-3000:]}")


async def call_tools(server: Path, env: dict[str, str], calls: list[tuple[str, dict]]) -> list[str]:
    from fastmcp import Client
    from fastmcp.client.transports import StdioTransport

    out = []
    transport = StdioTransport(command=sys.executable, args=[str(server)], env=env, cwd=str(server.parent))
    async with Client(transport) as client:
        names = {t.name for t in await client.list_tools()}
        for name, args in calls:
            assert name in names, f"{name} is not among the tools: {sorted(names)}"
            res = await client.call_tool(name, args)
            text = res.content[0].text if res.content else ""
            print(f"{name}({json.dumps(args)}) -> {text[:300]}")
            out.append(text)
    return out


def stop(proc: subprocess.Popen) -> None:
    """Ctrl-C, as a user stops it: `nightskill demo` then stops the CRM and the browser slot it started."""
    proc.send_signal(signal.SIGINT)
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()


def demo(work: Path) -> None:
    # The demo installs Agent Skills for Claude Code: into the test's folder, not the runner's ~/.claude.
    env = {**os.environ, "NIGHTSKILL_DEMO_DIR": str(work), "NIGHTSKILL_CLAUDE_SKILLS_DIR": str(work / "skills")}
    log = work / "demo.log"
    proc = subprocess.Popen(["nightskill", "demo", "--headless", "--no-register"], env=env, cwd=work,
                            stdout=log.open("w"), stderr=subprocess.STDOUT)
    try:
        wait("http://127.0.0.1:8091/admin/", proc, log)
        wait("http://127.0.0.1:7001/health", proc, log)
        server = work / "outputs" / "admin-panel" / "mcp_server" / "server.py"
        end = time.monotonic() + 120
        while not server.exists() and time.monotonic() < end:
            time.sleep(1)
        assert server.exists(), f"the demo did not download its tools:\n{log.read_text()[-3000:]}"
        tool_env = {**os.environ, "NIGHTSKILL_SANDBOX_URL": "http://127.0.0.1:7001",
                    "NIGHTSKILL_APP_URL": "http://127.0.0.1:8091/admin/", "NIGHTSKILL_DATA_DIR": str(work / "data")}
        found, added, again = asyncio.run(call_tools(server, tool_env, [
            ("admin_panel_search_customers", {"name": "a"}),
            ("admin_panel_add_customer", {"name": "Wheel Smoke", "email": "smoke@example.com", "company": "CI",
                                          "city": "Berlin", "status": "Lead"}),
            ("admin_panel_search_customers", {"name": "Wheel Smoke"}),
        ]))
        assert found.strip() not in ("", "[]"), "the read tool found no customers"
        assert "Wheel Smoke" in again, "the customer the write tool added is not found"
    finally:
        stop(proc)


def web_only(work: Path) -> None:
    env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY", "NIGHTSKILL_BROWSER_HEADLESS")}
    log = work / "daemon.log"
    proc = subprocess.Popen(["nightskill", "daemon", "--web-only", "--port", "7011"], env=env, cwd=work,
                            stdout=log.open("w"), stderr=subprocess.STDOUT)
    try:
        wait("http://127.0.0.1:7011/health", proc, log)
        from nightskill import hub

        folder = hub.fetch("todo", dest_root=work / "outputs")
        server = folder / "mcp_server" / "server.py"
        # The example todo app by its Compose name: outside Compose the slot serves it on 127.0.0.1 itself.
        tool_env = {**env, "NIGHTSKILL_SANDBOX_URL": "http://127.0.0.1:7011", "NIGHTSKILL_APP_URL": "http://todoapp/",
                    "NIGHTSKILL_DATA_DIR": str(work / "data")}
        _, listed = asyncio.run(call_tools(server, tool_env, [("todo_add", {"title": "wheel smoke task"}),
                                                              ("todo_list", {})]))
        assert "wheel smoke task" in listed, "the task the write tool added is not listed"
        page = httpx.get("http://127.0.0.1:8097/", timeout=5)
        assert page.status_code == 200 and "New task title" in page.text, "the example todo page is not served"
    finally:
        stop(proc)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("demo", "web-only"):
        raise SystemExit(__doc__)
    if shutil.which("nightskill") is None:
        raise SystemExit("nightskill is not on PATH: install the wheel first")
    with tempfile.TemporaryDirectory() as tmp:
        (demo if mode == "demo" else web_only)(Path(tmp))
    print(f"wheel smoke test ({mode}) passed")
