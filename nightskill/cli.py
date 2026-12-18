"""The `nightskill` command line.

Most commands talk to the API over HTTP, so they work the same from the host
and from inside a container (`docker compose exec api nightskill ...`).
`serve`, `worker`, `hello`, `test` and `install-skills` run locally.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import webbrowser
from pathlib import Path
from typing import Any, Optional

import httpx
import typer
from rich.console import Console
from rich.table import Table

from nightskill import __version__
from nightskill.config import get_settings
from nightskill.errors import Problem, api_unreachable, explain, http_problem, run_cli, show
from nightskill.sessions import with_session

# Never print local variables in tracebacks: they can hold API keys.
app = typer.Typer(help="nightskill: your agents learn any app overnight, while you sleep.", no_args_is_help=True,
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


@app.command()
def serve(host: str = "0.0.0.0", port: int = 8000) -> None:
    """Run the API (REST + WebSocket)."""
    import uvicorn

    uvicorn.run("nightskill.api.main:app", host=host, port=port, log_level="warning", proxy_headers=True)


@app.command()
def daemon(
    port: int = typer.Option(7101, help="Port the worker connects to"),
    host: str = typer.Option("127.0.0.1", help="Use 0.0.0.0 to accept connections from another machine or a VM"),
    slot: int = typer.Option(101, help="Slot number shown in logs"),
    web_only: bool = typer.Option(False, "--web-only", help="Serve a browser for web apps only (no desktop needed)"),
) -> None:
    """Serve this machine's desktop as a sandbox slot (Linux, Windows or macOS).

    Run it on the machine that runs the app, best a VM or Windows Sandbox, then
    add it to NIGHTSKILL_EXTRA_SLOTS on the nightskill stack, for example
    win1=http://host.docker.internal:7101.
    """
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
    what = "web browser" if web_only else f"{plat} desktop"
    console.print(f"nightskill daemon: {what} on http://{host}:{port} (slot {slot})")
    serve(slot, port, host, web_only=web_only)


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


@app.command()
def learn(
    app_name: str = typer.Argument(..., metavar="APP",
                                   help="App name from config/apps.yaml, e.g. calculator (with --lite also a link)"),
    budget: Optional[float] = typer.Option(None, help="USD budget for this run (default NIGHTSKILL_MAX_RUN_USD)"),
    goal: Optional[str] = typer.Option(None, help="Override the learning goal"),
    no_browser: bool = typer.Option(False, "--no-browser", help="Do not open the control room"),
    follow: bool = typer.Option(True, "--follow/--detach", "-f/-d", help="Follow the run with a live progress line "
                                "and its cost until it ends (default), or start it and return"),
    lite: bool = typer.Option(False, "--lite", help="Web apps without Docker: everything in this process "
                              '(pip install "nightskill[lite]")'),
    api_port: int = typer.Option(8100, help="--lite: port of the API and the control room"),
    daemon_port: int = typer.Option(7201, help="--lite: port of the browser slot"),
    keep_open: bool = typer.Option(False, "--keep-open", help="--lite: keep the API and the control room up after "
                                   "the run, until Ctrl-C"),
    show_browser: bool = typer.Option(False, "--show-browser", help="--lite: open the agents' browser as a window "
                                      "(sites with bot checks trust it more than a headless one)"),
    new: bool = typer.Option(False, "--new", help="--lite: start a new run even if the last run of this app "
                             "did not finish (by default it continues from its last checkpoint)"),
    no_progress: bool = typer.Option(False, "--no-progress", help="Do not draw the live progress and cost line"),
    yes: bool = typer.Option(False, "--yes", "-y", help="When APP is not an exact name, take the best match "
                             "without asking (and install it, if it must be installed)"),
) -> None:
    """Start a learning run and open the live control room.

    With --lite, APP may be a link (nightskill learn https://some.site --lite): no Docker, no API to
    start first. The run happens in this process and prints its progress until it ends."""
    if no_progress:
        os.environ["NIGHTSKILL_NO_PROGRESS"] = "1"
    app_name = _resolve_app(app_name, lite=lite, yes=yes)
    if lite:
        from nightskill.lite import LiteError, LiteOptions, run_lite

        opts = LiteOptions(api_port=api_port, daemon_port=daemon_port, budget_usd=budget, goal=goal,
                           keep_open=keep_open, show_browser=show_browser, new_run=new,
                           open_browser=not no_browser and not os.environ.get("NIGHTSKILL_NO_BROWSER"))
        try:
            res = run_lite(app_name, opts, console)
        except LiteError as exc:
            _fail(exc)
        except KeyboardInterrupt:
            console.print("stopped: run the same command again to continue, or add --new to start over")
            raise typer.Exit(130) from None
        raise typer.Exit(0 if res["status"] == "done" else 1)
    run = _req("POST", "/api/runs", json={"app": app_name, "budget_usd": budget, "goal": goal})
    console.print(f"Started run [bold]{run['id']}[/bold] for [bold]{app_name}[/bold] "
                  f"(budget {_usd(run['budget_usd'])}).")
    ui = os.environ.get("NIGHTSKILL_UI_URL", get_settings().ui_url).rstrip("/")
    _open(f"{ui}/live/{run['id']}", no_browser)
    if follow:
        _follow(run["id"])
    else:
        console.print(f"Follow it with: nightskill status {run['id']}")


@app.command()
def repair(
    app_name: str = typer.Argument(..., metavar="APP", help="The app whose tools stopped working"),
    tool: Optional[list[str]] = typer.Option(None, "--tool", help="A tool to repair (repeatable). Default: every "
                                             "tool that failed when used, from outputs/APP/mcp_server/failures.jsonl"),
    budget: float = typer.Option(0.3, help="USD budget for the repair run"),
    lite: bool = typer.Option(False, "--lite", help="Web apps without Docker, as with learn --lite"),
    api_port: int = typer.Option(8100, help="--lite: port of the API and the control room"),
    daemon_port: int = typer.Option(7201, help="--lite: port of the browser slot"),
    no_browser: bool = typer.Option(False, "--no-browser", help="Do not open the control room"),
) -> None:
    """Relearn the tools that stopped working (the app changed) and test them again.

    The generated server notes every tool call that failed on the app. This explores only what those tools need,
    regenerates them and ships them again once their tests pass; the other tools stay as they are."""
    from nightskill.generation.render import failures

    found = failures(app_name)
    names = list(tool or found)
    if not names:
        console.print(f"No tool of {app_name} has failed since it shipped. Name one with --tool to repair it anyway.")
        raise typer.Exit(0)
    reasons = {n: str((found.get(n) or {}).get("error") or "it no longer works on the app") for n in names}
    for n, why in reasons.items():
        console.print(f"[yellow]repair[/] {n}: {why[:160]}", soft_wrap=True)
    if lite:
        from nightskill.lite import LiteError, LiteOptions, run_lite

        opts = LiteOptions(api_port=api_port, daemon_port=daemon_port, budget_usd=budget, repair=reasons,
                           open_browser=not no_browser and not os.environ.get("NIGHTSKILL_NO_BROWSER"))
        try:
            res = run_lite(app_name, opts, console)
        except LiteError as exc:
            _fail(exc)
        fixed = [n for n in names if n in res.get("verified", [])]
        console.print(f"repaired {len(fixed)} of {len(names)}" + (f": {', '.join(fixed)}" if fixed else ""))
        raise typer.Exit(0 if len(fixed) == len(names) else 1)
    run = _req("POST", "/api/runs", json={"app": app_name, "budget_usd": budget, "repair": reasons})
    console.print(f"Started repair run [bold]{run['id']}[/bold] for {', '.join(names)}.")
    ui = os.environ.get("NIGHTSKILL_UI_URL", get_settings().ui_url).rstrip("/")
    _open(f"{ui}/live/{run['id']}", no_browser)


def _pick(message: str, options: list[str], yes: bool) -> int | None:
    """Asks which of `options` the user means: its index, or None for no."""
    from rich.markup import escape

    console.print(f"[yellow]?[/] {escape(message)}", soft_wrap=True)
    for i, o in enumerate(options, 1):
        console.print(f"  {i}) {escape(o)}", soft_wrap=True, highlight=False)
    if yes:
        console.print(f"Taking 1) {escape(options[0])} (--yes).", highlight=False)
        return 0
    answer = typer.prompt("Pick a number, or n for none", default="1").strip().lower()
    if answer.isdigit() and 1 <= int(answer) <= len(options):
        return int(answer) - 1
    return None


def _resolve_app(query: str, lite: bool = False, yes: bool = False) -> str:
    """The app `nightskill learn QUERY` means: a configured name as it is, a typo after "did you mean", and a
    description or a link through the app finder of the API (which installs an app only after a yes)."""
    from nightskill import resolve
    from nightskill.config import load_apps_config

    apps = load_apps_config()
    q = query.strip()
    if q in apps or (lite and resolve.is_url(q)):
        return q
    close = resolve.close_apps(q, apps, kind="web" if lite else None)
    if close:
        i = _pick(f"There is no app named {q!r}. Did you mean:", [f"{n} ({apps[n].get('title') or n})" for n, _ in close],
                  yes and close[0][1] >= 0.8)
        if i is not None:
            return close[i][0]
    if lite:
        web = ", ".join(sorted(n for n, a in apps.items() if a.get("kind") == "web"))
        _fail(Problem(f"unknown web app {q!r}", f"pass its link (https://...) or one of the web apps: {web}"))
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
    t = Table("role", "configured", "resolved", "model id", "fallback")
    for r in router.role_table():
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
                              help="claude, codex, gemini, copilot, or all (every agent installed on this machine)"),
    target: Optional[Path] = typer.Option(None, help="Destination folder (default: the agent's skills folder)"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Do not ask for confirmation"),
) -> None:
    """Copy the generated skills of APP into a coding agent's skills folder (only when you ask)."""
    from nightskill.config import get_settings
    from nightskill.generation.install import AGENTS, install, mcp_setup, skills_dir

    if agent != "all" and agent not in AGENTS:
        _fail(Problem(f"unknown agent {agent!r}", f"use one of {', '.join(AGENTS)}, or all", code=2))
    agents = [a for a in AGENTS if Path(AGENTS[a]["home"]).expanduser().exists()] if agent == "all" else [agent]
    if not agents:
        _fail(Problem("none of Claude Code, Codex, Gemini CLI or Copilot CLI is installed here",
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
        print(mcp_setup(app_name, a, server) + "\n")  # plain print: a wrapped command cannot be pasted
    if failed:
        raise typer.Exit(1)


@app.command("hub")
def hub_list() -> None:
    """List the apps that were already learned and can be installed with `nightskill install APP`."""
    from nightskill import hub

    index = hub.load_index()
    table = Table(title="nightskill hub: learned apps, ready to install")
    for col in ("app", "kind", "verified tools", "screens", "learning cost"):
        table.add_column(col)
    for e in index["apps"]:
        table.add_row(f"{e['name']} ({e['title']})", e["platform"], str(len(e["tools"])), str(e.get("screens", "")),
                      _usd(e.get("cost_usd")))
    console.print(table)
    console.print("Install one with: nightskill install APP --agent claude")


@app.command("install")
def install_from_hub(
    app_name: str = typer.Argument(..., metavar="APP"),
    agent: str = typer.Option("claude", "--agent", "-a", help="claude, codex, gemini or copilot"),
    sandbox_url: str = typer.Option("http://localhost:7001", help="The nightskill daemon the tools drive the app through"),
    app_url: str = typer.Option(None, "--app-url", help="Web apps: where the app runs for you, if not where it was learned"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Do not ask for confirmation"),
) -> None:
    """Install a learned app from the hub: its Agent Skills and its MCP server, for a coding agent."""
    import shlex
    import shutil
    import subprocess

    from nightskill import hub
    from nightskill.generation.install import AGENTS, check_agent, install, mcp_setup, skills_dir

    try:
        check_agent(agent)
        e = hub.entry(app_name)
    except ValueError as exc:
        _fail(Problem(exc.args[0], f"use one of {', '.join(AGENTS)}", code=2))
    except KeyError as exc:
        _fail(Problem(exc.args[0], f"pick one of those, or learn it yourself: nightskill learn {app_name}", code=2))
    console.print(f"[bold]{e['title']}[/bold]: {len(e['tools'])} verified tools")
    for t in e["tools"]:
        console.print(f"  {t['name']}: {t['description'][:110]}")
    if not yes and not typer.confirm(f"Install them for {AGENTS[agent]['label']} (skills into {skills_dir(agent)})?"):
        raise typer.Exit(1)
    folder = hub.fetch(app_name)
    try:
        res = install(app_name, agent=agent, outputs=folder.parent)
    except FileNotFoundError as exc:
        _fail(Problem(str(exc), f"install {AGENTS[agent]['label']} first, or pick another agent with --agent"))
    console.print(f"installed {len(res['installed'])} skills into {res['target']}")
    for p in res["skipped"]:
        console.print(f"[yellow]skipped[/yellow] {p}", soft_wrap=True)
    server = str(folder.resolve() / "mcp_server" / "server.py")
    cmd = mcp_setup(app_name, agent, server, sandbox_url, app_url)
    cli = {"claude": "claude", "codex": "codex", "gemini": "gemini"}.get(agent)
    if cli and shutil.which(cli) and (yes or typer.confirm(f"Register the MCP server with `{cli} mcp add`?")):
        done = subprocess.run(shlex.split(cmd), capture_output=True, text=True)
        console.print("MCP server registered." if done.returncode == 0 else f"[red]{done.stderr.strip()[:300]}[/red]")
    else:
        console.print("Register the MCP server with:")
        print(cmd)
    if e.get("kind") == "web":
        where = app_url or e.get("launch", "")
        daemon = (f"Start a browser slot with `nightskill daemon --web-only --port 7001` (no Docker needed); "
                  f"the tools open {where}" + ("" if app_url else " (change it with --app-url)") + ".")
    else:
        daemon = ("Start one on the machine that has the app (`nightskill daemon --port 7001`), "
                  "or use the Docker desktop (`docker compose up desktop`).")
    console.print(
        f"\nThe tools drive {e['title']} through a nightskill daemon. {daemon} The server needs: "
        f"pip install -r {folder / 'mcp_server' / 'requirements.txt'}", soft_wrap=True)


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
def doctor() -> None:
    """Check every service the stack needs."""
    from nightskill.sandbox.pool import configured_slots

    s = get_settings()
    checks = [
        ("API", f"{_api()}/api/health"),
        ("UI", s.ui_url),
        ("Langfuse", f"{s.langfuse_public_url}/api/public/health"),
        ("Grafana", f"{s.grafana_url}/api/health"),
    ]
    checks += [(f"Slot {sl.name}", f"{sl.api_url}/health") for sl in configured_slots()]
    bad = 0
    for name, url in checks:
        try:
            ok = httpx.get(url, timeout=4).status_code < 400
        except httpx.HTTPError:
            ok = False
        bad += not ok
        console.print(("[green]ok  [/green] " if ok else "[red]down[/red] ") + f"{name:<16} {url}")
    providers()
    from nightskill.models.router import get_router

    missing = get_router().local_model_problems()
    for problem in missing:
        console.print(f"[red]missing[/red] {problem}", soft_wrap=True)
    raise typer.Exit(1 if bad or missing else 0)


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
    import getpass

    from nightskill.agents.login import login
    from nightskill.drivers.browser import BrowserDriver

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
    user: str = typer.Option(..., "--user", help="The user name (a service account is a good idea)"),
) -> None:
    """Save a login for a site. The password is asked without echo (or read from NIGHTSKILL_SITE_PASSWORD)."""
    import getpass

    from nightskill import credentials

    password = os.environ.get("NIGHTSKILL_SITE_PASSWORD") or getpass.getpass("Password: ")
    if not password:
        _fail(Problem("No password given.", "type it when asked, or set NIGHTSKILL_SITE_PASSWORD"))
    path = credentials.save(site, user, password)
    console.print(f"Saved the login for {path.stem} (readable by you only).")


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
    from nightskill import sessions

    rows = sessions.saved()
    if as_json:
        print(json.dumps({"enabled": sessions.enabled(), "sessions": rows}))
        return
    console.print(f"Saved sessions are {'on' if sessions.enabled() else 'off'}.")
    table = Table("site", "cookies", "storage origins", "saved")
    for r in rows:
        table.add_row(r["host"], str(r["cookies"]), str(r["origins"]), time.strftime("%Y-%m-%d %H:%M", time.localtime(r["saved_at"])))
    console.print(table)


@session_app.command("delete")
def session_delete(host: str = typer.Argument(..., help="the site, as `session list` shows it")) -> None:
    """Delete a saved session."""
    from nightskill import sessions

    if not sessions.delete(host):
        console.print(f"No saved session for {host}.")
        raise typer.Exit(1)
    console.print(f"Deleted the session for {sessions.host_of(host)}.")
