"""Slot daemon: owns the real driver next to the app and serves it over HTTP.

Endpoints: /launch, /snapshot, /act, /screenshot, /reset, /health, /check, /page (web apps: page
access, see agents/access.py), and for the
app finder /apps/installed, /apps/search, /apps/install, /apps/probe (Linux only).
The worker reaches it through `RemoteDriver`; generated MCP servers do too.

It runs in two places:
- Linux: inside the desktop container, one process per X display (AT-SPI driver).
- Windows and macOS: on the machine (best a VM or Windows Sandbox) that runs the
  app, started with `nightskill daemon`. It picks the UI Automation or the AX
  driver for the host OS. Set NIGHTSKILL_DAEMON_TOKEN to require a shared token.

Usage: python -m nightskill.sandbox.daemon --slot 1 --port 7001
"""

from __future__ import annotations

import argparse
import asyncio
import hmac
import os
import re
import shlex
import shutil
import socket
import sys
import time
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.responses import Response
from pydantic import BaseModel

from nightskill.drivers.base import Action, ActionResult, Snapshot, UIDriver


class LaunchBody(BaseModel):
    app: dict[str, Any]
    # A web app already open in this slot goes on where it is: a new tab in the same browser, so its cookies and
    # local storage stay (a tool call from a new MCP server process sees what the last one did). False: a clean
    # browser, for a test or an explorer.
    keep: bool = False


class ResetBody(BaseModel):
    hard: bool = False


class SearchBody(BaseModel):
    terms: list[str] = []
    names: list[str] = []


class InstallBody(BaseModel):
    package: str | None = None
    deb_url: str | None = None


class PageOpBody(BaseModel):
    op: str
    args: dict[str, Any] = {}


class TrafficBody(BaseModel):
    on: bool


class FetchBody(BaseModel):
    url: str


class ProbeBody(BaseModel):
    launch: str
    timeout: float = 60


def _screen() -> tuple[int, int]:
    w, h = os.environ.get("SCREEN", "1280x800").split("x")
    return int(w), int(h)


def host_platform() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def display_alive(display: str | None) -> bool:
    """True when the X server of `display` (":2") accepts connections, or when there is no X display to check."""
    if not display or host_platform() != "linux" or not display.startswith(":"):
        return True
    import socket

    path = f"/tmp/.X11-unix/X{display[1:].split('.')[0]}"
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            s.connect(path)
        return True
    except OSError:
        return False


# Words that start a command but are not the program to look for.
_SHELL_WORDS = {"cd", "export", "true", ":", "set", "unset", "source", ".", "echo", "[", "[[", "test", "fi", "done", "}"}
_SHELL_LEADS = {"if", "then", "elif", "else", "while", "until", "do", "!", "{"}  # the command is the next word
_LAUNCHERS = {"exec", "start", "nohup", "env", "setsid", "command"}  # the program is the next word


def missing_programs(launch: str) -> list[str]:
    """Programs named in a launch command that this machine does not have.

    "gsettings set ...; mousepad" -> [] when both exist, "libreoffice --calc" -> ["libreoffice"] when
    LibreOffice is not installed. Used to offer only apps that can really start in this sandbox.
    """
    missing: list[str] = []
    for part in re.split(r"&&|\|\||[;|&]", launch or ""):
        try:
            words = shlex.split(part, posix=host_platform() != "windows")
        except ValueError:
            continue
        while words and (words[0] in _SHELL_LEADS or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[0])):  # FOO=bar cmd
            words.pop(0)
        while words and words[0] in _LAUNCHERS:
            words.pop(0)
            while words and (words[0].startswith(("-", "/")) or words[0] in ('""', "")):  # start "" /b prog
                words.pop(0)
        if not words or words[0] in _SHELL_WORDS:
            continue
        prog = words[0].strip('"')
        if shutil.which(prog) is None and prog not in missing:
            missing.append(prog)
    return missing


def is_web(app: dict[str, Any]) -> bool:
    return app.get("kind") == "web" or app.get("driver") == "browser"


def check_app(app: dict[str, Any], web_only: bool = False) -> dict[str, Any]:
    """Can this daemon start `app`? Web apps run in the bundled browser and always can."""
    if is_web(app):
        return {"available": True, "reason": ""}
    if web_only:
        return {"available": False, "reason": "this slot runs web apps only (a browser slot, e.g. the lite mode)"}
    want, here = app.get("platform") or "linux", host_platform()
    if want != here:
        return {"available": False, "reason": f"a {want} app, this slot runs {here}"}
    missing = missing_programs(app.get("launch", ""))
    if missing:
        return {"available": False, "reason": f"not installed in the sandbox ({', '.join(missing)} not found)"}
    return {"available": True, "reason": ""}


def make_driver(app: dict[str, Any]) -> UIDriver:
    """Browser for web apps, otherwise the accessibility driver of this operating system."""
    if app.get("kind") == "web" or app.get("driver") == "browser":
        from nightskill.drivers.browser import BrowserDriver

        return BrowserDriver(screen=_screen())
    want = app.get("platform") or "linux"
    here = host_platform()
    if want != here:
        raise HTTPException(400, f"app '{app.get('name')}' is a {want} app, this daemon runs on {here}")
    if here == "windows":
        from nightskill.drivers.windows_uia import WindowsUIADriver

        return WindowsUIADriver()
    if here == "macos":
        from nightskill.drivers.mac_ax import MacAXDriver

        return MacAXDriver()
    from nightskill.drivers.atspi import LinuxAtspiDriver

    return LinuxAtspiDriver()


def create_app(slot: int, web_only: bool = False) -> FastAPI:
    """`web_only`: a browser slot (`nightskill daemon --web-only`, the lite mode). It reports the platform
    "web", runs web apps only and needs no desktop: the pool sends it web apps only (pool.slot_serves)."""
    api = FastAPI(title=f"nightskill sandbox slot {slot}")
    state: dict[str, Any] = {"driver": None, "app": None, "started": time.time(), "actions": 0, "used": time.time()}
    api.state.slot_state = state  # serve() reads when it was last used
    lock = asyncio.Lock()
    token = os.environ.get("NIGHTSKILL_DAEMON_TOKEN", "")

    from nightskill.local_only import LocalOnly

    @api.exception_handler(Exception)
    async def report_errors(request: Request, exc: Exception) -> JSONResponse:
        # The worker shows this text in the run: a bare "Internal Server Error" tells nobody anything.
        import traceback

        traceback.print_exception(exc)
        from nightskill.drivers.browser import NO_SCREEN_RX, launch_problem

        if NO_SCREEN_RX.search(str(exc)):  # the reason first, not Playwright's "Target page ... has been closed"
            return JSONResponse({"detail": launch_problem(exc)[:500]}, status_code=500)
        return JSONResponse({"detail": f"{type(exc).__name__}: {exc}"[:500]}, status_code=500)

    @api.middleware("http")
    async def require_token(request: Request, call_next):  # noqa: ANN001, ANN202
        # This API moves the mouse and types on the desktop: off a private network, require a token.
        if token and not hmac.compare_digest(request.headers.get("x-nightskill-token", ""), token):
            return JSONResponse({"detail": "missing or wrong X-Nightskill-Token"}, status_code=401)
        try:
            return await call_next(request)
        finally:
            if request.url.path != "/health":
                state["used"] = time.time()

    api.add_middleware(LocalOnly)  # added last, so it is asked first

    def driver() -> UIDriver:
        if state["driver"] is None:
            raise HTTPException(409, "no app launched in this slot, call /launch first")
        return state["driver"]

    @api.get("/health")
    async def health() -> Any:
        display = os.environ.get("DISPLAY")
        if not web_only and not display_alive(display):
            # A slot without its screen cannot run anything: report it so the pool skips it.
            return JSONResponse({"ok": False, "slot": slot, "detail": f"X display {display} is not running"}, status_code=503)
        if web_only:
            from nightskill.drivers.browser import has_screen, headless_default

            if not headless_default() and not has_screen():
                # Every launch would fail: say so here, where the pool and `nightskill doctor` look.
                return JSONResponse({"ok": False, "slot": slot, "detail": "NIGHTSKILL_BROWSER_HEADLESS=0 asks for a "
                                     "browser window and there is no screen (DISPLAY is not set): unset it or run "
                                     "under xvfb-run"}, status_code=503)
        return {
            "ok": True,
            "slot": slot,
            "platform": "web" if web_only else host_platform(),
            "display": os.environ.get("DISPLAY"),
            # Which computer the app runs on: a tool that saves a file checks the file only when it is this one.
            "host": socket.gethostname(),
            "app": (state["app"] or {}).get("name"),
            # A desktop of its own (--private), and the app whose tools started it: other apps' tools start another.
            "private": os.environ.get("NIGHTSKILL_PRIVATE_DESKTOP") == "1",
            "for": os.environ.get("NIGHTSKILL_DAEMON_APP", ""),
            # Whether the app is still on the screen: you may have closed the browser window.
            "open": state["driver"] is not None and getattr(state["driver"], "is_open", True),
            "note": _why_closed(state),
            "profile": getattr(state["driver"], "profile_dir", "") or "",
            "idle_s": int(time.time() - state["used"]),
            "actions": state["actions"],
            "uptime_s": int(time.time() - state["started"]),
        }

    @api.post("/check")
    async def check(body: LaunchBody) -> dict[str, Any]:
        return check_app(body.app, web_only)

    # App finder (Linux sandbox): what is installed, what apt offers, install on request.
    def linux_only() -> Any:
        if web_only:
            raise HTTPException(501, "the app finder installs desktop apps, this slot runs web apps only")
        if host_platform() != "linux":
            raise HTTPException(501, f"the app finder installs apps in the Linux sandbox only, this slot runs {host_platform()}")
        from nightskill.sandbox import local_apps

        return local_apps

    @api.get("/apps/installed")
    async def apps_installed() -> list[dict[str, Any]]:
        return await asyncio.to_thread(linux_only().installed_apps)

    @api.post("/apps/search")
    async def apps_search(body: SearchBody) -> list[dict[str, Any]]:
        la = linux_only()
        try:
            return await asyncio.to_thread(la.apt_search, body.terms, body.names)
        except la.InstallError as exc:
            raise HTTPException(503, str(exc)) from exc

    @api.post("/apps/install")
    async def apps_install(body: InstallBody) -> dict[str, Any]:
        la = linux_only()
        try:
            if body.deb_url:
                return await asyncio.to_thread(la.deb_install, body.deb_url)
            return await asyncio.to_thread(la.apt_install, body.package or "")
        except la.InstallError as exc:
            raise HTTPException(400, str(exc)) from exc

    @api.post("/apps/probe")
    async def apps_probe(body: ProbeBody) -> dict[str, Any]:
        la = linux_only()
        # The API probes on a slot no agent holds; the lock keeps it from overlapping a /launch here.
        async with lock:
            return await asyncio.to_thread(la.probe, body.launch, body.timeout)

    async def fresh_samples(app: dict[str, Any]) -> None:
        """The files the app opens while it is learned and tested (samples.py), as new: a photo, a text file."""
        try:
            from nightskill import samples

            await asyncio.to_thread(samples.ensure, app.get("name") or "")
        except Exception:  # noqa: BLE001, S110 - an app that opens no file does not need them
            pass

    def with_working_file(app: dict[str, Any]) -> dict[str, Any]:
        """The app with its own example file open, as new, while it is learned and tested (agents/working_file.py)."""
        from nightskill import samples
        from nightskill.drivers.base import own_home

        if app.get("kind") == "web" or not own_home():
            return app
        path = samples.fresh_working(str(app.get("name") or ""), Path.home())
        if not path:
            return app
        from nightskill.agents.survey import with_file  # a computer that only runs tools has no agents installed

        return with_file(app, str(path))

    async def unlock(drv: Any) -> None:
        """An example file with a password asks for it at every start: it is nightskill's own."""
        from nightskill import samples

        if not samples.locked(str((drv.app or {}).get("name") or "")):
            return
        for _ in range(12):  # the window shows its field a moment after it opens, and takes the keyboard later still
            snap = await drv.snapshot()
            fields = [e for e in snap.actionable() if e.role == "password text"]
            if fields:
                await drv.act(Action(kind="type", element_id=fields[0].id, selector=fields[0].selector(), text=samples.PASSWORD, clear=True))
                await drv.act(Action(kind="key", keys="Return"))
                # Open once the field is gone and the screen stays as it is: the field goes first, and the content, the title and
                # the menus come up to some seconds later. A tool that began in between did not find its buttons.
                last, same, locked = None, 0, snap.window_title
                for _ in range(20):
                    await asyncio.sleep(0.4)
                    now = await drv.snapshot()
                    shows = (now.window_title, tuple(now.texts), tuple((e.role, e.name, tuple(e.states)) for e in now.actionable()))
                    if any(e.role == "password text" for e in now.actionable()):
                        same, last = 0, None
                        continue
                    same, last = (same + 1 if shows == last else 0), shows
                    if same >= (2 if now.window_title != locked else 5):  # an app that keeps its title is watched longer
                        return
            await asyncio.sleep(0.3)

    @api.post("/launch")
    async def launch(body: LaunchBody) -> dict[str, Any]:
        async with lock:
            old = state["driver"]
            same_kind = old is not None and state["app"] and state["app"].get("kind") == body.app.get("kind")
            if old is not None and not same_kind:
                await old.close()
                state["driver"] = None
            if web_only and not is_web(body.app):
                raise HTTPException(400, f"app '{body.app.get('name')}' is a desktop app, this slot runs web apps only")
            if state["driver"] is None:
                state["driver"] = make_driver(body.app)
            elif state["app"] and state["app"].get("name") != body.app.get("name"):
                await state["driver"].close()
            held = (state["app"] or {}).get("name") if old is not None and same_kind else None
            # A saved login (storage_state) goes to the driver only, never into what this slot keeps or reports.
            state["app"] = {k: v for k, v in body.app.items() if k not in ("storage_state", "account_profile", "reload")}
            drv = state["driver"]
            if body.app.get("kind") != "web" and body.keep and held == body.app.get("name") \
                    and await _running(drv, body.app):
                # An agent's next session (a new MCP server process) goes on with the app as it is: the image it
                # painted, the document it typed stay open. A test asks for a clean state (keep false).
                drv.app = body.app
                return {"ok": True, "app": body.app.get("name"), "kept": True}
            if body.app.get("kind") != "web":
                await fresh_samples(body.app)
            if body.app.get("kind") == "web":
                if body.keep:
                    await drv.launch(body.app, keep=True)
                else:
                    await drv.launch(body.app)
            else:
                # A previous instance is killed so every launch starts from a clean, known state.
                # One that has ended left its settings behind (OBS keeps the scenes a test made): those go too, when
                # they are this slot's own.
                running = await _running(drv, body.app)
                app = await asyncio.to_thread(with_working_file, body.app)
                drv.app = app
                if running or (body.app.get("reset") and not body.keep and _own_home()):
                    await drv.reset()
                else:
                    await drv.launch(app)
                if app is not body.app:
                    await unlock(drv)
            return {"ok": True, "app": body.app.get("name")}

    @api.post("/close")
    async def close() -> dict[str, Any]:
        """Close the app and stay up: a learning run needs the signed-in window this slot holds."""
        async with lock:
            if state["driver"] is not None:
                await state["driver"].close()
            state["driver"] = state["app"] = None
            return {"ok": True}

    @api.post("/reset")
    async def reset(body: ResetBody) -> dict[str, Any]:
        async with lock:
            if state["app"] and state["app"].get("kind") != "web":
                await fresh_samples(state["app"])
                app = await asyncio.to_thread(with_working_file, state["app"])
                driver().app = app
                await driver().reset(hard=body.hard)
                if app is not state["app"]:
                    await unlock(driver())
                return {"ok": True}
            await driver().reset(hard=body.hard)
            return {"ok": True}

    @api.get("/snapshot")
    async def snapshot() -> Snapshot:
        async with lock:
            return await driver().snapshot()

    @api.post("/act")
    async def act(action: Action) -> ActionResult:
        async with lock:
            state["actions"] += 1
            return await driver().act(action)

    # Page access (web apps): what keeps the app from showing, and the fixes (agents/access.py).
    def browser() -> Any:
        drv = driver()
        if not hasattr(drv, "page_status"):
            raise HTTPException(400, "page access works for web apps only")
        return drv

    @api.get("/page")
    async def page() -> dict[str, Any]:
        async with lock:
            return await browser().page_status()

    @api.get("/page/screenshot")
    async def page_screenshot() -> Response:
        async with lock:
            return Response(content=await browser().page_screenshot(), media_type="image/png")

    @api.post("/page/op")
    async def page_op(body: PageOpBody) -> dict[str, Any]:
        async with lock:
            state["actions"] += 1
            return await browser().page_op(body.op, **body.args)

    # The data requests of a web app's page (generation/direct.py), and one of them read again (runtime read_direct).
    @api.post("/traffic")
    async def record(body: TrafficBody) -> dict[str, Any]:
        async with lock:
            browser().record(body.on)
            return {"ok": True}

    @api.get("/traffic")
    async def traffic() -> dict[str, Any]:
        async with lock:
            return await browser().traffic()

    # The check boxes clicked since it was asked to watch them, as they were before (generation/cleanup.py).
    @api.post("/ticks")
    async def watch_ticks(body: TrafficBody) -> dict[str, Any]:
        async with lock:
            browser().watch_ticks(body.on)
            return {"ok": True}

    @api.get("/ticks")
    async def ticks() -> list[dict[str, Any]]:
        async with lock:
            return browser().ticks()

    @api.post("/fetch")
    async def fetch(body: FetchBody) -> dict[str, Any]:
        async with lock:
            if not body.url.startswith(("https://", "http://")):
                raise HTTPException(400, "only a web address can be read")
            return await browser().fetch(body.url)

    @api.get("/screenshot")
    async def screenshot() -> Response:
        if state["driver"] is None:
            if web_only:  # no desktop to grab, and nothing in the browser yet
                raise HTTPException(409, "no app launched in this slot yet")
            from nightskill.drivers.native import grab_png

            png = await asyncio.to_thread(grab_png)
        else:
            png = await driver().screenshot()
        return Response(content=png, media_type="image/png")

    return api


def _why_closed(state: dict[str, Any]) -> str:
    """What is known about why the app closed by itself: "" while it is open."""
    app = state["app"] or {}
    if state["driver"] is None or getattr(state["driver"], "is_open", True) or is_web(app) or host_platform() != "linux":
        return ""
    from nightskill.java_bridge import crash_note

    return crash_note(app.get("launch") or "")


def _own_home() -> bool:
    """Whether the apps of this slot have a HOME of their own (serve --private), not yours."""
    return os.environ.get("NIGHTSKILL_PRIVATE_DESKTOP") == "1" and "private-desktop" in Path.home().parts


async def _running(drv: UIDriver, app: dict[str, Any]) -> bool:
    import subprocess

    if getattr(drv, "is_open", True) is False:  # it crashed: a process of the same name (a zombie, another
        return False  # desktop's copy) is not this app
    if hasattr(drv, "running"):  # native drivers look for their windows, on their own thread
        try:
            return bool(await drv.running())
        except Exception:  # noqa: BLE001
            return False
    process = app.get("process")
    if not process:
        return False
    return subprocess.run(["pgrep", "-x", process], capture_output=True).returncode == 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--slot", type=int, required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--web-only", action="store_true", help="a browser slot: web apps only, no desktop needed")
    parser.add_argument("--idle", type=float, default=0, help="stop after this many minutes without a call (0: never)")
    args = parser.parse_args()
    serve(args.slot, args.port, args.host, web_only=args.web_only, idle_minutes=args.idle)


def serve(slot: int, port: int, host: str = "127.0.0.1", web_only: bool = False, idle_minutes: float = 0) -> None:
    if not web_only and host_platform() == "linux":
        from nightskill.drivers.system_gi import ensure_pyatspi

        try:  # a conda env or a venv: the accessibility bindings of the system's Python, when its version matches
            ensure_pyatspi()
        except ImportError:
            pass  # web apps still work; a desktop app reports what is missing when it launches
    api = create_app(slot, web_only)
    server = uvicorn.Server(uvicorn.Config(api, host=host, port=port, log_level="warning"))

    async def run() -> None:
        state = api.state.slot_state

        async def stop_when_idle() -> None:
            while not server.should_exit:
                await asyncio.sleep(min(15, idle_minutes * 60 / 4))
                if time.time() - state["used"] > idle_minutes * 60:
                    server.should_exit = True

        watch = asyncio.create_task(stop_when_idle()) if idle_minutes > 0 else None
        try:
            await server.serve()
        finally:
            if watch:
                watch.cancel()
            if web_only and state["driver"] is not None:
                try:  # closed in order, so a signed-in window saves its profile
                    await asyncio.wait_for(state["driver"].close(), 10)
                except Exception:  # noqa: BLE001 - it is gone already (Ctrl-C reaches the browser too)
                    pass

    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
