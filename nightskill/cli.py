"""The `nightskill` command line.

Most commands talk to the API over HTTP, so they work the same from the host
and from inside a container (`docker compose exec api nightskill ...`).
`serve`, `worker`, `hello`, `test` and `install-skills` run locally.
"""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import webbrowser
from collections import Counter
from pathlib import Path
from typing import Any, Optional

import typer
from rich.console import Console
from rich.table import Table

from nightskill import __version__
from nightskill.config import get_settings
from nightskill.errors import Problem, api_unreachable, explain, http_problem, missing_module, run_cli, show
from nightskill.sessions import with_session

# Never print local variables in tracebacks: they can hold API keys.
app = typer.Typer(help="nightskill: a copilot for Claude Code, Codex, Gemini CLI, Cursor and OpenClaw that learns from your sessions. It also makes tools of jobs that come back and of apps with no API.", no_args_is_help=True,
                  add_completion=False, pretty_exceptions_show_locals=False)
memory_app = typer.Typer(help="Inspect and maintain the hierarchical memory.", no_args_is_help=True)
app.add_typer(memory_app, name="memory")
session_app = typer.Typer(help="Your logins from your own Chrome, for the sandbox browser.", no_args_is_help=True)
app.add_typer(session_app, name="session")
credentials_app = typer.Typer(help="Logins for the sites runs explore (typed into the site's form, never sent to a model).",
                              no_args_is_help=True)
app.add_typer(credentials_app, name="credentials")
console = Console()


def _api() -> str:
    return os.environ.get("NIGHTSKILL_API_URL", get_settings().api_url).rstrip("/")


def _usd(value: Any) -> str:
    """$0.50, but $0.004 for budgets below a cent (they are useful for quick checks)."""
    v = float(value or 0)
    return f"${v:.2f}" if v >= 0.01 or v == 0 else f"${v:.4f}"


def _req(method: str, path: str, **kw: Any) -> Any:
    import httpx

    try:
        r = httpx.request(method, f"{_api()}{path}", timeout=kw.pop("timeout", 30), **kw)
    except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
        _fail(api_unreachable(_api()))
        raise typer.Exit(2) from exc
    except httpx.HTTPError as exc:
        _fail(explain(exc))
        raise typer.Exit(2) from exc
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail", r.text)
        except ValueError:
            detail = r.text
        _fail(http_problem(r.status_code, str(detail), path))
    return r.json()


def _fail(p: Problem | BaseException, fix: str = "") -> None:
    """Prints what happened and what to do, then ends the command with the problem's exit code."""
    p = explain(p) if not isinstance(p, Problem) else p
    show(console, p.what, fix or p.fix)
    raise typer.Exit(p.code)


def _open(url: str, no_browser: bool) -> None:
    console.print(f"Live view: [bold cyan]{url}[/bold cyan]")
    if no_browser or os.environ.get("NIGHTSKILL_NO_BROWSER") or Path("/.dockerenv").exists():
        return
    try:
        webbrowser.open(url, new=2)
    except Exception:  # noqa: BLE001
        pass


# Services ----------------------------------------------------------------------


@app.command()
def version() -> None:
    """Print the version."""
    console.print(__version__)


def _print_version(value: bool) -> None:
    if value:
        console.print(__version__)
        raise typer.Exit()


@app.callback()
def _main(show_version: bool = typer.Option(False, "--version", "-V", is_eager=True, callback=_print_version,
                                            help="Print the version and exit.")) -> None:
    """nightskill: a copilot for Claude Code, Codex, Gemini CLI, Cursor and OpenClaw that learns from your sessions. It also makes tools of jobs that come back and of apps with no API."""
    from nightskill.generation.install import update_learned_apps

    try:
        updated = update_learned_apps()
    except Exception:  # noqa: BLE001  (never in the way of the command itself)
        return
    if updated:  # on stderr: the output of the command may be JSON
        Console(stderr=True).print(f"[dim]Updated the tools of {', '.join(updated)} to nightskill {__version__}: your "
                                   "agent uses them from its next session.[/dim]", soft_wrap=True, highlight=False)


@app.command()
def serve(host: str = typer.Option("127.0.0.1", help="0.0.0.0 accepts connections from other computers. The API has no login"),
          port: int = 8000) -> None:
    """Run the API (REST + WebSocket)."""
    import uvicorn

    uvicorn.run("nightskill.api.main:app", host=host, port=port, log_level="warning", proxy_headers=True)


@app.command()
def ui(
    port: Optional[int] = typer.Option(None, help="Its port (8100, or the next free one)"),
    no_browser: bool = typer.Option(False, "--no-browser", help="Do not open it in the browser"),
) -> None:
    """Open nightskill as an app in the browser: run the learned tools, once or for a table, and connect them to your agents."""
    from nightskill.lite import LiteError, LiteOptions, run_ui

    opts = LiteOptions(open_browser=not no_browser)
    if port:
        opts.api_port, opts.ports_given = port, frozenset({"api"})
    try:
        run_ui(opts, console)
    except LiteError as exc:
        _fail(exc)


@app.command()
def daemon(
    port: int = typer.Option(7101, help="Port the worker connects to"),
    host: str = typer.Option("127.0.0.1", help="Use 0.0.0.0 to accept connections from another machine or a VM"),
    slot: int = typer.Option(101, help="Slot number shown in logs"),
    web_only: bool = typer.Option(False, "--web-only", help="Serve a browser for web apps only (no desktop needed)"),
    private: bool = typer.Option(False, "--private", help="Linux: serve a private desktop (its own display, HOME "
                                 "and accessibility bus) instead of this screen: what tools of desktop apps learned "
                                 "with --lite use"),
    sandbox: bool = typer.Option(False, "--sandbox", help="Serve the sandbox desktop container (Docker) on PORT "
                                 "instead: what tools of apps learned with --sandbox use"),
    vnc_port: Optional[int] = typer.Option(None, help="--sandbox: also publish the container's screen (noVNC) on "
                                           "this port"),
    account: bool = typer.Option(False, "--account", help="--private: the apps run with your own HOME (signed in as "
                                 "you) on a private desktop shown as a window (Xephyr): what tools of apps learned "
                                 "with --lite --account use"),
    idle: float = typer.Option(0, "--idle", metavar="MINUTES", help="Stop after this many minutes without a call "
                               "(0: never). The learned tools start one with 30"),
) -> None:
    """Serve this machine's desktop as a sandbox slot (Linux, Windows or macOS).

    Run it on the machine that runs the app, best a VM or Windows Sandbox, then
    add it to NIGHTSKILL_EXTRA_SLOTS on the nightskill stack, for example
    win1=http://host.docker.internal:7101.

    The tools you learned with --lite do not need it: they start their own in the background.
    """
    if sandbox:
        _daemon_sandbox(port, vnc_port, idle)
        return
    from nightskill.sandbox.daemon import host_platform, serve

    plat = host_platform()
    token = os.environ.get("NIGHTSKILL_DAEMON_TOKEN", "")
    if host not in ("127.0.0.1", "localhost") and not token:
        console.print("[yellow]warning[/yellow]: listening beyond localhost without NIGHTSKILL_DAEMON_TOKEN. "
                      "Anyone who reaches this port can drive the desktop.")
    if plat == "macos" and not web_only:
        try:
            import ApplicationServices as AX

            if not AX.AXIsProcessTrusted():
                console.print("[red]Accessibility permission missing[/red]: allow this terminal in System Settings > "
                              "Privacy & Security > Accessibility, and Screen Recording for screenshots.")
        except ImportError:
            console.print('[red]pyobjc missing[/red]: pip install "nightskill[macos]"')
    if plat == "windows" and not web_only:
        try:
            import uiautomation  # noqa: F401
        except ImportError:
            console.print('[red]uiautomation missing[/red]: pip install "nightskill[windows]"')
    desk = None
    if private and not web_only:
        from nightskill import private_desktop as PD
        from nightskill.config import get_settings

        if plat != "linux":
            _fail(Problem("--private works on Linux only", "on Windows and macOS run the daemon in a VM or Windows "
                          "Sandbox, see docs/platforms.md"))
        if missing := PD.problems():
            _fail(Problem(f"a private desktop needs {', '.join(missing)}", PD.fix_for(missing)))
        if account:
            from nightskill.accounts import xephyr_problem

            if problem := xephyr_problem():
                _fail(Problem(f"--account: {problem}", "run it in your desktop session"))
        desk = PD.PrivateDesktop(visible=account, own_home=account, title=f"nightskill slot {slot}")
        folder = Path(get_settings().data_dir) / "private-desktop" / f"slot{slot}"
        os.environ.update(desk.start(Path.home() if account else folder, folder), NIGHTSKILL_PRIVATE_DESKTOP="1")
        import signal

        def _exit(signum: int, frame: object) -> None:
            raise SystemExit(0)  # a kill or a service stop ends like Ctrl-C: the desktop is stopped below

        signal.signal(signal.SIGTERM, _exit)
    what = "web browser" if web_only else (f"private desktop {desk.display}" if desk else f"{plat} desktop")
    console.print(f"nightskill daemon: {what} on http://{host}:{port} (slot {slot})")
    try:
        serve(slot, port, host, web_only=web_only, idle_minutes=idle)
    finally:
        if desk:
            desk.stop()


def _daemon_sandbox(port: int, vnc_port: int | None, idle: float = 0) -> None:
    """`nightskill daemon --sandbox`: the sandbox container on 127.0.0.1:PORT until Ctrl-C, or `idle` minutes."""
    import signal
    import time

    from nightskill import sandbox_container as SC

    def _exit(signum: int, frame: object) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, _exit)
    try:
        img = SC.ensure_image(console.print)
        box = SC.Sandbox(port, vnc_port).start(img)
    except SC.SandboxError as exc:
        _fail(exc)
    screen = f", its screen on http://127.0.0.1:{vnc_port}/vnc.html" if vnc_port else ""
    console.print(f"nightskill daemon: sandbox container {box.name} ({box.image}) on {box.url}{screen}. "
                  "Ctrl-C stops it.", soft_wrap=True)
    try:
        from nightskill.runtime.ns_runtime import health

        while box.running():
            time.sleep(2)
            if idle and float((health(box.url) or {}).get("idle_s") or 0) > idle * 60:
                return
        show(console, f"the sandbox container {box.name} stopped", f"see docker logs {box.name}")
        raise typer.Exit(1)
    except KeyboardInterrupt:
        pass
    finally:
        box.stop()


@app.command()
def worker() -> None:
    """Run the background worker (learning runs, dreaming jobs, generation)."""
    from nightskill.worker.main import main

    main()


# Runs ----------------------------------------------------------------------------


@app.command()
def apps() -> None:
    """List the apps nightskill knows how to launch (config/apps.yaml)."""
    from nightskill.config import load_apps_config

    t = Table("name", "title", "kind", "goal")
    for name, a in load_apps_config().items():
        t.add_row(name, a.get("title", ""), a.get("kind", "desktop"), (a.get("goal") or "")[:70])
    console.print(t)


NOTIFY: Any = typer.Option(None, "--notify", metavar="telegram", help="Send a report when it ends, to the people in "
                           "NIGHTSKILL_TELEGRAM_ALLOWED_USERS")


@app.command()
def learn(
    app_name: str = typer.Argument(..., metavar="APP",
                                   help="App name from config/apps.yaml, e.g. calculator (with --lite also a link)"),
    budget: Optional[float] = typer.Option(None, help="USD budget for this run (default NIGHTSKILL_MAX_RUN_USD)"),
    goal: Optional[str] = typer.Option(None, help="Override the learning goal"),
    target: Optional[list[str]] = typer.Option(None, "--target", "-t", help="A task to learn, in your words "
                                               "(repeatable). The run learns only these and ends when they are "
                                               "reached; without any it learns the whole app"),
    targets_file: Optional[Path] = typer.Option(None, "--targets-file", help="A text file with one task to learn "
                                                "per line"),
    no_research: bool = typer.Option(False, "--no-research", help="Do not read about the app on the web and "
                                     "look at its first screen before exploring"),
    desktops: int = typer.Option(0, "--desktops", min=0, max=8, help="--lite with a desktop app on Linux: on how many private "
                                 "desktops the agents work at the same time (0: as many as this computer has room for, at most 3)"),
    no_browser: bool = typer.Option(False, "--no-browser", help="Do not open the control room"),
    follow: bool = typer.Option(True, "--follow/--detach", "-f/-d", help="Follow the run with a live progress line "
                                "and its cost until it ends (default), or start it and return"),
    lite: bool = typer.Option(False, "--lite", help="Without Docker: everything in this process, for a "
                              'web app or an app installed here (pip install "nightskill[lite]")'),
    api_port: Optional[int] = typer.Option(None, help="--lite: port of the API and the control room "
                                           "(default 8100, or the next free one)"),
    daemon_port: Optional[int] = typer.Option(None, help="--lite: port of the browser slot (default 7201, or the next "
                                              "free one)"),
    keep_open: bool = typer.Option(False, "--keep-open", help="--lite: keep the API and the control room up after "
                                   "the run, until Ctrl-C"),
    show_browser: bool = typer.Option(False, "--show-browser", help="--lite: open the agents' browser as a window "
                                      "(sites with bot checks trust it more than a headless one)"),
    new: bool = typer.Option(False, "--new", help="--lite: start a new run even if the last run of this app "
                             "did not finish (by default it continues from its last checkpoint)"),
    sandbox: bool = typer.Option(False, "--sandbox", help="Lite mode with the app in a sandbox container (Docker): "
                                 "only the desktop container of the stack runs, the app runs in it and not on this "
                                 "computer, and an app it lacks is installed in it with apt"),
    no_progress: bool = typer.Option(False, "--no-progress", help="Do not draw the live progress and cost line"),
    yes: bool = typer.Option(False, "--yes", "-y", help="When APP is not an exact name, take the best match "
                             "without asking (and install it, if it must be installed); with --connect, connect "
                             "without asking"),
    connect: Optional[str] = typer.Option(None, "--connect", "-c", metavar="AGENT",
                                          help="When the run ends, copy the skills into this coding agent and "
                                          "register the MCP server: claude, codex, cursor, gemini, copilot, openclaw or all"),
    account: Optional[bool] = typer.Option(None, "--account/--no-account", help="--lite on your own computer: "
                                           "use the app signed in as you, in a separate window (Slack, WhatsApp "
                                           "and other apps that need a sign-in). Asked by default for such apps"),
    notify: Optional[str] = NOTIFY,
) -> None:
    """Start a learning run, follow it, and (with --connect) give its tools to your coding agent.

    With --lite, APP may be a link (nightskill learn https://some.site --lite): no Docker, no API to
    start first. The run happens in this process and prints its progress until it ends.

    One command from a link to tools in Claude Code: nightskill learn https://your.app --lite --connect claude

    Only some tasks: nightskill learn gimp --lite -t "crop an image" -t "resize an image to 800 pixels wide"

    With --sandbox (lite mode with Docker for the app alone) the app runs in a container, not on this computer:
    nightskill learn gnumeric --sandbox"""
    agents = _connect_agents(connect) if connect else []
    _check_notify(notify)
    if notify and not (follow or lite or sandbox):
        _fail(Problem("--notify needs this command to stay until the run ends", "leave out --detach", code=2))
    targets = _read_targets(target, targets_file)
    if no_progress:
        os.environ["NIGHTSKILL_NO_PROGRESS"] = "1"
    lite = lite or sandbox
    app_name = _resolve_app(app_name, lite=lite, yes=yes, sandbox=sandbox)
    ask = _interactive() and not yes
    if ask and not no_research:
        _ask_search_key(lite)
    if ask and not targets and not goal:
        targets = _ask_targets(app_name)
    if account and not lite:
        _fail(Problem("--account works with --lite, on your own computer", "add --lite", code=2))
    use_account = _account_choice(app_name, account, ask, sandbox) if lite else False
    if lite:
        from nightskill.lite import LiteError, LiteOptions, run_lite

        opts = LiteOptions(**_lite_ports(api_port, daemon_port), budget_usd=budget, goal=goal,
                           keep_open=keep_open, show_browser=show_browser, new_run=new, sandbox=sandbox,
                           targets=targets, research=not no_research, account=use_account, desktops=desktops,
                           open_browser=not no_browser and not os.environ.get("NIGHTSKILL_NO_BROWSER"))
        if not sandbox:
            _host_ready(app_name, yes)
        opts.use_screen = False if sandbox else _ok_to_use_screen(app_name, yes)
        try:
            res = run_lite(app_name, opts, console)
        except LiteError as exc:
            _notify_error(notify, app_name, "learning did not start", exc)
            _fail(exc)
        except KeyboardInterrupt:
            console.print("stopped: run the same command again to continue, or add --new to start over")
            raise typer.Exit(130) from None
        _notify_learned(notify, res)
        if agents and res["status"] == "done":
            _connect(res["app"], agents, Path(res["outputs"]), yes, sandbox=sandbox, account=use_account)
        raise typer.Exit(0 if res["status"] == "done" else 1)
    run = _req("POST", "/api/runs", json={"app": app_name, "budget_usd": budget, "goal": goal,
                                          **({"targets": targets} if targets else {}),
                                          **({"research": False} if no_research else {})})
    console.print(f"Started run [bold]{run['id']}[/bold] for [bold]{app_name}[/bold] "
                  f"(budget {_usd(run['budget_usd'])}).")
    ui = os.environ.get("NIGHTSKILL_UI_URL", get_settings().ui_url).rstrip("/")
    _open(f"{ui}/live/{run['id']}", no_browser)
    if follow or agents:
        r = _follow(run["id"])
        if notify:
            _notify_learned(notify, _learned(run["id"], app_name, r))
        if agents and r.get("status") == "done":
            _connect(app_name, agents, get_settings().outputs_dir / app_name, yes)
    else:
        console.print(f"Follow it with: nightskill status {run['id']}")


def _check_notify(notify: Optional[str]) -> None:
    from nightskill.notify import problem

    if notify and (wrong := problem(notify)):
        _fail(wrong)


def _learned(run_id: str, app_name: str, run: dict[str, Any]) -> dict[str, Any]:
    """A run of the API, told as run_lite tells one of its own."""
    rows = [s for s in _req("GET", f"/api/apps/{app_name}/skills") if s.get("run_id") in (run_id, None)]
    return {"run_id": run_id, "app": app_name, "status": run.get("status"), "cost_usd": float(run.get("cost_usd") or 0),
            "verified": [s["name"] for s in rows if s.get("status") == "verified"], "error": run.get("error"),
            "failed": {s["name"]: s.get("reason") or "" for s in rows if s.get("status") == "failed"},
            "outputs": str(get_settings().outputs_dir / app_name)}


def _notify_learned(notify: Optional[str], res: dict[str, Any]) -> None:
    from nightskill import notify as N

    if notify:
        _notified(N.send(N.learn_report(res, Path(res["outputs"]) / "mcp_server"), N.last_screenshot(res["run_id"])))


def _notify_error(notify: Optional[str], app_name: str, headline: str, exc: Exception) -> None:
    from nightskill import notify as N

    if notify:
        _notified(N.send(N.report(app_name, headline, error=explain(exc).what)))


def _notified(arrived: bool) -> None:
    console.print("Report sent in Telegram." if arrived else
                  "[yellow]warning[/] the report did not reach everybody in Telegram; the reason is above")


_NEEDS_SIGN_IN: set[str] = set()  # web apps picked in "did you mean" that the finder said ask for a sign-in


def _account_choice(app_name: str, account: Optional[bool], ask: bool, sandbox: bool) -> bool:
    """learn --lite: whether to use the app signed in as you, in a separate window. --account or --no-account
    decides; else, for an app that shows little before a sign-in (Slack, WhatsApp...), the question."""
    from nightskill import accounts, credentials
    from nightskill.config import load_apps_config
    from nightskill.demo.run import has_screen
    from nightskill.lite import app_kind, host_platform
    from nightskill.resolve import is_url

    if sandbox:
        if account:
            _fail(Problem("--account uses your own computer, and --sandbox keeps the app away from it",
                          "leave out one of them", code=2))
        return False
    if account is not None:
        return account
    if not ask or not has_screen():
        return False
    spec = load_apps_config().get(app_name) or ({"url": app_name} if is_url(app_name) else {})
    if not (app_name in _NEEDS_SIGN_IN or accounts.needs_account(app_name, spec)):
        return False
    if credentials.lookup(spec.get("url") or ""):
        return False  # its login is saved (nightskill credentials set): the run logs in with it, and nobody is asked
    kind, here = app_kind(app_name), host_platform()
    if kind == "desktop" and here != "linux":
        return False  # a Mac: already the app on this screen; Windows: no desktop apps in lite mode
    from rich.markup import escape

    title = escape(spec.get("title") or app_name)
    where = ("a browser window of its own (not your browser: your tabs are not touched). You sign in there once; "
             "later runs and the learned tools stay signed in" if kind == "web" else
             "a separate window that shows a private desktop, where the app runs with your own HOME: the copy you "
             "are already signed in to (quit it first)")
    console.print(f"[yellow]?[/] {title} shows little before you sign in. nightskill can learn it signed in as you, "
                  f"on this computer, in {where}. The run only opens, reads and searches: nightskill itself refuses "
                  "Send, Post, Reply, Delete and typing a message there. What is on screen goes to your model "
                  "provider, so a test workspace keeps your real chats out of it.", soft_wrap=True, highlight=False)
    return typer.confirm("Use it signed in as you, in a separate window?", default=True)


def _interactive() -> bool:
    """Whether a person is at the terminal to answer a question (not a script, a pipe or CI)."""
    if os.environ.get("NIGHTSKILL_NO_ASK") or os.environ.get("CI"):
        return False
    try:
        return sys.stdin.isatty() and sys.stdout.isatty()
    except (AttributeError, ValueError):
        return False


def _ask_targets(app_name: str) -> list[str]:
    """`learn` without --target: asks whether there is anything in particular to learn. The answers become the
    run's targets; an empty first answer learns the whole app."""
    from rich.markup import escape

    console.print(f"[yellow]?[/] Is there anything in particular you want nightskill to learn in "
                  f"[bold]{escape(app_name)}[/bold]? Type one task per line, in your words (for example: "
                  "export the page as PDF). Press Enter on an empty line to start; press Enter now to learn "
                  "the whole app.", soft_wrap=True, highlight=False)
    out: list[str] = []
    while len(out) < 20:
        try:
            line = typer.prompt(f"Task {len(out) + 1}", default="", show_default=False).strip()
        except (EOFError, typer.Abort):
            break
        if not line:
            break
        parts = [re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", p) for p in line.split(";")]
        out += [t for t in _read_targets(parts, None) if t.lower() not in {o.lower() for o in out}]
    if out:
        console.print(f"Learning only these {len(out)} task(s); the run ends when every one is reached.",
                      highlight=False)
    else:
        console.print("Learning the whole app.", highlight=False)
    return out


SAME_APP = 0.95  # resolve.score of a saved app named as asked, but for its version number (gimp for gimp-2-10)

TAVILY_WHY = ("Before it clicks anything, nightskill reads about the app on the web: what it is for, where its "
              "main tasks are, and what must never be done for real (sending, posting, deleting). With Tavily "
              "this research is reliable and costs nothing (1000 free searches a month, a key at "
              "https://app.tavily.com); without a key it uses DuckDuckGo, which often blocks scripts, and then "
              "only what the model already knows.")


def _ask_search_key(lite: bool = True) -> None:
    """At the start of `learn`: no search key found and no provider chosen, so say why Tavily helps and ask for
    a key. A key given is checked and saved in the .env file; none, and the run goes on with DuckDuckGo."""
    import getpass

    from nightskill import search as web
    from nightskill import setup_wizard as wiz

    if (os.environ.get("NIGHTSKILL_SEARCH_PROVIDER") or "").strip() or wiz.found_search_keys():
        return
    path = wiz.env_file()
    console.print(f"[yellow]note[/] No Tavily key found. {TAVILY_WHY}", soft_wrap=True, highlight=False)
    try:
        key = getpass.getpass("TAVILY_API_KEY (hidden; Enter to go on without it): ").strip()
    except (EOFError, KeyboardInterrupt):
        key = ""
    if not key:
        console.print("Going on with DuckDuckGo. Set NIGHTSKILL_SEARCH_PROVIDER=duckduckgo to stop this question, "
                      "or add a key later with `nightskill init`.", soft_wrap=True, highlight=False)
        return
    ok, why = web.check_key("tavily", key)
    if not ok:
        show(console, f"Tavily: {why}", "check the key at https://app.tavily.com; this run goes on with DuckDuckGo")
        return
    try:
        wiz.set_env(path, {"TAVILY_API_KEY": key})
        where = f"saved TAVILY_API_KEY in {path} (readable by you only)"
    except OSError as exc:
        where = f"could not save it in {path} ({exc.strerror}); set TAVILY_API_KEY yourself to keep it"
    os.environ["TAVILY_API_KEY"] = key
    console.print(f"[green]ok[/]   {why}; {where}", soft_wrap=True, highlight=False)
    if not lite:
        console.print("The API reads it when it starts: restart the stack (docker compose up -d) for runs to use "
                      "it.", soft_wrap=True, highlight=False)


def _read_targets(targets: Optional[list[str]], targets_file: Optional[Path]) -> list[str]:
    """--target values and the lines of --targets-file (blank lines and # comments skipped), in order."""
    out = [t.strip() for t in targets or [] if t.strip()]
    if targets_file is not None:
        try:
            lines = targets_file.read_text().splitlines()
        except OSError as exc:
            _fail(Problem(f"cannot read {targets_file}: {exc.strerror}", "give a text file with one task per line",
                          code=2))
        out += [ln.strip().lstrip("-*0123456789.) ").strip() for ln in lines
                if ln.strip() and not ln.strip().startswith("#")]
    seen: set[str] = set()
    return [t for t in out if t and not (t.lower() in seen or seen.add(t.lower()))]


@app.command()
def research(
    app_name: str = typer.Argument(..., metavar="APP", help="An app name from config/apps.yaml, or a link"),
    target: Optional[list[str]] = typer.Option(None, "--target", "-t", help="A task you want learned (repeatable)"),
    targets_file: Optional[Path] = typer.Option(None, "--targets-file", help="A text file with one task per line"),
    refresh: bool = typer.Option(False, "--refresh", help="Search again even if a recent brief is kept"),
    as_json: bool = typer.Option(False, "--json", help="Print the brief as JSON"),
) -> None:
    """What a learning run reads about an app before it clicks anything: what the app is for, the tasks people do
    with it and where they are, and what must never be done for real (sending, posting, deleting).

    Searches with Tavily (TAVILY_API_KEY, 1000 free searches a month), Brave Search (BRAVE_API_KEY) or DuckDuckGo
    (no key, best effort). `nightskill init` sets a key up. The brief is kept for two weeks."""
    import asyncio

    from rich.markup import escape

    from nightskill import search as web
    from nightskill.agents import research as rs
    from nightskill.config import load_apps_config
    from nightskill.log import configure_logging

    configure_logging("cli", level="WARNING")
    targets = _read_targets(target, targets_file)
    apps = load_apps_config()
    spec = {"name": app_name, **apps[app_name]} if app_name in apps else None
    try:
        provider = web.configured()
    except web.SearchError as exc:
        _fail(Problem(str(exc), "set NIGHTSKILL_SEARCH_PROVIDER to tavily, brave, duckduckgo or none", code=2))
    if not as_json:
        console.print(f"Researching [bold]{escape(app_name)}[/bold] (search: {provider})", highlight=False)
    try:
        r = asyncio.run(rs.research_app(app_name, spec, targets=targets, refresh=refresh, persist=False,
                                        on_step=None if as_json else lambda m: console.print(f"  {escape(m)}",
                                                                                             highlight=False)))
    except Exception as exc:  # noqa: BLE001 - a model error, shown as a problem with its fix
        _fail(exc)
    if as_json:
        print(json.dumps(rs.as_json(r), indent=2))
        return
    console.print(escape(rs.brief_text(r)), soft_wrap=True, highlight=False)
    if r.brief.sources:
        console.print("Sources: " + ", ".join(r.brief.sources[:6]), soft_wrap=True, highlight=False)
    if r.note:
        fix = ("set TAVILY_API_KEY (free at https://app.tavily.com) with `nightskill init`, or BRAVE_API_KEY"
               if "used up" not in r.note else "the free searches come back next month; BRAVE_API_KEY is used until then "
               "when it is set")
        if r.searched:
            console.print(f"[yellow]note[/] search: {escape(r.note)}. {escape(fix[0].upper() + fix[1:])}.",
                          soft_wrap=True, highlight=False)
        else:
            show(console, f"search: {r.note}", fix)
    console.print(f"[dim]{len(r.queries)} searches, {_usd(r.cost_usd)}, kept in {rs.cache_path(r.app)}[/dim]",
                  highlight=False)


def _thank(entry: dict[str, Any]) -> None:
    """Thanks the people who taught nightskill a hub app, by name, before it is installed."""
    from rich.markup import escape

    from nightskill import hub

    lines = hub.thanks(entry)
    if not lines:
        return
    console.print(f"[magenta]Thank you[/magenta] to the people who taught nightskill {escape(entry.get('title') or '')}:")
    for line in lines:
        console.print(f"  [magenta]{escape(line)}[/magenta]", highlight=False)


def _connect_agents(agent: str, option: str = "--connect") -> list[str]:
    from nightskill.generation.install import AGENTS

    if agent == "all":
        from nightskill.setup_wizard import agents_installed

        found = agents_installed()
        if not found:
            _fail(Problem("none of Claude Code, Codex, Cursor, Gemini CLI, Copilot CLI or OpenClaw is installed here",
                          "install one of them" + (", or leave out --connect and use nightskill install-skills later"
                                                   if option == "--connect" else " first")))
        return found
    if agent not in AGENTS:
        _fail(Problem(f"unknown agent {agent!r} for {option}", f"use one of {', '.join(AGENTS)}, or all", code=2))
    return [agent]


def _register_mcp(app_name: str, agent: str, server: str, sandbox_url: str = "http://localhost:7001",
                  app_url: str | None = None, yes: bool = False, daemon: str | None = None) -> bool:
    """Registers the app's MCP server with the agent's own `mcp add` when its CLI is here (asking first), else
    prints the command. True when it was registered."""
    from nightskill.generation.install import BY_FILE, agent_path, mcp_setup, register

    how = dict(sandbox_url=sandbox_url, app_url=app_url, python=sys.executable,
               data_dir=str(Path(get_settings().data_dir).resolve()), daemon=daemon)
    by_file = agent in BY_FILE
    if (by_file or shutil.which(agent)) and (yes or typer.confirm(
            f"Add the MCP server to {agent_path(agent, 'mcp')}?" if by_file else f"Register the MCP server with `{agent} mcp add`?",
            default=True)):
        done, what = register(app_name, agent, server, **how)
        if done:
            console.print(f"MCP server registered{f' in {what}' if by_file else ''}.", soft_wrap=True, highlight=False)
            return True
        show(console, what, "run the command below by hand" if not by_file else "add the lines below by hand")
    cmd = mcp_setup(app_name, agent, server, **how)
    console.print("Register the MCP server with:")
    print(cmd)  # plain print: a wrapped command cannot be pasted
    return False


def _is_desktop(folder: Path) -> bool:
    m = re.search(r'^APP = json\.loads\((".*")\)$', (folder / "mcp_server" / "server.py").read_text(), re.M)
    return bool(m) and json.loads(json.loads(m.group(1))).get("kind") != "web"


def _connect(app_name: str, agents: list[str], folder: Path, yes: bool, sandbox_url: str = "http://localhost:7001",
             app_url: str | None = None, sandbox: bool = False, account: bool = False) -> None:
    """The end of `learn --connect`: the skills into each agent's folder, the MCP server registered, and the
    first thing to ask."""
    from nightskill.generation.install import AGENTS, install, starts_itself
    from nightskill.setup_wizard import example_prompt

    specs_file = folder / "mcp_server" / "tool_specs.json"
    if not specs_file.exists():
        show(console, f"{app_name} has no verified tools to connect yet", f"see why in {folder / 'report.md'}")
        return
    tools = list(json.loads(specs_file.read_text()).values())
    server = str(folder.resolve() / "mcp_server" / "server.py")
    for agent in agents:
        label = AGENTS[agent]["label"]
        if not yes and not typer.confirm(f"Connect the {len(tools)} {app_name} tools to {label} "
                                         "(copy the skills, register the MCP server)?", default=True):
            continue
        try:
            res = install(app_name, agent=agent, outputs=folder.parent)
        except FileNotFoundError as exc:
            show(console, str(exc), f"install {label}, or connect another agent with --connect")
            continue
        count = len(res["installed"])
        console.print(f"{label}: {count} skill{'' if count == 1 else 's'} in {res['target']}", soft_wrap=True)
        _register_mcp(app_name, agent, server, sandbox_url, app_url, yes,
                      daemon="--sandbox" if sandbox else "--private --account" if account and _is_desktop(folder) else None)
    title = app_name
    if m := re.search(r'^APP = json\.loads\((".*")\)$', (folder / "mcp_server" / "server.py").read_text(), re.M):
        spec = json.loads(json.loads(m.group(1)))
        title = spec.get("title") or app_name
        desktop = spec.get("kind") != "web"
        if not sandbox and desktop and not sys.platform.startswith("linux"):
            console.print("The tools drive the app on this screen: keep `nightskill daemon --port 7001` running while "
                          "you use them.")
        elif not starts_itself(folder):  # a nightskill checkout's outputs/ keep the runtime they were made with
            console.print(f"Keep `nightskill daemon {'--private' if desktop else '--web-only'} --port 7001` running "
                          "while you use the tools.")
        else:
            console.print(f"Nothing to start: the tools open {title} by themselves when your agent first uses them"
                          f"{', signed in as you' if account else ''}, and close it after half an hour without use.",
                          soft_wrap=True, highlight=False)
    from rich.markup import escape

    ask = json.dumps(example_prompt(app_name, title, tools), ensure_ascii=False)
    start = "openclaw agent --agent main --message" if agents[:1] == ["openclaw"] else agents[0] if agents else "claude"
    console.print(f"\nTry it: [bold]{escape(start)} {escape(ask)}[/bold]", soft_wrap=True)


@app.command()
def repair(
    app_name: str = typer.Argument(..., metavar="APP", help="The app whose tools stopped working"),
    tool: Optional[list[str]] = typer.Option(None, "--tool", help="A tool to repair (repeatable). Default: every "
                                             "tool that failed when used, from outputs/APP/mcp_server/failures.jsonl"),
    budget: float = typer.Option(0.3, help="USD budget for the repair run"),
    lite: bool = typer.Option(False, "--lite", help="Without Docker, as with learn --lite"),
    sandbox: bool = typer.Option(False, "--sandbox", help="Lite mode with the app in the sandbox container, as with "
                                 "learn --sandbox"),
    api_port: Optional[int] = typer.Option(None, help="--lite: port of the API and the control room "
                                           "(default 8100, or the next free one)"),
    daemon_port: Optional[int] = typer.Option(None, help="--lite: port of the browser slot (default 7201, or the next "
                                              "free one)"),
    no_browser: bool = typer.Option(False, "--no-browser", help="Do not open the control room"),
) -> None:
    """Relearn the tools that stopped working (the app changed) and test them again.

    The generated server notes every tool call that failed on the app. This explores only what those tools need,
    regenerates them and ships them again once their tests pass; the other tools stay as they are."""
    from nightskill.generation.render import NO_REASON, failures

    found = failures(app_name)
    names = list(tool or found)
    if not names:
        console.print(f"No tool of {app_name} has failed since it shipped. Name one with --tool to repair it anyway.")
        raise typer.Exit(0)
    reasons = {n: str((found.get(n) or {}).get("error") or NO_REASON) for n in names}
    _repair(app_name, reasons, budget, lite or sandbox, api_port, daemon_port, no_browser, sandbox)


def _quiet_logs() -> None:
    """Commands that print their own results keep the library's info logs (a pytest tail) off the terminal."""
    from nightskill.log import configure_logging

    configure_logging("cli", level="WARNING")


def _ok_to_use_screen(app_name: str, yes: bool) -> bool:
    """A desktop app in lite mode on a Mac runs on this screen: say so and ask first. Elsewhere nothing to ask."""
    from nightskill.lite import app_kind, host_platform

    if app_kind(app_name) != "desktop" or host_platform() != "macos":
        return False
    console.print("[yellow]note[/]  On a Mac the agents use this screen, mouse and keyboard while they work with "
                  "the app, and the app's own data may change. Do not use the computer meanwhile; a VM is "
                  "safer (docs/platforms.md).", soft_wrap=True)
    if not (yes or typer.confirm("Go on?", default=False)):
        raise typer.Exit(1)
    return True


def _lite_ports(api_port: int | None, daemon_port: int | None) -> dict[str, Any]:
    """LiteOptions arguments for the ports a command was given: the ones left out keep their defaults, and move
    to a free port when another program (or another run) has them."""
    out: dict[str, Any] = {"ports_given": frozenset(k for k, v in (("api", api_port), ("daemon", daemon_port)) if v)}
    if api_port:
        out["api_port"] = api_port
    if daemon_port:
        out["daemon_port"] = daemon_port
    return out


def _repair(app_name: str, reasons: dict[str, str], budget: float, lite: bool, api_port: int | None, daemon_port: int | None,
            no_browser: bool, sandbox: bool = False, notify: str | None = None) -> None:
    """A repair run for these tools, each with why it needs one."""
    names = list(reasons)

    def tell(res: dict[str, Any], fixed: list[str]) -> None:
        from nightskill import notify as N

        if notify:
            said = f"repaired {len(fixed)} of {len(names)} broken tools"
            still = {n: (res.get("failed") or {}).get(n) or why for n, why in reasons.items() if n not in fixed}
            _notified(N.send(N.report(app_name, said, repaired=fixed, failed=still, cost=res.get("cost_usd"),
                                      error=str(res.get("error") or ""),
                                      try_=N.example(Path(res["outputs"]) / "mcp_server", fixed)),
                             N.last_screenshot(res["run_id"])))

    for n, why in reasons.items():
        console.print(f"[yellow]repair[/] {n}: {why[:160]}", soft_wrap=True)
    if lite:
        from nightskill.lite import LiteError, LiteOptions, run_lite

        opts = LiteOptions(**_lite_ports(api_port, daemon_port), budget_usd=budget, repair=reasons, sandbox=sandbox,
                           open_browser=not no_browser and not os.environ.get("NIGHTSKILL_NO_BROWSER"))
        opts.use_screen = False if sandbox else _ok_to_use_screen(app_name, False)
        try:
            res = run_lite(app_name, opts, console)
        except LiteError as exc:
            _notify_error(notify, app_name, f"{len(names)} tools are broken ({', '.join(names[:5])}) and the repair did "
                          "not start", exc)
            _fail(exc)
        fixed = [n for n in names if n in res.get("verified", [])]
        console.print(f"repaired {len(fixed)} of {len(names)}" + (f": {', '.join(fixed)}" if fixed else ""))
        from nightskill.heal import mark_repaired

        mark_repaired(get_settings().outputs_dir / app_name / "mcp_server", fixed)
        tell(res, fixed)
        raise typer.Exit(0 if len(fixed) == len(names) else 1)
    run = _req("POST", "/api/runs", json={"app": app_name, "budget_usd": budget, "repair": reasons})
    console.print(f"Started repair run [bold]{run['id']}[/bold] for {', '.join(names)}.")
    ui = os.environ.get("NIGHTSKILL_UI_URL", get_settings().ui_url).rstrip("/")
    _open(f"{ui}/live/{run['id']}", no_browser)
    if notify:
        res = _learned(run["id"], app_name, _follow(run["id"]))
        tell(res, [n for n in names if n in res["verified"]])


def _pick(message: str, options: list[str], yes: bool) -> int | None:
    """Asks which of `options` the user means: its index, or None for no."""
    from rich.markup import escape

    console.print(f"[yellow]?[/] {escape(message)}", soft_wrap=True)
    for i, o in enumerate(options, 1):
        console.print(f"  {i}) {escape(o)}", soft_wrap=True, highlight=False)
    if yes:
        console.print(f"Taking 1) {escape(options[0])} (--yes).", highlight=False)
        return 0
    for _ in range(3):
        answer = typer.prompt("Pick a number, or n for none", default="1").strip().lower()
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return int(answer) - 1
        if answer in ("y", "yes"):  # a yes takes the first, as the default does
            return 0
        if answer in ("n", "no", "none", "q"):
            return None
        console.print(f"Type a number from 1 to {len(options)}, or n for none.", highlight=False)
    return None


def _api_up() -> bool:
    import httpx

    try:
        return httpx.get(f"{_api()}/api/health", timeout=3).status_code < 500
    except httpx.HTTPError:
        return False


def _resolve_lite(q: str, apps: dict[str, Any], yes: bool) -> str:
    """`learn NAME --lite` for a name nightskill does not know yet: the apps installed on this computer and the
    web apps it may mean, in one "did you mean" list. Nothing starts before a pick."""
    import asyncio

    from nightskill import app_lookup as L
    from nightskill import resolve
    from nightskill.lite import host_platform
    from nightskill.sandbox.daemon import missing_programs

    here = host_platform()

    def runs_here(a: dict[str, Any]) -> bool:
        if a.get("kind", "desktop") == "web":
            return True
        return here != "windows" and (a.get("platform") or "linux") == here and not missing_programs(a.get("launch") or "")

    options: list[tuple[str, Any, str, float]] = []
    for n, sc in resolve.close_apps(q, {n: a for n, a in apps.items() if runs_here(a)}):
        a = apps[n]
        where = "web app" if a.get("kind") == "web" else "installed on this computer"
        options.append(("config", n, f"{n} ({a.get('title') or n}, {where})", sc))
    same = [o for o in options if o[3] >= SAME_APP]
    if len(same) == 1:
        # The app saved under a longer name ("gimp" for gimp-2-10, learned before): no need to ask.
        console.print(f"Taking {same[0][2]}.")
        return str(same[0][1])
    known = {apps[n].get("process") or (apps[n].get("launch") or "").split(" ")[0] for _, n, _, _ in options}
    with console.status(f"Looking for {q!r} on this computer and on the web..."):
        desk = [c for c in L.desktop_candidates(q) if c["entry"].get("program") not in known] if here != "windows" else []
        web = asyncio.run(L.web_candidates(q))
    options += [("desktop", c["entry"], L.describe(c), c["score"]) for c in desk]
    options += [("web", c["url"], L.describe(c), 0.75) for c in web]
    _NEEDS_SIGN_IN.update(c["url"] for c in web if c.get("login"))
    if here == "linux":
        with console.status(f"Looking for {q!r} in the apt packages..."):
            apt = L.apt_candidates(q)
        options += [("apt", p["package"], f"{p['package']}: not installed, install it with apt (sudo asks for your "
                     "password)" + (f", {p['summary']}" if p.get("summary") else ""), 0.9 if p.get("exact") else 0.6)
                    for p in apt]
    if not options:
        _fail(Problem(f"no app named {q!r} on this computer, and no web app found for it",
                      "pass its link: nightskill learn https://... --lite, or check the name (nightskill apps lists "
                      "the ones nightskill knows)"))
    i = _pick(f"There is no app named {q!r} yet. Did you mean:", [o[2] for o in options],
              yes and (len(options) == 1 or options[0][3] >= 0.9))
    if i is None:
        console.print("Nothing was started.")
        raise typer.Exit(1)
    kind, value, _, _ = options[i]
    if kind == "config":
        return str(value)
    if kind == "web":
        return str(value)
    if kind == "apt":
        value = _apt_install_app(str(value), yes)
    try:
        name = L.save_desktop(value)
    except ValueError as exc:
        _fail(Problem(str(exc), "add the app to config/apps.yaml by hand (docs/configuration.md)"))
    console.print(f"Added the app [bold]{name}[/bold] ({value['name']}).")
    return name


def _apt_install_app(package: str, yes: bool) -> dict[str, Any]:
    """Installs a package on this computer with `sudo apt-get install` (sudo asks for the password on this terminal
    and the install waits for it); returns the app it added."""
    from nightskill import app_lookup as L

    cmd = f"sudo apt-get install {package}"
    if not (yes or typer.confirm(f"Install {package} on this computer with `{cmd}`? sudo asks for your password.",
                                 default=True)):
        console.print("Nothing was installed or started.")
        raise typer.Exit(1)
    before = L.installed_here()
    console.print(f"Running `{cmd}`; type your password when sudo asks for it.", highlight=False)
    code = L.apt_install_here(package)
    if code != 0:
        _fail(Problem(f"apt-get install {package} failed (exit code {code})",
                      f"see the output above, install it yourself ({cmd}), then run the command again"))
    entries = L.new_entries(before, package)
    if not entries:
        _fail(Problem(f"{package} was installed but has no app with a window (no menu entry)",
                      "pick another package, or add the app to config/apps.yaml by hand (docs/configuration.md)"))
    return entries[0] if len(entries) == 1 else entries[_pick(f"{package} added these apps. Which one?",
                                                              [e["name"] for e in entries], yes) or 0]


def _resolve_sandbox(q: str, apps: dict[str, Any], yes: bool) -> str:
    """`learn NAME --sandbox` for a name nightskill does not know yet: the configured apps the sandbox can run, the
    apps the sandbox has, the web apps and the Debian packages it may mean, in one "did you mean" list. A package
    is installed in the container (never on this computer) and kept in the local sandbox image."""
    import asyncio

    from nightskill import app_lookup as L
    from nightskill import resolve
    from nightskill import sandbox_container as SC
    from nightskill.lite import next_free_port

    runs = {n: a for n, a in apps.items() if a.get("kind", "desktop") == "web" or (a.get("platform") or "linux") == "linux"}
    options: list[tuple[str, Any, str, float]] = []
    for n, sc in resolve.close_apps(q, runs):
        a = apps[n]
        where = "web app" if a.get("kind") == "web" else "desktop app, in the sandbox"
        options.append(("config", n, f"{n} ({a.get('title') or n}, {where})", sc))
    try:
        img = SC.ensure_image(console.print)
        with console.status("Starting the sandbox container..."):
            box = SC.Sandbox(next_free_port("127.0.0.1", 7290)).start(img)
    except SC.SandboxError as exc:
        _fail(exc)
    try:
        known = {apps[n].get("process") for _, n, _, _ in options}
        with console.status(f"Looking for {q!r} in the sandbox, in its apt packages and on the web..."):
            have = [c for c in L.desktop_candidates(q, box.installed()) if c["entry"].get("program") not in known]
            pkgs = [p for p in box.search(q) if not p.get("installed")]
            pkgs.sort(key=lambda p: (not p.get("exact"), len(p["package"])))
            web = asyncio.run(L.web_candidates(q))
        options += [("box", c["entry"], f"{c['title']}, the app in the sandbox ({c['entry'].get('program')})",
                     c["score"]) for c in have]
        options += [("web", c["url"], L.describe(c), 0.75) for c in web]
        options += [("apt", p["package"], SC.describe_package(p), 0.9 if p.get("exact") else 0.6) for p in pkgs[:3]]
        options.sort(key=lambda o: -o[3])
        if not options:
            _fail(Problem(f"no app named {q!r} in the sandbox or its apt packages, and no web app found for it",
                          "pass its link: nightskill learn https://... --sandbox, or check the name"))
        i = _pick(f"There is no app named {q!r} yet. Did you mean:", [o[2] for o in options],
                  yes and (len(options) == 1 or options[0][3] >= 0.9))
        if i is None:
            console.print("Nothing was started.")
            raise typer.Exit(1)
        kind, value, _, _ = options[i]
        if kind in ("config", "web"):
            return str(value)
        if kind == "apt":
            console.print(f"Installing {value} in the sandbox container (not on this computer); this can take a few "
                          "minutes.", highlight=False)
            try:
                entries = box.install(str(value))
            except SC.SandboxError as exc:
                _fail(exc)
            if not entries:
                _fail(Problem(f"{value} was installed in the sandbox but has no app with a window (no menu entry)",
                              "pick another package"))
            value = entries[0] if len(entries) == 1 else entries[_pick(f"{value} added these apps. Which one?",
                                                                       [e["name"] for e in entries], yes) or 0]
            with console.status("Keeping it in the local sandbox image..."):
                kept = box.keep()
            console.print(f"Installed; the next sandboxes start from {kept}.", highlight=False)
        try:
            name = L.save_desktop(value, platform="linux")
        except ValueError as exc:
            _fail(Problem(str(exc), "add the app to config/apps.yaml by hand (docs/configuration.md)"))
        console.print(f"Added the app [bold]{name}[/bold] ({value['name']}, in the sandbox).")
        return name
    finally:
        box.stop()


def _host_ready(app_name: str, yes: bool) -> None:
    """Linux, a desktop app on a private desktop: what this computer lacks for it (the private desktop's packages,
    the app itself), installed with `sudo apt-get install` after a yes; sudo asks for the password here."""
    import shutil

    from nightskill import app_lookup as L
    from nightskill.config import load_apps_config
    from nightskill.lite import app_kind, host_platform

    if host_platform() != "linux" or app_kind(app_name) != "desktop" or shutil.which("apt-get") is None:
        return
    from nightskill import private_desktop as PD
    from nightskill.sandbox.daemon import missing_programs

    want: list[str] = []
    for pkg in PD.problems():
        want += [pkg] + (["python3-gi", "libatk-adaptor"] if pkg == "python3-pyatspi" else [])
    spec = load_apps_config().get(app_name) or {}
    want += [p for p in missing_programs(spec.get("launch") or "") if L.apt_has(p)]
    from nightskill.sandbox import local_apps

    # Installed already (python3-pyatspi for another Python than this one): apt cannot help, the run says what can.
    want = [p for p in dict.fromkeys(want) if not local_apps.is_installed(p)]
    if want:
        _install_here(spec.get("title") or app_name, want, yes)
    _java_ready(spec, yes)


def _java_ready(spec: dict[str, Any], yes: bool) -> None:
    """A Java app, and the library that shows its controls is a version that crashes it: the fixed one, after a yes."""
    from nightskill import java_bridge as J

    if not J.is_java(spec.get("launch") or "") or not (version := J.old()):
        return
    console.print(f"[yellow]note[/]  {J.PACKAGES[0]} {version} on this computer {J.WHY}.", soft_wrap=True)
    if not J.can_update():
        return
    if not (yes or typer.confirm("Install the fixed version (Ubuntu's package)? sudo asks for your password.", default=True)):
        return
    try:
        console.print(f"[green]fixed[/] {J.update()}", soft_wrap=True, highlight=False)
    except Exception as exc:  # noqa: BLE001 - the app can still be learned, it may only close now and then
        show(console, f"could not update {J.PACKAGES[0]}: {exc}", "nightskill doctor --fix tries it again")


def _install_here(title: str, want: list[str], yes: bool) -> None:
    from nightskill import app_lookup as L

    cmd = f"sudo apt-get install {' '.join(want)}"
    console.print(f"[yellow]note[/]  To learn {title} here this computer needs "
                  f"{', '.join(want)}.", soft_wrap=True)
    if not (yes or typer.confirm(f"Install them with `{cmd}`? sudo asks for your password.", default=True)):
        return  # the run then stops with what to do
    console.print(f"Running `{cmd}`; type your password when sudo asks for it.", highlight=False)
    if code := L.apt_install_here(want):
        show(console, f"apt-get install failed (exit code {code})", f"see the output above, or run `{cmd}` yourself")


def _resolve_app(query: str, lite: bool = False, yes: bool = False, sandbox: bool = False) -> str:
    """The app `nightskill learn QUERY` means: a configured name as it is, a typo after "did you mean", and a
    description or a link through the app finder of the API (which installs an app only after a yes)."""
    from nightskill import resolve
    from nightskill.config import load_apps_config

    apps = load_apps_config()
    q = query.strip()
    if q in apps or (lite and resolve.is_url(q)):
        return q
    if sandbox:
        return _resolve_sandbox(q, apps, yes)
    close = resolve.close_apps(q, apps, kind="web" if lite else None)
    if close:
        i = _pick(f"There is no app named {q!r}. Did you mean:", [f"{n} ({apps[n].get('title') or n})" for n, _ in close],
                  yes and close[0][1] >= 0.8)
        if i is not None:
            return close[i][0]
    if lite:
        return _resolve_lite(q, apps, yes)
    if not _api_up():
        _fail(Problem(f"the nightskill API is not running at {_api()} (it comes with `docker compose up`)",
                      f"learn it without Docker: nightskill learn {shlex.quote(q)} --lite (a web app, or an app "
                      "installed on this computer)"))
    with console.status("Looking for the app (the app finder may ask a small model)..."):
        found = _req("POST", "/api/apps/find", json={"query": q}, timeout=600)
    cands = found.get("candidates") or []
    if found.get("status") == "not_found" or not cands:
        _fail(Problem(found.get("message") or f"no app matches {q!r}",
                      "type the app's exact name (nightskill apps lists them), describe it in other words, or paste "
                      "a link"))
    if found.get("status") == "found" and len(cands) == 1:
        c = cands[0]
        console.print(found.get("message") or c.get("title"))
    else:
        i = _pick(found.get("message") or "Did you mean:", [resolve.describe_candidate(c) for c in cands], yes)
        if i is None:
            console.print("Nothing was started.")
            raise typer.Exit(1)
        c = cands[i]
    if c.get("source") == "config" and c.get("app_name"):
        return str(c["app_name"])
    if c.get("install"):
        console.print(f"Installing {c.get('title')} in the sandbox; this can take a few minutes.")
    app = _req("POST", "/api/apps/accept", json={"candidate": c}, timeout=1500)
    console.print(f"Added the app [bold]{app['name']}[/bold] ({app.get('title') or app['name']}).")
    return str(app["name"])


@app.command()
def find(query: str = typer.Argument(..., help="An app's name, a description (\"a paint program\") or a link")) -> None:
    """Find the app you mean, without starting anything: exact names, typos, descriptions and links."""
    from rich.markup import escape

    from nightskill import resolve
    from nightskill.config import load_apps_config

    apps = load_apps_config()
    close = resolve.close_apps(query, apps)
    for n, sc in close:
        console.print(f"  {n} ({escape(apps[n].get('title') or n)})  match {sc:.0%}", highlight=False)
    if close and close[0][1] == 1.0:
        console.print(f"Start it with: nightskill learn {close[0][0]}")
        return
    if close:  # the app finder also looks at what the sandbox has installed, but these already answer without it
        import httpx

        try:
            httpx.get(f"{_api()}/api/health", timeout=2)
        except httpx.HTTPError:
            console.print(f"Start it with: nightskill learn {close[0][0]}  (web apps: add --lite)", highlight=False)
            return
    found = _req("POST", "/api/apps/find", json={"query": query}, timeout=600)
    console.print(f"[bold]{found.get('status')}[/bold]: {escape(found.get('message') or '')}", soft_wrap=True)
    for c in found.get("candidates") or []:
        console.print(f"  {escape(resolve.describe_candidate(c))}", soft_wrap=True, highlight=False)
    if found.get("candidates"):
        console.print(f"Start it with: nightskill learn {json.dumps(query)}")


def _follow(run_id: str, interval: float = 3.0) -> dict[str, Any]:
    """Prints a run's groups as they change, with a live line of its progress and cost, until it ends.

    Ctrl-C only stops following: the run goes on."""
    from nightskill.progress import RunBar

    seen: dict[str, str] = {}
    bar = RunBar(console).start()
    r: dict[str, Any] = {}
    try:
        while True:
            d = _req("GET", f"/api/runs/{run_id}")
            r = d["run"]
            groups = d.get("groups") or []
            for g in groups:
                if seen.get(g["id"]) != g["status"]:
                    seen[g["id"]] = g["status"]
                    console.print(f"[cyan]group[/]  {g['title'][:60]}: {g['status']}", highlight=False)
            phase = {"running": "exploring", "generating": "generating"}.get(r["status"], r["status"])
            bar.update(cost=float(r.get("cost_usd") or 0), budget=float(r.get("budget_usd") or 0), phase=phase,
                       groups_total=len(groups), steps=sum(int(g.get("steps") or 0) for g in groups),
                       groups_done=sum(g["status"] in ("done", "failed", "skipped") for g in groups))
            if r["status"] in ("done", "failed", "stopped"):
                break
            time.sleep(interval)
    except KeyboardInterrupt:
        bar.stop()
        console.print(f"Stopped following; the run goes on. See it with: nightskill status {run_id}")
        raise typer.Exit(0) from None
    finally:
        bar.stop()
    color = "green" if r.get("status") == "done" else "red"
    console.print(f"[{color}]{r.get('status')}[/] cost ${float(r.get('cost_usd') or 0):.4f} of "
                  f"{_usd(r.get('budget_usd'))}. Outputs: nightskill status {run_id}")
    return r


@app.command()
def runs(limit: int = 15) -> None:
    """List recent runs."""
    t = Table("id", "app", "status", "cost", "budget", "created")
    for r in _req("GET", "/api/runs", params={"limit": limit}):
        t.add_row(r["id"], r["app"], r["status"] + (f" ({r['pause_reason']})" if r.get("pause_reason") else ""),
                  f"${float(r['cost_usd']):.4f}", f"{_usd(r['budget_usd'])}", str(r["created_at"])[:19])
    console.print(t)


@app.command()
def status(run_id: str) -> None:
    """Show a run with its task groups."""
    d = _req("GET", f"/api/runs/{run_id}")
    r = d["run"]
    console.print(f"[bold]{r['id']}[/bold] {r['app']} {r['status']} cost ${float(r['cost_usd']):.4f} "
                  f"/ {_usd(r['budget_usd'])} control={d['control']['mode']} alive={d['alive']}")
    t = Table("group", "title", "status", "steps", "cost", "depends")
    for g in d["groups"]:
        t.add_row(g["id"], g["title"], g["status"], str(g.get("steps") or 0), f"${float(g.get('cost_usd') or 0):.4f}",
                  ",".join(g.get("depends_on") or []))
    console.print(t)


def _control(run_id: str, action: str, **extra: Any) -> None:
    st = _req("POST", f"/api/runs/{run_id}/control", json={"action": action, **extra})
    console.print(f"{run_id}: mode={st['mode']} speed={st['speed']}")


@app.command()
def pause(run_id: str) -> None:
    """Pause a run at the next safe point."""
    _control(run_id, "pause")


@app.command()
def resume(run_id: str) -> None:
    """Resume a paused run (also after a restart: it continues from the last checkpoint)."""
    _control(run_id, "resume")


@app.command()
def step(run_id: str) -> None:
    """Let a paused run execute exactly one more action."""
    _control(run_id, "step")


@app.command()
def stop(run_id: str) -> None:
    """Stop a run for good."""
    _control(run_id, "stop")


@app.command()
def speed(run_id: str, value: float) -> None:
    """Set the playback speed of a run (0.25 .. 4)."""
    _control(run_id, "speed", speed=value)


@app.command()
def budget(run_id: str, usd: float, resume_run: bool = typer.Option(True, "--resume/--no-resume")) -> None:
    """Raise the budget of a run (and resume it)."""
    _req("POST", f"/api/runs/{run_id}/budget", json={"budget_usd": usd, "resume": resume_run})
    console.print(f"{run_id}: budget {_usd(usd)}")


@app.command()
def generate(run_id: str) -> None:
    """Re-run generation (skills, MCP server, tests, report) for a run."""
    console.print(_req("POST", f"/api/runs/{run_id}/generate"))


@app.command()
def cost(run_id: Optional[str] = typer.Argument(None)) -> None:
    """Show spend, by model and by role."""
    d = _req("GET", "/api/cost", params={"run_id": run_id} if run_id else None)
    console.print(f"Total ${d['total_usd']:.4f} in {d['calls']} calls ({d['vision_calls']} vision). "
                  f"All time ${d['all_time_usd']:.4f} of ${d['global_max_usd']:.2f} global cap.")
    for key in ("by_model", "by_role"):
        t = Table(key.replace("by_", ""), "calls", "input", "output", "cost")
        for r in d[key]:
            t.add_row(str(r["key"]), str(r["calls"]), str(r["input_tokens"]), str(r["output_tokens"]),
                      f"${float(r['cost_usd'] or 0):.5f}")
        console.print(t)


@app.command()
def providers() -> None:
    """Show which model providers are enabled and which model each role uses."""
    from nightskill.models.router import get_router

    router = get_router(reload=True)
    t = Table("provider", "enabled", "reason", "SMALL", "MEDIUM", "LARGE")
    for p in router.all_provider_status():
        tiers = p.get("tiers", {})
        t.add_row(p["name"], "yes" if p["enabled"] else "no", p.get("reason", ""), tiers.get("SMALL", ""),
                  tiers.get("MEDIUM", ""), tiers.get("LARGE", ""))
    console.print(t)
    rows = router.role_table()
    errors = {r["error"] for r in rows if r.get("error")}
    if rows and len(errors) == 1 and all(r.get("error") for r in rows):
        # No provider at all: every role fails the same way, so say it once instead of once per role.
        show(console, f"no role has a model: {errors.pop()}", "run `nightskill init` to set a key")
        return
    t = Table("role", "configured", "resolved", "model id", "fallback")
    for r in rows:
        t.add_row(r["role"], r["configured"], r.get("alias") or "-", r.get("model_id") or r.get("error", ""),
                  r.get("fallback_from") or "")
    console.print(t)


@app.command()
def hello() -> None:
    """One tiny traced model call: checks the key, the router and Langfuse."""
    from langchain_core.messages import HumanMessage

    from nightskill.log import configure_logging
    from nightskill.models.llm import CallContext, invoke
    from nightskill.observability import langfuse_client as lfc

    configure_logging("cli")

    async def _go() -> tuple[str, str | None]:
        from nightskill.db.engine import init_db

        persist = True
        try:
            await init_db()
        except Exception:  # noqa: BLE001 - works without a database too
            persist = False
        raw, _ = await invoke(CallContext(role="state_labeler", tags=["hello"], persist=persist),
                              [HumanMessage("Say hello to nightskill in five words.")], max_tokens=30)
        lfc.flush()
        return str(raw.content), raw.response_metadata["nightskill"]

    text, meta = asyncio.run(_go())
    console.print(f"[green]{text}[/green]")
    console.print(f"model {meta['model']}, cost ${meta['cost_usd']:.6f}")
    if meta.get("trace_url"):
        console.print(f"Langfuse trace: {meta['trace_url']}")


@app.command("test")
def test_outputs(
    app_name: str = typer.Argument(..., metavar="APP"),
    sandbox_url: str = typer.Option("http://localhost:7001", help="Sandbox slot daemon to test against"),
    e2e: bool = typer.Option(False, "--e2e", help="Also run the headless `claude` CLI end-to-end test"),
) -> None:
    """Run the generated tests of an app (and optionally the Claude Code e2e test) on this machine."""
    _quiet_logs()
    from nightskill.generation.testing import claude_e2e, e2e_case, run_pytest

    server_dir = get_settings().outputs_dir / app_name / "mcp_server"
    if not (server_dir / "server.py").exists():
        _fail(Problem(f"No generated MCP server for {app_name} at {server_dir}.",
                      f"Learn it first (nightskill learn {app_name}), or get it from the hub (nightskill install "
                      f"{app_name})."))
    results = asyncio.run(run_pytest(server_dir, sandbox_url))
    ok = all(v["passed"] for v in results.values()) and bool(results)
    for name, v in sorted(results.items()):
        console.print(("[green]PASS[/green] " if v["passed"] else "[red]FAIL[/red] ") + name
                      + ("" if v["passed"] else f"  {v['message'][:200]}"))
    if e2e:
        specs = json.loads((server_dir / "tool_specs.json").read_text())
        first = next((s for s in specs.values() if s.get("tests")), None)
        if first is None:
            console.print("No tool with a test case for the e2e test.")
        else:
            task, expect = e2e_case(app_name, first)
            res = asyncio.run(claude_e2e(app_name, server_dir, sandbox_url, task, expect))
            console.print(f"e2e: {res['status']} {res.get('reason', '')}")
            if res.get("task"):
                console.print(f"  task:   {res['task']}\n  expect: {res.get('expected')}\n  answer: {res.get('answer', '')[:300]}")
            if res.get("claude_cost_usd") is not None:
                console.print(f"  claude cost: ${float(res['claude_cost_usd']):.4f}")
            ok = ok and res["status"] != "failed"
    raise typer.Exit(0 if ok else 1)


@app.command("install-skills")
def install_skills(
    app_name: str = typer.Argument(..., metavar="APP"),
    agent: str = typer.Option("claude", "--agent", "-a",
                              help="claude, codex, cursor, gemini, copilot, openclaw, or all (every agent installed on this machine)"),
    target: Optional[Path] = typer.Option(None, help="Destination folder (default: the agent's skills folder)"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Do not ask for confirmation"),
) -> None:
    """Copy the generated skills of APP into a coding agent's skills folder (only when you ask)."""
    from nightskill.config import get_settings
    from nightskill.generation.install import AGENTS, agent_path, install, mcp_setup, skills_dir

    if agent != "all" and agent not in AGENTS:
        _fail(Problem(f"unknown agent {agent!r}", f"use one of {', '.join(AGENTS)}, or all", code=2))
    agents = [a for a in AGENTS if agent_path(a, "home").exists()] if agent == "all" else [agent]
    if not agents:
        _fail(Problem("none of Claude Code, Codex, Cursor, Gemini CLI, Copilot CLI or OpenClaw is installed here",
                      "install one of them, or copy the skills to a folder of your choice with --target"))
    dests = {a: (target or skills_dir(a)) for a in agents}
    where = ", ".join(f"{dests[a]} ({AGENTS[a]['label']})" for a in agents)
    if not yes and not typer.confirm(f"Copy the {app_name} skills into {where}?"):
        raise typer.Exit(1)
    server = str(get_settings().outputs_dir.resolve() / app_name / "mcp_server" / "server.py")
    failed = False
    for a in agents:
        try:
            res = install(app_name, target, agent=a)
        except FileNotFoundError as exc:
            show(console, str(exc), f"learn it first (nightskill learn {app_name}), or install it from the hub "
                 f"(nightskill install {app_name})")
            failed = True
            continue
        for p in res["installed"]:
            console.print(f"installed {p}", soft_wrap=True)
        for p in res["skipped"]:
            console.print(f"[yellow]skipped[/yellow] {p}", soft_wrap=True)
        console.print(f"\nTo use the tools from {AGENTS[a]['label']}, register the MCP server:")
        print(mcp_setup(app_name, a, server, python=sys.executable,
                        data_dir=str(get_settings().data_dir.resolve())) + "\n")  # plain print: a wrapped command cannot be pasted
    if failed:
        raise typer.Exit(1)


hub_app = typer.Typer(help="The skill hub: apps already learned, ready to install; search it, share yours.")
app.add_typer(hub_app, name="hub")


@hub_app.callback(invoke_without_command=True)
def hub_main(ctx: typer.Context) -> None:
    """List the apps that were already learned and can be installed with `nightskill install APP`."""
    if ctx.invoked_subcommand is None:
        hub_list()


@hub_app.command("list")
def hub_list() -> None:
    """List the apps of the hub with their verified tools."""
    from nightskill import hub

    index = hub.load_index()
    table = Table(title="nightskill hub: learned apps, ready to install")
    for col in ("app", "kind", "verified tools", "last verified", "screens", "learning cost", "taught by"):
        table.add_column(col, no_wrap=col == "last verified")  # half a date says nothing
    for e in index["apps"]:
        by = ", ".join(f"@{c['github']}" for c in e.get("contributors", [])[:3])
        table.add_row(f"{e['name']} ({e['title']})", e["platform"], str(len(e["tools"])),
                      e.get("verified_at") or e.get("learned_at") or "", str(e.get("screens", "")),
                      _usd(e["cost_usd"]) if e.get("cost_usd") else "", by)
    console.print(table)
    console.print("Search it with: nightskill hub search WORDS. Install an app with: nightskill install APP --agent claude")


@hub_app.command("search")
def hub_search(query: list[str] = typer.Argument(..., help="Words: an app, a task (\"pivot table\"), a tool name"),
               limit: int = typer.Option(10, help="Show at most this many apps")) -> None:
    """Find apps and tools in the hub by what they do."""
    from rich.markup import escape

    from nightskill import hub

    text = " ".join(query)
    found = hub.search(text, limit=limit)
    if not found:
        _fail(Problem(f"nothing in the hub matches {text!r}",
                      f"try other words, or learn it yourself: nightskill learn {json.dumps(text)}"))
    by_name = {}
    for r in found:
        e = r["app"]
        by_name = {t["name"]: t for t in e.get("tools", [])}
        by = ", ".join(f"@{c['github']}" for c in e.get("contributors", [])[:3])
        console.print(f"[bold]{e['name']}[/bold] ({escape(e.get('title', ''))}, {len(e.get('tools', []))} tools"
                      + (f", taught by {by}" if by else "") + ")", highlight=False)
        for name in r["tools"][:4]:
            console.print(f"  {name}: {escape(by_name[name].get('description', '')[:100])}", highlight=False)
    console.print(f"Install one with: nightskill install {found[0]['app']['name']} --agent claude")


@hub_app.command("contributors")
def hub_contributors() -> None:
    """The people who taught nightskill the apps in the hub, most tools first."""
    from nightskill import hub

    table = Table(title="nightskill hub: thank you to everyone who shared an app")
    for col in ("contributor", "tools", "apps"):
        table.add_column(col)
    for p in hub.leaderboard():
        table.add_row(f"@{p['github']}", str(p["tools"]), ", ".join(p["apps"]))
    console.print(table)
    console.print("Share an app you learned with: nightskill hub publish APP")


@hub_app.command("combine")
def hub_combine(
    app_name: str = typer.Argument(..., metavar="APP", help="The app in the outputs dir to combine into"),
    other: Path = typer.Argument(..., help="Another learned copy of the same app (its folder: mcp_server/, skills/)"),
) -> None:
    """Combine another learned copy of an app into yours: the tools of both, once each.

    Runs rarely ship the same tools. Tools with the same steps become one (your name stays, the tests of both are
    kept), new ones are added, and a tool with the same name but other steps is replaced by the other copy's."""
    from nightskill.hub_merge import combine

    mine = get_settings().outputs_dir / app_name
    for folder in (mine, other):
        if not (folder / "mcp_server" / "tool_specs.json").exists():
            _fail(Problem(f"{folder} is not a learned app (no mcp_server/tool_specs.json)",
                          "point at an app's output folder, the one with report.md, skills/ and mcp_server/"))
    res = combine(mine, other)
    console.print(f"Combined into {mine}: {res['summary']}. {len(res['tools'])} tools now.", soft_wrap=True)


@hub_app.command("publish")
def hub_publish(
    app_name: str = typer.Argument(..., metavar="APP", help="An app you learned (a folder in the outputs dir)"),
    repo: str = typer.Option("melih-unsal/nightskill", help="The hub repository"),
    note: str = typer.Option("", help="A line for the pull request (what you tried the tools on, the app's version)"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Only check the folder and show what would be shared"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Do not ask for confirmation"),
) -> None:
    """Share an app you learned with everyone: it is checked, then opened as a pull request to the hub.

    Needs the GitHub CLI (`gh`), logged in. Your fork of the hub repository is used; nothing is pushed to the hub
    itself. The folder is checked first: every part is there, the tools have tests, and no key, token, saved
    session or cookie is in any file."""
    from nightskill import hub

    folder = get_settings().outputs_dir / app_name
    if not folder.is_dir():
        _fail(Problem(f"there is no learned app {app_name!r} in {folder.parent}",
                      f"learn it first (nightskill learn {app_name}), then publish it"))
    problems = hub.check(folder)
    if problems:
        _fail(Problem(f"{app_name} cannot go to the hub yet: " + "; ".join(problems),
                      "fix those in the app's folder (re-run `nightskill generate RUN` for missing parts), then try again"))
    specs = json.loads((folder / "mcp_server" / "tool_specs.json").read_text())
    files = hub._files(folder)
    console.print(f"[green]ok[/] {app_name}: {len(specs)} verified tools, {len(files)} files, no secrets found")
    for name in specs:
        console.print(f"  {name}", highlight=False)
    console.print(f"report.md and app_graph.json hold words the run saw on the screens. Read them before you share: {folder}",
                  soft_wrap=True)
    if dry_run:
        console.print("Dry run: nothing was shared.")
        if missing := hub.publish_needs():
            console.print(f"To share it: {missing}, then run this without --dry-run.", soft_wrap=True)
        return
    if missing := hub.publish_needs():
        _fail(Problem("publishing needs git and the GitHub CLI (gh), logged in", missing))
    if not yes and not typer.confirm(f"Open a pull request that shares {app_name} with the hub ({repo})?", default=True):
        raise typer.Exit(1)
    try:
        with console.status("Opening the pull request..."):
            from nightskill.hub_merge import combine

            res = hub.publish(app_name, folder, repo=repo, note=note, combine=combine)
    except (RuntimeError, ValueError) as exc:
        _fail(Problem(f"publishing failed: {exc}", "check `gh auth status`, then try again"))
    if not res["url"]:
        console.print(f"The hub already has these tools of {app_name} from @{res['login']}: nothing to add, so no pull "
                      f"request was opened. Install it with `nightskill install {app_name}`.", soft_wrap=True)
        return
    if res.get("merged", {}).get("summary"):
        console.print(f"The hub already had {app_name}: combined, {res['merged']['summary']}.", soft_wrap=True)
    console.print(f"[green]Thank you, @{res['login']}![/green] Pull request: {res['url']}")
    console.print(f"Once it is merged, anyone can install it with `nightskill install {app_name}`, and everyone who "
                  f"does is told that @{res['login']} taught nightskill these {len(res['tools'])} tools.")


@app.command("install")
def install_from_hub(
    app_name: str = typer.Argument(..., metavar="APP"),
    agent: str = typer.Option("claude", "--agent", "-a", help="claude, codex, cursor, gemini, copilot, openclaw, or all (every agent "
                              "installed on this machine)"),
    sandbox_url: str = typer.Option("http://localhost:7001", help="The nightskill daemon the tools drive the app through"),
    app_url: str = typer.Option(None, "--app-url", help="Web apps: where the app runs for you, if not where it was learned"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Do not ask for confirmation"),
) -> None:
    """Install a learned app from the hub: its Agent Skills and its MCP server, for a coding agent."""
    from nightskill import hub
    from nightskill.generation import plain
    from nightskill.generation.install import AGENTS, install, skills_dir, starts_itself
    from nightskill.hub_merge import app_spec

    agents = _connect_agents(agent, "--agent")
    try:
        e = hub.entry(app_name)
    except KeyError as exc:
        _fail(Problem(exc.args[0], f"pick one of those, or learn it yourself: nightskill learn {app_name}", code=2))
    console.print(f"[bold]{e['title']}[/bold]: {len(e['tools'])} verified tools")
    for t in e["tools"]:
        console.print(f"  {t['name']}: {t['description'][:110]}")
    _thank(e)
    where_to = ", ".join(f"{AGENTS[a]['label']} (skills into {skills_dir(a)})" for a in agents)
    if not yes and not typer.confirm(f"Install them for {where_to}?"):
        raise typer.Exit(1)
    folder = hub.fetch(app_name)
    if runs := plain.commands(app_spec(folder)):  # a line that only starts the program is not worth a question
        console.print(f"\nTo start {e['title']} clean, its tools run these commands on this computer:")
        for what, command in runs.items():
            console.print(f"  {what}: {command}", soft_wrap=True, highlight=False, markup=False)
        if not yes and not typer.confirm("Go on?"):
            raise typer.Exit(1)
    server = str(folder.resolve() / "mcp_server" / "server.py")
    for n, a in enumerate(agents):
        try:
            res = install(app_name, agent=a, outputs=folder.parent)
        except FileNotFoundError as exc:
            _fail(Problem(str(exc), f"install {AGENTS[a]['label']} first, or pick another agent with --agent"))
        count = len(res["installed"])
        console.print(f"installed {count} skill{'' if count == 1 else 's'} into {res['target']}", soft_wrap=True)
        for p in res["skipped"]:
            console.print(f"[yellow]skipped[/yellow] {p}", soft_wrap=True)
        if n == 0:
            _server_needs(folder, yes)
        _register_mcp(app_name, a, server, sandbox_url, app_url, yes)
    if e.get("kind") == "web":
        where = app_url or e.get("launch", "")
        daemon = ("They start it in the background by themselves" if starts_itself(folder) else
                  "Start a browser slot with `nightskill daemon --web-only --port 7001` (no Docker needed)") + \
            f"; the tools open {where}" + ("" if app_url else " (change it with --app-url)") + "."
    elif starts_itself(folder) and sys.platform.startswith("linux"):
        daemon = "They start it in the background by themselves, on a private desktop that keeps the app off your screen."
        from rich.markup import escape

        from nightskill import private_desktop as PD

        if missing := PD.problems():  # said now, and not by the first call of the agent
            daemon += f"\n\n[yellow]One thing is missing[/yellow] ({', '.join(missing)}): {escape(PD.fix_for(missing))}"
    else:
        daemon = ("Start one on the machine that has the app (`nightskill daemon --port 7001`; on Linux "
                  "`nightskill daemon --private --port 7001` keeps it off your screen), "
                  "or use the Docker desktop (`docker compose up desktop`).")
    console.print(f"\nThe tools drive {e['title']} through a nightskill daemon. {daemon}", soft_wrap=True)


def _server_needs(folder: Path, yes: bool) -> None:
    """Installs what the app's MCP server needs to run (fastmcp, httpx) into this Python, which is the one the server
    is registered with, asking first. Only nightskill has to be installed before `nightskill install`."""
    import subprocess

    from nightskill import hub

    missing = hub.missing_needs(hub.server_needs(folder))
    if not missing:
        return
    cmd = [sys.executable, "-m", "pip", "install", *missing]
    if not yes and not typer.confirm(f"The MCP server needs {', '.join(missing)}. Install with pip now?", default=True):
        console.print("Install them before using the tools: " + " ".join(cmd), soft_wrap=True, highlight=False)
        return
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode == 0:
        console.print(f"installed {', '.join(missing)} for the MCP server", highlight=False)
    else:
        show(console, f"pip could not install {', '.join(missing)}: {(done.stderr or done.stdout).strip()[-300:]}",
             "run the command yourself: " + " ".join(cmd))


@app.command()
def demo(
    crm_port: int = typer.Option(8091, "--crm-port", help="Port of the Acme CRM example app"),
    daemon_port: int = typer.Option(7001, "--daemon-port", help="Port of the browser slot the tools drive"),
    headless: bool = typer.Option(False, "--headless", help="Do not show the browser window"),
    no_register: bool = typer.Option(False, "--no-register", help="Print the claude mcp add command instead of running it"),
) -> None:
    """Try learned tools in one command: a no-API CRM, a browser slot and its MCP server. No Docker, no API key."""
    from nightskill.demo.run import DemoError, DemoOptions, run_demo

    try:
        run_demo(DemoOptions(crm_port=crm_port, daemon_port=daemon_port, show_browser=not headless,
                             register=not no_register), console)
    except DemoError as exc:
        _fail(exc)


@app.command()
def doctor(
    fix: bool = typer.Option(False, "--fix", help="Repair what can be repaired here: the browser, the folders, the "
                             ".env file, missing local models (asks before each)"),
    yes: bool = typer.Option(False, "--yes", "-y", help="With --fix: repair without asking"),
    services: bool = typer.Option(True, "--services/--local", help="Also check the Docker stack's services "
                                  "(--local: only what this machine needs, as for lite mode)"),
) -> None:
    """Check what nightskill needs, and with --fix repair it."""
    from nightskill.setup_wizard import local_checks

    bad = 0
    if services:
        try:
            from nightskill.sandbox.pool import configured_slots
        except ImportError as exc:  # pip install "nightskill[demo]" or [lite]: no Docker stack packages (redis)
            console.print(f"[yellow]skip[/] {'Docker stack':<20} its packages are not installed here ({exc.name or exc}): "
                          "checking what this machine needs", soft_wrap=True, highlight=False)
            services = False
    if services:
        s = get_settings()
        checks = [
            ("API", f"{_api()}/api/health"),
            ("UI", s.ui_url),
            ("Langfuse", f"{s.langfuse_public_url}/api/public/health"),
            ("Grafana", f"{s.grafana_url}/api/health"),
        ]
        checks += [(f"Slot {sl.name}", f"{sl.api_url}/health") for sl in configured_slots()]
        down = []
        for name, url in checks:
            import httpx

            try:
                ok = httpx.get(url, timeout=4).status_code < 400
            except httpx.HTTPError:
                ok = False
            bad += not ok
            if not ok:
                down.append(name)
            console.print(("[green]ok  [/green] " if ok else "[red]down[/red] ") + f"{name:<20} {url}")
        if down:
            console.print("[cyan]fix[/]  start the stack with `docker compose up -d` (or check these without Docker "
                          "with `nightskill doctor --local`, for lite mode)", highlight=False)
    failed = []
    for c in local_checks():
        console.print(("[green]ok  [/green] " if c.ok else "[red]no  [/red] ") + f"{c.name:<20} {c.detail}",
                      soft_wrap=True, highlight=False)
        if c.ok:
            continue
        if fix and c.apply is not None and (yes or typer.confirm(f"  fix: {c.fix}?", default=True)):
            try:
                console.print(f"[green]fixed[/] {c.apply()}", soft_wrap=True, highlight=False)
                continue
            except Exception as exc:  # noqa: BLE001 - report it and go on with the next check
                show(console, f"could not fix {c.name}: {exc}", c.fix)
        else:
            console.print(f"[cyan]fix[/]  {c.fix}" + ("" if fix or c.apply is None else "  (or: nightskill doctor --fix)"),
                          soft_wrap=True, highlight=False)
        failed.append(c.name)
    from nightskill import search as web

    try:
        engine = web.configured()
        notes = {"none": "no web search (NIGHTSKILL_SEARCH_PROVIDER=none): the research uses what the model knows",
                 "duckduckgo": "DuckDuckGo, no key: it often blocks scripts; a free Tavily key makes research "
                               "reliable (nightskill init)"}
        note = notes.get(engine) or f"{web.PROVIDERS[engine]['label']}, key set"
        fine = engine in ("tavily", "brave")
        if engine == "tavily" and web.key_for(engine):  # its check is free
            works, why = web.check_key(engine, web.key_for(engine))
            fine = works and "used up" not in why
            spare = web.spares(engine)
            note = f"Tavily: {why}" + (f"; {web.short_name(spare[0])} is used instead" if spare and not fine else "")
        console.print(("[green]ok  [/green] " if fine else "[yellow]note[/] ")
                      + f"{'web research':<20} {note}", soft_wrap=True, highlight=False)
    except web.SearchError as exc:
        console.print(f"[yellow]note[/] {'web research':<20} {exc}", soft_wrap=True, highlight=False)
    if sys.platform.startswith("linux"):
        from nightskill import private_desktop as PD

        missing = PD.problems()
        if missing:  # only desktop apps need it, so it is a note and not a failure
            console.print(f"[yellow]note[/] {'desktop apps':<20} without Docker they run on a private desktop, which "
                          f"needs {', '.join(missing)}: {PD.fix_for(missing)}", soft_wrap=True, highlight=False)
        else:
            console.print(f"[green]ok  [/green] {'desktop apps':<20} a private desktop is ready (nightskill learn APP "
                          "--lite)", soft_wrap=True, highlight=False)
    _failures_line()
    if services:
        providers()
    raise typer.Exit(1 if bad or failed else 0)


def _failures_line() -> None:
    """The tools that broke in use lately: a note, since the app changing is not this machine's fault."""
    from nightskill import heal as H

    try:
        broke, auto = H.recent_failures(), H.auto_repair_settings()["auto"]
    except Exception:  # noqa: BLE001 - doctor checks the rest all the same
        return
    if broke:
        console.print(f"[yellow]note[/] {'tool failures':<20} {len(broke)} tool{'s' if len(broke) > 1 else ''} broke in "
                      f"use in the last {H.RECENT_DAYS} days (the app changed?): nightskill failures"
                      + ("" if auto else ", or let them relearn themselves: nightskill failures --auto-repair on"),
                      soft_wrap=True, highlight=False)
    else:
        console.print(f"[green]ok  [/green] {'tool failures':<20} none in the last {H.RECENT_DAYS} days"
                      f"{' (self-repair on)' if auto else ''}", soft_wrap=True, highlight=False)


@app.command()
def init(
    provider: Optional[str] = typer.Option(None, help="anthropic, openai, google or ollama (asked when not given)"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Keep a key that is already set, install the browser "
                             "without asking"),
) -> None:
    """Set nightskill up in one go: a model provider and its key (checked), the browser, and the next command.

    The key is written to the .env file nightskill reads, readable by you only. Set NIGHTSKILL_ENV_FILE to use
    another file."""
    import getpass

    from nightskill import setup_wizard as wiz

    path = wiz.env_file()
    current = wiz.read_env(path)
    found = wiz.found_keys(current)
    console.print(f"[bold]nightskill {__version__} setup[/bold]  (settings file: {path})", highlight=False)
    if found and (yes or provider is None) and not (provider and provider not in found):
        for name, where in found.items():
            console.print(f"[green]ok[/]   {wiz.PROVIDERS[name]['label']} key found in the {where}")
        chosen = None
    else:
        names = list(wiz.PROVIDERS) + ["ollama"]
        chosen = provider
        if chosen is None:
            ollama = wiz.ollama_running()
            labels = [wiz.PROVIDERS[n]["label"] for n in wiz.PROVIDERS] + [
                "Ollama, local models, no key" + (" (running here)" if ollama else " (not running here)")]
            i = _pick("Which model provider should the agents use?", labels, False)
            if i is None:
                raise typer.Exit(1)
            chosen = names[i]
        if chosen not in names:
            _fail(Problem(f"unknown provider {chosen!r}", f"use one of {', '.join(names)}", code=2))
    if chosen == "ollama":
        url = typer.prompt("Ollama address", default=wiz.OLLAMA_URL).rstrip("/")
        if not wiz.ollama_running(url):
            show(console, f"Ollama does not answer at {url}", "start it (`ollama serve`), then run `nightskill init` "
                 "again; `nightskill doctor --fix` pulls the models the roles need")
        wiz.set_env(path, {"OLLAMA_BASE_URL": f"{url}/v1"})
        console.print(f"[green]saved[/] OLLAMA_BASE_URL in {path}. Route roles to it on the Settings page or in "
                      "config/models.yaml (see docs/local-models.md).", soft_wrap=True)
    elif chosen:
        p = wiz.PROVIDERS[chosen]
        console.print(f"Get a key at {p['where']}", highlight=False)
        key = (os.environ.get("NIGHTSKILL_INIT_KEY") or getpass.getpass(f"{p['env']} (hidden): ")).strip()
        if not key:
            _fail(Problem("No key given.", f"run `nightskill init` again and paste the key from {p['where']}"))
        ok, why = wiz.check_key(chosen, key)
        if not ok:
            _fail(Problem(f"{p['label']}: {why}.", f"check the key at {p['where']} and run `nightskill init` again"))
        wiz.set_env(path, {p["env"]: key})
        console.print(f"[green]ok[/]   {why}; saved {p['env']} in {path} (readable by you only)", soft_wrap=True)
    _init_search(path, current, yes)
    try:
        from nightskill.lite import chromium_installed, ensure_chromium

        if chromium_installed():
            console.print("[green]ok[/]   the browser for web apps (Chromium) is installed")
        elif yes or typer.confirm("Install the browser for web apps (Chromium, about 150 MB)?", default=True):
            ensure_chromium(console)
    except Exception:  # noqa: BLE001 - Playwright is an extra
        console.print('[yellow]note[/] web apps without Docker need the lite extra: pip install "nightskill[lite]"')
    agents = wiz.agents_installed()
    from nightskill.generation.install import AGENTS

    console.print("[green]ok[/]   coding agents here: " + (", ".join(AGENTS[a]["label"] for a in agents) or "none found"))
    target = agents[0] if agents else "claude"
    console.print("\nNext, one of:")
    console.print("  nightskill demo                                       tools for an example CRM, no key needed")
    console.print(f"  nightskill learn https://your.app --lite --connect {target}   learn your web app and connect it")
    console.print("  nightskill hub                                        apps already learned, ready to install")


def _init_search(path: Path, current: dict[str, str], yes: bool) -> None:
    """The web search the research agent uses before a run: a key found is kept, else one is asked for (Tavily
    first: 1000 free searches a month), else DuckDuckGo without a key."""
    import getpass

    from nightskill import search as web
    from nightskill import setup_wizard as wiz

    found = wiz.found_search_keys(current)
    if found:
        for name, where in found.items():
            console.print(f"[green]ok[/]   {web.PROVIDERS[name]['label']} key found in the {where} (web research "
                          "before each run)", highlight=False)
        return
    if yes:
        console.print("[yellow]note[/] no search key: runs research apps with DuckDuckGo, which often blocks "
                      "scripts. A free Tavily key (https://app.tavily.com) makes it reliable: nightskill init",
                      soft_wrap=True, highlight=False)
        return
    console.print("Before it clicks anything, nightskill reads about the app on the web (what it is for, the tasks "
                  "people do with it). That needs a search key.", soft_wrap=True)
    names = ["tavily", "brave", "duckduckgo"]
    labels = [web.PROVIDERS[n]["label"] for n in names]
    i = _pick("Which web search should the research use?", labels, False)
    chosen = names[i] if i is not None else "duckduckgo"
    if chosen == "duckduckgo":
        wiz.set_env(path, {"NIGHTSKILL_SEARCH_PROVIDER": "duckduckgo"})
        console.print("[yellow]note[/] DuckDuckGo needs no key but often answers scripts with a bot check; then the "
                      "research uses what the model knows. Add a key later with `nightskill init`.", soft_wrap=True)
        return
    p = web.PROVIDERS[chosen]
    var = p["env"][0]
    console.print(f"Get a key at {p['where']}", highlight=False)
    key = (os.environ.get("NIGHTSKILL_INIT_SEARCH_KEY") or getpass.getpass(f"{var} (hidden, empty to skip): ")).strip()
    if not key:
        console.print("skipped: the research uses DuckDuckGo until a key is set", highlight=False)
        return
    ok, why = web.check_key(chosen, key)
    if not ok:
        show(console, f"{p['label']}: {why}", f"check the key at {p['where']} and run `nightskill init` again")
        return
    wiz.set_env(path, {var: key})
    console.print(f"[green]ok[/]   {why}; saved {var} in {path} (readable by you only)", soft_wrap=True,
                  highlight=False)


# Safety: policies and the audit log -------------------------------------------------------------


def _server_or_fail(app_name: str) -> None:
    from nightskill import safety

    try:
        safety.server_dir(app_name)
    except FileNotFoundError as exc:
        _fail(Problem(str(exc), f"learn it (nightskill learn {app_name}) or install it (nightskill install {app_name})"))


@app.command()
def policy(
    app_name: str = typer.Argument(..., metavar="APP"),
    mode: Optional[str] = typer.Option(None, help="allow (default): every tool runs; read-only: only tools that "
                                       "read run"),
    allow: Optional[list[str]] = typer.Option(None, help="Tools that always run (a name or a pattern, repeatable)"),
    deny: Optional[list[str]] = typer.Option(None, help="Tools that never run"),
    audit: Optional[bool] = typer.Option(None, "--audit/--no-audit", help="Keep a line per tool call in audit.jsonl"),
    reset: bool = typer.Option(False, "--reset", help="Back to the default policy"),
) -> None:
    """Show or change which tools of APP run and which never do."""
    from nightskill import safety

    _server_or_fail(app_name)
    changing = any(x is not None for x in (mode, allow, deny, audit)) or reset
    if changing:
        try:
            safety.set_policy(app_name, mode, allow, deny, audit, reset)
        except ValueError as exc:
            _fail(Problem(str(exc), "nightskill policy --help explains the modes", code=2))
    p = safety.get_policy(app_name)
    console.print(f"[bold]{app_name}[/bold] policy: mode {p['mode']}, audit {'on' if p['audit'] else 'off'}"
                  + "".join(f", {k} {', '.join(p[k])}" for k in ("allow", "deny") if p[k]), highlight=False)
    table = Table("tool", "decision", "why")
    for name, verdict, why in safety.explain(app_name):
        table.add_row(name, f"[{'green' if verdict == 'allow' else 'red'}]{verdict}[/]", why)
    console.print(table)


def _pairs(values: list[str] | None, what: str, lists: set[str] | None = None) -> dict[str, Any]:
    """NAME=VALUE as a dict. A name of `lists` can be there more than once, one entry each time."""
    out: dict[str, Any] = {}
    for v in values or []:
        name, eq, value = v.partition("=")
        if not eq or not name.strip():
            _fail(Problem(f"{v!r} is not {what}", "nightskill run --help shows how to write it", code=2))
        name, value = name.strip(), value.strip()
        if lists and name in lists and name in out:
            out[name] = [*(out[name] if isinstance(out[name], list) else [out[name]]), value]
        else:
            out[name] = value
    return out


@app.command("run")
def run_cmd(
    tool_name: str = typer.Argument(..., metavar="JOB_OR_TOOL_OR_REQUEST", help="A job (nightskill job list), the link of a job, a learned "
                                    "tool (nightskill chat try tools), or what you want done in your own words, in quotes"),
    args: Optional[list[str]] = typer.Argument(None, metavar="[NAME=VALUE]...", help="Its arguments. With --from: the same "
                                               "value for every row"),
    table: Optional[Path] = typer.Option(None, "--from", help="A CSV or Excel (.xlsx) file: the tool runs once for each row"),
    columns: Optional[list[str]] = typer.Option(None, "--map", help="COLUMN=ARGUMENT, for a column with another name (repeatable)"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Check the table and show the first calls; run nothing"),
    limit: int = typer.Option(0, min=0, help="Run at most this many rows now. The same command goes on after them"),
    pause: float = typer.Option(0.0, min=0, help="Seconds between two rows, for a site that does not like haste"),
    retry_unsure: bool = typer.Option(False, "--retry-unsure", help="Also run the rows again that may be in the app already"),
    encoding: Optional[str] = typer.Option(None, help="The encoding of a CSV that is not UTF-8 (cp1254: Turkish Excel)"),
    out: Optional[Path] = typer.Option(None, "--out", help="Where the table with the results goes. Default: beside the table"),
    keep_open: bool = typer.Option(False, "--keep-open", help="A job: go on with the desktop apps as they are open"),
    fresh: bool = typer.Option(False, "--fresh", help="Open the desktop app anew first (a job: every app of it); what is not saved there is lost"),
    show_browser: bool = typer.Option(False, "--show-browser", help="A job learned by watching: see the browser while it runs"),
    budget: float = typer.Option(0.05, min=0, help="In your own words: the most that the model may cost, in dollars"),
    no_compare: bool = typer.Option(False, "--no-compare", help="A job that saves something: do not open the record again to compare it with what was typed"),
    no_model: bool = typer.Option(False, "--no-model", help="A job learned by watching: stop at a step that does not work, instead of "
                                  "having a small model look at the page"),
    no_code: bool = typer.Option(False, "--no-code", help="In your own words: the model may not run Python or shell commands"),
) -> None:
    """Run a job or a learned tool, once or for each row of a table. No model is asked, unless you ask in your own words or a step
    of a job in a website does not work (--no-model).

    nightskill run order-items products=@input.csv zip=80202

    nightskill run add_expense --from expenses.csv account=Cash

    nightskill run "order the products in input.csv for Ada Park, zip 80202"

    nightskill run month-report

    A row that is done is not run again when you repeat the command, so an interrupted table goes on where it stopped."""
    import signal
    import threading

    from rich.markup import escape

    from nightskill import share as S
    from nightskill import web_job as W

    if S.is_source(tool_name):
        tool_name = _from_link(tool_name, dry_run)
    try:
        web = W.load(tool_name)
    except W.WebJobError as exc:
        _fail(Problem(str(exc), "nightskill job delete removes it", code=2))
    if web and table is None:
        return _run_web_job(web, _pairs(args, "NAME=VALUE", {n for n, v in web.inputs.items() if v.get("list")}), dry_run, show_browser, not no_model, not no_compare)
    if not web and (project := _project_job(tool_name)):
        if table:
            _fail(Problem(f"{tool_name} is a job in a project: it runs once, not for the rows of a table", f"nightskill job show {tool_name}", code=2))
        return _run_project_job(project, _pairs(args, "NAME=VALUE"), dry_run)
    if re.search(r"\s", tool_name.strip()):
        if args or table:
            _fail(Problem("a request in your own words has all of it in one pair of quotes, also the name of the table",
                          'nightskill run "order the products in input.csv for Ada Park"', code=2))
        return _run_words(tool_name, budget, not no_code, dry_run, show_browser)
    from nightskill import assistant as A
    from nightskill import table_run as T
    from nightskill.progress import TableBar

    tools = {} if web else A.learned_tools()
    tool = W.as_tool(web) if web else tools.get(tool_name)
    if tool is None:
        import difflib

        from nightskill import jobs as J

        if job := _job(tool_name):
            if table is not None:
                _fail(Problem("--from is for a tool, not for a saved job", f"nightskill run {tool_name}", code=2))
            return _run_job(job, tools, _pairs(args, "NAME=VALUE"), dry_run, True if keep_open else False if fresh else None)
        near = difflib.get_close_matches(tool_name, [*tools, *J.names()], 3, 0.5)
        _fail(Problem(f"there is no learned tool {tool_name}", f"did you mean {', '.join(near)}?" if near else
                      "nightskill chat try tools lists them; learn an app first (nightskill learn APP)"))
    given = _pairs(args, "NAME=VALUE")
    if table is None:
        try:
            params = A.arguments(tool, given)
        except A.BadArguments as exc:
            _fail(Problem(str(exc), f"nightskill run {tool_name} NAME=VALUE", code=2))
        if dry_run:
            console.print(f"Would run {escape(A.shown(tool, params))}", highlight=False)
            return
        said = asyncio.run(A.call(tool, params, fresh=fresh))
        if "error" in said:
            _fail(Problem(said["error"], "nightskill audit shows the last calls"))
        console.print(escape(str(said.get("result", ""))), highlight=False)
        return

    try:
        names, source = T.read_table(table, encoding)
        used = T.match_columns(tool, names, _pairs(columns, "COLUMN=ARGUMENT"), given)
        rows = T.prepare(tool, source, used, given)
    except T.TableError as exc:
        _fail(Problem(str(exc), f"nightskill run {tool_name} --from {table} --dry-run checks it without running anything", code=2))
    journal = T.Journal(table, tool_name)
    unused = [c for c in names if c not in used.values()]
    console.print(f"{len(rows)} rows. " + ", ".join(f"{c} -> {n}" for n, c in used.items())
                  + (f". Not used: {', '.join(unused)}" if unused else ""), highlight=False, markup=False)
    bad = [r for r in rows if r.problem]
    for r in bad[:5]:
        console.print(f"  row {r.line} is not run: {r.problem}", style="yellow", highlight=False, markup=False)
    if len(bad) > 5:
        console.print(f"  and {len(bad) - 5} more rows with a problem", style="yellow", highlight=False)
    was = Counter(journal.status(r) for r in rows if not r.problem)
    if was["done"] or was["unsure"]:
        console.print(f"From before: {was['done']} done" + (f", {was['unsure']} unsure" if was["unsure"] else "") + ", not run again."
                      if not retry_unsure else f"From before: {was['done']} done, not run again. {was['unsure']} unsure, run again.",
                      highlight=False)
    known = {r.key for r in rows}
    if gone := sum(e["status"] == "done" and k not in known for k, e in journal.last.items()):
        console.print(f"{gone} rows that were done before are not in the table as it is now. If you changed a value or an argument "
                      f"of them, they run again as new rows ({journal.path.name} has the list).", style="yellow", highlight=False)
    left = T.todo(rows, journal, retry_unsure, limit)
    if dry_run:
        for r in left[:3]:
            console.print(f"  row {r.line}: {A.shown(tool, r.params)}", highlight=False, markup=False)
        console.print(f"{len(left)} rows would run. Nothing was run.", highlight=False)
        return

    if web and importlib.util.find_spec("playwright") is None:  # said once, before a row begins
        _fail(missing_module("playwright"))
    stop, before = threading.Event(), signal.getsignal(signal.SIGINT)

    def interrupted(*_: object) -> None:
        if stop.is_set():
            raise KeyboardInterrupt
        stop.set()
        console.print("Stopping after this row. Ctrl-C again stops now, and this row is then unsure.")

    report, helped = T.Report(), {}

    def ran(r: T.Row, said: dict) -> None:
        helped.update(said.get("help") or {})
        bar.row(r.line, said)

    try:
        with journal:
            signal.signal(signal.SIGINT, interrupted)
            with TableBar(console, tool_name, len(left)) as bar:
                report = T.run_rows(tool, left, journal, ran, stop, pause,
                                    type("Rows", (T.Worker,), {"code": W.rows_code(show_browser, not no_model, not no_compare)}) if web else T.Worker)
    except T.Busy as exc:
        _fail(Problem(str(exc), "wait for it to end"))
    except KeyboardInterrupt:
        report.stopped = "stopped by you in the middle of a row"
        journal = T.Journal(table, tool_name)
    finally:
        signal.signal(signal.SIGINT, before)
    target = out or table.with_name(f"{table.stem}.{tool_name}.csv")
    T.write_result(target, names, source, rows, journal, with_result=any(st.get("op") == "read" for st in tool.spec["steps"]))
    all_ = Counter(status for _, status, _, _ in T.outcome(rows, journal))
    console.print(f"[green]{all_['done']} done[/], [red]{all_['failed']} failed[/], [yellow]{all_['unsure']} unsure[/], "
                  f"{all_['not run']} not run. The table with each row's result: {escape(str(target))}", highlight=False)
    for r, status, detail, _ in [x for x in T.outcome(rows, journal) if x[1] in ("failed", "unsure")][:5]:
        console.print(f"  row {r.line} {status}: {detail[:200]}", highlight=False, markup=False)
    for line in _helped(helped):
        console.print(line, style="dim", highlight=False, markup=False, soft_wrap=True)
    if all_["unsure"]:
        console.print("An unsure row may be in the app already: look before you run it again with --retry-unsure.")
    if report.stopped:
        console.print(f"Stopped: {report.stopped}", style="yellow", highlight=False, markup=False)
    if report.now["done"] and tool.app.get("kind") != "web":
        console.print(f"If {tool.app.get('title') or tool.app['name']} does not save by itself, save there now.", highlight=False)
    if all_["failed"] or all_["unsure"] or bad or report.stopped:
        raise typer.Exit(1)


def _from_link(source: str, dry_run: bool = False, yes: bool = False, run: bool = True) -> str:
    """The name of the job in a link, once a person has seen what it does and said yes."""
    from nightskill import jobs as J
    from nightskill import share as S

    try:
        with console.status("reading the job"):
            job = S.get(source)
        if old := next((n for n in J.names() if (o := _job(n)) and hasattr(o, "site") and S.same(dataclasses.replace(o, name=job.name), job)), None):
            return old  # seen and kept before
    except S.ShareError as exc:
        _fail(Problem(str(exc), "ask for the link again, or for the file of the job", code=2))
    console.print(f"[bold]{job.name}[/], a job from {job.shared}", highlight=False)
    console.print()
    for what, said in S.about(job):
        console.print(f"  {what:<8} {said}", highlight=False, markup=False, soft_wrap=True)
    console.print()
    for n, line in enumerate(S.steps(job), 1):
        console.print(f"  {n:>3}. {line}", style="dim", highlight=False, markup=False, soft_wrap=True)
    console.print()
    if dry_run:
        console.print("Nothing was run, and nothing was saved.")
        raise typer.Exit()
    if not yes:
        if not _person():
            _fail(Problem("a job from a link has to be looked at by a person first", f"nightskill job add {source if len(source) < 200 else 'LINK'}, "
                          f"then nightskill run {job.name}", code=2))
        if not typer.confirm("Keep it and run it?" if run else "Keep it?", default=False):
            console.print("Nothing was run, and nothing was saved.")
            raise typer.Exit()
    job = S.keep(job)
    _browser_here()
    if run:
        console.print(f"Kept as {job.name}. From now on: {_command_of(job.name)}\n", highlight=False, markup=False, soft_wrap=True)
    return job.name


def _person() -> bool:
    return sys.stdin.isatty()


def _browser_here() -> None:
    """Somebody who starts with a link has no browser for it yet."""
    from nightskill.lite import LiteError, chromium_installed, ensure_chromium

    try:
        if not chromium_installed():
            ensure_chromium(console)
    except LiteError as exc:
        _fail(exc)


def _job(name: str) -> Any:
    from nightskill import jobs as J
    from nightskill import project_job as P
    from nightskill import web_job as W

    try:
        return W.load(name) or P.load(name) or J.load(name)
    except (J.JobError, W.WebJobError, P.ProjectJobError) as exc:
        _fail(Problem(str(exc), "nightskill job save makes it anew"))


def _project_job(name: str) -> Any:
    from nightskill import project_job as P

    try:
        return P.load(name)
    except P.ProjectJobError as exc:
        _fail(Problem(str(exc), "nightskill job delete removes it", code=2))


def _run_project_job(job: Any, given: dict[str, str], dry_run: bool) -> None:
    from nightskill import project_job as P

    began = time.monotonic()
    try:
        if dry_run:
            P.values_of(job, given)
            console.print(job.script, highlight=False, markup=False, soft_wrap=True)
            return
        said = P.run(job, given, Path.cwd())
    except P.ProjectJobError as exc:
        _fail(Problem(f"{job.name}: {exc}", f"nightskill job show {job.name}"))
    console.print(said, highlight=False, markup=False, soft_wrap=True)
    console.print(f"{time.monotonic() - began:.1f} s, no model.", style="dim", highlight=False)


def _helped(help_: dict[str, Any]) -> list[str]:
    """What a model did for steps that did not work, and what that cost."""
    if not help_.get("asked"):
        return []
    calls = f"{help_['asked']} model call{'s' if help_['asked'] != 1 else ''}, ${help_['usd']:.4f}"
    if not help_["said"]:
        return [f"A model looked at the page and could not help ({calls})."]
    return [*(f"Helped with {s}." for s in help_["said"]), f"{calls}." + (" It is kept in the job, so the next run needs no model for it." if help_["kept"] else "")]


def _run_web_job(job: Any, given: dict[str, str], dry_run: bool, show: bool = False, model: bool = True, compare: bool = True) -> None:
    from nightskill import reopen
    from nightskill import web_job as W
    from nightskill.step_help import Helper

    helper, seen = Helper() if model else None, {} if compare else None

    def looked() -> list[str]:
        return _helped({"asked": helper.asked, "usd": helper.usd, "said": helper.said, "kept": helper.kept}) if helper else []

    try:
        if dry_run:
            job, given = W.spread(job, given)
            W.values_of(job, given)
            for line in W.told(job):
                console.print(line, highlight=False, markup=False, soft_wrap=True)
            console.print("Nothing was run.")
            return
        _quiet_logs()
        began = time.monotonic()
        with console.status(job.site):
            said = asyncio.run(_once(job, given, show, helper, seen))
    except W.WebJobError as exc:
        for line in looked():
            console.print(line, style="dim", highlight=False, markup=False, soft_wrap=True)
        _fail(Problem(str(exc), f"nightskill job show {job.name}; or let your agent do it again, and it is learned anew", code=2))
    console.print(said, highlight=False, markup=False, soft_wrap=True)
    if about := reopen.line(seen):
        console.print(about + ".", highlight=False, markup=False, soft_wrap=True)
    was = f" Your agent took {job.was['seconds']:.1f} s." if job.was.get("seconds") else ""
    took, lines = time.monotonic() - began, looked()
    console.print(f"[dim]{took:.1f} s{'' if lines else ', no model, $0'}.{was}[/]", highlight=False, soft_wrap=True)
    for line in lines:
        console.print(line, style="dim", highlight=False, markup=False, soft_wrap=True)


def _run_words(text: str, budget: float, code: bool, dry_run: bool, show: bool) -> None:
    from rich.markup import escape

    from nightskill import ask as Q
    from nightskill import web_job as W

    _quiet_logs()
    began, status = time.monotonic(), console.status("reading the request")

    def say(call: str) -> None:
        console.print(f"[cyan]>[/] {escape(call if len(call) <= 700 else call[:697] + '...')}", highlight=False, soft_wrap=True)
        status.update("running")

    try:
        with status:
            asked = asyncio.run(Q.ask(text, say, budget, code, dry_run, show))
    except W.WebJobError as exc:
        _fail(Problem(str(exc), "nightskill init sets up a model. A job with its inputs needs none: nightskill job list", code=2))
    console.print(asked.answer, highlight=False, markup=False, soft_wrap=True, style="red" if asked.failed else None)
    for line in Q.summary(asked, began):
        console.print(line, style="dim", highlight=False, markup=False, soft_wrap=True)
    if asked.failed:
        raise typer.Exit(1)


async def _once(job: Any, given: dict[str, str], show: bool, helper: Any = None, reopened: dict | None = None) -> str:
    from nightskill import web_job as W

    browser = W.Browser(headless=not show)
    try:
        return await W.run(job, given, browser, helper=helper, reopened=reopened)
    finally:
        await browser.close()


def _run_job(job: Any, tools: dict, given: dict[str, str], dry_run: bool, keep_open: bool | None = None) -> None:
    from rich.markup import escape

    from nightskill import jobs as J

    if dry_run:
        try:
            inputs = J.check(job, tools, given)
        except J.JobError as exc:
            _fail(Problem(str(exc), f"nightskill job show {job.name}", code=2))
        for line in J.told(job, tools):
            console.print(line, highlight=False, markup=False, soft_wrap=True)
        console.print("".join(f"{n}={v}. " for n, v in inputs.items()) + "Nothing was run.", highlight=False, markup=False)
        return
    total = len(job.steps)
    status = console.status("")

    def tell(i: int, call: str, seconds: float) -> None:
        short = call if len(call) <= 100 else call[:97] + "..."
        if seconds:
            console.print(f"[green]{i}/{total}[/] {escape(short)}  [dim]{seconds:.1f} s[/]", highlight=False, soft_wrap=True)
        else:
            status.update(f"{i}/{total} {escape(short)}")

    try:
        with status:
            ran = J.run(job, tools, given, tell, keep_open=keep_open)
    except J.JobError as exc:
        _fail(Problem(str(exc), f"nightskill job show {job.name}", code=2))
    except KeyboardInterrupt:
        console.print("Stopped by you. The step that ran may have done its work.")
        raise typer.Exit(130) from None
    if ran.error and "--keep-open" in ran.error:
        _fail(Problem(ran.error, f"nightskill run {job.name} --keep-open"))
    if ran.error:
        app_name = job.steps[ran.done]["app"]
        _fail(Problem(ran.error, f"{ran.done} of {total} steps were done. If {app_name} changed, nightskill heal {app_name} repairs "
                                 "its tools; the job needs no change"))
    for answer in ran.answers:
        console.print(escape(answer), highlight=False)
    console.print(f"Done: {total} calls in {ran.seconds:.0f} s. No model was asked, so it cost $0.", highlight=False)


job_app = typer.Typer(help="Jobs: what your agent did once, as one command that needs no model.", no_args_is_help=True)
app.add_typer(job_app, name="job")


@job_app.command("save")
def job_save(
    name: str = typer.Argument(..., help="What to call it: month-report. `nightskill run month-report` then runs it"),
    inputs: Optional[list[str]] = typer.Option(None, "--input", metavar="NAME=VALUE", help="A value of these calls that you want to "
                                               "give at each run: month=\"This Month\" (repeatable)"),
    last: int = typer.Option(0, "--last", min=0, help="Take the last N calls. Default: back to the first break of five minutes"),
    skip: Optional[list[int]] = typer.Option(None, "--skip", metavar="STEP", help="Leave this step out (repeatable)"),
    fresh: bool = typer.Option(False, "--fresh", help="Open every desktop app anew at each run"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show the job; save nothing"),
    force: bool = typer.Option(False, "--force", help="Replace a job of the same name"),
) -> None:
    """Make one command of what your agent just did with the learned tools.

    nightskill job save month-report --input month="This Month"

    What a step read is read again at each run, and what was made of it is made again: no model is asked."""
    from rich.markup import escape

    from nightskill import assistant as A
    from nightskill import jobs as J

    tools = A.learned_tools()
    given = _pairs(inputs, "NAME=VALUE")
    try:
        J.path(name)
        if name in tools:
            raise J.JobError(f"{name} is the name of a tool: choose another one")
        calls = J.last_job(J.recent_calls(tools), last)
        if bad := [n for n in skip or [] if not 1 <= n <= len(calls)]:
            raise J.JobError(f"there is no step {bad[0]} to skip")
        calls = [c for i, c in enumerate(calls, 1) if i not in (skip or [])]
        if not calls:
            raise J.JobError("no learned tool was called in the last day")
        job, notes = J.make(name, calls, tools, given, fresh)
    except J.JobError as exc:
        _fail(Problem(str(exc), "let your agent do the job once, then save it (nightskill job save --help)", code=2))
    for line in J.told(job, tools):
        console.print(line, highlight=False, markup=False, soft_wrap=True)
    for note in notes:
        console.print("[yellow]note[/] " + escape(note), highlight=False, soft_wrap=True)
    if dry_run:
        console.print("Nothing was saved.")
        return
    if name in J.names() and not force:
        _fail(Problem(f"there is a job {name} already", "add --force to replace it, or choose another name", code=2))
    file = J.save(job)
    for call in calls:  # what the agent left in the apps is this job's own work: a run may open them anew
        J.mine(tools[call["tool"]].app["name"], call["ended"])
    console.print(f"Saved to {file}", highlight=False, markup=False, soft_wrap=True)
    more = "".join(f" {n}={shlex.quote(v)}" for n, v in job.inputs.items())
    console.print(f"Run it, with no model: nightskill run {name}{more}", highlight=False, markup=False, soft_wrap=True)


@job_app.command("list")
def job_list() -> None:
    """The jobs you saved, those nightskill made by watching, and those that others shared."""
    from nightskill import jobs as J
    from nightskill import project_job as P
    from nightskill import web_job as W

    names = J.names()
    if not names:
        console.print("No job is saved yet. Let your agent do one with the learned tools, then: nightskill job save NAME")
        return
    table = Table("job", "steps", "apps", "inputs", "saved")
    for name in names:
        job = _job(name)
        if isinstance(job, P.ProjectJob):
            table.add_row(name, "", Path(job.root).name, ", ".join(f"{n}={v.get('example', '')}" for n, v in job.inputs.items()), "by watching")
            continue
        if isinstance(job, W.WebJob):
            table.add_row(name, str(len(job.steps)), job.site, ", ".join(
                f"{n}={', '.join(v['example']) if v.get('list') else v.get('example', '')}" for n, v in job.inputs.items()),
                          f"from {job.shared}" if job.shared else "by watching")
            continue
        table.add_row(name, str(len(job.steps)), ", ".join(dict.fromkeys(s["app"] for s in job.steps)),
                      ", ".join(f"{n}={v}" for n, v in job.inputs.items()), job.saved)
    console.print(table)


@job_app.command("share")
def job_share(
    name: str = typer.Argument(..., help="as `nightskill job list` shows it"),
    examples: Optional[bool] = typer.Option(None, "--examples/--no-examples", help="Whether the values you used go along, as examples. "
                                            "Default: only for a job that sends and saves nothing"),
    out: Optional[Path] = typer.Option(None, "--out", help="Write the job to this .yaml file instead, for a gist or a repository"),
) -> None:
    """Make a link of a job: others run it with one command, with no agent and no model.

    nightskill job share city-forecast

    The job is in the link itself. Nothing is uploaded, and your logins and sessions are never in it."""
    import yaml
    from rich.markup import escape

    from nightskill import share as S
    from nightskill import web_job as W

    job = _job(name) or _no_job(name)
    if not isinstance(job, W.WebJob):
        _fail(Problem(f"{name} works with learned apps, and only jobs in websites can be shared",
                      "nightskill job list shows them: those by watching", code=2))
    try:
        job, notes = S.ready(job, examples)
        url = S.link(job)
        if out:
            out.write_text(yaml.safe_dump(job.as_dict(), sort_keys=False, allow_unicode=True, width=130), encoding="utf-8")
    except S.ShareError as exc:
        _fail(Problem(str(exc), f"nightskill job show {name} names its file, which you can change", code=2))
    except OSError as exc:
        _fail(Problem(f"{out} cannot be written: {exc.strerror}", "choose another place with --out"))
    console.print("This goes along:")
    for what, said in S.about(job)[:2]:
        console.print(f"  {what:<8} {said}", highlight=False, markup=False, soft_wrap=True)
    for n, line in enumerate(S.steps(job), 1):
        console.print(f"  {n:>3}. {line}", style="dim", highlight=False, markup=False, soft_wrap=True)
    for what, said in S.about(job):
        if what == "input":
            console.print(f"  {what:<8} {said}", highlight=False, markup=False, soft_wrap=True)
    for note in notes:
        console.print(f"  [yellow]note[/]     {escape(note)}", highlight=False, soft_wrap=True)
    if out:
        console.print(f"\nWritten to {out}. Others run it with: nightskill run THE-ADDRESS-OF-THAT-FILE", highlight=False, markup=False, soft_wrap=True)
        return
    console.print("\nThe link. The job is in it, nothing was uploaded:\n")
    print(url)
    console.print("\nOthers open it to see what it does, or run it: nightskill run LINK", highlight=False, markup=False)


@job_app.command("add")
def job_add(
    source: str = typer.Argument(..., metavar="LINK", help="The link of a job, the address of its file, or a .yaml file here"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Keep it without the question. For links that you made yourself"),
) -> None:
    """Keep a job that somebody shared, without running it."""
    from nightskill import share as S

    if not S.is_source(source):
        _fail(Problem(f"{source} is no link and no .yaml file", "nightskill job add https://...", code=2))
    name = _from_link(source, yes=yes, run=False)
    console.print(f"Kept. Run it: {_command_of(name)}", highlight=False, markup=False, soft_wrap=True)


def _command_of(name: str) -> str:
    from nightskill import web_job as W

    job = W.load(name)
    return " ".join([W.command(dataclasses.replace(job, inputs={n: v for n, v in job.inputs.items() if "example" in v})),
                     *(f"{n}=..." for n, v in job.inputs.items() if "example" not in v)])


@job_app.command("show")
def job_show(name: str = typer.Argument(..., help="as `nightskill job list` shows it")) -> None:
    """The steps of a job, and what each argument is made of."""
    from nightskill import assistant as A
    from nightskill import jobs as J
    from nightskill import project_job as P
    from nightskill import web_job as W

    job = _job(name) or _no_job(name)
    if isinstance(job, P.ProjectJob):
        for line in (f"{job.description} ({job.root})", *(f"{n}: {v.get('description', '')}" for n, v in job.inputs.items()),
                     f"Learned from commit {job.commit[:10]}, {job.saved}. Run it: {P.command(job)}", "", job.script):
            console.print(line, highlight=False, markup=False, soft_wrap=True)
        console.print(f"You can change it in {J.path(name)}", highlight=False, markup=False, soft_wrap=True)
        return
    web = isinstance(job, W.WebJob)
    if web:
        console.print(f"{job.description} ({job.site})", highlight=False, markup=False, soft_wrap=True)
    for line in W.told(job) if web else J.told(job, A.learned_tools()):
        console.print(line, highlight=False, markup=False, soft_wrap=True)
    if web:
        for n, v in job.inputs.items():
            console.print(f"{n}: {v.get('description', '')}", highlight=False, markup=False, soft_wrap=True)
    elif job.inputs:
        console.print("Inputs: " + ", ".join(f"{n}={v}" for n, v in job.inputs.items()), highlight=False, markup=False)
    console.print(f"You can change it in {J.path(name)}", highlight=False, markup=False, soft_wrap=True)


@job_app.command("delete")
def job_delete(name: str = typer.Argument(..., help="as `nightskill job list` shows it")) -> None:
    """Delete a saved job. The tools it uses stay."""
    from nightskill import jobs as J

    if name not in J.names():
        _no_job(name)
    J.path(name).unlink()
    console.print(f"Deleted {name}.", highlight=False)


def _no_job(name: str) -> None:
    _fail(Problem(f"there is no saved job {name}", "nightskill job list shows them", code=2))


@app.command("watch")
def watch_cmd(
    connect: Optional[str] = typer.Option(None, "--connect", metavar="claude", help="Once: from then on it goes by itself. What "
                                          "Claude Code does in a browser, and what comes back in your projects, is offered to it as a tool"),
    hours: float = typer.Option(24.0, "--hours", min=0, help="How far back to look"),
    budget: float = typer.Option(0.25, "--budget", "-b", help="The most to spend on the model in a day, in US dollars"),
    serve: bool = typer.Option(False, "--serve", hidden=True, help="The MCP server that --connect registers"),
    connected: bool = typer.Option(False, "--connected", hidden=True, help="What the server starts: learn while the agent works"),
) -> None:
    """Make commands of what your agent did: in its browser, and of jobs that come back in a git project. You teach nothing.

    nightskill watch --connect claude

    Claude Code keeps its sessions on this computer. nightskill reads the steps of a browser job there (Playwright MCP), a small
    model finds the inputs and the answer once, and then the job runs without a model: nightskill run NAME. A job that
    sends, saves or buys something is never tried by itself.

    In a git project it looks at requests that ended in a commit like an earlier one: a release, one more example. The script of it is
    kept when it makes the same commit on a copy of the project, and with other inputs, too."""
    from nightskill import watch as V

    _quiet_logs()
    if serve:
        V.server().run(show_banner=False)
        return
    if connect:
        _watch_connect(connect)
        return
    def say(line: str) -> None:
        console.print(line, highlight=False, markup=False, soft_wrap=True)

    def learned(job: Any) -> None:
        if isinstance(job, V.P.ProjectJob):
            console.print(f"[green]learned[/] {job.name}  [dim]tried on copies of the project, also with other inputs[/]", highlight=False)
            return say("  " + V.P.command(job))
        console.print(f"[green]learned[/] {job.name}  " + ("[dim]not tried: it changes something on the site[/]" if job.acts else
                                                          "[dim]tried without a model, also with other inputs[/]"), highlight=False)
        say("  " + V.W.command(job))

    try:
        if connected:
            asyncio.run(V.follow(budget, say, learned))
            return
        made = asyncio.run(V.look(time.time() - hours * 3600, budget, say))
    except V.W.WebJobError as exc:
        _fail(Problem(str(exc), "nightskill init sets up a model"))
    for job in made:
        learned(job)
    if not made:
        console.print("Nothing new: nothing that Claude Code did in a browser, and no commit of it like an earlier one, that was not looked at yet "
                      "(--hours looks further back).")


@app.command("copilot")
def copilot_cmd(
    what: str = typer.Argument("status", metavar="[check|on|off|status|open|now|forget|ahead|no-ahead]", help="check: what your sessions cost and what of it need not have been, nothing is changed. on: from then on it goes by itself. off: takes back "
                               "exactly what was added. open: the page with what it saved. now: learn from the sessions at once. ahead, no-ahead: whether a small model looks into a request before a larger one begins"),
    json_: bool = typer.Option(False, "--json", help="status and check, for programs"),
    project: str = typer.Option("", "--project", help="forget: the folder of the project"),
    note: str = typer.Option("", "--note", help="forget: the note that is wrong, as it is shown"),
    budget: float = typer.Option(0.25, "--budget", "-b", help="now: the most to spend on the model, in US dollars"),
) -> None:
    """A copilot for Claude Code, Codex, Gemini CLI, Cursor and OpenClaw: it learns from your sessions and makes the next ones cheaper.

    nightskill copilot on

    Claude Code sends its tools and everything so far again with each step. nightskill puts away the tools that your sessions never
    used, tells each new session what earlier ones found out about the project, finds the place in the code before a larger model
    begins, and makes one call of a job that comes back. A tool that was put away comes back by itself when you ask for something that needs it. Everything stays on this computer.

    Codex, Gemini CLI and OpenClaw get the notes and the place in the code too, and Cursor as well in its terminal. What one of them found out helps the others."""
    from nightskill import copilot as C

    _quiet_logs()
    try:
        if what == "on":
            jobs, others = importlib.util.find_spec("fastmcp"), [x["id"] for x in C.agents()]
            claude = "claude" in others or not others
            if jobs and claude:
                _watch_connect("claude", browser=False)
            C.on(lambda x: console.print(x[0].upper() + x[1:], highlight=False, markup=False, soft_wrap=True))
            n = len(C.of_claude(C.past()))
            if any(x["id"] == "codex" and x["on"] and not x["heard"] for x in C.agents()):
                console.print("Codex asks once whether a new hook may run: open codex, type /hooks and trust nightskill.", highlight=False, soft_wrap=True)
            console.print("Work as always. " + ("nightskill learns from your sessions meanwhile." if n >= C.ENOUGH or not claude else
                          f"nightskill puts tools of Claude Code away after {C.ENOUGH} sessions, there are {n} so far.") + " See it: nightskill copilot", highlight=False, soft_wrap=True)
            if not jobs and claude:
                console.print('[dim]One call for a job that comes back needs more: uv tool install "nightskill[lite]", then this again.[/]', highlight=False, soft_wrap=True)
        elif what == "check":
            _copilot_check(json_)
        elif what == "off":
            console.print("Off. The settings of your agents are as they were before." if C.off() else "It was not on.", highlight=False)
        elif what == "learn":  # the hook starts it
            asyncio.run(C.learn())
        elif what == "forget":
            if not C.forget(project, note):
                _fail(Problem("there is no such note", "nightskill copilot status shows them", code=2))
        elif what in ("ahead", "no-ahead"):
            if not C.state().get("on"):
                _fail(Problem("the copilot is off", "nightskill copilot on", code=2))
            C.do({"what": what})
            console.print("A small model looks into a request first when a larger one does the work." if what == "ahead" else "The larger model begins at once.", highlight=False)
        elif what == "now":
            if not C.state().get("on"):
                _fail(Problem("the copilot is off", "nightskill copilot on", code=2))
            asyncio.run(C.update(_reader(budget), lambda x: console.print(x, highlight=False, markup=False, soft_wrap=True), now=True))
        elif what == "open":
            server, address = C.page()
            console.print(f"{address}\n[dim]Only for this computer. Ctrl+C ends it.[/]", highlight=False, soft_wrap=True)
            import webbrowser

            webbrowser.open(address)
            with contextlib.suppress(KeyboardInterrupt):
                server.serve_forever()
        elif what == "status":
            got = C.status()
            if json_:
                print(json.dumps(got, ensure_ascii=False))
                return
            _copilot_status(got)
        else:
            _fail(Problem(f"copilot has no {what}", "check, on, off, status, open, now, forget, ahead or no-ahead", code=2))
    except C.CopilotError as exc:
        _fail(Problem(str(exc), "nightskill copilot status"))


def _reader(budget: float) -> Any:
    from nightskill.watch import Reader, W

    try:
        return Reader(budget)
    except W.WebJobError as exc:
        _fail(Problem(str(exc), "nightskill init sets up a model"))


def _copilot_check(json_: bool) -> None:
    from nightskill import copilot as C

    with console.status("Reading your sessions of the last 30 days") if not json_ else contextlib.nullcontext():
        sessions, sizes = C.past(), None
        away = C.unused(sessions, 1)
        if C.of_claude(sessions) and any(away.values()):  # two requests that say hi, to Haiku: how much your Claude Code sends with every step
            with contextlib.suppress(C.CopilotError):
                sizes = (C.first_request({}), C.first_request(C.settings(away)))
        got = C.check(sessions, sizes)
    if json_:
        print(json.dumps(got, ensure_ascii=False))
        return

    def say(x: str) -> None:
        console.print(x, highlight=False, markup=False, soft_wrap=True)

    if not sessions:
        return say("There are no sessions of Claude Code, Codex, Gemini CLI or OpenClaw on this computer from the last 30 days.")
    say(f"Your last 30 days: {got['sessions']} sessions, {got['requests']:,} steps, {got['tokens'] / 1e6:,.1f}M tokens, ${got['usd']:,.2f} at API prices\n")
    say("What of it need not have been:")
    if got["tool_tokens"]:
        say(f"  {got['tool_tokens'] / 1e6:>7,.1f}M tokens   descriptions of {len(got['tools'])} tools and {len(got['skills'])} skills that you never used, sent {got['requests']:,} times (at least ${got['tool_usd']:,.2f})")
    if got["cache"]:
        say(f"  ${got['cache_usd']:>7,.2f}         the cache was kept for {'an hour' if got['cache'] == '5m' else 'five minutes'}, and your pauses are cheaper with {'five minutes' if got['cache'] == '5m' else 'an hour'}")
    if got["searching"]:
        say(f"  {got['searching']:>7.0%}          of the steps were reading and searching before the first change")
    if got["could"] and got["usd"]:
        say(f"\nAt least ${got['could']:,.2f} of ${got['usd']:,.2f}, {got['could'] / got['usd']:.0%}, without the searching.")
    say("\nNothing was changed. Switch it on: nightskill copilot on")


def _copilot_status(got: dict[str, Any]) -> None:
    def say(x: str) -> None:
        console.print(x, highlight=False, markup=False, soft_wrap=True)

    if not got["on"]:
        return say("The copilot is off: nightskill copilot on")
    say("Beside " + ", ".join(x["name"] + ("" if x["heard"] else " (not heard from yet" + (": type /hooks there and trust it)" if x["id"] == "codex" else ")")) for x in got["agents"] if x["on"]))
    if got["before"] and any(got["away"].values()):
        say(f"Sent with every step: {got['after']:,} tokens, {got['before']:,} before. Put away: {len(got['away']['tools'])} tools, the descriptions of {len(got['away']['skills'])} skills")
        say(f"Not sent so far: {got['not_sent']:,} tokens, at least ${got['usd_not_sent']:.4f} at API prices. Learning cost ${got['learning_usd']:.4f}")
    elif got["waiting"]:
        say(f"Learning. Tools are put away after {got['waiting']} more sessions")
    if c := got.get("cache"):
        say(f"The cache is kept for {'5 minutes' if c['holds'] == '5m' else 'an hour'}, which fits your pauses: the input of {c['sessions']} past sessions is {c['less']:.0%} cheaper that way")
    if (a := got["ahead"])["on"]:
        say(f"The small model looked into {a['times']} requests before a larger one began: ${a['usd']:.4f}, {a['seconds']:.0f} seconds each" if a["times"] else "A small model looks into a request before a larger one begins")
    for p in got["projects"]:
        say(f"\n{p['name']}  {len(p['notes'])} notes from {p['sessions']} sessions")
        for note in p["notes"]:
            say(f"  - {note}")
    if got["sessions"]:
        say("\nLast sessions")
        for s in got["sessions"][:8]:
            say(f"  {s['tokens']:>11,} tokens  {s['requests']:>4} steps  ${s['usd']:<8.4f} {s['project'][:18]:<18} {' '.join(s['asked'].split())[:60]}")


def _watch_connect(agent: str, browser: bool = True) -> None:
    from nightskill import watch as V

    if agent != "claude":
        _fail(Problem(f"watching {agent} is not possible yet", "nightskill watch --connect claude", code=2))
    from nightskill.config import ROOT
    from nightskill.jobs import home
    from nightskill.lite import LiteError, ensure_chromium

    env = {}  # the server runs in the folder of each session
    if home() == Path(get_settings().data_dir):
        env["NIGHTSKILL_DATA_DIR"] = str(home().resolve())
    if (keys := Path(os.environ.get("NIGHTSKILL_ENV_FILE", ROOT / ".env"))).exists():
        env["NIGHTSKILL_ENV_FILE"] = str(keys.resolve())
    cmd = ["claude", "mcp", "add", "-s", "user", "nightskill-watch", *(x for k, v in env.items() for x in ("-e", f"{k}={v}")),
           "--", sys.executable, "-P", "-m", "nightskill", "watch", "--serve"]
    if not shutil.which("claude"):
        _fail(Problem("there is no claude command on this computer", shlex.join(cmd)))
    try:
        if browser:
            ensure_chromium(console)
    except LiteError as exc:
        _fail(exc)
    V.connect_now()
    subprocess.run(["claude", "mcp", "remove", "-s", "user", "nightskill-watch"], capture_output=True, text=True, timeout=60)
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if done.returncode:
        _fail(Problem(f"claude mcp add did not work: {done.stderr.strip()[:300]}", shlex.join(cmd)))
    console.print("Connected. Use Claude Code as always. What it does in the browser from now on becomes a command, "
                  "and so does a job that comes back in a git project: nightskill job list", highlight=False, soft_wrap=True)


@app.command("audit")
def audit_cmd(app_name: str = typer.Argument(..., metavar="APP"), limit: int = typer.Option(20)) -> None:
    """The last tool calls of APP: when, which tool, with what, the decision, and how it went."""
    from rich.markup import escape

    from nightskill import safety

    _server_or_fail(app_name)
    rows = safety.audit_log(app_name, limit)
    if not rows:
        console.print(f"No tool of {app_name} was called yet (or the audit log is off: nightskill policy {app_name}).")
        return
    table = Table("at", "tool", "arguments", "decision", "result", "s")
    for r in rows:
        table.add_row(r.get("at", ""), r.get("tool", ""), escape(json.dumps(r.get("params") or {}, ensure_ascii=False)[:60]),
                      r.get("decision", ""), "[green]ok[/]" if r.get("ok") else f"[red]{escape(r.get('error', '')[:50])}[/]",
                      str(r.get("seconds", "")))
    console.print(table)


# Self-healing -----------------------------------------------------------------------------------------------


def _health_table(health: dict) -> None:
    from rich.markup import escape

    table = Table("tool", "now", "why")
    for t in health["working"]:
        table.add_row(t, "[green]works[/]", "")
    for t, why in health["failing"].items():
        table.add_row(t, "[red]broken[/]", escape(why[:120]))
    for t in health.get("untested") or []:
        blocked = t in (health.get("blocked") or [])
        table.add_row(t, "[dim]not tested[/]", "its test needs a broken tool first" if blocked else "it has no test")
    console.print(table)


@app.command()
def heal(
    app_name: str = typer.Argument(..., metavar="APP"),
    check_only: bool = typer.Option(False, "--check-only", help="Only test the tools and write health.json"),
    lite: bool = typer.Option(False, "--lite", help="Without Docker: start a browser slot (a private desktop for "
                              "a desktop app) for the tests and repair as with repair --lite"),
    sandbox_url: str = typer.Option("http://localhost:7001", help="Sandbox slot to test against (without --lite)"),
    budget: float = typer.Option(0.3, help="USD budget for the repair run"),
    daemon_port: Optional[int] = typer.Option(None, help="--lite: port of the browser slot (default 7201, or the next "
                                              "free one)"),
    api_port: Optional[int] = typer.Option(None, help="--lite: port of the API during the repair (default 8100, or "
                                           "the next free one)"),
    no_browser: bool = typer.Option(False, "--no-browser", help="Do not open the control room"),
    notify: Optional[str] = typer.Option(None, "--notify", metavar="telegram", help="Send a report when something broke, "
                                         "was repaired or could not be tested. Nothing is sent when every tool works"),
) -> None:
    """Test every tool of APP on the app now, and relearn the ones that broke (the app changed)."""
    _quiet_logs()
    _check_notify(notify)
    from nightskill import safety
    from nightskill import heal as H
    from nightskill.generation.render import failures

    _server_or_fail(app_name)
    server_dir = safety.server_dir(app_name)
    daemon = desk = None
    if lite:
        from nightskill.config import get_settings as settings
        from nightskill.lite import (LiteError, LiteOptions, check_ports, check_slot, ensure_chromium, lite_dir,
                                     start_slot)

        opts = LiteOptions(**_lite_ports(None, daemon_port))
        opts.use_screen = _ok_to_use_screen(app_name, False)
        try:
            check_ports(opts, console, which=("daemon",))
            sandbox_url = opts.daemon_url
            desktop = check_slot(app_name, opts)
            if not desktop:
                ensure_chromium(console)
            daemon, desk, where = start_slot(opts, lite_dir(Path(settings().data_dir)), desktop, "heal-daemon.log")
        except LiteError as exc:
            _notify_error(notify, app_name, "its tools could not be tested", exc)
            _fail(exc)
        console.print(where, soft_wrap=True)
    try:
        with console.status(f"Testing the tools of {app_name} on the app..."):
            health = H.check(server_dir, sandbox_url)
    finally:
        if daemon is not None:
            from nightskill.lite import stop_slot

            stop_slot(daemon, desk)
    if health["error"] and not health["working"] and not health["failing"]:
        not_run = Problem(f"the tests of {app_name} did not run: {health['error'].strip().splitlines()[-1][:200]}",
                          "start the sandbox (docker compose up), or use --lite")
        _notify_error(notify, app_name, "its tools could not be tested", not_run)
        _fail(not_run)
    _health_table(health)
    broken = {**{t: str(f.get("error") or "failed for an agent") for t, f in failures(app_name).items()},
              **health["failing"]}
    if not broken:
        console.print(f"[green]All {len(health['working'])} tested tools of {app_name} work.[/] "
                      f"(health.json, {health['seconds']}s)", highlight=False)
        raise typer.Exit(0)
    console.print(f"{len(broken)} broken: {', '.join(broken)}", highlight=False)
    if check_only:
        console.print(f"Repair them with: nightskill heal {app_name}" + (" --lite" if lite else ""))
        if notify:
            from nightskill import notify as N

            _notified(N.send(N.report(app_name, f"{len(broken)} of {len(broken) + len(health['working'])} tools are broken",
                                      failed=broken)))
        raise typer.Exit(1)
    _repair(app_name, broken, budget, lite, api_port, daemon_port, no_browser, notify=notify)


@app.command("failures")
def failures_cmd(
    app_name: Optional[str] = typer.Argument(None, metavar="[APP]", help="Only this app's tools"),
    days: float = typer.Option(7.0, help="How many days back"),
    auto_repair: Optional[str] = typer.Option(None, "--auto-repair", metavar="on|off", help="Relearn a tool in the "
                                              "background when it breaks because the app changed. Off by default: "
                                              "each repair spends model money (--budget of nightskill repair)"),
    per_day: Optional[int] = typer.Option(None, "--per-day", help="With --auto-repair on: repairs of one tool a day "
                                          "at most (default 2)"),
) -> None:
    """The tools that failed for your agents lately (a control gone, a window left open), and how to fix them."""
    from rich.markup import escape

    from nightskill import heal as H

    if auto_repair is not None:
        if auto_repair.strip().lower() not in ("on", "off"):
            _fail(Problem(f"--auto-repair takes on or off, not {auto_repair!r}"))
        path = H.set_auto_repair(auto_repair.strip().lower() == "on", per_day)
        console.print(f"Self-repair is {auto_repair.strip().lower()} (saved in {path}).", soft_wrap=True, highlight=False)
    broke = H.recent_failures(app_name, days)
    if not broke:
        console.print(f"No tool{' of ' + app_name if app_name else ''} failed in use in the last {days:g} days.")
    else:
        table = Table("app", "tool", "failed", "last", "why", "fix")
        for f in broke:
            fix = f"nightskill repair {f['app']} --tool {f['tool']}"
            table.add_row(escape(f["app"]), escape(f["tool"]), f"{f['count']}x" + (f" ({f['repairs']} repaired today)"
                          if f["repairs"] else ""), escape(f"{f.get('at', '')}{' v' + f['version'] if f.get('version') else ''}"),
                          escape(str(f.get("error") or "")[:120]), escape(fix))
        console.print(table)
    cfg = H.auto_repair_settings()
    where = " (NIGHTSKILL_AUTO_REPAIR)" if cfg.get("from_env") else ""
    if cfg["auto"]:
        console.print(f"Self-repair: on{where}, up to {cfg['per_day']} repairs of one tool a day, ${cfg['budget']:g} each.",
                      highlight=False)
    else:
        console.print(f"Self-repair: off{where}. `nightskill failures --auto-repair on` relearns a tool by itself when "
                      "it breaks (each repair spends model money).", soft_wrap=True, highlight=False)


@app.command()
def schedule(
    app_name: str = typer.Argument(..., metavar="APP"),
    at: str = typer.Option("03:00", "--at", help="Time of day, HH:MM, on this machine's clock"),
    lite: bool = typer.Option(False, "--lite", help="Heal with --lite (without Docker)"),
    budget: float = typer.Option(0.3, help="USD budget of each repair"),
    notify: Optional[str] = typer.Option(None, "--notify", metavar="telegram", help="Send a report when something broke, "
                                         "was repaired or could not be tested. Nothing is sent when every tool works"),
    print_only: bool = typer.Option(False, "--print", help="Only print the line; change nothing"),
    remove: bool = typer.Option(False, "--remove", help="Stop healing APP on a schedule"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Do not ask for confirmation"),
) -> None:
    """Heal APP every day: cron on Linux and macOS, the Task Scheduler on Windows."""
    from nightskill import heal as H

    if remove:
        if H.remove_schedule(app_name):
            console.print(f"{app_name} is no longer healed on a schedule.")
        else:
            console.print(f"{app_name} was not scheduled.")
        return
    _server_or_fail(app_name)
    _check_notify(notify)
    try:
        hour, minute = H.parse_time(at)
    except ValueError as exc:
        _fail(Problem(str(exc), "nightskill schedule APP --at 03:00", code=2))
    cwd = Path.cwd()
    log = Path(get_settings().data_dir).resolve() / "logs" / f"heal-{app_name}.log"
    if os.name == "nt":
        entry: str | list[str] = H.schtasks_args(app_name, hour, minute, lite, budget, cwd, log, notify)
        shown = subprocess.list2cmdline(entry)
    else:
        entry = H.cron_line(app_name, hour, minute, lite, budget, cwd, log, notify)
        shown = entry
    console.print(shown, soft_wrap=True, highlight=False, markup=False)
    if notify:
        from nightskill.notify import saved

        if not saved():
            console.print("[yellow]warning[/] the bot's token or the allowed users are not in your .env file, so the "
                          "scheduled run will not find them", soft_wrap=True)
    if print_only:
        return
    if os.name != "nt" and not shutil.which("crontab"):
        _fail(Problem("crontab is not installed on this machine",
                      "add the line above to your scheduler by hand, or install cron"))
    if not yes and not typer.confirm(f"Heal {app_name} every day at {hour:02d}:{minute:02d}?"):
        raise typer.Exit(1)
    log.parent.mkdir(parents=True, exist_ok=True)
    try:
        where = H.install_schedule(app_name, entry)
    except (OSError, subprocess.CalledProcessError) as exc:
        _fail(Problem(f"could not add the schedule: {exc}", "add the line above to your scheduler by hand"))
    console.print(f"Added to {where}. The log goes to {log}; nightskill heal {app_name} --check-only runs it now.",
                  highlight=False)


@app.command("diff")
def diff_cmd(
    app_name: str = typer.Argument(..., metavar="APP"),
    back: int = typer.Option(1, "--back", help="Compare with this many versions ago"),
) -> None:
    """What changed in the tools of APP since an earlier version (a repair, a regeneration, a combine)."""
    from rich.markup import escape

    from nightskill import safety
    from nightskill import heal as H

    _server_or_fail(app_name)
    d = safety.server_dir(app_name)
    vs = H.versions(d)
    if not vs:
        console.print(f"{app_name} has one version of its tools so far: a repair or a new run keeps the earlier one.")
        return
    old_path = vs[-min(back, len(vs))]
    changes = H.diff(json.loads(old_path.read_text()), json.loads((d / "tool_specs.json").read_text()))
    console.print(f"{app_name}: now vs {old_path.stem.removeprefix('tool_specs-')} ({len(vs)} earlier versions)",
                  highlight=False)
    if not any(changes.values()):
        console.print("No change.")
        return
    for t in changes["added"]:
        console.print(f"[green]+ {t}[/]")
    for t in changes["removed"]:
        console.print(f"[red]- {t}[/]")
    for t, what in changes["changed"].items():
        console.print(f"[yellow]~ {t}[/]: {escape('; '.join(what))}", soft_wrap=True)
    h = H.last_health(d)
    if h:
        console.print(f"Last check {h['at']}: {len(h['working'])} working, {len(h['failing'])} broken.", highlight=False)


# QA -----------------------------------------------------------------------------------------------------------


@app.command()
def qa(
    target: str = typer.Argument(..., metavar="URL|APP", help="A web app's link, or a configured or learned web app"),
    pages: int = typer.Option(30, "--pages", help="Visit at most this many pages"),
    click: bool = typer.Option(True, "--click/--no-click", help="Click the buttons that are safe to click"),
    slow_ms: int = typer.Option(3000, "--slow-ms", help="A page slower than this is a finding"),
    fail_on: str = typer.Option("high", "--fail-on", help="Exit 1 on a finding this bad or worse: high, medium, low "
                                "or never"),
    out: Optional[Path] = typer.Option(None, "--out", help="Folder for the reports (default outputs/qa/NAME)"),
    show_browser: bool = typer.Option(False, "--show-browser", help="Watch the browser while it tests"),
) -> None:
    """Test a web app for bugs and gaps instead of learning it: errors, broken links, failed requests, slow pages,
    unlabeled controls. No model, no cost; writes a report, JSON and JUnit XML."""
    from urllib.parse import urlparse

    from nightskill import qa as Q
    from nightskill.config import load_apps_config
    from nightskill.resolve import is_url

    if fail_on not in ("high", "medium", "low", "never"):
        _fail(Problem(f"unknown level {fail_on!r}", "use --fail-on high, medium, low or never", code=2))
    apps = load_apps_config()
    learned = get_settings().outputs_dir / target
    if is_url(target):
        url, name = target, urlparse(target).netloc.replace(":", "-") or "site"
    elif target in apps and apps[target].get("kind") == "web" and apps[target].get("url"):
        url, name = os.environ.get("NIGHTSKILL_APP_URL") or apps[target]["url"], target
    elif target in apps:
        _fail(Problem(f"{target} is a desktop app, and QA mode tests web apps for now",
                      "pass a web app's link, or check a desktop app's tools with nightskill heal " + target, code=2))
    else:
        _fail(Problem(f"unknown app {target!r}", "pass the web app's link (https://...), or a name from nightskill apps",
                      code=2))
    out = out or get_settings().outputs_dir / "qa" / name
    console.print(f"Testing {url}: up to {pages} pages" + (", clicking safe buttons" if click else "") + "...",
                  highlight=False)
    try:
        with console.status("") as status:
            res = Q.run(url, max_pages=pages, click=click, slow_ms=slow_ms, headless=not show_browser,
                        on_page=lambda n, u: status.update(f"page {n}: {u}"))
    except Exception as exc:  # noqa: BLE001
        problem = explain(exc)
        _fail(problem if problem.fix else Problem(f"the browser could not test {url}: {exc}",
                                                  "nightskill doctor --fix installs the browser"))
    if learned.is_dir():
        for gap in Q.gaps(learned):
            res.add(gap)
    files = Q.write(res, out, name)
    c = res.counts()
    table = Table("severity", "kind", "what", "page")
    colors = {"high": "red", "medium": "yellow", "low": "dim"}
    from rich.markup import escape

    for f in res.findings[:25]:
        table.add_row(f"[{colors[f.severity]}]{f.severity}[/]", f.kind, escape(f.what[:70]), escape(f.page[-40:]))
    if res.findings:
        console.print(table)
    console.print(f"{len(res.pages)} pages, {c['high']} high, {c['medium']} medium, {c['low']} low "
                  f"({res.seconds}s). Report: {files['report']}", highlight=False)
    console.print(f"For CI: {files['junit']} (JUnit), {files['findings']} (JSON)", highlight=False)
    raise typer.Exit(1 if Q.fails(res, fail_on) else 0)


# Teach by demonstration -------------------------------------------------------------------------------------


def _teach_target(target: str, app: Optional[str]) -> tuple[str, Optional[str]]:
    """(app name, url) for record and describe: a link, a configured web app or a learned app."""
    from nightskill.config import load_apps_config
    from nightskill.record import app_name_for
    from nightskill.resolve import is_url

    apps = load_apps_config()
    if is_url(target):
        return app or app_name_for(target, apps), target
    learned = get_settings().outputs_dir / target
    cfg = apps.get(target) or {}
    if cfg and cfg.get("kind") != "web" and not (learned / "mcp_server").is_dir():
        _fail(Problem(f"{target} is a desktop app, and recording works in web apps for now",
                      f"describe the task instead: nightskill describe {target} --name TAG \"what to do\"", code=2))
    if cfg or learned.is_dir():
        url = os.environ.get("NIGHTSKILL_APP_URL") or cfg.get("url")
        if not url and (learned / "mcp_server" / "server.py").exists():
            from nightskill.export import load

            url = load(learned)[0].get("url")
        return app or target, url
    _fail(Problem(f"unknown app {target!r}", "pass the web app's link (https://...), or a name from nightskill apps",
                  code=2))
    raise AssertionError  # unreachable: _fail exits


@app.command()
def record(
    target: str = typer.Argument(..., metavar="URL|APP"),
    name: str = typer.Option(..., "--name", "-n", help="A short tag for what you will do (add-contact)"),
    describe_: str = typer.Option("", "--describe", "-d", help="What it does, in a sentence (the tool's description)"),
    app_name: Optional[str] = typer.Option(None, "--app", help="The app to add it to (default: from the link)"),
) -> None:
    """Teach by demonstration: do a task once in a browser window, and it becomes a tool and a skill of the app."""
    from rich.markup import escape

    from nightskill import record as R

    app_, url = _teach_target(target, app_name)
    if not url:
        _fail(Problem(f"no link for {app_}", "pass the app's link: nightskill record https://... --app " + app_, code=2))
    if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        _fail(Problem("recording opens a browser window, and this machine has no screen (DISPLAY is not set)",
                      f"run it on your desktop, or describe the task instead: nightskill describe {app_} --name {name} "
                      "\"...\""))
    console.print(f"Opening {url}. Do the task once in the window, then close it (or press Enter here).",
                  highlight=False)
    try:
        events = asyncio.run(R.record_session(url))
    except Exception as exc:  # noqa: BLE001
        _fail(explain(exc))
    try:
        spec, rec = R.save(get_settings().outputs_dir / app_, name, describe_ or f"{name.replace('-', ' ')} in {app_}",
                           url, events)
    except R.RecordError as exc:
        _fail(Problem(str(exc), "record again, and click, type or choose something in the window"))
    console.print(f"[green]Recorded[/] {spec.name} ({len(spec.steps)} steps"
                  + (f", arguments: {', '.join(p.name for p in spec.params)}" if spec.params else "") + ")")
    for i, st in enumerate(spec.steps, 1):
        what = " ".join(str(x) for x in (st.role, st.name or st.css, st.text or st.keys) if x)
        console.print(f"  {i}. {escape(st.op)} {escape(what or ('the page' if st.op == 'read' else ''))}".rstrip(),
                      highlight=False)
    console.print(f"Saved in {rec}. Test it: nightskill test {app_}  Use it: nightskill install-skills {app_}",
                  highlight=False)


def _teach_account(target: str, account: bool | None) -> None:
    """--account for a lesson: you signed in to the site, in nightskill's window for it."""
    from nightskill import accounts, credentials
    from nightskill import teach as T
    from nightskill.lite import LiteError, account_window

    try:
        spec = T.app_for(target)
    except T.TeachError as exc:
        _fail(Problem(str(exc), "nightskill apps lists the names"))
    url = spec.get("url") if spec.get("kind") == "web" else None
    if not url:
        if account:
            _fail(Problem("--account of teach is for websites", "a desktop app is taught without it", code=2))
        return
    if account is None:
        if credentials.lookup(url) or accounts.profile_for(url) or not _interactive() or not accounts.needs_account(target, spec):
            return
        from nightskill.demo.run import has_screen

        if not has_screen():
            return
        console.print(f"[yellow]?[/] {accounts.host_of(url)} shows little before you sign in. nightskill can open a browser "
                      "window of its own for it (your browser and its tabs are not touched): you sign in there once, and "
                      "the agent then does your task there as you, for real. What is on that screen goes to your model "
                      "provider.", soft_wrap=True, highlight=False)
        account = typer.confirm("Sign in there?", default=True)
    if account:
        try:
            account_window(url, console)
        except LiteError as exc:
            _fail(exc)


@app.command()
def teach(
    target: Optional[str] = typer.Argument(None, metavar="APP|URL", help="The app to do it in: a name or a link"),
    task: Optional[str] = typer.Argument(None, help="What to do, once (\"Add a task called Buy milk and mark it done\")"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="The tool's name (default: from the task)"),
    replace: bool = typer.Option(False, "--replace", help="With --name: in place of the app's tool with that name, once the "
                                 "new one passed its tests"),
    budget: float = typer.Option(0.5, "--budget", "-b", help="The most to spend on the model, in US dollars"),
    account: Optional[bool] = typer.Option(None, "--account/--no-account", help="A site that needs a sign-in (Reddit, "
                                           "Slack): you sign in once, in a browser window of its own, and the agent and "
                                           "the tool work there as you. Asked by default for such sites. Without a task "
                                           "it only signs in"),
    after: Optional[list[str]] = typer.Option(None, "--after", metavar="'TOOL NAME=VALUE ...'", help="Call this tool of the "
                                              "app first (repeatable): a table to sort, a task to mark done. The tests of "
                                              "the new tool start with it too"),
    no_research: bool = typer.Option(False, "--no-research", help="Do not read on the web first how the task is done in the app"),
    mcp: bool = typer.Option(False, "--mcp", help="Let your own agent do it: an MCP server (stdio) with the actions"),
) -> None:
    """An agent does a task in an app once, and it becomes a tested tool: description, plan and arguments included.

    While the app opens it reads on the web how the task is done there. The searches are in general words: the names and texts
    of your task are not in them.

    With --mcp your own agent does it, and no model key is needed: claude mcp add nightskill-teach -- nightskill teach --mcp
    """
    from rich.markup import escape

    from nightskill import teach as T

    _quiet_logs()
    outputs = get_settings().outputs_dir
    if mcp:
        T.mcp_server(outputs).run(show_banner=False)
        return
    if replace and not name:
        _fail(Problem("--replace needs --name", "add --name with the tool that the new one takes the place of", code=2))
    if target and (task or account):
        _teach_account(target, account)
        if not task:
            return
    if not target or not task:
        _fail(Problem("teach needs an app and a task", 'nightskill teach todo "Add a task called Buy milk", or --mcp for your '
                      "own agent", code=2))
    try:
        out = asyncio.run(T.teach(target, task, outputs, budget, name,
                                  lambda line: console.print(f"  {escape(line)}", highlight=False, soft_wrap=True),
                                  _login_ask(headed=False) if _interactive() else None, after, replace,
                                  not no_research))
    except T.TeachError as exc:
        _fail(Problem(str(exc), exc.fix or "say the task in other words, or do it yourself once: nightskill record (web apps)"))
    except Exception as exc:  # noqa: BLE001
        _fail(explain(exc))
    console.print(f"[{'green' if out['ok'] else 'yellow'}]" + escape(T.report(out, out["app"])) + "[/]", highlight=False, soft_wrap=True)
    console.print(f"Model cost: ${out['cost_usd']:.3f}", highlight=False)
    raise typer.Exit(0 if out["ok"] else 1)


@app.command("describe")
def describe_cmd(
    target: str = typer.Argument(..., metavar="APP"),
    text: str = typer.Argument(..., help="What to do, step by step, in your words"),
    name: str = typer.Option(..., "--name", "-n", help="A short tag for the skill (weekly-report)"),
) -> None:
    """Teach by description: write a skill from your words, for the agent to follow with the app's tools."""
    from nightskill import record as R

    app_, _ = _teach_target(target, None)
    try:
        R.describe(get_settings().outputs_dir / app_, name, text)
    except R.RecordError as exc:
        _fail(Problem(str(exc), f"nightskill describe {app_} --name {name} \"Every Friday, list the open tickets, ...\"",
                      code=2))
    skill = get_settings().outputs_dir / app_ / "skills"
    console.print(f"[green]Described[/] {name}: a skill in {skill}. Use it: nightskill install-skills {app_}",
                  highlight=False)


# Slack, WhatsApp and Telegram

chat_app = typer.Typer(help="Talk to nightskill from Slack, WhatsApp or Telegram: use the learned tools, start runs, heal apps.",
                       no_args_is_help=True)
app.add_typer(chat_app, name="chat")


@chat_app.command("serve")
def chat_serve(
    port: int = typer.Option(8787, help="Port of the webhook server"),
    host: str = typer.Option("127.0.0.1", help="Put a tunnel or a reverse proxy with HTTPS in front of it"),
) -> None:
    """Answer Slack, WhatsApp and Telegram messages. Slack and WhatsApp call this server (webhooks); Telegram is asked
    for new messages, so with Telegram alone no port is opened."""
    _quiet_logs()
    from nightskill import chat

    ready = chat.configured()
    if not ready:
        _fail(Problem("neither Slack, WhatsApp nor Telegram is set up",
                      "set NIGHTSKILL_TELEGRAM_BOT_TOKEN (Telegram), NIGHTSKILL_SLACK_SIGNING_SECRET and "
                      "NIGHTSKILL_SLACK_BOT_TOKEN (Slack), or the NIGHTSKILL_WHATSAPP_* variables (WhatsApp) in .env; "
                      "the docs page Chat walks through it"))
    webhooks = [p for p in ready if p != "telegram"]
    if webhooks:
        try:
            import uvicorn
        except ImportError:
            _fail(Problem("the chat server needs the server extra", 'pip install "nightskill[server]"'))
    for platform in ready:
        users = ", ".join(chat.allowed_users(platform))
        console.print(f"{platform}: " + (f"answers {users}" if users else
                                         "[yellow]nobody is allowed yet[/]: the bot tells each person the line to add"))
        if wrong := asyncio.run(chat.check_token(platform)):
            console.print(f"[yellow]warning[/] {platform} refuses the token, so no answer will arrive: {wrong}",
                          soft_wrap=True, highlight=False)
    if not webhooks:
        console.print("Reading the bot's messages. Ctrl-C to quit.", highlight=False)
        with contextlib.suppress(KeyboardInterrupt):
            asyncio.run(chat.serve_telegram())
        return
    console.print(f"Webhooks on http://{host}:{port}: /slack/events, /slack/command, /whatsapp/webhook", highlight=False)
    uvicorn.run(chat.create_app(), host=host, port=port, log_level="warning")


@chat_app.command("try")
def chat_try(text: str = typer.Argument(..., help="A message, as you would send it: add milk to my list, learn todo 0.5")) -> None:
    """Answer one message here, as the bot would, without Slack, WhatsApp or Telegram: a request in your words, or a command."""
    _quiet_logs()
    from nightskill import chat

    async def main() -> None:
        bot = chat.Bot()
        done = asyncio.Event()

        async def reply(msg: str) -> None:
            console.print(msg, highlight=False, markup=False)
            done.set()

        console.print(await bot.handle(text, reply, "terminal"), highlight=False, markup=False)
        if bot.tasks:  # heal and qa answer when they are done
            await asyncio.wait(bot.tasks)

    asyncio.run(main())


# Export -----------------------------------------------------------------------------------------------------


@app.command("export")
def export_cmd(
    app_name: str = typer.Argument(..., metavar="APP"),
    as_: list[str] = typer.Option(["all"], "--as", help="openapi, openai, anthropic, python, cli, rest, clawhub or all "
                                  "(repeatable)"),
    out: Optional[Path] = typer.Option(None, "--out", help="Folder to write to (default outputs/APP/export)"),
    port: int = typer.Option(8765, help="The port the rest server listens on, and openapi.json names"),
) -> None:
    """Export the tools of APP to OpenAPI, OpenAI or Anthropic tool schemas, a Python module, a CLI, a REST server or a ClawHub skill."""
    from nightskill import export, safety

    _server_or_fail(app_name)
    formats = None if "all" in as_ else [f.strip() for x in as_ for f in x.split(",") if f.strip()]
    try:
        written = export.export(safety.server_dir(app_name).parent, formats, out, port)
    except export.ExportError as exc:
        _fail(Problem(str(exc), f"nightskill export {app_name} --as all writes every format", code=2))
    table = Table("format", "file", "use it")
    for fmt, path in written:
        table.add_row(fmt, str(path), export.usage(app_name, fmt, path))
    console.print(table)
    console.print("The python, cli and rest files drive the app through the sandbox, like the MCP server, with the "
                  f"same policy (nightskill policy {app_name}).", highlight=False)


@app.command("badge")
def badge_cmd(
    app_name: str = typer.Argument(..., metavar="APP"),
    fmt: str = typer.Option("markdown", "--format", help="markdown, html or rst"),
    live: Optional[bool] = typer.Option(None, "--live/--static", help="live: a badge that follows the hub's "
                                        "badge.json (apps in the hub); static: a fixed one (default: live when "
                                        "APP is in the hub)"),
) -> None:
    """Write the "learned by nightskill" badge of APP and print the snippet for its README."""
    from nightskill import badge, hub, safety

    _server_or_fail(app_name)
    if fmt not in badge.FORMATS:
        _fail(Problem(f"unknown format {fmt!r}", f"use one of: {', '.join(badge.FORMATS)}", code=2))
    app_dir = safety.server_dir(app_name).parent
    try:
        hub.entry(app_name)
        in_hub = True
    except Exception:  # not in the hub, or the hub cannot be read: a static badge works anywhere
        in_hub = False
    live = in_hub if live is None else live
    svg_path, json_path = badge.write(app_dir)
    console.print(f"Wrote {svg_path} and {json_path} ({badge.message(app_dir)}).", highlight=False, soft_wrap=True)
    console.print("Paste this into the app's README:\n", highlight=False)
    print(badge.snippet(app_name, app_dir, live, fmt))
    if not in_hub:
        console.print(f"\nShare the app (nightskill hub publish {app_name}) and the badge can link to its hub page "
                      "and update itself as the tools grow.", highlight=False)


# Memory ------------------------------------------------------------------------------


@memory_app.command("l0")
def memory_l0() -> None:
    """Show the L0 items (always-in-prompt rules)."""
    t = Table("id", "status", "scope", "conf", "text")
    for i in _req("GET", "/api/memory/l0"):
        t.add_row(str(i["id"]), i["status"], i.get("scope") or "*", f"{float(i.get('confidence') or 0):.2f}", i["text"][:90])
    console.print(t)


@memory_app.command("search")
def memory_search(query: str, app_name: Optional[str] = typer.Option(None, "--app")) -> None:
    """Vector search over L2."""
    for i in _req("GET", "/api/memory/search", params={"q": query, **({"app": app_name} if app_name else {})}):
        console.print(f"[bold]L2#{i['id']}[/bold] ({i.get('score', 0):.2f}) {i['title']}: {i['text'][:160]}")


@memory_app.command("grep")
def memory_grep(pattern: str, app_name: Optional[str] = typer.Option(None, "--app")) -> None:
    """Exact text search (ripgrep) over the L2 markdown mirror."""
    for i in _req("GET", "/api/memory/grep", params={"pattern": pattern, **({"app": app_name} if app_name else {})}):
        console.print(f"[bold]L2#{i['id']}[/bold] {i['title']}: {i.get('text', '')[:160]}")


@memory_app.command("consolidate")
def memory_consolidate(run_id: Optional[str] = typer.Argument(None)) -> None:
    """Queue an L2 dreaming job (L3 -> L2)."""
    console.print(_req("POST", "/api/memory/consolidate", params={"run_id": run_id} if run_id else None))


@memory_app.command("promote")
def memory_promote() -> None:
    """Queue an L0 promotion job (L2 -> L0 candidates)."""
    console.print(_req("POST", "/api/memory/promote"))


@memory_app.command("approve")
def memory_approve(item_id: int) -> None:
    """Approve an L0 candidate."""
    console.print(_req("POST", f"/api/memory/l0/{item_id}", json={"status": "approved"})["status"])


@memory_app.command("reject")
def memory_reject(item_id: int) -> None:
    """Reject (or demote) an L0 item."""
    console.print(_req("POST", f"/api/memory/l0/{item_id}", json={"status": "rejected"})["status"])


@app.command()
def access(
    url: str = typer.Argument(..., help="Web app address, e.g. https://pypi.org/"),
    max_usd: float = typer.Option(0.03, help="Model spend limit for this page"),
    vision: bool = typer.Option(True, help="Let the vision model look at the page"),
    hold_s: float = typer.Option(0.0, help="Keep the browser open this long at the end (to watch or record it)"),
    as_json: bool = typer.Option(False, "--json", help="Print the result as JSON"),
) -> None:
    """Open a web app in a local browser and get it past certificate errors, bot checks and overlays.

    Runs the access agent (agents/access.py) on this machine's display, without the API or a database.
    Model spend is added up in <data_dir>/spend_ledger.json and never passes NIGHTSKILL_GLOBAL_MAX_USD."""
    from nightskill.agents.access import AccessRuntime, SpendLedger, ensure_access
    from nightskill.drivers.browser import BrowserDriver
    from nightskill.models.llm import CallContext

    settings = get_settings()
    ledger = SpendLedger(settings.data_dir / "spend_ledger.json", settings.global_max_usd)

    async def on_event(kind: str, data: dict[str, Any]) -> None:
        if not as_json:
            detail = ", ".join(f"{k}={v}" for k, v in data.items() if k not in ("step",) and v not in (None, ""))
            console.print(f"[cyan]{kind:>11}[/] {detail}"[:300])

    async def go() -> dict[str, Any]:
        drv = BrowserDriver()
        await drv.launch(with_session({"name": "access-check", "kind": "web", "url": url}))
        try:
            rt = AccessRuntime(driver=drv, ctx=CallContext(role="access", persist=False), max_usd=max_usd,
                               use_vision=vision, ledger=ledger, on_event=on_event)
            res = await ensure_access(rt, url=url)
            if hold_s > 0:
                await asyncio.sleep(hold_s)
            return res
        finally:
            await drv.close()

    res = asyncio.run(go())
    res["ledger_total_usd"] = round(ledger.total(), 6)
    if as_json:
        console.print_json(json.dumps(res, default=str))
    else:
        color = "green" if res.get("ok") else "red"
        console.print(f"[{color}]{'OK' if res.get('ok') else 'NOT REACHED'}[/] {res.get('kind')}: {res.get('note')} "
                      f"({res.get('steps')} steps, {res.get('llm_calls')} model calls, {_usd(res.get('cost_usd'))}; "
                      f"all spend {_usd(res['ledger_total_usd'])} of {_usd(settings.global_max_usd)})")
    raise typer.Exit(0 if res.get("ok") else 1)


@app.command()
def captcha(
    url: str = typer.Argument(..., help="A page with a CAPTCHA, e.g. https://nopecha.com/demo/textcaptcha"),
    limit: int = typer.Option(6, help="Text CAPTCHAs to answer on the page at most"),
    max_usd: float = typer.Option(0.10, help="Model spend limit for this page"),
    record: str = typer.Option("", help="Record the browser into this folder (a .webm per page)"),
    hold_s: float = typer.Option(2.0, help="Keep the browser open this long at the end (to watch or record it)"),
    as_json: bool = typer.Option(False, "--json", help="Print the result as JSON"),
) -> None:
    """Open a page in a local browser and solve its CAPTCHAs with the vision model.

    Text CAPTCHAs are read and typed in, "I am not a robot" boxes are ticked, image puzzles are answered.
    Runs on this machine, without the API or a database. Spend is added to <data_dir>/spend_ledger.json."""
    from nightskill.agents.access import SpendLedger
    from nightskill.agents.captcha import Solver
    from nightskill.drivers.browser import BrowserDriver
    from nightskill.models.llm import CallContext

    settings = get_settings()
    ledger = SpendLedger(settings.data_dir / "spend_ledger.json", settings.global_max_usd)
    ledger.check(max_usd)

    async def on_event(kind: str, data: dict[str, Any]) -> None:
        if not as_json:
            detail = ", ".join(f"{k}={v}" for k, v in data.items() if v not in (None, ""))
            console.print(f"[cyan]{kind:>8}[/] {detail}"[:300])

    async def go() -> dict[str, Any]:
        drv = BrowserDriver(record_video_dir=record or None)
        await drv.launch(with_session({"name": "captcha", "kind": "web", "url": url}))
        try:
            await drv.page_op("wait", seconds=1.5)
            solver = Solver(drv, CallContext(role="captcha", persist=False), max_usd=max_usd, limit=limit, on_event=on_event)
            res = await solver.solve_page(url)
            res["final_url"] = drv.page.url
            res["final_title"] = await drv.page.title()
            if hold_s > 0:
                await asyncio.sleep(hold_s)
            return res
        finally:
            await drv.close()

    res = asyncio.run(go())
    if res.get("cost_usd"):
        ledger.add(float(res["cost_usd"]), f"captcha {url}")
    if as_json:
        console.print_json(json.dumps(res, default=str))
    else:
        if not res.get("found"):
            console.print(f"[yellow]No CAPTCHA found[/] {res.get('skipped', '')}")
        else:
            for r in res.get("results", []):
                color = "green" if r.get("status") in ("solved", "answered") else "red"
                console.print(f"[{color}]{r.get('status', ''):>9}[/] {r.get('kind')} {r.get('id')} "
                              f"{r.get('text') or ''} tries={r.get('tries') or r.get('rounds') or ''}")
            console.print(f"{res.get('solved', 0)} of {len(res.get('results', []))} answered, {res.get('calls', 0)} model "
                          f"calls, {_usd(res.get('cost_usd'))}. Now on {res.get('final_title')!r} ({res.get('final_url')})")
    raise typer.Exit(0 if res.get("solved") else 1)


def _login_ask(headed: bool) -> Any:
    """Asks at the terminal for what only you know (agents/login.py): a login, a 2FA code, a sign-in through another site."""
    import getpass

    async def ask(kind: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        if kind == "sso":
            if not headed:
                console.print(f"[yellow]sign in[/] {payload.get('host')} signs in with {payload.get('provider')}: run "
                              f"this again with --headed and sign in in the browser window it opens.")
                return None
            console.print(f"[yellow]sign in[/] Sign in with {payload.get('provider')} in the browser window.")
            if payload.get("error"):
                console.print(f"    {payload['error']}")
            done = (await asyncio.to_thread(input, "    press Enter once you have signed in (or type skip): ")).strip()
            return None if done.lower() in ("skip", "s", "n", "no") else {"action": "submit"}
        if kind == "otp":
            console.print(f"[yellow]2FA[/] {payload.get('prompt') or 'The site asks for a security code.'}")
            if payload.get("error"):
                console.print(f"    the site said: {payload['error']}")
            code = (await asyncio.to_thread(input, "    code: ")).strip()
            return {"code": code} if code else None
        console.print(f"[yellow]login[/] {payload.get('reason')}")
        user = (await asyncio.to_thread(input, f"    {payload.get('user_label') or 'User name'}: ")).strip()
        if not user:
            return None
        password = await asyncio.to_thread(getpass.getpass, f"    {payload.get('pass_label') or 'Password'}: ")
        return {"username": user, "password": password, "save": True}

    return ask


@app.command("login")
def login_cmd(
    url: str = typer.Argument(..., help="The app's first page, e.g. https://intranet.example/Login.asp"),
    headed: bool = typer.Option(False, help="Show the browser window"),
) -> None:
    """Log in to a site once, here in the terminal, and save the session (2FA included).

    A site that signs in with Google, Microsoft or a company SSO: add --headed and sign in yourself in the window.

    Uses the saved login for the site, else asks for it (the password without echo). When the site asks for a 2FA
    code, type the code you received. The browser session is then saved, so runs and the generated MCP tools start
    logged in and the site does not ask for a code again."""
    from nightskill.agents.login import login
    from nightskill.drivers.browser import BrowserDriver

    ask = _login_ask(headed)

    async def note(phase: str, data: dict[str, Any]) -> None:
        from nightskill.agents.login import describe

        console.print(f"[cyan]login[/] {describe({'phase': phase, **data})}")

    async def go() -> dict[str, Any]:
        drv = BrowserDriver(headless=not headed)
        await drv.launch(with_session({"name": "login", "kind": "web", "url": url}))
        try:
            await drv.page_op("wait", seconds=1.0)
            return await login(drv, url, ask, note)
        finally:
            await drv.close()

    res = asyncio.run(go())
    if headed and res["status"] == "not_needed" and _interactive():
        # Its first page is open to all and has the sign-in behind a button (Reddit, GitHub): you sign in in the window.
        from nightskill.lite import LiteError, account_window

        try:
            _, ok = account_window(url, console)
        except LiteError as exc:
            _fail(exc)
        raise typer.Exit(0 if ok else 1)
    color = "green" if res["status"] in ("logged_in", "not_needed") else "red"
    console.print(f"[{color}]{res['status']}[/] {res.get('note', '')}")
    raise typer.Exit(0 if res["ok"] else 1)


@credentials_app.command("list")
def credentials_list(as_json: bool = typer.Option(False, "--json")) -> None:
    """The saved logins: site and user name, never the password."""
    from nightskill import credentials

    rows = credentials.saved()
    if as_json:
        print(json.dumps({"credentials": rows}))
        return
    table = Table("site", "user", "saved")
    for r in rows:
        table.add_row(r["host"], r["username"], time.strftime("%Y-%m-%d %H:%M", time.localtime(r["saved_at"])))
    console.print(table)


@credentials_app.command("set")
def credentials_set(
    site: str = typer.Argument(..., help="The site, e.g. https://intranet.example"),
    user: Optional[str] = typer.Option(None, "--user", help="The user name (a service account is a good idea). Asked when "
                                       "left out"),
) -> None:
    """Save a login for a site: learn, teach and the generated tools then log in there without you.

    The password is asked without echo (or read from NIGHTSKILL_SITE_PASSWORD). It is kept on this computer, readable by
    you only, and typed into the site's own login form: never sent to a model."""
    import getpass

    from nightskill import credentials

    user = user or (typer.prompt("User name") if _interactive() else "")
    if not user:
        _fail(Problem("No user name given.", "add --user NAME"))

    password = os.environ.get("NIGHTSKILL_SITE_PASSWORD") or getpass.getpass("Password: ")
    if not password:
        _fail(Problem("No password given.", "type it when asked, or set NIGHTSKILL_SITE_PASSWORD"))
    path = credentials.save(site, user, password)
    console.print(f"Saved the login for {path.stem} (readable by you only). learn, teach and the tools log in there with it.",
                  soft_wrap=True, highlight=False)


@credentials_app.command("delete")
def credentials_delete(host: str = typer.Argument(..., help="the site, as `credentials list` shows it")) -> None:
    """Delete a saved login."""
    from nightskill import credentials

    if not credentials.delete(host):
        console.print(f"No saved login for {host}.")
        raise typer.Exit(1)
    console.print("Deleted.")


def main() -> None:  # pragma: no cover - the console script
    """The `nightskill` command: an unexpected failure ends with what happened and what to do, not a traceback
    (NIGHTSKILL_DEBUG=1 shows it)."""
    run_cli(app, console)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())


# Saved browser sessions ----------------------------------------------------------


@session_app.command("export")
def session_export(
    url: str = typer.Argument(..., help="the site, e.g. https://bank.example"),
    cdp: str = typer.Option("http://127.0.0.1:9222", "--cdp", help="your Chrome's debugging address"),
) -> None:
    """Save one site's login from your running Chrome, for the sandbox browser.

    Start Chrome with a debugging port and its own profile folder (Chrome 136+ refuses the port on the default one),
    log in to the site there, then run this:

        chrome --remote-debugging-port=9222 --user-data-dir=~/.nightskill/chrome
    """
    from nightskill import sessions

    try:
        state = asyncio.run(sessions.export_from_chrome(cdp, url))
    except Exception as exc:  # noqa: BLE001
        _fail(Problem(f"Could not read the session from {cdp}: {(str(exc).splitlines() or [''])[0][:300]}",
                      "start Chrome with --remote-debugging-port=9222 and log in there first; "
                      "`nightskill session export --help` shows how"))
    if not state["cookies"] and not state["origins"]:
        console.print(f"[yellow]That Chrome has no cookies or storage for {sessions.host_of(url)}.[/yellow] Log in there first.")
        raise typer.Exit(1)
    path = sessions.save(url, state)
    console.print(f"Saved {len(state['cookies'])} cookies and {len(state['origins'])} storage origins to {path}")
    console.print("This file is a key to your account: keep it out of repositories. "
                  "Delete it with: nightskill session delete " + sessions.host_of(url))
    if not sessions.enabled():
        console.print("[yellow]Saved sessions are off[/yellow] (Settings page, or NIGHTSKILL_BROWSER_SESSIONS): runs will not use it.")


@session_app.command("list")
def session_list(as_json: bool = typer.Option(False, "--json")) -> None:
    """The saved sessions (sites and counts, never cookie values)."""
    from nightskill import accounts, sessions

    rows = sessions.saved()
    windows = accounts.saved()
    if as_json:
        print(json.dumps({"enabled": sessions.enabled(), "sessions": rows, "signed_in_windows": windows}))
        return
    console.print(f"Saved sessions are {'on' if sessions.enabled() else 'off'}.")
    table = Table("site", "cookies", "storage origins", "saved")
    for r in rows:
        table.add_row(r["host"], str(r["cookies"]), str(r["origins"]), time.strftime("%Y-%m-%d %H:%M", time.localtime(r["saved_at"])))
    for w in windows:
        table.add_row(w["host"], "signed-in window (learn --account)", "", time.strftime("%Y-%m-%d %H:%M",
                                                                                          time.localtime(w["saved_at"])))
    console.print(table)


@session_app.command("delete")
def session_delete(host: str = typer.Argument(..., help="the site, as `session list` shows it")) -> None:
    """Delete a saved session, and the site's window profile you signed in to with learn --account."""
    from nightskill import accounts, sessions

    forgot = accounts.forget(host)
    if forgot:
        console.print(f"Deleted nightskill's signed-in window for {sessions.host_of(host)}.")
    if sessions.delete(host):
        console.print(f"Deleted the session for {sessions.host_of(host)}.")
    elif not forgot:
        console.print(f"No saved session for {host} in {accounts.accounts_dir()}. Sign-ins are kept in the data "
                      "folder of the folder you ran learn in: run this there, or set NIGHTSKILL_DATA_DIR to it.",
                      soft_wrap=True, highlight=False)
        raise typer.Exit(1)
