"""Lite mode: learn a web app, or a desktop app installed on this computer, without Docker, in one process.

    pip install "nightskill[lite]"
    nightskill learn https://some.site --lite --budget 0.5
    nightskill learn slack --lite        a name: the app installed here, or its web app (asks which)

What `docker compose up` provides, replaced by things that run inside this process:

* Postgres with pgvector: an embedded server (pixeltable-pgserver) whose data lives in
  <data_dir>/lite/pgdata. The schema is created the same way the API creates it (db.engine.init_db).
* Redis: an in-memory fakeredis (NIGHTSKILL_REDIS_URL=fakeredis://, see events.make_redis).
* Hatchet: the inline queue, tasks run as asyncio tasks next to the API (NIGHTSKILL_QUEUE_BACKEND=inline).
* The sandbox desktop: `nightskill daemon --web-only` as a child process, a headless Chromium from
  Playwright, registered as the only slot (NIGHTSKILL_EXTRA_SLOTS, NIGHTSKILL_DESKTOP_SLOTS=0).
* The API (and the control room, when a frontend build is found) on one port, 8100 by default.

A desktop app runs on a private desktop on Linux (nightskill.private_desktop: its own display, HOME and
accessibility bus, never your screen), and the slot daemon serves that desktop instead of a browser. On a Mac
the agents use the real screen, after a yes. Windows apps go through `nightskill daemon` (best in a VM).
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import re
import shlex
import signal
import socket
import subprocess
import sys
import time
import warnings
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import httpx
from rich.console import Console

from nightskill.errors import Problem
from nightskill.log import get_logger

log = get_logger(__name__)
LITE_SLOT = "lite1"
LITE_SLOT_INDEX = 201
DONE = ("done", "failed", "stopped")


class LiteError(Problem):
    """A problem the user can fix (a busy port, a missing extra, a desktop app): printed without a traceback,
    as what happened and what to do."""


@dataclass
class LiteOptions:
    host: str = "127.0.0.1"
    api_port: int = 8100
    daemon_port: int = 7201
    budget_usd: float | None = None
    goal: str | None = None
    keep_open: bool = False  # keep the API and the control room up after the run, until Ctrl-C
    open_browser: bool = True
    # The browser the agents drive opens as a window (sites trust a windowed browser more than a headless one).
    # Screenshots stay the page's own pixels, never the rest of your screen.
    show_browser: bool = False
    data_dir: Path | None = None  # default: the settings' data_dir (NIGHTSKILL_DATA_DIR)
    # A run of the same app that did not finish (Ctrl-C, a crash, a reboot) continues from its last checkpoint,
    # unless this is set.
    new_run: bool = False
    repair: dict[str, str] | None = None  # `nightskill repair --lite`: {tool: why it fails}
    progress: bool | None = None  # the live status line with the cost: None = on in a terminal
    # A Mac has no private desktop: the agents use the real screen, mouse and keyboard, only after the user said yes.
    use_screen: bool = False
    extra_env: dict[str, str] = field(default_factory=dict)
    # The ports the user chose (--api-port, --daemon-port): "api", "daemon". A default port that is taken moves to
    # a free one; a chosen one is kept, and a run on it fails with what to do.
    ports_given: frozenset[str] = frozenset()
    # --sandbox: the app runs in the sandbox desktop container (Docker), not on this computer.
    sandbox: bool = False
    # --target: the tasks to learn; the run ends when they are reached. Empty: learn everything.
    targets: list[str] = field(default_factory=list)
    research: bool = True  # --no-research: no web research and no first look before exploring
    # Linux: on how many private desktops of their own the agents learn a desktop app at the same time (0: by processors).
    desktops: int = 0
    # --account: the app signed in as you, in a separate window on this computer (see nightskill/accounts.py)
    account: bool = False

    @property
    def api_url(self) -> str:
        return f"http://{self.host}:{self.api_port}"

    @property
    def daemon_url(self) -> str:
        return f"http://{self.host}:{self.daemon_port}"


# Settings ------------------------------------------------------------------------------------------


def lite_dir(data_dir: Path) -> Path:
    return Path(data_dir) / "lite"


def lite_env(opts: LiteOptions, database_url: str, data_dir: Path, ui: bool) -> tuple[dict[str, str], dict[str, str]]:
    """(forced, defaults): the environment of a lite run.

    `forced` replaces what is set (a .env written for the Docker stack points at its Postgres, Redis and
    slots, which lite mode does not use); `defaults` only fill in what the user did not set."""
    forced = {
        "NIGHTSKILL_LITE": "true",
        "NIGHTSKILL_DATABASE_URL": database_url,
        "NIGHTSKILL_REDIS_URL": "fakeredis://",
        "NIGHTSKILL_QUEUE_BACKEND": "inline",
        "NIGHTSKILL_DESKTOP_SLOTS": "0",
        "NIGHTSKILL_EXTRA_SLOTS": f"{LITE_SLOT}={opts.daemon_url}",
        "NIGHTSKILL_API_URL": opts.api_url,
        "NIGHTSKILL_UI_URL": opts.api_url if ui else "",
        "NIGHTSKILL_PUBLIC_HOST": opts.host,
        "NIGHTSKILL_BROWSER_HEADLESS": "0" if opts.show_browser else "1",
        "NIGHTSKILL_BROWSER_VIEWPORT": "1",
        # One browser slot: a second agent would only wait for it.
        "NIGHTSKILL_MAX_PARALLEL_AGENTS": "1",
        "NIGHTSKILL_LOG_FILE": str(lite_dir(data_dir) / "nightskill.log"),
        "NIGHTSKILL_DATA_DIR": str(data_dir),
        # The example file an app opens with while it is learned (agents/working_file.py), and the home it is made in.
        "NIGHTSKILL_WORKING_FILES": "" if opts.account or opts.sandbox or opts.use_screen else str(lite_dir(data_dir) / "working"),
        "NIGHTSKILL_DESKTOP_HOME": str(lite_dir(data_dir) / "desktop" / "home"),
    }
    defaults = {
        # The local embedding model is a large download; the hash embedder needs none (see memory/embeddings.py).
        "NIGHTSKILL_EMBEDDING_PROVIDER": "hash",
    }
    forced.update(opts.extra_env)
    return forced, defaults


def apply_env(forced: dict[str, str], defaults: dict[str, str]) -> None:
    """Sets the environment and drops the cached settings so every module sees the lite ones."""
    os.environ.update(forced)
    for k, v in defaults.items():
        os.environ.setdefault(k, v)
    from nightskill.config import _base_settings

    _base_settings.cache_clear()


def port_free(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
        except OSError:
            return False
    return True


def next_free_port(host: str, port: int, taken: set[int] | None = None) -> int:
    """The first free port after `port` (the next hundred), else one the system picks."""
    for p in range(port + 1, min(port + 100, 65535)):
        if p not in (taken or set()) and port_free(host, p):
            return p
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return int(s.getsockname()[1])


def check_ports(opts: LiteOptions, console: Console | None = None, which: tuple[str, ...] = ("api", "daemon")) -> None:
    """Makes sure the run's ports are free. A default port in use (another run, another program) moves to the next
    free one, so two runs can go at once; a port the user chose is kept, and in use it is an error."""
    used: set[int] = set()
    for key, what, attr, flag in (("api", "API", "api_port", "--api-port"),
                                  ("daemon", "browser slot", "daemon_port", "--daemon-port")):
        if key not in which:
            continue
        port = getattr(opts, attr)
        if port not in used and port_free(opts.host, port):
            used.add(port)
            continue
        if key in opts.ports_given:
            raise LiteError(f"port {port} for the {what} is in use", f"pick another one with {flag}, or stop what runs there")
        new = next_free_port(opts.host, port, used)
        if console is not None:
            console.print(f"Port {port} is in use: the {what} runs on {new}.", highlight=False)
        setattr(opts, attr, new)
        used.add(new)


def is_url(target: str) -> bool:
    from nightskill.agents.app_finder import URL_RE

    return bool(URL_RE.match(target.strip()))


# Services ------------------------------------------------------------------------------------------


def start_postgres(pgdata: Path) -> tuple[Any, str]:
    """Starts (or reuses) the embedded Postgres in `pgdata`. Returns (server, SQLAlchemy URL)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # platformdirs warns about XDG_RUNTIME_DIR on headless Linux
        make_runtime_dir()
        try:
            import pixeltable_pgserver as pgserver
        except ImportError as exc:
            raise LiteError("lite mode needs its extra, which is not installed", 'pip install "nightskill[lite]"') from exc
        pgdata.parent.mkdir(parents=True, exist_ok=True)
        check_postgres_user_access(pgdata, Path(pgserver.__file__).parent)
        server = pgserver.get_server(pgdata, cleanup_mode="stop")
    check_pgvector(server.get_uri(database="postgres"), pgdata)
    return server, server.get_uri(database="postgres", driver="psycopg")


def make_runtime_dir() -> None:
    """The user's own folder for the lock file of the embedded Postgres. Without it the lock is /tmp/.lockfile for everybody,
    and the second user of a computer may not open the first one's. Not for root: Postgres then runs as another user."""
    if getattr(os, "geteuid", lambda: 0)() == 0:
        return
    with contextlib.suppress(ImportError, OSError):
        import platformdirs

        platformdirs.user_runtime_path("python_PostgresServer").mkdir(parents=True, exist_ok=True)


# The user the embedded Postgres runs as when nightskill runs as root (Postgres refuses to run as root).
PG_USER = "pgserver"


def unreachable_for_others(path: Path) -> Path | None:
    """The first folder on the way to `path` that a user other than its owner cannot enter, or None."""
    import stat

    p = path.resolve()
    for d in [*reversed(p.parents), p] if p.is_dir() else reversed(p.parents):
        try:
            mode = d.stat().st_mode
        except OSError:
            break  # not made yet: what is above it decides
        if not mode & stat.S_IXOTH:
            return d
    return None


def check_postgres_user_access(pgdata: Path, install: Path) -> None:
    """As root the embedded Postgres runs as the user pgserver: it must reach its programs and its data."""
    if sys.platform == "win32" or os.geteuid() != 0:
        return
    for what, path in (("its programs", install), ("its data", pgdata.parent)):
        if blocked := unreachable_for_others(path):
            raise LiteError(f"nightskill runs as root, so its embedded Postgres runs as the user {PG_USER}, which "
                            f"cannot open {blocked} ({what}: {path})",
                            "run nightskill as a normal user, or install it and run it from folders other users can "
                            f"enter (not under {blocked}), e.g. a venv in /opt and NIGHTSKILL_DATA_DIR=/var/lib/nightskill")


# pixeltable-pgserver 0.7.2 ships a pgvector built with AVX-512 instructions where it does not check the CPU, so
# CREATE EXTENSION vector kills Postgres on CPUs without AVX-512 (most desktop and laptop CPUs).
BAD_PGSERVER = {"0.7.2"}


def check_pgvector(uri: str, pgdata: Path) -> None:
    """Creates pgvector in the embedded Postgres now, so a pgvector that cannot run on this computer stops the run
    with what to do, not with a traceback from the API's start."""
    import psycopg

    try:
        with psycopg.connect(uri, autocommit=True, connect_timeout=30) as conn:
            conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            conn.execute("SELECT '[1,2,3]'::vector <=> '[3,2,1]'::vector")
        return
    except psycopg.Error as exc:
        error = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
    from importlib.metadata import PackageNotFoundError, version

    try:
        pgserver_version = version("pixeltable-pgserver")
    except PackageNotFoundError:
        pgserver_version = "?"
    log = ""
    with contextlib.suppress(OSError):
        log = (pgdata / "log").read_text(errors="replace")[-4000:]
    fix = (f'pip install "pixeltable-pgserver>=0.7.1,!=0.7.2" (pixeltable-pgserver {pgserver_version} is installed), '
           "then run the command again")
    if "Illegal instruction" in log or "signal 4" in log or pgserver_version in BAD_PGSERVER:
        raise LiteError(f"the embedded Postgres crashed loading pgvector: pixeltable-pgserver {pgserver_version} was "
                        "built for CPUs with AVX-512, which this computer does not have", fix)
    raise LiteError(f"the embedded Postgres could not load pgvector ({error})",
                    f"see {pgdata / 'log'}; if it names an illegal instruction: {fix}")


def chromium_installed() -> bool:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise LiteError("lite mode needs Playwright, which is not installed", 'pip install "nightskill[lite]"') from exc
    if lib := playwright_lacks():
        raise LiteError(f"Playwright does not start here: {lib} is missing", "on Linux the browser needs some system packages: "
                        f"`{system_packages('libatomic1' if 'atomic' in lib else '')}`")
    with sync_playwright() as p:
        return Path(p.chromium.executable_path).exists()


def playwright_lacks() -> str:
    """The system library that Playwright's own Node.js cannot find, "" when it starts. A bare container has no libatomic,
    and Playwright only says "Connection closed while reading from the driver" then."""
    import playwright

    node = os.environ.get("PLAYWRIGHT_NODEJS_PATH") or str(Path(playwright.__file__).parent / "driver" / "node")
    try:
        res = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return ""  # Playwright says what it is
    lib = re.search(r"error while loading shared libraries: ([^:\s]+)", res.stderr)
    return lib[1] if lib else ""


def system_packages(first: str = "") -> str:
    """The command that installs what the browser needs on Linux, for a user or for root (a container has no sudo).
    `first` is a package that Playwright's own installer needs before it can run."""
    deps = shlex.join([sys.executable, "-m", "playwright", "install-deps", "chromium"])
    sudo = "" if hasattr(os, "geteuid") and os.geteuid() == 0 else "sudo "
    return (f"{sudo}apt-get update && {sudo}apt-get install -y {first} && " if first else "") + sudo + deps


def ensure_chromium(console: Console) -> None:
    if not chromium_installed():
        # Without the headless shell, a second browser of 130 MB: the full one runs without a window too.
        args = ["-m", "playwright", "install", "--no-shell", "chromium"]
        console.print("Installing Chromium for Playwright, about 210 MB, once")
        res = subprocess.run([sys.executable, *args])
        if res.returncode != 0 or not chromium_installed():
            raise LiteError("could not install Chromium", f"run `{shlex.join([sys.executable, *args])}` and try again")
    if why := chromium_problem():
        raise LiteError(f"Chromium does not start here: {why}", "on Linux it needs some system packages: "
                        f"`{system_packages()}`")


def chromium_problem() -> str:
    """Why the browser does not start on this computer, "" when it does: a fresh Linux often lacks its libraries, and
    without this check only the first tool call would say so."""
    from playwright.sync_api import sync_playwright

    try:
        with sync_playwright() as p:
            p.chromium.launch(headless=True, channel="chromium").close()
        return ""
    except Exception as exc:  # noqa: BLE001
        text = str(exc)
        lib = re.search(r"error while loading shared libraries: ([^:\s]+)", text)
        return f"{lib[1]} is missing" if lib else next((x.strip() for x in text.splitlines() if x.strip()), type(exc).__name__)[:200]


def start_daemon(opts: LiteOptions, log_path: Path, desktop_env: dict[str, str] | None = None,
                 desktop: bool = False, index: int = LITE_SLOT_INDEX) -> subprocess.Popen:
    """The slot daemon as a child process (Playwright gets its own process and event loop): a browser slot
    (`--web-only`), or a desktop slot on the private desktop whose environment is `desktop_env`."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    out = log_path.open("ab")
    cmd = [sys.executable, "-m", "nightskill.sandbox.daemon", "--slot", str(index),
           "--port", str(opts.daemon_port), "--host", opts.host]
    if not desktop and desktop_env is None:
        cmd.append("--web-only")
    env = {**os.environ, **(desktop_env or {}), **({"NIGHTSKILL_SECOND_DESKTOP": "1"} if index != LITE_SLOT_INDEX else {})}
    from nightskill.private_desktop import die_with_parent

    try:
        return subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, env=env,
                                preexec_fn=die_with_parent if sys.platform.startswith("linux") else None)
    finally:
        out.close()  # the child has its own copy


async def wait_http(url: str, proc: subprocess.Popen | None = None, timeout: float = 60) -> None:
    token = os.environ.get("NIGHTSKILL_DAEMON_TOKEN", "")
    end = time.monotonic() + timeout
    async with httpx.AsyncClient(timeout=2, headers={"X-Nightskill-Token": token} if token else None) as c:
        while time.monotonic() < end:
            if proc is not None and proc.poll() is not None:
                raise LiteError(f"the browser slot exited (code {proc.returncode})", "its log, daemon.log in the lite folder, says why; `nightskill doctor --fix` installs a missing browser")
            with contextlib.suppress(httpx.HTTPError):
                if (await c.get(url)).status_code == 200:
                    return
            await asyncio.sleep(0.3)
    raise LiteError(f"{url} did not answer within {timeout:.0f}s", "run the command again; if it keeps failing, the logs in the lite folder say why")


def stop_process(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(5)


# The control room ------------------------------------------------------------------------------------


def find_ui_dist() -> Path | None:
    """A built control room (npm run build): NIGHTSKILL_UI_DIST, the checkout's frontend/dist, or one shipped
    in the package."""
    from nightskill.config import ROOT

    for p in (os.environ.get("NIGHTSKILL_UI_DIST"), ROOT / "frontend" / "dist", Path(__file__).parent / "_ui"):
        if p and (Path(p) / "index.html").exists():
            return Path(p)
    return None


def mount_ui(api: Any, dist: Path) -> None:
    """Serves the control room from the API's port. Paths the UI routes itself (/live/<run>) get index.html."""
    from fastapi.staticfiles import StaticFiles
    from starlette.exceptions import HTTPException as StarletteHTTPException

    class SPA(StaticFiles):
        async def get_response(self, path: str, scope: Any) -> Any:
            try:
                return await super().get_response(path, scope)
            except StarletteHTTPException as exc:
                if exc.status_code != 404 or path.startswith(("api/", "ws/")):
                    raise
                return await super().get_response("index.html", scope)

    if not any(getattr(r, "name", "") == "ui" for r in api.routes):
        api.mount("/", SPA(directory=dist, html=True), name="ui")


# The app -----------------------------------------------------------------------------------------------


def host_platform() -> str:
    return "windows" if sys.platform == "win32" else "macos" if sys.platform == "darwin" else "linux"


def app_kind(target: str) -> str:
    """web or desktop: what kind of slot the run needs."""
    from nightskill.config import load_apps_config

    if is_url(target):
        return "web"
    return (load_apps_config().get(target.strip()) or {}).get("kind", "web")


def check_desktop_app(name: str) -> dict[str, Any]:
    """The configured desktop app `name`, if it can run on this computer; raises LiteError with what to do."""
    from nightskill.config import load_apps_config
    from nightskill.sandbox.daemon import missing_programs

    spec = load_apps_config()[name]
    here = host_platform()
    if (spec.get("platform") or "linux") != here:
        raise LiteError(f"{name} is a {spec.get('platform') or 'linux'} app and this computer runs {here}",
                        f"run `nightskill daemon` on a {spec.get('platform') or 'linux'} machine (docs/platforms.md)")
    if here == "windows":
        raise LiteError("lite mode learns desktop apps on Linux and macOS", "on Windows run `nightskill daemon` "
                        "(best in Windows Sandbox or a VM) and the Docker stack, see docs/platforms.md")
    if here == "linux" and (missing := missing_programs(spec.get("launch") or "")):
        raise LiteError(f"{spec.get('title') or name} is not installed on this computer ({', '.join(missing)} "
                        "not found)", "install it first, or learn its web version: nightskill learn URL --lite")
    return spec


async def register_app(target: str, sandbox: bool = False) -> str:
    """The name of the app to learn. A link becomes a web app entry in data/apps.user.yaml (the same entry
    the Runs page's app finder makes); a name must be a configured app (a desktop one must run here, or with
    `sandbox` in the sandbox container, which start_slot checked)."""
    from nightskill.agents.app_finder import FinderError, _find_url, accept
    from nightskill.config import load_apps_config

    target = target.strip()
    if is_url(target):
        found = await _find_url(target)
        if found.status != "found" or not found.candidates or found.candidates[0].source != "web":
            raise LiteError(found.message)
        try:
            app = await accept(found.candidates[0])
        except FinderError as exc:
            raise LiteError(str(exc)) from exc
        return app["name"]
    apps = load_apps_config()
    if target not in apps:
        raise LiteError(f"unknown app {target!r}", "pass a link (https://...) or one of the web apps in "
                        f"config/apps.yaml ({', '.join(sorted(n for n, a in apps.items() if a.get('kind') == 'web'))})")
    if apps[target].get("kind", "desktop") != "web" and not sandbox:
        check_desktop_app(target)
    return target


# Progress ------------------------------------------------------------------------------------------------


class Progress:
    """Prints a run's events in the terminal as they happen (they are emitted in this process)."""

    def __init__(self, console: Console, run_id: str, budget_usd: float = 0.0, bar: bool | None = None) -> None:
        from nightskill.progress import RunBar

        self.console = console
        self.run_id = run_id
        self.groups: dict[str, str] = {}
        self.cost = 0.0
        self.budget_reached = asyncio.Event()
        # The live line at the bottom: phase, groups, steps and the cost against the budget (on in a terminal).
        self.bar = RunBar(console, budget_usd, enabled=bar)

    def __call__(self, event: dict[str, Any]) -> None:
        if event.get("run_id") != self.run_id:
            return
        try:
            self.bar.on_event(event)
        except Exception:  # noqa: BLE001 - the status line never stops a run
            pass
        try:
            line = self.line(event)
        except Exception:  # noqa: BLE001 - a progress line never stops a run
            return
        if line:
            self.console.print(line, highlight=False, soft_wrap=True)

    def line(self, event: dict[str, Any]) -> str | None:
        t, p = event["type"], event.get("payload") or {}
        from rich.markup import escape

        if t == "research":
            if p.get("phase") == "step":
                return f"[cyan]research[/] {escape(str(p.get('message') or ''))[:150]}"
            if p.get("phase") == "failed":
                return f"[yellow]research[/] failed, exploring without it: {escape(str(p.get('error') or ''))[:150]}"
            if p.get("phase") == "done":
                names = [x.get("name", "") for x in p.get("targets") or []]
                how = "from the web" if p.get("searched") else "from what the model knows (no web search)"
                return (f"[cyan]research[/] {escape(str(p.get('category') or ''))}: {len(names)} tasks {how}: "
                        + escape("; ".join(names[:8])) + (" ..." if len(names) > 8 else ""))
        if t == "home":
            return f"[cyan]first look[/] {escape(str(p.get('screen') or ''))[:200]}"
        if t == "survey":
            if p.get("phase") == "step":
                return f"[cyan]survey[/] {escape(str(p.get('message') or ''))[:150]}"
            if p.get("phase") == "done":
                return (f"[cyan]survey[/] {p.get('opened', 0)} menus opened, {p.get('menus', 0)} entries "
                        f"({p.get('greyed', 0)} greyed out without a document) in {p.get('seconds', 0)} s; "
                        + (f"{p['dialogs']} dialogs opened and closed ({p.get('dialog_failed', 0)} would not open) "
                           f"in {p.get('dialog_seconds', 0)} s; " if p.get("dialogs") else "")
                        + f"{p.get('tasks', 0)} tasks, {p.get('new_tasks', 0)} of them not in a menu")
        if t == "support":
            names = [x.get("name", "") for x in p.get("tasks") or []]
            return ("[cyan]plan[/]   your tasks also need: " + escape("; ".join(names))) if names else None
        if t == "plan":
            for g in p.get("groups") or []:
                self.groups[g["id"]] = g.get("title", g["id"])
            targets = p.get("targets") or []
            reached = f" (targets reached {sum(bool(x.get('reached')) for x in targets)}/{len(targets)})" if targets else ""
            if p.get("done"):
                return ("[cyan]plan[/]   every target reached" if targets and all(x.get("reached") for x in targets)
                        else "[cyan]plan[/]   nothing left to explore") + reached
            todo = [g.get("title", "") for g in p.get("groups") or [] if g.get("status") == "pending"]
            return f"[cyan]plan[/]   round {p.get('iteration')}{reached}: " + escape("; ".join(todo) or "no new groups")
        if t == "group_status":
            title = self.groups.get(event.get("group_id") or "", event.get("group_id") or "")
            return f"[cyan]group[/]  {title}: {p.get('status')}"
        if t == "action":
            mark = "" if p.get("ok", True) else f"  [red]failed[/] {str(p.get('error') or '')[:100]}"
            return f"  step {p.get('step')}: {str(p.get('describe') or '')[:110]}{mark}"
        if t == "access" and p.get("phase") == "fix":
            return f"[cyan]access[/] {p.get('kind')}: {p.get('op')}"
        if t == "access" and p.get("phase") == "finish":
            return f"[cyan]access[/] {'page reached' if p.get('ok') else 'page not reached'}: {str(p.get('note') or '')[:120]}"
        if t == "login":
            from nightskill.agents.login import describe

            return f"[cyan]login[/]  {describe(p)}"
        if t == "budget_reached":
            self.budget_reached.set()
            return (f"[yellow]budget[/] ${float(p.get('cost_usd') or 0):.3f} of ${float(p.get('budget_usd') or 0):.2f} "
                    "spent on exploring: generating the tools from what was learned")
        if t == "generation":
            phase = p.get("phase")
            if phase == "testing":
                return f"[cyan]tests[/]  verifying {len(p.get('tools') or [])} tools on the app"
            if phase == "done":
                return f"[cyan]tools[/]  {p.get('verified', 0)} verified, {p.get('failed', 0)} failed"
            return f"[cyan]generate[/] {phase}"
        if t == "run_status":
            return f"[cyan]run[/]    {p.get('status')}" + (f" ({p['pause_reason']})" if p.get("pause_reason") else "")
        return None


def ask_in_terminal(console: Console, q: dict[str, Any], ui: bool) -> dict[str, Any] | None:
    """A run's question (a site's login, a 2FA code), asked here. The password is read without echo.

    With the control room up, it answers there (None). Without a terminal either: a skip (the run goes on without
    a login).
    """
    import getpass

    rid = q["request_id"]
    if ui:  # the control room shows the dialog: two places asking at once would only confuse
        what = {"otp": "the 2FA code", "sso": f"you to sign in with {q.get('provider')}"}.get(q.get("kind"), "the login")
        console.print(f"[yellow]{'2FA' if q.get('kind') == 'otp' else 'login'}[/]{'    ' if q.get('kind') == 'otp' else '  '}"
                      f"{q.get('host')} asks for {what}: answer in the control room (Live view)")
        return None
    if not sys.stdin.isatty():
        return {"request_id": rid, "action": "skip"}
    try:
        if q.get("kind") == "sso":
            console.print(f"[yellow]sign in[/] {q.get('how')}", soft_wrap=True)
            if q.get("error"):
                console.print(f"         {q['error']}")
            done = input("         press Enter once you have signed in (or type skip): ").strip().lower()
            return {"request_id": rid, "action": "skip" if done in ("skip", "s", "n", "no") else "submit"}
        if q.get("kind") == "otp":
            console.print(f"[yellow]2FA[/]    {q.get('host')}: {q.get('prompt') or 'the site asks for a security code'}")
            if q.get("error"):
                console.print(f"         the site said: {q['error']}")
            code = input("         code (empty to skip): ").strip()
            return {"request_id": rid, "action": "submit", "code": code} if code else {"request_id": rid, "action": "skip"}
        console.print(f"[yellow]login[/]  {q.get('reason') or 'The first page of the app asks to log in.'}")
        console.print("         Typed into the site's own form only, never sent to a model. Empty to go on without it.")
        user = input(f"         {q.get('user_label') or 'User name'}: ").strip()
        if not user:
            return {"request_id": rid, "action": "skip"}
        password = getpass.getpass(f"         {q.get('pass_label') or 'Password'}: ")
        save = input(f"         save this login for {q.get('host')}? [Y/n] ").strip().lower() not in ("n", "no")
        return {"request_id": rid, "action": "submit", "username": user, "password": password, "save": save}
    except (EOFError, KeyboardInterrupt):
        return {"request_id": rid, "action": "skip"}


# Main ------------------------------------------------------------------------------------------------------


class _Server:
    """uvicorn without its signal handlers: Ctrl-C reaches the launcher, which stops everything in order."""

    def __init__(self, app: Any, host: str, port: int) -> None:
        import uvicorn

        class Server(uvicorn.Server):
            @contextlib.contextmanager
            def capture_signals(self):  # noqa: ANN202
                yield

        self.server = Server(uvicorn.Config(app, host=host, port=port, log_level="warning", lifespan="on"))
        self.task: asyncio.Task | None = None

    async def start(self, timeout: float = 120) -> None:
        self.task = asyncio.create_task(self.server.serve())
        end = time.monotonic() + timeout
        while not self.server.started:
            if self.task.done():
                exc = self.task.exception() if not self.task.cancelled() else None
                raise LiteError(f"the API did not start: {exc!r}", "nightskill.log in the lite folder says why")
            if time.monotonic() > end:
                raise LiteError("the API did not start in time", "nightskill.log in the lite folder says why")
            await asyncio.sleep(0.1)

    async def stop(self) -> None:
        if self.task is None:
            return
        self.server.should_exit = True
        with contextlib.suppress(Exception, asyncio.CancelledError):
            await asyncio.wait_for(self.task, 10)


async def _api(c: httpx.AsyncClient, method: str, path: str, **kw: Any) -> Any:
    r = await c.request(method, path, **kw)
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail", r.text)
        except ValueError:
            detail = r.text
        from nightskill.errors import http_problem

        p = http_problem(r.status_code, str(detail), path)
        raise LiteError(p.what, p.fix)
    return r.json()


UNFINISHED = ("running", "researching", "generating", "queued", "paused")
INTERRUPTED = "interrupted: run the same command again to continue from the last checkpoint"


async def unfinished_run(app_name: str) -> dict[str, Any] | None:
    """The app's newest run that did not finish: its process was stopped or killed before the end.

    A run that was running is marked paused first (nothing holds it any more), so resuming it continues from its
    last checkpoint instead of from the start.
    """
    from sqlalchemy import select, update

    from nightskill.db.engine import get_engine
    from nightskill.db.tables import runs, task_groups

    async with get_engine().begin() as conn:
        row = (await conn.execute(select(runs).where(runs.c.app == app_name, runs.c.status.in_(UNFINISHED))
                                  .order_by(runs.c.created_at.desc()).limit(1))).first()
        if row is not None and row.status != "paused":
            await conn.execute(update(runs).where(runs.c.id == row.id).values(status="paused", pause_reason=INTERRUPTED))
            await conn.execute(update(task_groups).where(task_groups.c.run_id == row.id, task_groups.c.status == "running")
                               .values(status="paused"))
    return dict(row._mapping) if row is not None else None


def over_global_spend(row: dict[str, Any]) -> str | None:
    """What to tell the person when the run stopped at NIGHTSKILL_GLOBAL_MAX_USD, the limit over all runs. Nothing
    resumes such a run by itself, so the command ends with the fix instead of waiting."""
    reason = str(row.get("pause_reason") or "")
    if row.get("status") != "paused" or not reason.startswith("global budget"):
        return None
    return (f"{reason} Set NIGHTSKILL_GLOBAL_MAX_USD higher, then run the same command again to continue from "
            "the last checkpoint.")


async def _start_run(c: httpx.AsyncClient, app_name: str, opts: LiteOptions, console: Console) -> dict[str, Any]:
    """Continues the app's unfinished run, or starts a new one."""
    old = None if opts.new_run or opts.repair else await unfinished_run(app_name)
    if old is not None and list((old.get("settings") or {}).get("targets") or []) != list(opts.targets):
        console.print(f"The unfinished run {old['id']} learns other tasks: starting a new run.")
        old = None
    if old is not None:
        await _api(c, "POST", f"/api/runs/{old['id']}/control", json={"action": "resume"})
        console.print(f"Continuing run [bold]{old['id']}[/] for [bold]{app_name}[/] from its last checkpoint "
                      f"(spent ${float(old['cost_usd'] or 0):.2f} of ${float(old['budget_usd']):.2f}). "
                      "Start over with --new.")
        return (await _api(c, "GET", f"/api/runs/{old['id']}"))["run"]
    run = await _api(c, "POST", "/api/runs", json={"app": app_name, "budget_usd": opts.budget_usd, "goal": opts.goal,
                                                   **({"repair": opts.repair} if opts.repair else {}),
                                                   **({"targets": opts.targets} if opts.targets else {}),
                                                   **({"research": False} if not opts.research else {})})
    console.print(f"Started run [bold]{run['id']}[/] for [bold]{app_name}[/] (budget ${float(run['budget_usd']):.2f}).")
    return run


async def _run(target: str, opts: LiteOptions, console: Console, ui: Path | None) -> dict[str, Any]:
    from nightskill.api.main import app as api
    from nightskill.config import get_settings
    from nightskill.events import add_local_listener, remove_local_listener
    from nightskill.log import configure_logging

    configure_logging("lite")
    if ui is not None:
        mount_ui(api, ui)
    server = _Server(api, opts.host, opts.api_port)
    started = time.monotonic()
    progress: Progress | None = None
    run_id: str | None = None
    finished = False
    try:
        await server.start()  # creates the schema (init_db) and seeds the L0 memory
        app_name = await register_app(target, opts.sandbox)
        async with httpx.AsyncClient(base_url=opts.api_url, timeout=60) as c:
            run = await _start_run(c, app_name, opts, console)
            run_id = run["id"]
            if ui is not None:
                live = f"{opts.api_url}/live/{run_id}"
                console.print(f"Live view: [bold cyan]{live}[/]")
                if opts.open_browser:
                    with contextlib.suppress(Exception):
                        import webbrowser

                        webbrowser.open(live, new=2)
            progress = Progress(console, run_id, float(run.get("budget_usd") or 0), bar=opts.progress)
            progress.bar.start()
            add_local_listener(progress)
            wrapped = False
            asked: set[str] = set()
            row: dict[str, Any] = run
            while True:
                row = (await _api(c, "GET", f"/api/runs/{run_id}"))["run"]
                progress.cost = float(row.get("cost_usd") or 0)
                progress.bar.update(cost=progress.cost, budget=float(row.get("budget_usd") or 0))
                if row["status"] in DONE:
                    finished = True
                    break
                if spent := over_global_spend(row):
                    # Every model call would stop again: end here, the run keeps its checkpoint and its reason.
                    finished = True
                    row = {**row, "error": spent}
                    break
                if row["status"] == "paused" and row.get("pause_reason") in ("credentials", "otp", "sso"):
                    q = (await _api(c, "GET", f"/api/runs/{run_id}/input")).get("input")
                    if q and q["request_id"] not in asked:
                        asked.add(q["request_id"])
                        reply = await asyncio.to_thread(ask_in_terminal, console, q, ui is not None)
                        if reply is not None:
                            with contextlib.suppress(Exception):  # answered in the control room meanwhile
                                await _api(c, "POST", f"/api/runs/{run_id}/input", json=reply)
                if row["status"] == "paused" and row.get("pause_reason") == "budget" and not wrapped:
                    # Nobody is at the control room to raise the budget: finish with what was learned.
                    await _api(c, "POST", f"/api/runs/{run_id}/control", json={"action": "wrap_up"})
                    wrapped = True
                await asyncio.sleep(2)
            skills = await _api(c, "GET", f"/api/apps/{app_name}/skills")
        progress.bar.stop()
        verified = [s["name"] for s in skills if s.get("status") == "verified"]
        untested = [s["name"] for s in skills if s.get("status") == "untested"]
        failed = {s["name"]: s.get("reason") or "" for s in skills if s.get("status") == "failed" and s.get("run_id") == run_id}
        out = {"run_id": run_id, "app": app_name, "status": row["status"], "cost_usd": float(row.get("cost_usd") or 0),
               "seconds": time.monotonic() - started, "verified": verified, "untested": untested, "error": row.get("error"),
               "failed": failed,
               "outputs": str(get_settings().outputs_dir / app_name),
               "not_learned": ((row.get("summary") or {}).get("generation") or {}).get("not_learned") or [],
               "direct": [t["name"] for t in ((row.get("summary") or {}).get("generation") or {}).get("tools") or [] if t.get("direct")],
               "ticked": (((row.get("summary") or {}).get("generation") or {}).get("cleanup") or {}).get("ticked") or [],
               "left": (((row.get("summary") or {}).get("generation") or {}).get("cleanup") or {}).get("left") or []}
        _summary(console, out)
        if opts.keep_open:
            console.print(f"The API{' and the control room' if ui else ''} stay up at {opts.api_url}. Ctrl-C to quit.")
            while True:
                await asyncio.sleep(3600)
        return out
    finally:
        if progress is not None:
            progress.bar.stop()
            remove_local_listener(progress)
        await _stop_tasks(finish_memory=finished)
        if run_id is not None and not finished:
            # Ctrl-C: the run's task is gone, do not leave it "running". Paused, the same command continues it.
            from nightskill.api.main import _set_status

            with contextlib.suppress(Exception):
                await _set_status(run_id, "paused", INTERRUPTED)
        await server.stop()


MEMORY_TASKS = ("consolidate_l2", "distill_pages", "promote_l0")
MEMORY_WAIT_S = 90.0


async def _stop_tasks(finish_memory: bool = False) -> None:
    """Cancels what the inline queue still runs, so the process can end. After a finished run its memory jobs end
    first: the L0 promotion starts when the run is done, and was cancelled here a few seconds into its model call,
    so no lite run ever added a rule to L0."""
    from nightskill.queue.base import get_queue

    with contextlib.suppress(Exception):
        q = get_queue()
        if finish_memory:
            end = time.monotonic() + MEMORY_WAIT_S
            while (dreams := [t for t in list(getattr(q, "tasks", {}).values()) if t.get_name().startswith(MEMORY_TASKS)]) \
                    and time.monotonic() < end:
                await asyncio.wait(dreams, timeout=1)  # one may queue the next: consolidating, then the pages
        for t in list(getattr(q, "tasks", {}).values()):
            t.cancel()
        if getattr(q, "tasks", None):
            await asyncio.wait(list(q.tasks.values()), timeout=5)


def _summary(console: Console, out: dict[str, Any]) -> None:
    color = "green" if out["status"] == "done" else "red"
    console.print(f"\n[{color}]{out['status']}[/] in {out['seconds'] / 60:.1f} min, cost ${out['cost_usd']:.4f}. "
                  f"{len(out['verified'])} verified tools" + (f": {', '.join(out['verified'])}" if out["verified"] else "."))
    if out.get("direct"):
        console.print(f"{len(out['direct'])} read the site's own data, without opening the page: {', '.join(out['direct'])}")
    if out.get("untested"):
        console.print(f"{len(out['untested'])} tools act for real (send, post, delete) and ship untested, their last step was "
                      f"never pressed: {', '.join(out['untested'])}")
    for x in out.get("not_learned") or []:
        console.print(f"[yellow]not learned[/]: {x['task']} ({x['tool']} failed, see report.md). Run the same command "
                      "with --new to try again.", highlight=False)
    if out.get("left"):
        console.print(f"[yellow]still in the app[/]: {', '.join(out['left'])}. nightskill added these examples while it learned "
                      "and could not delete them: delete them yourself.", highlight=False)
    if out.get("ticked"):
        console.print(f"[yellow]not put back[/]: {'; '.join(out['ticked'])}. nightskill clicked these check boxes while it "
                      "learned: put them back yourself.", highlight=False)
    if out.get("error"):
        console.print(f"[red]error[/]: {str(out['error'])[:500]}")
    if Path(out["outputs"]).exists():
        console.print(f"Outputs: [bold]{out['outputs']}[/] (report.md, skills/, mcp_server/)", soft_wrap=True)
    if out["verified"] or out.get("untested"):
        console.print(f"Install the skills into Claude Code: nightskill install-skills {out['app']}")
        console.print(f"Share it with everybody, with your name on it: nightskill hub publish {out['app']} --dry-run")


def check_slot(target: str, opts: LiteOptions) -> bool:
    """Whether TARGET is a desktop app, after checking this computer can run it: installed here, and on Linux the
    packages of a private desktop, on a Mac a yes to using this screen. Raises LiteError with the fix."""
    if app_kind(target) != "desktop":
        return False
    if opts.sandbox:  # the container runs it: checked there once it is up (start_slot)
        return True
    spec = check_desktop_app(target.strip())
    if host_platform() == "linux":
        from nightskill import private_desktop as PD

        if missing := PD.problems():
            raise LiteError(f"a desktop app needs a private desktop, and this computer lacks {', '.join(missing)}",
                            PD.fix_for(missing))
    elif not opts.use_screen:
        raise LiteError(f"learning {spec.get('title') or target} here uses this Mac's screen, mouse and keyboard",
                        "say yes when asked, or run it in a VM; see docs/platforms.md")
    return True


def start_slot(opts: LiteOptions, folder: Path, desktop: bool, log_name: str = "daemon.log",
               target: str | None = None, say: Any = print, number: int = 1) -> tuple[subprocess.Popen, Any, str]:
    """The sandbox slot of a lite run: a browser, or for a desktop app a private desktop on Linux (this screen on a
    Mac). Returns (daemon, private desktop or None, where it runs); stop both with stop_slot. `number`: which of the run's
    private desktops it is, each with a home of its own."""
    desk: Any = None
    desk_env = None
    daemon: subprocess.Popen | None = None
    if opts.sandbox:
        return None, *start_sandbox(opts, target, say)  # type: ignore[return-value]
    try:
        if desktop and host_platform() == "linux":
            from nightskill.private_desktop import PrivateDesktop

            desk = PrivateDesktop(visible=opts.account, own_home=opts.account, title=f"nightskill: {target or 'app'}")
            place = folder / ("desktop" if number == 1 else f"desktop{number}")
            desk_env = desk.start(Path.home() if opts.account else place / "home", place)
        daemon = start_daemon(opts, folder / log_name, desk_env, desktop=desktop, index=LITE_SLOT_INDEX + number - 1)
        asyncio.run(wait_http(f"{opts.daemon_url}/health", daemon))
    except BaseException:
        stop_slot(daemon, desk)
        raise
    where = (f"Your own desktop session {desk.display} in a separate window, on {opts.daemon_url}"
             if desk and opts.account
             else f"Private desktop {desk.display} on {opts.daemon_url} (the app runs there, not on your screen)" if desk
             else f"Desktop slot (this screen) on {opts.daemon_url}" if desktop
             else f"Browser slot {LITE_SLOT} on {opts.daemon_url}")
    return daemon, desk, where


def desktops_for(opts: LiteOptions, desktop: bool) -> int:
    """How many private desktops learn the app at the same time. One when it is your own copy, a container or a repair; else
    at most three, with a processor left for this computer and memory for each copy of the app."""
    if not desktop or host_platform() != "linux" or opts.account or opts.sandbox or opts.repair:
        return 1
    if opts.desktops:
        return max(1, opts.desktops)
    try:
        free = int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) // 1024  # type: ignore[index]
    except (OSError, TypeError):
        free = 0
    return max(1, min(3, (os.cpu_count() or 1) - 1, 1 + free // 2048))


def more_slots(opts: LiteOptions, folder: Path, target: str, many: int) -> list[tuple[Any, Any, str]]:
    """The private desktops after the first one, as (daemon, desktop, address). Each opens the app once while the first one
    has it open too: an app that runs only once on a computer is learned on one desktop, as before."""
    from nightskill.config import get_app
    from nightskill.drivers.remote import RemoteDriver

    out: list[tuple[Any, Any, str]] = []
    ports = {opts.api_port, opts.daemon_port}
    app = get_app(target)

    async def opens(url: str) -> bool:
        driver = RemoteDriver(url)
        try:
            await driver.launch(app)
            return bool((await driver.snapshot()).elements)
        except Exception as exc:  # noqa: BLE001
            log.info("second_copy_failed", app=target, error=str(exc)[:200])
            return False
        finally:
            await driver.close()

    if many < 2 or not asyncio.run(opens(opts.daemon_url)):
        return out
    for number in range(2, many + 1):
        sub = replace(opts, daemon_port=next_free_port(opts.host, opts.daemon_port, ports))
        ports.add(sub.daemon_port)
        daemon = desk = None
        try:
            daemon, desk, _ = start_slot(sub, folder, True, f"daemon{number}.log", target=target, number=number)
            if asyncio.run(opens(sub.daemon_url)):
                out.append((daemon, desk, sub.daemon_url))
                continue
        except Exception as exc:  # noqa: BLE001 - the run goes on with the desktops it has
            log.info("second_desktop_failed", app=target, error=str(exc)[:200])
        stop_slot(daemon, desk)
        break
    return out


def start_sandbox(opts: LiteOptions, target: str | None = None, say: Any = print) -> tuple[Any, str]:
    """The sandbox desktop container on opts.daemon_port, after checking it can run `target`."""
    from nightskill import sandbox_container as SC
    from nightskill.config import load_apps_config

    try:
        img = SC.ensure_image(say)
        box = SC.Sandbox(opts.daemon_port).start(img)
    except SC.SandboxError as exc:
        raise LiteError(exc.what, exc.fix) from exc
    spec = load_apps_config().get((target or "").strip())
    if spec and spec.get("kind", "desktop") != "web":
        ok, why = box.can_run(spec)
        if not ok:
            box.stop()
            raise LiteError(f"{spec.get('title') or target} cannot run in the sandbox: {why}",
                            f"run `nightskill learn {target} --lite --sandbox` with the app's name to pick a package "
                            "to install in it, or leave out --sandbox")
    return box, f"Sandbox container {box.name} on {box.url} (the app runs there, not on this computer)"


def stop_slot(daemon: subprocess.Popen | None, desk: Any) -> None:
    stop_process(daemon)
    if desk is not None:
        desk.stop()


def app_url(target: str) -> str:
    """The link of a web app: the target itself, or the url of the configured app."""
    from nightskill.config import load_apps_config

    if is_url(target):
        return target if "://" in target else f"https://{target}"
    return str((load_apps_config().get(target.strip()) or {}).get("url") or "")


def account_window(url: str, console: Console) -> tuple[Path, bool]:
    """nightskill's own browser window for the site at `url`, with you signed in: you do that once, in the window. The
    profile it is kept in, and whether you are signed in there."""
    from nightskill import accounts
    from nightskill.demo.run import has_screen

    if not has_screen():
        raise LiteError("--account opens a browser window to sign in, and there is no screen here (no DISPLAY)",
                        "run it on your own computer, or leave out --account")
    profile = accounts.profile_dir(url)
    accounts.release(profile)  # the learned tools may have it open in the background
    if accounts.signed_in(url):
        console.print(f"[green]account[/] signed in before: using nightskill's window for {accounts.host_of(url)} "
                      f"({profile}). To sign in again: nightskill session delete {accounts.host_of(url)}",
                      soft_wrap=True, highlight=False)
        return profile, True
    if not sys.stdin.isatty():
        raise LiteError(f"signing in to {url} needs you at the terminal", "run it in a terminal once; later runs "
                        "use the kept sign-in")
    ok = asyncio.run(accounts.sign_in_window(url, profile, lambda m: console.print(f"[yellow]sign in[/] {m}",
                                                                                     soft_wrap=True, highlight=False)))
    console.print(f"[green]account[/] signed in; later runs and the tools use this window's profile ({profile})"
                  if ok else "[yellow]account[/] skipped: it goes on in the window without a sign-in",
                  soft_wrap=True, highlight=False)
    return profile, ok


def signs_in_as_you(target: str) -> bool:
    """Whether a run logs in to a chat, mail or social site with a login you saved: the same care as with --account."""
    from nightskill import accounts, credentials
    from nightskill.config import load_apps_config

    url = app_url(target)
    return bool(url and credentials.lookup(url)) and accounts.needs_account(target, load_apps_config().get(target.strip()) or {"url": url})


def prepare_account(target: str, desktop: bool, opts: LiteOptions, console: Console) -> None:
    """--account: the app signed in as you, in a separate window on this computer. A web app gets a browser window
    with a profile kept for its site (you sign in there once); a desktop app on Linux runs with your own HOME on
    a private desktop shown as a window; on a Mac it already is your app on this screen."""
    from nightskill import accounts
    from nightskill.config import load_apps_config
    from nightskill.drivers.base import ACCOUNT_ENV

    # The drivers refuse what would act in the account for real (Send, Post, Delete, typing a message...).
    opts.extra_env[ACCOUNT_ENV] = "1"
    if not desktop:
        url = app_url(target)
        if not url:
            raise LiteError(f"{target} has no link to sign in at", "pass the app's link: nightskill learn https://... "
                            "--lite --account")
        profile, _ = account_window(url, console)
        opts.show_browser = True
        opts.extra_env["NIGHTSKILL_BROWSER_PROFILE_DIR"] = str(profile)
        return
    here = host_platform()
    if here == "macos":
        console.print("[green]account[/] on a Mac the run uses the app on this screen: the copy you are signed in "
                      "to.", soft_wrap=True)
        return
    if here != "linux":
        raise LiteError("--account with a desktop app works on Linux and macOS", "learn the app's web version "
                        "instead: nightskill learn https://... --lite --account")
    if problem := accounts.xephyr_problem():
        raise LiteError(f"--account with a desktop app: {problem}", "or learn the app's web version: nightskill learn "
                        "https://... --lite --account")
    spec = load_apps_config().get(target.strip()) or {}
    if accounts.app_running(spec):
        raise LiteError(f"{spec.get('title') or target} is open: a second copy would only hand over to it",
                        "quit it (also from the tray), then run this again")
    console.print(f"[green]account[/] {spec.get('title') or target} runs with your own HOME (signed in as you) on a "
                  "private desktop shown in a separate window. Watch it there; do not type in that window while "
                  "the run works.", soft_wrap=True, highlight=False)


def run_lite(target: str, opts: LiteOptions, console: Console | None = None) -> dict[str, Any]:
    """`nightskill learn TARGET --lite`. Blocks until the run ends (or Ctrl-C), then stops everything it started."""
    console = console or Console()
    from nightskill.config import get_settings

    if opts.data_dir is not None:
        os.environ["NIGHTSKILL_DATA_DIR"] = str(opts.data_dir)
        from nightskill.config import _base_settings

        _base_settings.cache_clear()
    data_dir = Path(get_settings().data_dir).resolve()
    folder = lite_dir(data_dir)
    folder.mkdir(parents=True, exist_ok=True)
    check_ports(opts, console)
    from nightskill.models.router import get_router

    from nightskill.setup_wizard import provider_check

    provider = provider_check()  # the same check `nightskill doctor` shows
    if not provider.ok:
        raise LiteError(f"no model provider is set up: {provider.detail}", provider.fix)
    router = get_router(reload=True)
    for problem in router.local_model_problems():
        console.print(f"[yellow]warning[/] {problem}", soft_wrap=True)
    desktop = check_slot(target, opts)
    if not desktop and not opts.sandbox:  # the sandbox container has its own browser
        ensure_chromium(console)
    if opts.show_browser:
        from nightskill.demo.run import has_screen

        if not has_screen():
            raise LiteError("--show-browser needs a screen and there is none here (no DISPLAY)", "run without it, or under xvfb-run")
    if opts.account and not opts.sandbox:
        prepare_account(target, desktop, opts, console)
    elif not desktop and signs_in_as_you(target):
        from nightskill.drivers.base import ACCOUNT_ENV

        opts.extra_env[ACCOUNT_ENV] = "1"
        console.print("[green]account[/] logs in with the login you saved. The run only opens, reads and searches there: Send, "
                      "Post, Reply and Delete are refused. To learn one of those: nightskill teach", soft_wrap=True, highlight=False)
    ui = find_ui_dist()
    console.print(f"nightskill lite: data in {folder}", soft_wrap=True)
    pg, db_url = start_postgres(folder / "pgdata")
    daemon: subprocess.Popen | None = None
    desk: Any = None
    more: list[tuple[Any, Any, str]] = []
    try:
        apply_env(*lite_env(opts, db_url, data_dir, ui is not None))
        daemon, desk, where = start_slot(opts, folder, desktop, target=target, say=console.print)
        console.print(f"{where}, API on {opts.api_url}"
                      + ("" if ui else " (no control room build found: `npm run build` in frontend/ to get one)"))
        more = more_slots(opts, folder, target, desktops_for(opts, desktop))
        if more:
            slots = [opts.daemon_url, *(url for _, _, url in more)]
            apply_env({"NIGHTSKILL_EXTRA_SLOTS": ",".join(f"lite{n}={url}" for n, url in enumerate(slots, 1)),
                       "NIGHTSKILL_MAX_PARALLEL_AGENTS": str(len(slots))}, {})
            console.print(f"{len(slots)} private desktops: the agents learn different tasks at the same time")
        return asyncio.run(_run(target, opts, console, ui))
    finally:
        for its_daemon, its_desk, _ in more:
            stop_slot(its_daemon, its_desk)
        stop_slot(daemon, desk)
        with contextlib.suppress(Exception):
            pg.cleanup()


# The control room without a run ------------------------------------------------------------------------


async def _keep_up(opts: LiteOptions, console: Console, ui: Path) -> None:
    from nightskill.api.main import app as api
    from nightskill.log import configure_logging

    configure_logging("lite")
    mount_ui(api, ui)
    server = _Server(api, opts.host, opts.api_port)
    try:
        await server.start()
        console.print(f"nightskill is open at [bold cyan]{opts.api_url}/tools[/]. Ctrl-C to quit.", highlight=False)
        if opts.open_browser:
            with contextlib.suppress(Exception):
                import webbrowser

                webbrowser.open(f"{opts.api_url}/tools", new=2)
        while True:
            await asyncio.sleep(3600)
    finally:
        await _stop_tasks()
        await server.stop()


def run_ui(opts: LiteOptions, console: Console | None = None) -> None:
    """`nightskill ui`: the control room on this computer, to run the learned tools and to learn from. Until Ctrl-C."""
    from nightskill.config import get_settings

    console = console or Console()
    ui = find_ui_dist()
    if ui is None:
        raise LiteError("no control room build was found", "install nightskill from PyPI, or run `npm ci && npm run build` in frontend/")
    data_dir = Path(get_settings().data_dir).resolve()
    folder = lite_dir(data_dir)
    folder.mkdir(parents=True, exist_ok=True)
    check_ports(opts, console)
    ensure_chromium(console)
    # A plain `kill`, or the end of the session, stops the database and the browser too, like Ctrl-C.
    signal.signal(signal.SIGTERM, lambda *_: signal.raise_signal(signal.SIGINT))
    pg, db_url = start_postgres(folder / "pgdata")
    daemon: subprocess.Popen | None = None
    try:
        apply_env(*lite_env(opts, db_url, data_dir, True))
        daemon, _, _ = start_slot(opts, folder, False)
        asyncio.run(_keep_up(opts, console, ui))
    except KeyboardInterrupt:
        pass
    finally:
        stop_slot(daemon, None)
        with contextlib.suppress(Exception):
            pg.cleanup()
