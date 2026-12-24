"""`nightskill demo`: try learned tools on a real no-API app in one command, with no Docker and no API key.

    uv tool install "nightskill[demo]"     # or pip, in a venv
    nightskill demo

It starts three things on this machine and keeps them up until Ctrl-C:

* Acme CRM (nightskill/demo/acme_crm), a Django admin with customers and orders and no API, on port 8091.
  Every browser session gets its own copy of the seed database, so nothing you do changes the next run.
* A browser slot (`nightskill daemon --web-only`, Playwright's Chromium) on port 7001: what the tools drive.
* The tools nightskill learned from that CRM (outputs/admin-panel in the hub): Agent Skills for Claude Code,
  and its MCP server, registered with `claude mcp add` when the claude CLI is installed.

Then you ask Claude Code a question about the CRM, and it answers by operating the app.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import httpx
from rich.console import Console

from nightskill.errors import Problem

APP = "admin-panel"
CRM_DIR = Path(__file__).parent / "acme_crm"
TRY = ("admin_panel_filter_customers_by_status", "status=Lead")
QUESTION = "Which Acme CRM customers are leads? Make Linus Torvalds active."


class DemoError(Problem):
    """A problem the user can fix (a missing extra, a busy port): printed without a traceback."""


@dataclass
class DemoOptions:
    host: str = "127.0.0.1"
    crm_port: int = 8091
    daemon_port: int = 7001
    show_browser: bool = True  # a visible browser window, where the machine has a screen
    register: bool = True  # register the MCP server with the claude CLI
    data_dir: Path | None = None

    @property
    def crm_url(self) -> str:
        return f"http://{self.host}:{self.crm_port}/admin/"

    @property
    def daemon_url(self) -> str:
        return f"http://{self.host}:{self.daemon_port}"


def home(opts: DemoOptions) -> Path:
    """Where the demo keeps its database and the downloaded tools: ~/.nightskill unless --data-dir says otherwise."""
    return opts.data_dir or Path(os.environ.get("NIGHTSKILL_DEMO_DIR") or Path.home() / ".nightskill")


def check_extras() -> None:
    missing = []
    for module, package in (("django", "django"), ("fastmcp", "fastmcp"), ("playwright", "playwright"),
                            ("uvicorn", "uvicorn")):
        try:
            __import__(module)
        except ImportError:
            missing.append(package)
    if missing:
        raise DemoError(f"the demo needs {', '.join(missing)}, which is not installed", 'pip install "nightskill[demo]"')


def has_screen() -> bool:
    from nightskill.drivers.browser import has_screen as screen

    return screen()


def crm_env(folder: Path) -> dict[str, str]:
    return {**os.environ, "DJANGO_SETTINGS_MODULE": "settings", "ACME_SEED_DB": str(folder / "seed.sqlite3"),
            "ACME_SESSION_DIR": str(folder / "sessions"), "PYTHONDONTWRITEBYTECODE": "1"}


def seed_crm(folder: Path, console: Console) -> None:
    """The seed database: built once, then copied for every browser session."""
    if (folder / "seed.sqlite3").exists():
        return
    console.print("Building the Acme CRM database (once)...")
    env = crm_env(folder)
    for args in (["migrate", "--noinput"], ["seed"]):
        done = subprocess.run([sys.executable, "manage.py", *args], cwd=CRM_DIR, env=env,
                              capture_output=True, text=True)
        if done.returncode != 0:
            (folder / "seed.sqlite3").unlink(missing_ok=True)
            raise DemoError(f"could not build the CRM database: {(done.stderr or done.stdout).strip()[-400:]}",
                            'reinstall the extra (pip install "nightskill[demo]") and run the demo again')


def start_crm(opts: DemoOptions, folder: Path) -> subprocess.Popen:
    log = open(folder / "crm.log", "ab")  # noqa: SIM115 - the child writes to it until the demo ends
    return subprocess.Popen(
        [sys.executable, "manage.py", "runserver", "--insecure", "--noreload", f"{opts.host}:{opts.crm_port}"],
        cwd=CRM_DIR, env=crm_env(folder), stdout=log, stderr=subprocess.STDOUT)


def start_daemon(opts: DemoOptions, folder: Path) -> subprocess.Popen:
    env = {**os.environ, "NIGHTSKILL_BROWSER_HEADLESS": "false" if opts.show_browser and has_screen() else "true"}
    log = open(folder / "daemon.log", "ab")  # noqa: SIM115
    return subprocess.Popen(
        [sys.executable, "-m", "nightskill.sandbox.daemon", "--slot", "301", "--port", str(opts.daemon_port),
         "--host", opts.host, "--web-only"], env=env, stdout=log, stderr=subprocess.STDOUT)


def wait_http(url: str, proc: subprocess.Popen, what: str, log: Path, timeout: float = 90) -> None:
    end = time.time() + timeout
    while time.time() < end:
        if proc.poll() is not None:
            tail = log.read_text(errors="replace")[-600:] if log.exists() else ""
            raise DemoError(f"{what} stopped (exit {proc.returncode}). Its log, {log}:\n{tail}",
                            "the end of its log above says why; fix that, then run the demo again")
        try:
            if httpx.get(url, timeout=2).status_code < 500:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    raise DemoError(f"{what} did not answer on {url} within {int(timeout)} s",
                    f"its log, {log}, says why; run the demo again once it is fixed")


def stop(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


def check_port(host: str, port: int, flag: str) -> None:
    from nightskill.lite import port_free

    if not port_free(host, port):
        raise DemoError(f"port {port} is in use", f"use the demo that already runs, stop what runs there, or pick another port with {flag}")


def install_tools(opts: DemoOptions, console: Console) -> tuple[Path, str, bool]:
    """The CRM's learned tools: Agent Skills for Claude Code, and the MCP server command.
    Returns (folder, the claude mcp add command, whether it was registered)."""
    from nightskill import hub
    from nightskill.generation.install import install

    folder = hub.fetch(APP, dest_root=home(opts) / "outputs")
    server = folder.resolve() / "mcp_server" / "server.py"
    name = f"nightskill-{APP}"
    cmd = ["claude", "mcp", "add", "-s", "user", name, "-e", f"NIGHTSKILL_SANDBOX_URL={opts.daemon_url}",
           "-e", f"NIGHTSKILL_APP_URL={opts.crm_url}", "--", sys.executable, str(server)]
    shown = " ".join(f'"{c}"' if " " in c else c for c in cmd)
    registered = False
    if opts.register and shutil.which("claude"):
        subprocess.run(["claude", "mcp", "remove", "-s", "user", name], capture_output=True, text=True)
        done = subprocess.run(cmd, capture_output=True, text=True)
        registered = done.returncode == 0
        if not registered:
            console.print(f"[yellow]claude mcp add failed: {(done.stderr or done.stdout).strip()[:300]}[/yellow]")
    # After `claude mcp add`: on a computer where Claude Code never ran, that makes its folder.
    try:
        res = install(APP, agent="claude", outputs=folder.parent)
        console.print(f"Installed {len(res['installed'])} Agent Skills into {res['target']}")
    except (FileNotFoundError, ValueError) as exc:  # no Claude Code on this machine: the MCP server still works
        if registered:
            console.print(f"[yellow]Agent Skills not installed: {exc}[/yellow]")
    return folder, shown, registered


def ready(opts: DemoOptions, cmd: str, registered: bool) -> list[str]:
    """What to do now, in another terminal: with an agent, or without one."""
    from rich.markup import escape

    from nightskill.runtime.ns_runtime import command

    job = [f"Then make one command of what it did, and run that with no model:\n  {command('job', 'save', 'leads')}\n"
           f"  {command('run', 'leads')}\n"]
    if registered:
        lines = ["Registered the MCP server with Claude Code (claude mcp add -s user).",
                 f"\n[bold]Ready. Now ask Claude Code, in another terminal:[/bold]\n  claude \"{QUESTION}\"\n", *job]
    else:
        lines = [f"\n[bold]Ready. Try a tool in another terminal, no agent needed:[/bold]\n  {command('run', *TRY)}\n",
                 f"To give the tools to Claude Code, run this and then ask it \"{QUESTION}\"\n  {escape(cmd)}\n", *job]
    return [*lines, f"The tools click through the CRM. Open {opts.crm_url} to look at it yourself. Ctrl-C stops the demo."]


def run_demo(opts: DemoOptions, console: Console | None = None) -> None:
    console = console or Console()
    check_extras()
    check_port(opts.host, opts.crm_port, "--crm-port")
    check_port(opts.host, opts.daemon_port, "--daemon-port")
    from nightskill.lite import ensure_chromium

    # A Claude Code session keeps the tools it found when it started: one opened too early never gets these.
    console.print('[bold]Getting the demo ready.[/bold] Start Claude Code only after "Ready" shows here: a session '
                  "that is already open does not get the new tools.")
    folder = home(opts) / "demo"
    folder.mkdir(parents=True, exist_ok=True)
    ensure_chromium(console)
    seed_crm(folder, console)
    crm = daemon = None
    try:
        crm = start_crm(opts, folder)
        daemon = start_daemon(opts, folder)
        wait_http(opts.crm_url, crm, "The CRM", folder / "crm.log")
        wait_http(f"{opts.daemon_url}/health", daemon, "The browser slot", folder / "daemon.log")
        console.print(f"Acme CRM on {opts.crm_url} (a Django admin with no API), browser slot on {opts.daemon_url}")
        _, cmd, registered = install_tools(opts, console)
        for line in ready(opts, cmd, registered):
            console.print(line, highlight=False, soft_wrap=True)
        while True:
            time.sleep(1)
            for proc, what, log in ((crm, "The CRM", "crm.log"), (daemon, "The browser slot", "daemon.log")):
                if proc.poll() is not None:
                    raise DemoError(f"{what} stopped", f"its log, {folder / log}, says why")
    except KeyboardInterrupt:
        console.print("\nDemo stopped.")
    finally:
        stop(daemon)
        stop(crm)
