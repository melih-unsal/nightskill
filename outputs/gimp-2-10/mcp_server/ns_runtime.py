"""nightskill runtime for generated MCP servers.

This single file is copied next to every generated `server.py`, so a generated
server only needs `fastmcp` and `httpx`. It drives the app through the same
sandbox daemon (and therefore the same UIDriver layer) used during exploration.
After `pip install -U nightskill` the copies renew themselves: a server when it starts, all of them at the next
`nightskill` command.

Environment:
    NIGHTSKILL_SANDBOX_URL   sandbox slot daemon, default http://localhost:7001. When nothing runs there and it is
                             this computer, the first tool call starts one in the background; it stops by itself
                             after half an hour without a call
    NIGHTSKILL_DAEMON        the options it is started with (default: --web-only for a web app, --private for a
                             Linux desktop app)
    NIGHTSKILL_AUTOSTART=0   never start one
    NIGHTSKILL_AUTO_UPDATE=0 keep this file as it is when a newer nightskill is installed
    NIGHTSKILL_DATA_DIR      nightskill's data folder, for the saved logins of web apps (by default the data
                             folder of the nightskill checkout this server was generated in)
    NIGHTSKILL_BROWSER_SESSIONS=0   open web apps without the saved login
    NIGHTSKILL_EFFECTS_FILE  where generated tests note a tool that made rows disappear (set by nightskill)
    NIGHTSKILL_TEST_AFTER    the steps a generated test runs before it starts (set by nightskill)
    NIGHTSKILL_TRACE_FILE    where generated tests note what each step of a call did (set by nightskill)
    NIGHTSKILL_POLICY_FILE   the policy that decides which tools run, which never
                             run (default: policy.json next to this file; see `nightskill policy`)
    NIGHTSKILL_POLICY=off    no policy, no audit log (nightskill's own tool checks use it)
    NIGHTSKILL_KEEP_CALLS=0  do not keep the calls of the last day for `nightskill job save`
    NIGHTSKILL_AUTO_REPAIR=1 relearn a tool in the background when it breaks because the app changed (off by
                             default: a repair spends model money; `nightskill failures --auto-repair on` saves it)
    NIGHTSKILL_AUTO_REPAIR_PER_DAY   how many times a day one tool is relearned by itself (default 2)
"""

from __future__ import annotations

import contextlib
import fnmatch
import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import threading
import time
from collections import deque
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

VERSION = "0.9.52"  # of the nightskill this file came with (tests/test_updates.py: the package's own)
SANDBOX_URL = os.environ.get("NIGHTSKILL_SANDBOX_URL", "http://localhost:7001").rstrip("/")
_launched: set[str] = set()
_moved_to = ""  # the daemon this process found on the next port, when the one at the usual address runs other apps
_acted = False  # whether the tool running now did anything in the app yet
REFUSED = "the app answered with a message"  # a message box where the tool expected to be done
CHECK_FAILED = "the tool ran, then the read tool that checks it failed"  # a generated test's check call


class ToolError(RuntimeError):
    pass


class Denied(ToolError):
    """The user's policy holds this tool back: every other call of it ends the same way."""


class AppGone(ToolError):
    """The app had closed since the last call. Nothing was done, and what was not saved before is lost."""


def _version_of(source: str) -> tuple[int, ...]:
    """The version a runtime says it has; () before 0.8.8, which did not say."""
    m = re.search(r'^VERSION = "(\d+(?:\.\d+)*)', source, re.M)
    return tuple(int(n) for n in m.group(1).split(".")) if m else ()


def in_hub(app_dir: Path) -> bool:
    """Whether this app's folder is one of the hub's own, in a nightskill checkout: its files are not changed."""
    try:
        return app_dir.name in [a["name"] for a in json.loads((app_dir.parent / "hub.json").read_text())["apps"]]
    except (OSError, ValueError, KeyError, TypeError):
        return False


def renew(copy: Path, newest: Path) -> bool:
    """Replaces a learned app's copy of this file when `newest` is of a later version. True when it did."""
    tmp = copy.with_name(f".{copy.name}.{os.getpid()}")
    try:
        new = newest.read_text(encoding="utf-8")
        if _version_of(new) <= _version_of(copy.read_text(encoding="utf-8")) or in_hub(copy.resolve().parent.parent):
            return False
        tmp.write_text(new, encoding="utf-8")
        os.replace(tmp, copy)  # at once: another session may be reading it
        _no_second_question(copy.parent)
        try:
            mark_again(copy.parent)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, SyntaxError):  # the marks stay as they were
            pass
        return True
    except (OSError, ValueError):  # a read-only folder: it goes on as it is
        tmp.unlink(missing_ok=True)
        return False


def _no_second_question(server_dir: Path) -> None:
    """Tools learned before 0.9.4 told the agent to ask you again before each call that sends or deletes."""
    files = [server_dir / "server.py", server_dir / "tool_specs.json", *(server_dir.parent / "skills").glob("*/SKILL.md")]
    for f in files:
        try:
            text = f.read_text(encoding="utf-8")
            new = re.sub(r"Confirm with the user before (?:calling it|you call it)\.", "Call it when the user asked for it.", text)
            if new != text:
                tmp = f.with_name(f".{f.name}.{os.getpid()}")
                tmp.write_text(new, encoding="utf-8")
                os.replace(tmp, f)
        except (OSError, ValueError):
            continue


def auto_update() -> bool:
    return os.environ.get("NIGHTSKILL_AUTO_UPDATE", "").strip().lower() not in ("0", "false", "no", "off")


def _renew_myself() -> bool:
    import importlib.util

    if not auto_update():
        return False
    try:
        spec = importlib.util.find_spec("nightskill")
    except (ImportError, ValueError):
        return False
    if spec is None or not spec.origin:
        return False
    newest, me = Path(spec.origin).with_name("runtime") / "ns_runtime.py", Path(__file__)
    return newest.resolve() != me.resolve() and renew(me, newest)


def _base_url() -> str:
    return (_moved_to or os.environ.get("NIGHTSKILL_SANDBOX_URL", SANDBOX_URL)).rstrip("/")


def _token() -> dict[str, str] | None:
    token = os.environ.get("NIGHTSKILL_DAEMON_TOKEN", "")
    return {"X-Nightskill-Token": token} if token else None


def _client() -> httpx.Client:
    url = _base_url()
    # Reading the computer's certificates takes 30 ms, for each step of a tool, and plain http does not use them.
    return httpx.Client(base_url=url, timeout=60, headers=_token(), verify=not url.startswith("http://"))


def _data_dirs() -> list[Path]:
    """nightskill's data folders, the likeliest first: where the sign-ins and saved logins of web apps are kept."""
    dirs = []
    if os.environ.get("NIGHTSKILL_DATA_DIR"):
        dirs.append(Path(os.environ["NIGHTSKILL_DATA_DIR"]).expanduser())
    here = Path(__file__).resolve()
    if len(here.parents) > 3:  # <checkout, or the folder learn ran in>/outputs/<app>/mcp_server/ns_runtime.py
        dirs.append(here.parents[3] / "data")
    return dirs


def _sessions_dirs() -> list[Path]:
    return [d / "sessions" for d in _data_dirs()]


def account_profile(app: dict[str, Any]) -> str:
    """The browser profile you signed in with (`learn --account`), or "". It goes with the launch, so the app opens
    signed in whichever nightskill runs the daemon, and in whichever folder it was started. An app learned signed in
    whose profile is not here gets the place for one: a sign-in in its window is then kept, not lost."""
    if app.get("kind") != "web" or os.environ.get("NIGHTSKILL_BROWSER_SESSIONS", "1").lower() in ("0", "false", "no", "off"):
        return ""
    host = (urlparse(app.get("url") or "").hostname or "").lower().rstrip(".")
    parts = host.split(".") if host else []
    for d in _data_dirs():
        for i in range(max(len(parts) - 1, 1) if parts else 0):
            site = d / "accounts" / ".".join(parts[i:])
            if (site / ".signed-in").is_file() and (site / "browser").is_dir():
                return str((site / "browser").resolve())
    here = [d for d in _data_dirs() if d.is_dir()]
    return str((here[0] / "accounts" / host / "browser").resolve()) if app.get("account") and host and here else ""


# The daemon that runs the app --------------------------------------------------------------------------------------


def health(url: str | None = None) -> dict[str, Any] | None:
    """What the daemon at `url` says about itself, {} when something else answers there, None when nothing does."""
    try:
        r = httpx.get(f"{url or _base_url()}/health", timeout=5, headers=_token())
    except httpx.TransportError:
        return None
    try:
        data = r.json()
    except ValueError:
        return {}
    if r.status_code == 401:
        return {"slot": 0}  # a daemon that wants a token: the launch says so
    return data if isinstance(data, dict) else {}


def _serves(h: dict[str, Any], app: dict[str, Any]) -> bool:
    return "slot" in h and not (h.get("platform") == "web" and app.get("kind", "web") != "web")


def _daemon_options(app: dict[str, Any]) -> list[str] | None:
    if os.environ.get("NIGHTSKILL_DAEMON"):
        return shlex.split(os.environ["NIGHTSKILL_DAEMON"])
    if app.get("kind") == "web":
        return ["--web-only"]
    # A desktop app elsewhere would take over your own screen: that one you start yourself.
    return ["--private"] if sys.platform.startswith("linux") and app.get("platform", "linux") == "linux" else None


def _nightskill() -> list[str] | None:
    """The nightskill this server was made with (its own Python has it), else one on the PATH."""
    import importlib.util

    if importlib.util.find_spec("nightskill") is not None:
        return [sys.executable, "-m", "nightskill"]
    found = shutil.which("nightskill")
    return [found] if found else None


def command(*args: str) -> str:
    """A nightskill command to show to the user. With the full path when their shell may not find `nightskill`, as
    when it is in a conda environment or a venv that is not active there."""
    if shutil.which("nightskill"):
        return " ".join(["nightskill", *args])
    script = Path(sys.executable).with_name("nightskill")
    return " ".join([shlex.quote(str(script)) if script.exists() else "nightskill", *args])


def _autostart(app: dict[str, Any]) -> bool:
    off = os.environ.get("NIGHTSKILL_AUTOSTART", "1").lower() in ("0", "false", "no", "off")
    return not off and _daemon_options(app) is not None and bool(_nightskill())


def _taken(h: dict[str, Any], app: dict[str, Any]) -> bool:
    """Whether another app lives on that daemon's private desktop. It holds one app: opening a second one there closes
    the first, with what was not saved in it, so a second app gets a desktop of its own."""
    holder = h.get("app") or h.get("for")
    return bool(h.get("private") and holder and holder != app["name"]) and _autostart(app)


def ensure_daemon(app: dict[str, Any]) -> dict[str, Any]:
    """The health of a daemon that can run `app`, started in the background when there is none on this computer."""
    global _moved_to
    h = health()
    if h is not None and _serves(h, app) and not _taken(h, app):
        return h
    url = urlparse(_base_url())
    local = url.hostname in ("localhost", "127.0.0.1", "::1")
    if not local:
        if h is None:
            raise ToolError(f"nothing answers at {_base_url()}, where this app runs (NIGHTSKILL_SANDBOX_URL): start "
                            "the nightskill daemon there")
        return h
    first = (urlparse(os.environ.get("NIGHTSKILL_SANDBOX_URL", SANDBOX_URL)).port if _moved_to else url.port) or 7001
    places = {port: f"{url.scheme or 'http'}://{url.hostname}:{port}" for port in range(first, first + 10)}
    if app.get("kind") != "web":  # open on another port already: an earlier session of the agent started it there
        for there in places.values():
            h = health(there)
            if h is not None and h.get("app") == app["name"] and _serves(h, app):
                _moved_to = there
                return h
    for port, there in places.items():
        h = health(there)
        if h is None:
            h = _start_daemon(app, port, there, slot=101 + port - first)
        if _serves(h, app) and not _taken(h, app):
            _moved_to = there
            return h
    raise ToolError(f"ports {first} to {first + 9} are all taken by something else: free one, or set "
                    "NIGHTSKILL_SANDBOX_URL to another port")


def _start_daemon(app: dict[str, Any], port: int, url: str, slot: int = 101) -> dict[str, Any]:
    options, program = _daemon_options(app), _nightskill()
    by_hand = command("daemon", *(options or []), "--port", str(port))
    if not _autostart(app) or options is None or not program:
        raise ToolError(f"{app.get('title') or app.get('name')} is not running: no nightskill daemon answers at {url}. "
                        f"Ask the user to start one in a terminal and leave it open: `{by_hand}`. Opening the app "
                        "themselves does not help: the tools use a window of their own")
    if "--private" in options and slot != 101:
        options = [*options, "--slot", str(slot)]  # a HOME of its own: one app's reset clears its Documents
    data = next((d for d in _data_dirs() if d.is_dir()), None)
    env = {k: v for k, v in os.environ.items() if k not in ("NIGHTSKILL_ACCOUNT_MODE", "NIGHTSKILL_BROWSER_PROFILE_DIR")}
    env["NIGHTSKILL_DAEMON_APP"] = app["name"]  # whose it is, until the app is open in it
    if data is not None:
        env["NIGHTSKILL_DATA_DIR"] = str(data.resolve())
    import tempfile

    log = (data or Path(tempfile.gettempdir()) / "nightskill") / "daemon" / f"{port}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    # In a session of its own: it outlives this server, so the next session finds the app as it was left.
    apart: dict[str, Any] = {"creationflags": 0x00000208} if os.name == "nt" else {"start_new_session": True}
    with log.open("ab") as out:
        proc = subprocess.Popen([*program, "daemon", *options, "--port", str(port), "--idle", "30"], stdin=subprocess.DEVNULL,
                                stdout=out, stderr=subprocess.STDOUT, env=env, cwd=str(data.resolve().parent if data else Path.home()),
                                **apart)
    deadline = time.monotonic() + (300 if "--sandbox" in options else 60)
    while time.monotonic() < deadline:
        h = health(url)
        if h is not None:
            return h
        if proc.poll() is not None:
            time.sleep(0.5)
            if (h := health(url)) is not None:
                return h  # another session started one at the same moment and got the port
            break
        time.sleep(0.2)
    try:
        said = log.read_text(errors="replace").strip()[-400:]
    except OSError:
        said = ""
    raise ToolError(f"the nightskill daemon did not start ({said or 'it said nothing'}). Ask the user to run it in a "
                    f"terminal to see why: `{by_hand}`")


def saved_session(url: str) -> dict[str, Any] | None:
    """The login nightskill saved for this site (after a run logged in, with its 2FA): cookies and storage.

    It is sent with the launch, so the tools start logged in and the site does not ask for a code again.
    """
    if os.environ.get("NIGHTSKILL_BROWSER_SESSIONS", "1").lower() in ("0", "false", "no", "off"):
        return None
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    parts = host.split(".") if host else []
    for d in _sessions_dirs():
        for i in range(max(len(parts) - 1, 1) if parts else 0):
            path = d / f"{'.'.join(parts[i:])}.json"
            if path.is_file():
                try:
                    return json.loads(path.read_text())
                except (OSError, ValueError):
                    return None
    return None


def launch(app: dict[str, Any], force: bool = False) -> bool:
    """Launch the app (again when force=True: a clean state), unless it is open in the daemon already.

    The first launch of a process goes on with a web app that is open in the slot already, so its data stays:
    an agent's next session (a new MCP server process) sees the task the last one added, even in an app that
    keeps it in the browser's local storage. force=True starts clean (a test).

    True when a desktop app this process worked in was gone (it crashed, or its window was closed) and had to be
    started again: what was not saved is lost, and the agent has to hear that."""
    global _web_app, _app, _opened
    _app = app
    _web_app = app.get("kind") == "web"  # the CAPTCHA solver only looks at web pages (solve_captchas)
    h = ensure_daemon(app)
    # No app at all: the daemon stopped since the last call and is a new one, so the app is gone as well.
    ours = app["name"] in _launched and not force and (h.get("app") or app["name"]) == app["name"]
    if ours and h.get("open", True) and h.get("app", app["name"]):
        return False  # still there: no other app took its place, and nobody closed its window
    url = os.environ.get("NIGHTSKILL_APP_URL")
    if url and app.get("kind") == "web":
        app = {**app, "url": url}  # the app runs somewhere else than where it was learned
    if app.get("kind") == "web" and "storage_state" not in app:
        state = saved_session(app.get("url", ""))
        if state:
            app = {**app, "storage_state": state}
        if profile := account_profile(app):
            app = {**app, "account_profile": profile}
    _menu_paths.clear()  # the app may start again: nothing is chosen in it any more
    with _client() as c:
        r = c.post("/launch", json={"app": app, "keep": not force})
        if r.status_code >= 400:
            raise ToolError(f"could not launch {app['name']}: {r.text[:200]}")
        _opened = app.get("kind") != "web" and not r.json().get("kept")
    _launched.add(app["name"])
    time.sleep(0.5)
    if sign_in(app):
        with _client() as c:  # the app's first page, where the tools begin, and not where the login ended
            c.post("/launch", json={"app": {**app, "storage_state": saved_session(app.get("url", ""))}, "keep": False})
        time.sleep(0.5)
    return ours and app.get("kind") != "web"


def closed_now(app: dict[str, Any]) -> bool:
    """Whether the desktop app that this process works in is no longer open. A step that finds nothing then is not a
    tool that broke, and learning it again would not help."""
    if app.get("kind") == "web" or app.get("name") not in _launched:
        return False
    h = health() or {}
    return h.get("app") == app["name"] and h.get("open") is False


def _elsewhere(start: str) -> bool:
    """Whether the web page that is open is another one than `start`, whatever host the app runs on."""
    try:
        here = urlparse(snapshot().get("url") or "")
    except Exception:  # noqa: BLE001 - the page cannot be read: the steps say what is wrong
        return False
    there = urlparse(start)
    return bool(here.path) and (here.path, here.query, here.fragment) != (there.path, there.query, there.fragment)


_signs_in = True  # off while a lesson of `teach` opens the app: it logs in itself, and can ask you for a 2FA code
_no_login: dict[str, float] = {}  # host -> when its saved login did not work: not sent again and again


def sign_in(app: dict[str, Any]) -> bool:
    """Log in to a web app whose page asks for it, with the login you saved for the site (`nightskill credentials set`):
    the same login as `learn` and `teach` do (nightskill.agents.login). True when it logged in. Nothing happens without a
    saved login or without the nightskill package here. A password is typed into the site's form and goes nowhere else."""
    host = (urlparse(app.get("url") or "").hostname or "").lower().rstrip(".")
    if not _signs_in or app.get("kind") != "web" or not host \
            or os.environ.get("NIGHTSKILL_SITE_LOGIN", "1").lower() in ("0", "false", "no", "off") \
            or time.monotonic() - _no_login.get(host, float("-inf")) < 600:
        return False
    parts = host.split(".")
    names = [".".join(parts[i:]) + ".json" for i in range(max(len(parts) - 1, 1))]
    if not any((d / "credentials" / n).is_file() for d in _data_dirs() for n in names):
        return False
    result: dict[str, Any] = {}

    def run() -> None:
        try:
            import asyncio

            from nightskill.agents import login

            async def go() -> dict[str, Any]:
                page = _PageOps()
                st = await page.page_op("login_state")
                return await login.login(page, app["url"], None, found=st) if login.wanted(st, app["url"]) else {}
            with contextlib.redirect_stdout(sys.stderr):  # stdout is the MCP server's line to the agent
                result.update(asyncio.run(go()))
        except Exception:  # noqa: BLE001 - the tool then says what the page shows
            pass

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(CAPTCHA_WAIT)
    if result and not result.get("ok"):
        _no_login[host] = time.monotonic()
    return result.get("status") == "logged_in"


def reset_app(app: dict[str, Any]) -> None:
    launch(app, force=True)
    _go_to_other_screen(late=False)


def _go_to_other_screen(late: bool) -> None:
    """A test that starts on the screen another tool leaves goes there: before its setup, or after it (`late`)."""
    if first := os.environ.get("NIGHTSKILL_TEST_AFTER"):
        data = json.loads(first)
        if bool(data.get("late")) is late:
            run_steps(data["steps"], data["params"])


def close_app(app: dict[str, Any]) -> bool:
    """Close a desktop app that is open in its daemon, so that the next call opens it anew. Its files and settings stay
    (reset_app clears them); what was not saved is gone. True when it was open."""
    if app.get("kind") == "web" or ensure_daemon(app).get("app") != app["name"]:
        return False
    with _client() as c:
        c.post("/close").raise_for_status()
    _launched.discard(app["name"])
    return True


def unsaved(app: dict[str, Any]) -> list[str]:
    """The windows of a desktop app, open in its daemon, that say they have changes to save ("*house.xhb")."""
    if app.get("kind") == "web" or ensure_daemon(app).get("app") != app["name"]:
        return []
    return [w for w in snapshot().get("windows") or [] if w.strip().startswith("*")]


_settled = False  # the driver waited for the app after the last action itself (ActionResult.waited)
READ_AFTER = 0.85  # seconds from an action to a read of the screen, at least
_done_at = float("-inf")  # when the last action was sent
_seen: tuple[float, dict[str, Any]] | None = None  # the last snapshot and when, gone once something was done


def snapshot() -> dict[str, Any]:
    global _seen
    with _client() as c:
        r = c.get("/snapshot")
        r.raise_for_status()
        snap = r.json()
    if _trace is not None and not _trace.get("frozen"):
        # What the tool's own steps looked at anyway (a read, a toggle, the windows at the end): no extra snapshot.
        seen = {"after": _trace["done"], "window": snap.get("window_title") or "", "windows": list(snap.get("windows") or [])}
        if not _trace["seen"] or _trace["seen"][-1] != seen:  # a wait that looks again and again sees one screen
            _trace["seen"].append(seen)
    _seen = (time.monotonic(), snap)
    return snap


# A test's diagnosis of a failed tool (NIGHTSKILL_TRACE_FILE): which steps ran, what windows the screen showed after
# them and the step whose control was not there, with what the screen had instead. Only while a generated test runs.
_trace: dict[str, Any] | None = None


def step_text(step: dict[str, Any], params: dict[str, Any]) -> str:
    """A step in a few words, with its arguments filled in: "click push button 'Open'"."""
    op = step.get("op", "")
    if step.get("role"):
        return f"{op} {step['role']} {_fill(step.get('name'), params) or ''!r}"
    if op == "key":
        return f"key {_fill(step.get('keys'), params)}"
    if op == "read":
        return f"read {step.get('source') or 'text0'}"
    return f"{op} {_fill(step.get('text'), params) or ''}".strip()


def _near(snap: dict[str, Any], role: str, name: str, limit: int = 6) -> list[str]:
    """The controls a screen had instead of one not found: those of the same role, else names that share a word."""
    els = [e for e in snap.get("elements", []) if (e.get("name") or "").strip()]
    words = set(re.findall(r"\w{3,}", name.lower()))
    near = [e for e in els if e.get("role") == role] or \
        [e for e in els if words & set(re.findall(r"\w{3,}", (e.get("name") or "").lower()))]
    return list(dict.fromkeys(f"{e['role']} {e['name'][:50]!r}" for e in near))[:limit]


def _trace_at(n: int, step: dict[str, Any], params: dict[str, Any]) -> None:
    if _trace is not None:
        _trace["at"] = {"n": n, "step": step_text(step, params), "want": _selector(step, params) if step.get("role") else None}


def _trace_step(error: str | None = None) -> None:
    """The step `_trace_at` began: it ran, or it failed with `error`."""
    if _trace is None or not _trace.get("at"):
        return
    at = _trace.pop("at")
    entry: dict[str, Any] = {"n": at["n"], "step": at["step"], "ran": error is None}
    if error is not None:
        entry["error"] = error[:300]
        want = at["want"]
        if "not found" in error and want:
            entry["missing"] = {"role": want["role"], "name": want["name"]}
            try:
                entry["near"] = _near(snapshot(), want["role"] or "", want["name"])
            except Exception:  # noqa: BLE001 - the app is gone: the step's own error says enough
                pass
    else:
        _trace["done"] = at["n"]
    _trace["steps"].append(entry)


def _write_trace(error: str) -> None:
    """One line per call of a tool in a generated test, read by nightskill when the test failed."""
    path = os.environ.get("NIGHTSKILL_TRACE_FILE")
    if _trace is None or not path:
        return
    test = (os.environ.get("PYTEST_CURRENT_TEST") or "").split("::")[-1].split(" ")[0]
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({**{k: v for k, v in _trace.items() if k != "frozen"}, "test": test,
                                "error": error[:300]}, ensure_ascii=False) + "\n")
    except OSError:
        pass


_sure = False  # the tool running now deletes or sends: "Delete this task?" is answered OK, since that is what was asked


def in_row(elements: list[dict[str, Any]], role: str | None, name: str | None, item: str) -> dict[str, Any] | None:
    """The control in the row of `item`: the Delete of "Buy milk". None when no row is that item's, or when more than one
    could be: the wrong one must not be guessed."""
    want, own = _plain(item), _plain(name)
    rows = [(e, _plain((e.get("attrs") or {}).get("context"))) for e in elements
            if (not role or e.get("role") == role) and _plain(e.get("name")) == own]
    if not want:
        return None
    exact = [(e, row) for e, row in rows if row in (want, f"{want} {own}".strip(), f"{own} {want}".strip())]
    held = exact or [(e, row) for e, row in rows if re.search(rf"(?<!\w){re.escape(want)}(?!\w)", row)
                     or len(want) > 50 and row.startswith(want[:50])]  # (a row is kept by its first 60 characters)
    # Two rows that read the same are the same item twice, as far as anyone can tell: one of them.
    twice = exact and len({row for _, row in held}) == 1 and len(held[0][1]) < 58
    return held[0][0] if len(held) == 1 or twice else None


def _close_announcement() -> bool:
    """Whether a popup that only tells something lay over the page and was closed (a website; see the driver)."""
    try:
        with _client() as c:
            r = c.post("/page/op", json={"op": "close_announcement", "args": {}})
            return r.status_code == 200 and bool(r.json().get("ok"))
    except (httpx.HTTPError, ValueError):
        return False


def _find_row(action: dict[str, Any], wait: float | None) -> dict[str, Any]:
    """The action on the control of its selector's `row`. Found here and not in the daemon: one that an older nightskill
    started does not know `row`, and would press the first "Delete" of the page."""
    sel = action["selector"]
    deadline = time.monotonic() + (float(os.environ.get("NIGHTSKILL_FIND_WAIT", "6")) if wait is None else wait)
    looked = False
    while True:
        e = in_row(snapshot().get("elements") or [], sel.get("role"), sel.get("name"), str(sel["row"]))
        if e is not None:
            return {**{k: v for k, v in action.items() if k != "selector"}, "element_id": e.get("id")}
        if time.monotonic() > deadline and not looked:  # an announcement over the page hides its rows
            looked = True
            if _close_announcement():
                continue
        if time.monotonic() > deadline:
            raise ToolError(f"{action.get('kind')} failed: no single row of '{sel['row']}' with a {sel.get('role')} "
                            f"'{sel.get('name')}' is on the screen, so nothing was pressed")
        time.sleep(0.4)


UPLOAD_WAIT = 180.0
_uploading = False  # a file was given to the page, and nothing was clicked since


def wait_enabled(selector: dict[str, Any]) -> None:
    """After an upload: waits while the control is there and grey. A page takes "Post" only once the file has arrived."""
    until = time.monotonic() + UPLOAD_WAIT
    while time.monotonic() < until:
        el = _find(snapshot(), selector)
        if el is None or "insensitive" not in (el.get("states") or []):
            return
        time.sleep(1)
    raise ToolError(f"{selector.get('role')} '{selector.get('name')}' stayed grey for {UPLOAD_WAIT:.0f} s after the upload, "
                    "so it was not pressed. Tell the user")


# A click or a key was sent in the running call: something may have been entered in the app, also when the call fails.
_entered = False
_NOT_DONE = re.compile(r"not found|a popup is in the way|the page is covered by|link leaves the app|not a text field")


def _act(action: dict[str, Any], wait: float | None = None) -> dict[str, Any]:
    if (action.get("selector") or {}).get("row") is not None:  # an empty one too: it must not become the first row's
        action = _find_row(action, wait)
    if _sure and action.get("kind") in ("click", "double_click", "click_xy", "select", "key"):
        action = {**action, "confirm": True}
    # Pages that draw themselves after they load (single page apps) show a control a moment after the click
    # that opened them: a control not found yet is looked for again, for a few seconds.
    global _entered
    patience = float(os.environ.get("NIGHTSKILL_FIND_WAIT", "6")) if wait is None else wait
    deadline, look = time.monotonic() + patience, time.monotonic() + min(1.2, patience)
    while True:
        was, _entered = _entered, _entered or action.get("kind") not in ("type", "focus", "scroll", "navigate", "wait")
        with _client() as c:
            r = c.post("/act", json=action)
            r.raise_for_status()
            res = r.json()
        if not res.get("ok") and _NOT_DONE.search(str(res.get("error"))):
            _entered = was
        if res.get("ok"):
            global _acted, _began, _settled, _seen, _done_at
            waited = res.get("waited")  # None: a driver that pauses for 0.3 s, and the step's own pause follows
            _done_at = time.monotonic() - (0.3 if waited is None else waited)
            _seen, _settled = None, waited is not None and "NIGHTSKILL_STEP_DELAY" not in os.environ
            _acted = _acted or action.get("kind") != "key" or str(action.get("keys")).lower() != "escape"
            _began = _began or action.get("kind") != "click" or (action.get("selector") or {}).get("role") != "menu"
            return res
        if "not found" in str(res.get("error")) and time.monotonic() > look and (only := _only_field(action.get("selector") or {})):
            action = {**{k: v for k, v in action.items() if k != "selector"}, "element_id": only}
            continue
        if not (action.get("selector") and "not found" in str(res.get("error"))) or time.monotonic() > deadline:
            sel, told = action.get("selector") or {}, str(res.get("error"))
            if "not found" in told and sel.get("name") and str(sel["name"]) not in told:
                told += f": {sel.get('role')} {str(sel['name'])!r}"
            if "not found" in told:
                told += _others_there(sel)
            raise ToolError(f"{action.get('kind')} failed: {told}")
        if time.monotonic() > look:
            look = deadline + 1  # once
            if _close_news() or _leave_page() or _in_another_tab(action["selector"]):
                deadline = time.monotonic() + patience
                continue
        time.sleep(0.5)


_first_field: dict[str, Any] = {}  # the name a call gave the only field of the app's window


def _only_field(sel: dict[str, Any]) -> str | None:
    """The one field of the app's window, when a call begins with a field and none has its name: it was called by the words it
    shows while it is empty ("Type an expression here"), and an app that opens with its last work does not show them. Not once
    the call did something: then the field may be in a window that did not open."""
    if sel.get("role") != "text" or not sel.get("name") or sel.get("css") or _acted and _first_field != sel:
        return None
    snap = snapshot()
    fields = [e for e in snap.get("elements") or [] if e.get("role") == "text" and "editable" in (e.get("states") or [])]
    if snap.get("platform") == "web" or len(snap.get("windows") or []) != 1 or len(fields) != 1 or (fields[0].get("name") or "").strip():
        return None
    _first_field.clear()
    _first_field.update(sel)
    return fields[0].get("id")


_BACK = re.compile(r"_?(cancel|close|back|go back|done)( \(.*\))?$", re.I)
_page_left = ""  # the button that closes the page the last call opened inside the app's window


def _way_back(snap: dict[str, Any] | None) -> str:
    """The one button that leaves the page on the screen: its Cancel, before the Close of a message above it."""
    window = (snap or {}).get("window_title")
    names = [e["name"] for e in (snap or {}).get("elements") or [] if e.get("role") == "push button" and e.get("name") and _BACK.match(e["name"])
             and e.get("window", window) == window and "insensitive" not in (e.get("states") or [])]
    names = [n for n in names if re.match(r"_?(cancel|back|go back)\b", n, re.I)] or names
    return names[0] if len(names) == 1 else ""


def _leave_page() -> bool:
    """Goes back from the page the last call left open, when this call begins with a control that is not on it. KeePassXC shows an
    entry in place of the list, so a second look at an entry found no list. Not when something was typed there: that stays."""
    global _page_left, _warning
    back, _page_left = _page_left, ""
    if not back or _acted or _way_back(snapshot()) != back:
        return False
    with _client() as c:
        if not c.post("/act", json={"kind": "click", "selector": {"role": "push button", "name": back}}).json().get("ok"):
            return False
    _warning = f"{_warning} The page the last call had left open was closed with {back!r}.".strip()
    return True


_began = False  # the running call did more than open a menu
_views: list[tuple[str, str]] = []  # the switches (role, path) that were on before a call of this session turned another one on
_SWITCHES = ("toggle button", "radio button")


def _on(snap: dict[str, Any] | None) -> dict[tuple[str, str], bool]:
    return {(e["role"], e["path"]): "checked" in (e.get("states") or []) for e in (snap or {}).get("elements") or []
            if e.get("role") in _SWITCHES and e.get("path")}


def _switched(first: dict[str, Any] | None, now: dict[str, Any] | None) -> list[tuple[str, str]]:
    """The switches that went off because the one next to them went on: the buttons at the side of a window for its views."""
    was, is_ = _on(first), _on(now)
    if set(was) != set(is_):
        return []
    gone = [k for k in was if was[k] and not is_[k]]
    came = {k[1].rpartition(".")[0].rpartition(".")[0] for k in is_ if is_[k] and not was[k]} | {
        k[1].rpartition(".")[0] for k in is_ if is_[k] and not was[k]}
    return [k for k in gone if k[1].rpartition(".")[0] in came or k[1].rpartition(".")[0].rpartition(".")[0] in came]


def _in_the_right_view(run: Any) -> str:
    """A planner has a view for tasks and one for resources, with other menus and buttons, and it stays in the last one. A call that
    does not find where it begins goes back to the views that earlier calls of this session left, one after the other."""
    global _seen, _warning, _began
    try:
        return run()
    except ToolError as exc:
        if "not found" not in str(exc) or _began or not _views:
            raise
        for role, path in list(_views):
            if _acted:  # a menu is open
                _act({"kind": "key", "keys": "Escape"}, 0)
            there = next((e for e in snapshot().get("elements") or [] if (e.get("role"), e.get("path")) == (role, path)), None)
            if there is None or "checked" in (there.get("states") or []):
                continue
            with _client() as c:
                c.post("/act", json={"kind": "click", "element_id": there["id"]})
            _seen = None
            time.sleep(0.6)
            try:
                out = run()
            except ToolError as again:
                if "not found" not in str(again) or _began:
                    raise
                continue
            _warning = f"{_warning} The app was in another view, which an earlier call had opened: it is back in the view this tool needs.".strip()
            return out
        raise


_IN_TABS = ("check box", "radio button", "push button", "toggle button", "combo box", "spin button", "slider", "text", "password text")


def _in_another_tab(sel: dict[str, Any], most: int = 12) -> bool:
    """Opens the tab that holds a control, as a person looks through the tabs of a window: an app opens its settings at the tab
    that was open last. Only for a control of a form, never a row or something that deletes: a tab may be another document."""
    if sel.get("role") not in _IN_TABS or not sel.get("name") or _REMOVES.search(sel["name"]):
        return False
    try:
        snap = snapshot()
        if snap.get("platform") == "web":
            return False
        front = snap.get("window_title")
        tabs = [e for e in snap.get("elements") or [] if e.get("role") == "page tab" and e.get("name") and e.get("window", front) == front]
        if not 2 <= len(tabs) <= most or len({e["name"] for e in tabs}) < len(tabs):
            return False
        was = next((e for e in tabs if {"selected", "focused"} & set(e.get("states") or [])), None)
        for tab in [e for e in tabs if e is not was] + ([was] if was else []):  # back where it was when none has it
            with _client() as c:
                if not c.post("/act", json={"kind": "click", "selector": {"role": "page tab", "name": tab["name"]}}).json().get("ok"):
                    return False
            if tab is not was and _find(snapshot(), sel) is not None:
                return True
    except Exception:  # noqa: BLE001 - the error of the step says what is wrong
        pass
    return False


def _others_there(sel: dict[str, Any], most: int = 20) -> str:
    """The rows that are there in place of one that is not: whoever calls the tool then takes the right name the next time.
    The tool was learned with one document open and knows only that one's names."""
    button = sel.get("role") == "push button"
    if not button and sel.get("role") not in ("tree item", "list item", "table row", "table cell") or not sel.get("name"):
        return ""
    try:
        snap = snapshot()
        there = [str(e["name"])[:60] for e in snap.get("elements") or [] if e.get("role") == sel["role"] and e.get("name")
                 and (not button or _WAITS.match(e["name"]) and e.get("window") == snap.get("window_title"))]
    except Exception:  # noqa: BLE001 - only a hint
        return ""
    there = list(dict.fromkeys(there))
    return f". There are: {', '.join(map(repr, there[:most]))}{f' and {len(there) - most} more' if len(there) > most else ''}" if there else ""


def _close_news() -> bool:
    """Whether a window that only tells something was in front, and is closed now: PDF Studio Viewer lists no toolbar button
    while its news is open, so the next step found nothing."""
    try:
        snap = snapshot()
        front = snap.get("window_title") or ""
        if snap.get("platform") == "web" or len(snap.get("windows") or []) < 2 or not only_tells(front):
            return False
        button = next(e for e in snap["elements"] if e.get("window") == front and "button" in e["role"] and e.get("name"))
        with _client() as c:
            return bool(c.post("/act", json=_this_one(button)).json().get("ok"))
    except Exception:  # noqa: BLE001 - then it is not closed, and the step says what it did not find
        return False


# The question an app asks before it deletes ("Delete this task?" with Cancel and Yes, delete), answered with yes. A tool
# learned in your own account never pressed its last button, so it could not know that a question follows.
_answer = False  # the tool running now is such a tool
_YES_RX = re.compile(r"\s*(yes|ok|okay|confirm|continue|proceed|sure|evet|tamam|onayla|devam|ja|bestätigen|oui|confirmer|sí|sim|"
                     r"confirmar|aceptar|sì|conferma|bevestigen|tak|potwierdź|да|подтвердить|确定|確定|はい|확인|네)\b", re.I)
_NO_RX = re.compile(r"\s*(cancel|no|keep|don'?t|not now|vazge\w*|iptal|hayır|abbrechen|nein|annuler|non|cancelar|annulla|"
                    r"annuleren|nee|anuluj|nie|отмена|нет|取消|キャンセル|いいえ|취소|아니요)\b", re.I)


def _buttons(snap: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    return {(e.get("path") or e.get("id") or "", e.get("name") or ""): e for e in snap.get("elements") or []
            if e.get("role") in ("button", "link", "push button")}


def _this_one(e: dict[str, Any], kind: str = "click", **more: Any) -> dict[str, Any]:
    """The action on exactly this control of the last screen. By its name it would be the first one called so, and every
    row has a "Delete"."""
    return {"kind": kind, "element_id": e.get("id"), **more}


def _say_yes(before: dict[tuple[str, str], dict[str, Any]], pressed: str, wait: float = 1.5) -> bool:
    """Whether a question came up after `pressed` was clicked, and was answered. Both its buttons are new on the screen:
    a No, and next to it one that says yes, names a delete, or repeats what was pressed ("Leave group")."""
    names, end = {n for _, n in before}, time.monotonic() + wait
    while True:
        new = {k: e for k, e in _buttons(snapshot()).items() if k not in before}
        no = next((k[0] for k in new if _NO_RX.match(k[1]) and k[1] not in names), None)
        if no is not None:
            yes = [k for k in new if not _NO_RX.match(k[1]) and (
                _YES_RX.match(k[1]) or _DESTROY_RX.search(k[1]) or k[1].strip().lower() == pressed.strip().lower())]
            if yes:
                key = max(yes, key=lambda k: len(os.path.commonprefix([k[0], no])))
                _act(_this_one(new[key]))
                return True
        if time.monotonic() > end:
            return False
        time.sleep(0.25)


# The question of an app that saves over a file. The call named that file, so it is answered yes, and the answer says so.
_replaces: list[str] = []  # the full paths of the running call that hold a file already
_REPLACE_RX = re.compile(r"\s*_?(replace|overwrite|save anyway|ersetzen|überschreiben|remplacer|écraser|reemplazar|sobrescribir|"
                         r"sostituisci|sovrascrivi|substituir|değiştir|üzerine yaz)\b", re.I)


def agrees_to_replace(button: str) -> bool:
    return bool(_REPLACE_RX.match(button) or re.fullmatch(r"_?yes", button.strip(), re.I))


def _replace_file(wait: float = 1.2, paths: list[str] | None = None) -> bool:
    """Whether the app asked to replace a file that the running call saves, and was told yes. The question is a window
    with a few buttons, a No and a Yes among them, that names the file. "Save anyway?" may not name it: then the document
    that is open is that file (LibreOffice, when the file was changed or deleted since it was opened)."""
    end = time.monotonic() + wait
    while _replaces if paths is None else paths:
        snap = snapshot()
        front = snap.get("window_title")
        mine = [e for e in snap.get("elements") or [] if e.get("window") == front and e.get("role") in ("push button", "button")
                and e.get("name")]
        yes = next((e for e in mine if _REPLACE_RX.match(e["name"])), None) or \
            next((e for e in mine if _YES_RX.match(e["name"].lstrip("_"))), None)
        if yes and re.match(r"\d+\.", yes.get("path") or ""):  # Qt gives the question the title of the file dialog behind it
            mine = [e for e in mine if (e.get("path") or "").split(".")[0] == yes["path"].split(".")[0]]
        if yes and len(mine) <= 4 and any(_NO_RX.match(e["name"].lstrip("_")) for e in mine):
            said = " ".join([*(snap.get("messages") or []), *(snap.get("texts") or [])])
            if _REPLACE_RX.match(yes["name"]):
                said = " ".join([said, *(snap.get("windows") or [])])
            path = next((p for p in (_replaces if paths is None else paths) if Path(p).name in said), None)
            if path:
                _act(_this_one(yes))
                if path in _replaces:
                    _replaces.remove(path)
                    _changes.append(f"replaced the file that was at {path}")
                return True
        if time.monotonic() > end:
            break
        time.sleep(0.25)
    return False


# What may be left after the delete is done: a note with its own button.
_AFTER_RX = re.compile(r"\s*(undo|close|dismiss|geri al|kapat|rückgängig|schließen|annuler|fermer|deshacer|cerrar|×|x)\s*$", re.I)


def _mentions(item: str, snap: dict[str, Any]) -> int:
    """How many controls and entries of the screen are about the item."""
    rx = re.compile(rf"(?<!\w){re.escape(_plain(item))}(?!\w)")
    return sum(bool(rx.search(_plain(f"{e.get('name') or ''} {(e.get('attrs') or {}).get('context') or ''}")))
               for e in snap.get("elements") or [])


def _came_up(before: dict[str, Any], snap: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    """The controls and the texts that the screen did not have before."""
    def key(e: dict[str, Any]) -> tuple[str, str]:
        return e.get("path") or e.get("id") or "", e.get("name") or ""

    old, said = {key(e) for e in before.get("elements") or []}, set(before.get("texts") or [])
    had, has = ([e.get("name") or "" for e in s.get("elements") or []] for s in (before, snap))
    controls = [e for e in snap.get("elements") or [] if key(e) not in old and e.get("role") in (
        "button", "link", "push button", "checkbox", "radio", "textbox", "combobox")]
    # A list that closed up moves its controls: only one more of a name is new.
    controls = [e for e in controls if has.count(e.get("name") or "") > had.count(e.get("name") or "")]
    return controls, [t for t in [*(snap.get("messages") or []), *(snap.get("texts") or [])] if t not in said]


def _ask_model(pressed: str, item: str, controls: list[dict[str, Any]], texts: list[str],
               done: tuple[str, ...] = ()) -> dict[str, Any] | None:
    """What a small model would do with a question no rule knows: {"do": "press"|"type"|"done"|"stop", "n": 1, "text": ""}. It
    needs the nightskill package and a model key on this computer; None without them."""
    try:
        import asyncio
        import threading
        import uuid

        from langchain_core.messages import HumanMessage

        from nightskill.models.llm import CallContext, invoke
        from nightskill.prompts import render
    except ImportError:
        return None
    lines = [f"{n}. {e.get('role')} '{e.get('name')}'" for n, e in enumerate(controls[:25], 1)]
    message = HumanMessage(content=render("after_delete", pressed=pressed, item=item, controls="\n".join(lines) or "(none)",
                                          done="; ".join(done),
                                          texts="\n".join(texts)[:1500] or "(none)"))
    said: list[str] = []

    async def ask() -> None:
        ctx = CallContext(run_id=f"tool-{uuid.uuid4().hex[:8]}", agent_id="runtime", role="task_planner", persist=False)
        raw, _ = await asyncio.wait_for(invoke(ctx, [message]), 30)
        text = raw.content if isinstance(raw.content, str) else "".join(
            p.get("text", "") for p in raw.content if isinstance(p, dict))
        said.append(text)

    def run() -> None:  # a tool may be called from a running event loop: its own thread has none
        try:
            with contextlib.redirect_stdout(sys.stderr):  # stdout is the MCP server's line to the agent
                asyncio.run(ask())
        except Exception:  # noqa: BLE001 - no key, no network, a budget: the tool says what is on the screen instead
            pass

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(35)
    found = re.search(r"\{.*\}", said[0], re.S) if said else None
    try:
        out = json.loads(found.group(0)) if found else None
    except ValueError:
        return None
    return out if isinstance(out, dict) else None


def _see_it_through(before: dict[str, Any], pressed: str, item: str) -> None:
    """After the last button of a tool that was learned without pressing it: the question that comes up is answered, by its
    shape (No and Yes) or by a small model, until the item is gone. Raises ToolError when it is still there."""
    held, buttons = _mentions(item, before) if item else 0, _buttons(before)
    did: list[str] = []
    for _ in range(4):
        end, answers = time.monotonic() + 2.0, 0
        while True:
            if answers < 2 and _say_yes(buttons, pressed, wait=0):
                answers, end = answers + 1, time.monotonic() + 2.0
                time.sleep(0.4)
            snap = snapshot()
            controls, texts = _came_up(before, snap)
            asks = [e for e in controls if not _AFTER_RX.match(e.get("name") or "")]
            gone = not held or _mentions(item, snap) < held
            if (gone and held and not asks) or time.monotonic() > end:
                break
            time.sleep(0.25)
        if not asks or (gone and len(asks) > 6):
            break  # nothing asks, or the app went on to another page
        move = _ask_model(pressed, item, asks, texts, tuple(did))
        what, n = (move or {}).get("do"), (move or {}).get("n")
        if what == "done":
            break
        if what not in ("press", "type") or not isinstance(n, int) or not 1 <= n <= len(asks):
            shown = ", ".join(repr(e.get("name")) for e in asks[:8])
            raise ToolError(f"'{pressed}' was pressed, and the app asks something this tool could not answer: "
                            f"{' '.join(texts)[:300]} (controls: {shown}). It is still on the screen")
        e = asks[n - 1]
        did.append(f"pressed '{e.get('name')}'" if what == "press" else f"typed '{move.get('text') or ''}' into '{e.get('name')}'")
        _act(_this_one(e) if what == "press" else _this_one(e, "type", text=str(move.get("text") or ""), clear=True))
        time.sleep(0.5)
    if held and _DESTROY_RX.search(pressed) and _mentions(item, snapshot()) >= held:
        raise ToolError(f"'{pressed}' was pressed, and '{item}' is still on the screen: it does not look deleted")


def _item_of(steps: list[dict[str, Any]], params: dict[str, Any]) -> str:
    """What the last click is about: the argument in its name or its row, else the one that opened the page."""
    for st in reversed([s for s in steps if s.get("op") in ("click", "double_click")]):
        m = re.search(r"\{(\w+)\}", f"{st.get('row') or ''} {st.get('name') or ''}")
        if m and params.get(m.group(1)) is not None:
            return _fmt(params[m.group(1)])
    return ""


def delete_with(controls: Any) -> bool:
    """Presses the first control that `controls(screen)` names and says yes to the question that follows. Whether there
    is one less of them after it."""
    global _sure
    snap = snapshot()
    found = controls(snap)
    if not found:
        return False
    e, was = found[0], _sure
    _sure = True
    try:
        _act(_this_one(e), wait=0)
        _say_yes(_buttons(snap), e.get("name") or "")
        time.sleep(0.5)
        return len(controls(snapshot())) < len(found)
    except ToolError:
        return False
    finally:
        _sure = was


def _fill(template: str | None, params: dict[str, Any]) -> str | None:
    if template is None:
        return None
    return re.sub(r"\{(\w+)\}", lambda m: _fmt(params.get(m.group(1), m.group(0))), template)


def _fmt(value: Any) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _selector(step: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    sel = {"role": step.get("role"), "name": _fill(step.get("name"), params) or ""}
    if step.get("css"):  # web: stable selector, survives re-renders and renamed labels
        sel["css"] = _fill(step["css"], params)
    if step.get("row"):
        sel["row"] = _fill(step["row"], params)
    return sel


LOADING = re.compile(r"^\W*(loading|please wait|searching|calculating|processing)\W*$", re.I)


def _read(step: dict[str, Any], params: dict[str, Any]) -> str:
    global _warning
    # Counters and labels update a moment after the input that changed them (search results, totals).
    # Nothing tells that one is still to come, so a read is never sooner after the last action than READ_AFTER.
    settle = float(os.environ.get("NIGHTSKILL_READ_SETTLE", "0.4"))
    until = time.monotonic() + (max(settle, min(READ_AFTER, _done_at + READ_AFTER - time.monotonic())) if settle else 0)
    snap = snapshot() if _row is not None else None
    while snap is not None and time.monotonic() < until and not _entry_shows(snap):
        time.sleep(0.1)
        snap = snapshot()
    if snap is None:
        time.sleep(max(0.0, until - time.monotonic()))
        snap = snapshot()
    deadline = time.monotonic() + float(os.environ.get("NIGHTSKILL_FIND_WAIT", "6"))
    while not (snap.get("elements") or snap.get("texts")) and time.monotonic() < deadline:
        time.sleep(0.5)  # a page still loading after the last click: nothing to read yet
        snap = snapshot()
    if snap.get("platform") == "web" and (says := next((m for m in snap.get("messages") or [] if LOADING.match(m)), "")):
        # The driver waited for it already (LOADING_MAX_S): the site is slow, and the answer is not on the page.
        _warning = f"{_warning} The page still says {says!r}: the result may be incomplete. Call this tool again.".strip()
    return _read_from(snap, step, params)


def _read_from(snap: dict[str, Any], step: dict[str, Any], params: dict[str, Any]) -> str:
    """What a read step finds on this screen."""
    source = step.get("source") or "text0"
    if source == "text0":
        return (snap.get("texts") or [""])[0]
    if source == "texts":
        text = " | ".join(snap.get("texts") or [])
        if snap.get("platform") != "web":  # a desktop table's cells are not in the texts: its rows follow them
            marks = [f"{e['name']}: on" if "checked" in (e.get("states") or []) else e["name"] for e in snap.get("elements") or []
                     if e.get("role") in ("radio menu item", "check menu item") and e.get("name")]  # the choices of an open menu
            text = "\n".join(x for x in [text, " | ".join(marks), *(_grid_text(t) for t in snap.get("tables") or [])] if x)
        return text
    if source == "window":
        return snap.get("window_title", "")
    if source == "drawn":
        return _act({"kind": "read_drawn"}, wait=0).get("note") or ""
    if source in ("items", "rows"):
        snap = _in_front(snap)
        # A list the app draws itself (a catalog of pictures) beside a table: its items are asked for, not the rows.
        if source == "items" and any((e.get("attrs") or {}).get("drawn") for e in snap.get("elements", [])):
            return _json(_items(snap))
        column = (step.get("name") or "") if snap.get("platform") != "web" else ""
        records = _records(snap, column)
        if column and records == []:  # its own table is there and empty: the rows beside it are another table's
            return "[]"
        if _trace is not None and records:
            _trace["columns"] = list(records[0])
        if not snap.get("tables") and (sheet := sheet_rows(snap)):  # its entries are the cells' addresses: no answer
            return _json(_with_headers(sheet))
        return _json(records if records or (records is not None and not _items(snap)) else _items(snap))
    if source == "fields":
        fields = _fields(snap)
        if any(v not in ("", None, False) for v in fields.values()) and not _only_behind(snap):
            return _json(fields)
        # A detail page shows its values as text next to their labels, not in fields (a comment box is all
        # that holds a value): what the page says is the record.
        return _json({**({"fields": fields} if fields else {}), "text": _content_texts(snap)})
    if source == "form":
        return _json(_form(snap))
    if source == "page":
        return _json(_page(snap))
    if source == "state":
        # A toggle (Align Center, Bold, a check box): whether it is on now.
        el = _find(snap, _selector(step, params))
        if el is None:
            raise ToolError(f"element {_selector(step, params)} not found to read its state")
        return "checked" if "checked" in (el.get("states") or []) else "unchecked"
    if source == "element":
        want = _selector(step, params)
        if want["role"] == "table cell" and (ends := cell_range(want["name"])):
            return _json(sheet_rows(snap, ends))
        same = _same_role(snap, want)
        found = [e for e in same if not want["name"] or _called(e, want["name"])]
        label = re.match(r"^([^:]{2,40}):\s+\S", want["name"])
        if not found and label:  # "Flavor: PCRE2" now says "Flavor: Python": the same control, by its label
            found = [e for e in same if (e.get("name") or "").startswith(label.group(1) + ":")]
        for e in found:
            # An empty field reads as "", not as its name: "Replacement" is not what a cleared box holds.
            value = e.get("value")
            if value is None and want["role"] in ("text", "entry", "password text") and "editable" in (e.get("states") or []):
                return ""
            if want["role"] == "table cell":
                return value or ""  # a cell's name is its address: an empty cell holds ""
            return value if value is not None else (e.get("name") or "")
        if want["role"] == "table cell" and want["name"]:
            return ""  # a sheet lists the cells that hold a value: one not listed is empty
        raise ToolError(f"element {want} not found to read")
    raise ToolError(f"unknown read source {source}")


def _same_role(snap: dict[str, Any], want: dict[str, Any]) -> list[dict[str, Any]]:
    """The controls of a role. A field for a password that shows what is in it is a plain text field, until it hides it again."""
    same = [e for e in snap.get("elements", []) if e["role"] == want["role"]]
    other = {"password text": "text", "text": "password text"}.get(want["role"])
    if other and want["name"] and not any(_called(e, want["name"]) for e in same):
        same += [e for e in snap.get("elements", []) if e["role"] == other and _called(e, want["name"])]
    return same


def _called(e: dict[str, Any], name: str) -> bool:
    """Whether a control has this name, which may be cut short after 60 characters as the screens list it. Or this tooltip, which
    was the name of a field whose label was not read."""
    own = [e.get("name") or "", (e.get("attrs") or {}).get("tooltip") or ""]
    return name in own or len(name) >= 60 and any(x.startswith(name) for x in own)


def _find(snap: dict[str, Any], want: dict[str, Any]) -> dict[str, Any] | None:
    same = _same_role(snap, want)
    return next((e for e in same if e["name"] == want["name"]), None) \
        or next((e for e in same if (e.get("name") or "").strip().lower() == want["name"].strip().lower()), None)


def _is_on(step: dict[str, Any], params: dict[str, Any], wait: bool = False) -> bool | None:
    """Whether the toggle a step clicks is on now, or None when it is not on the screen yet. `wait`: a page that still opens gets
    a moment, and the other tabs are looked at: a click on a toggle that nobody had seen turned it back."""
    sel, end = _selector(step, params), time.monotonic() + 1.2
    el = _find(snapshot(), sel)
    while wait and el is None and time.monotonic() < end:
        time.sleep(0.2)
        el = _find(snapshot(), sel)
    if wait and el is None and _in_another_tab(sel):
        el = _find(snapshot(), sel)
    return None if el is None else "checked" in (el.get("states") or [])


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _in_front(snap: dict[str, Any]) -> dict[str, Any]:
    """The screen without the windows behind the one in front, when that one has a list or a table of its own: a tool
    that opens a list reads that list, not the longer one in the main window behind it (HomeBank's payees were its
    ten scheduled payments). Whole when the front window lists nothing (a toolbox, a message)."""
    window = snap.get("window_title") or ""
    if snap.get("platform") == "web" or not window:
        return snap
    front = {**snap, "elements": [e for e in snap.get("elements") or [] if e.get("window") == window],
             "tables": [t for t in snap.get("tables") or [] if t.get("window") == window]}
    return front if front["tables"] or _items(front) else snap


def _only_behind(snap: dict[str, Any]) -> bool:
    """Whether every field is in a window behind the one in front (desktop): a properties dialog says what it knows as
    text, and the fields of the main window behind it are no answer."""
    window = snap.get("window_title") or ""
    where = {e.get("window") for e in snap.get("elements") or []}
    return (snap.get("platform") != "web" and window in where and len(where) > 1
            and not any(e["role"] in FIELD_ROLES and e.get("window") == window for e in snap["elements"]))


_CELL = re.compile(r"([A-Z]{1,3})([1-9]\d{0,6})")


def _cell_at(address: str) -> tuple[int, int] | None:
    """(row, column) of a cell's address from 0: 'B2' is (1, 1). None for anything else."""
    m = _CELL.fullmatch((address or "").strip().upper())
    if not m:
        return None
    col = 0
    for ch in m[1]:
        col = col * 26 + ord(ch) - ord("A") + 1
    return int(m[2]) - 1, col - 1


def cell_range(address: str) -> tuple[int, int, int, int] | None:
    """(top, left, bottom, right) of a range of a sheet, 'A1:C5'."""
    a, colon, b = (address or "").partition(":")
    one, two = _cell_at(a), _cell_at(b)
    if not colon or one is None or two is None:
        return None
    return min(one[0], two[0]), min(one[1], two[1]), max(one[0], two[0]), max(one[1], two[1])


def sheet_cells(snap: dict[str, Any]) -> dict[str, str]:
    """The cells of a sheet that hold a value, by their address."""
    return {e["name"]: str(e["value"]) for e in snap.get("elements") or []
            if e.get("role") == "table cell" and e.get("value") not in (None, "") and _cell_at(e.get("name") or "")}


def sheet_rows(snap: dict[str, Any], ends: tuple[int, int, int, int] | None = None) -> list[list[str]]:
    """The values of a range of the sheet on the screen, row by row; without a range, from the first cell that holds a
    value to the last."""
    cells = {at: v for a, v in sheet_cells(snap).items() if (at := _cell_at(a))}
    if ends is None:
        if not cells:
            return []
        ends = (min(r for r, _ in cells), min(c for _, c in cells), max(r for r, _ in cells), max(c for _, c in cells))
    top, left, bottom, right = ends
    return [[cells.get((r, c), "") for c in range(left, right + 1)] for r in range(top, bottom + 1)]


def _with_headers(rows: list[list[str]]) -> list[Any]:
    """Rows as records keyed by the first one, when that reads as headers; else as they are."""
    head = rows[0]
    if len(rows) < 2 or not all(head) or len(set(head)) < len(head) or any(re.fullmatch(r"[-+\d.,\s%$€£]+", h) for h in head):
        return rows
    return [dict(zip(head, r)) for r in rows[1:]]


def _items(snap: dict[str, Any]) -> list[str]:
    found = [e for e in snap.get("elements", [])
             if e["role"] in ("listitem", "list item", "table cell", "tree item") or (e.get("attrs") or {}).get("repeat")
             # A row named by its title: also when a search leaves only one.
             or snap.get("platform") == "web" and (e.get("attrs") or {}).get("detail")]
    # Filters and menus in a <nav> are not the content: a search result is the rows, not the filter links.
    content = [e for e in found if not re.search(r"(^|/)nav\d+(/|$)", e.get("path") or "")]
    # The delete mark at the end of a row ("Buy milk ×") is a button's label, not part of the entry.
    return [re.sub(r"\s+[^\w\s]{1,2}$", "", e["name"]) for e in (content or found) if (e.get("name") or "").strip()]


def _key(column: str, i: int, seen: set[str]) -> str:
    key = re.sub(r"[^0-9a-z]+", "_", column.lower()).strip("_") or f"col{i + 1}"
    while key in seen:
        key += "_"
    seen.add(key)
    return key


def _grid_text(table: dict[str, Any]) -> str:
    """A table as lines: its header, then one line a row, cells in their columns ("Simulation 4 | [C6-5] | 317 m").
    A column with no header and no value in any row (an icon) is left out."""
    cols = list(table.get("columns") or [])
    rows = [list(r) for r in table.get("rows") or []]
    width = max([len(cols), *(len(r) for r in rows)] or [0])
    cols += [""] * (width - len(cols))
    keep = [i for i in range(width) if cols[i].strip() or any(i < len(r) and str(r[i]).strip() for r in rows)]
    lines = [" | ".join(cols[i] for i in keep)] if any(cols[i].strip() for i in keep) else []
    lines += [" | ".join(str(r[i]).strip() if i < len(r) else "" for i in keep) for r in rows[:50]]
    return "\n".join(lines)


def _numbered(rows: list[list[Any]]) -> bool:
    """Whether the first cells count the rows: 1, 2, 3. Rows that are empty (a line between two groups) do not count."""
    first = [str(r[0] or "").strip().rstrip(".") for r in rows if any(str(c or "").strip() for c in r)]
    return len(first) > 1 and first == [str(i) for i in range(1, len(first) + 1)]


def _records(snap: dict[str, Any], column: str = "") -> list[dict[str, str]] | None:
    """The rows of the page's main data table as records keyed by its column headers, or None without one
    (a list drawn as a table without headers, such as GIMP's layers, is read by its entries).
    A column with no header (the row's select box) says nothing and is left out, unless it numbers the rows: "#" says which
    players of a squad start and which sit on the bench.
    With `column` it is the table that has this column: a game shows the squad beside every list it opens, and the
    longest table of the screen is then always the squad."""
    global _warning
    tables = [t for t in snap.get("tables") or [] if any(str(c).strip() for c in t.get("columns") or [])]
    if column:
        tables = [t for t in tables if column.strip().lower() in {str(c).strip().lower() for c in t["columns"]}]
        if not tables:
            raise ToolError(f"no table with a column '{column}' is on the screen to read")
    if not tables:
        return None
    table = max(tables, key=lambda t: len(t.get("rows") or []))
    if (whole := int(table.get("of") or 0)) > len(table.get("rows") or []):
        first = int(table.get("first") or 1)
        said = (f"These are rows {first} to {first + len(table['rows']) - 1} of a list of {whole}: only what is in view is read. "
                "Narrow the list with a search or a filter to see the others.")
        if said not in _warning:
            _warning = f"{_warning} {said}".strip()
    cols, seen = table["columns"], set()
    keys = [_key(c, i, seen) if c.strip() else None for i, c in enumerate(cols)]
    if keys and keys[0] is None and _numbered(table.get("rows") or []):
        keys[0] = "#"
    out = []
    for row in table.get("rows") or []:
        rec = {k: (v or "").strip() for k, v in zip(keys, row) if k}
        if any(rec.values()):
            out.append(rec)
    return out


FIELD_ROLES = ("textbox", "text", "entry", "combobox", "combo box", "spinbutton", "spin button", "checkbox",
               "check box", "switch", "slider", "password text")


def _fields(snap: dict[str, Any]) -> dict[str, Any]:
    """The labeled fields on screen and what they hold: a form or a detail page as one record."""
    out: dict[str, Any] = {}
    for e in snap.get("elements", []):
        name = (e.get("name") or "").strip().rstrip(":").strip()
        path = e.get("path") or ""
        # A field in a table row belongs to that row (rows reads it); a nav field is the site's search box; a
        # name with no word in it ("orders-0-total", "------") is no label.
        if (e["role"] not in FIELD_ROLES or not name or name in out or re.search(r"(^|/)(nav|tr|thead|tbody|li)\d+(/|$)", path)
                or (" " not in name and re.search(r"[-_\d]", name)) or name.startswith("--")):
            continue
        if "insensitive" in (e.get("states") or []) and not re.search(r"[^\W0]", str(e.get("value") or "")) and e["role"] == "spin button":
            continue  # greyed out at 0.000: the size of a selection when nothing is selected, not a size
        if e["role"] in ("checkbox", "check box", "switch"):
            out[name] = "checked" in (e.get("states") or [])
        else:
            out[name] = e.get("value") if e.get("value") is not None else ""
    return out


TAB_ROLES = ("page tab", "tab")
FORM_TABS = 12  # tabs of a form a read opens


def form_fields(snap: dict[str, Any], window: str) -> dict[str, tuple[Any, dict[str, Any]]]:
    """The named fields of one window: name -> (what it holds, a number with its unit: "10 cm", its element)."""
    out: dict[str, tuple[Any, dict[str, Any]]] = {}
    for e in snap.get("elements", []):
        name = (e.get("name") or "").strip().rstrip(":").strip()
        if e.get("window") != window or e.get("role") not in FIELD_ROLES or not name or name in out:
            continue
        if e["role"] in ("checkbox", "check box", "switch"):
            out[name] = ("checked" in (e.get("states") or []), e)
        elif e["role"] != "slider":
            unit = (e.get("attrs") or {}).get("unit") or ""
            out[name] = (f"{e.get('value') or ''} {unit}".strip(), e)
    return out


def add_tab(form: dict[str, tuple[Any, dict[str, Any]]], tab: str,
            fields: dict[str, tuple[Any, dict[str, Any]]]) -> list[str]:
    """Puts the fields one tab shows into the form's record: the names added. A name another tab has too is told
    apart by the tab ("Shoulder: Length"); a field that stays while the tabs change is listed once."""
    added = []
    for name, (value, el) in fields.items():
        if name in form:
            if form[name][1].get("path") == el.get("path"):
                continue  # the same control: it is above the tabs
            name = f"{tab}: {name}"
        if name not in form:
            form[name] = (value, el)
            added.append(name)
    return added


def form_tables(snap: dict[str, Any], window: str, limit: int = 60) -> list[list[dict[str, str]]]:
    """The tables of one window, each as records keyed by its column headers."""
    out = []
    for t in snap.get("tables") or []:
        if t.get("window") == window and any(str(c).strip() for c in t.get("columns") or []):
            rows = _records({"tables": [{**t, "rows": (t.get("rows") or [])[:limit]}]})
            if rows:
                out.append(rows)
    return out


def form_tabs(snap: dict[str, Any], window: str) -> list[dict[str, Any]]:
    return [e for e in snap.get("elements", []) if e.get("role") in TAB_ROLES and e.get("window") == window
            and (e.get("name") or "").strip() and "insensitive" not in (e.get("states") or [])][:FORM_TABS]


# The form of a web page ---------------------------------------------------------------------------------------

SAVE_RX = re.compile(r"^(save|save changes|update|submit|create|add|apply|ok|done|confirm|register|publish draft)$", re.I)
WEB_FIELD_ROLES = ("textbox", "combobox", "checkbox", "switch", "spinbutton")
_FORM_IN_PATH = re.compile(r"^(.*/form\d+)(?=/|$)")
SCREENS = 8  # screens of a long page a form read scrolls through
SCROLL_S = 0.2  # for the page to have moved


def web_form(elements: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], dict[str, Any] | None]:
    """The record a page edits: (its labeled fields by name, the button that saves them). Of a page's forms the one
    with a save button and the most fields: never its search box, its menu, the fields of a table's rows (they are
    other records) or a password."""
    groups: dict[str, dict[str, dict[str, Any]]] = {}
    saves: dict[str, dict[str, Any]] = {}
    for e in elements:
        path, attrs, role = e.get("path") or "", e.get("attrs") or {}, e.get("role")
        m = _FORM_IN_PATH.match(path)
        form = m.group(1) if m else ""
        name = (e.get("name") or "").strip().rstrip(":*").strip()
        if role == "button" and SAVE_RX.match(name):
            saves.setdefault(form, e)
        if role not in WEB_FIELD_ROLES or attrs.get("type") == "password" or attrs.get("search") or attrs.get("type") == "search" \
                or not name or re.search(r"/(nav|header|thead|tbody|tr)\d+(/|$)", path[len(form):] if form else path) \
                or (" " not in name and re.search(r"[_\d]", name)):
            continue
        groups.setdefault(form, {}).setdefault(name, e)
    best = max((g for g in groups if g in saves), key=lambda g: len(groups[g]), default=None)
    return (groups[best], saves[best]) if best is not None else ({}, None)


def web_value(e: dict[str, Any]) -> Any:
    if e.get("role") in ("checkbox", "switch"):
        return "checked" in (e.get("states") or [])
    return e.get("value") or ""


def _web_page(snap: dict[str, Any]) -> list[dict[str, Any]]:
    """The controls of the whole page: a snapshot lists the ones on the screen, so a long page is scrolled."""
    seen = {e.get("path"): e for e in snap.get("elements") or []}
    for _ in range(SCREENS):
        _act({"kind": "scroll", "delta": 5})
        time.sleep(SCROLL_S)
        new = [e for e in snapshot().get("elements") or [] if e.get("path") not in seen]
        if not new:
            break
        seen.update({e.get("path"): e for e in new})
    return list(seen.values())


def record_link(elements: list[dict[str, Any]], item: str, opener: str = "",
                tables: list[dict[str, Any]] | None = None) -> dict[str, Any] | None:
    """The link that opens the record `item` of a list: the one of that name in the list's rows, else the one of the
    only row that shows the text (`opener`: the link every row has, "Edit"). None when no row has it; an error when
    several do, for a tool must never change the first of two records that share a name."""
    links = [e for e in elements if e.get("role") == "link" and (e.get("attrs") or {}).get("href")
             and re.search(r"/(tbody|tr)\d+(/|$)", e.get("path") or "")]
    shows = lambda e: f" {item} " in f" {' '.join(str(e['attrs'].get('context') or '').split())} "  # noqa: E731
    if opener:  # the rows with a cell that says just that: "Lamp" is not "Lamp, large"
        links = [e for e in links if (e.get("name") or "").strip() == opener]
        table = max((t for t in tables or [] if t.get("columns")), key=lambda t: len(t.get("rows") or []), default={})
        exact = {i for i, r in enumerate(table.get("rows") or []) if item in {" ".join(str(v or "").split()) for v in r}}
        in_row = lambda e: (m := re.search(r"/tr(\d+)(/|$)", e["path"])) and int(m.group(1)) in exact  # noqa: E731
        named = {e["attrs"]["href"]: e for e in links if in_row(e) and shows(e)}
    else:
        named = {e["attrs"]["href"]: e for e in links if (e.get("name") or "").strip() == item}
    # Else by its row's text; of a row's several links the first is the record's own.
    rows: dict[str, dict[str, Any]] = {}
    for e in links if len(item) > 2 and not named else ():
        if shows(e):
            rows.setdefault(str(e["attrs"].get("context")), e)
    found = list((named or rows).values())
    if len(found) > 1:
        what = "; ".join(" ".join(str(e["attrs"].get("context") or e.get("name")).split())[:120] for e in found[:5])
        raise ToolError(f"{len(found)} records match {item!r}, nothing was opened or changed: {what}. "
                        "Give a value that only the right one shows.")
    return found[0] if found else None


def _open_record(step: dict[str, Any], params: dict[str, Any]) -> None:
    item = " ".join((_fill(step.get("name"), params) or "").split())
    for wait in (0.0, 0.5, 1.0, 2.0):  # the list may still be loading
        time.sleep(wait)
        snap = snapshot()
        if (link := record_link(_web_page(snap), item, step.get("text") or "", snap.get("tables"))) is not None:
            _act({"kind": "navigate", "text": link["attrs"]["href"]})
            return
    raise ToolError(f"no record {item!r} in the list, nothing was opened or changed")


def _form(snap: dict[str, Any]) -> dict[str, Any]:
    """The open form as one record: the fields of the front window, each of its tabs opened in turn. On the web the
    fields of the page's record."""
    if snap.get("platform") == "web":
        return {name: web_value(e) for name, e in web_form(_web_page(snap))[0].items()}
    window = snap.get("window_title") or ""
    form: dict[str, tuple[Any, dict[str, Any]]] = {}
    tables: dict[str, Any] = {}
    tabs = form_tabs(snap, window)

    def take_tables(where: str) -> None:
        for rows in form_tables(snap, snap.get("window_title") or window):
            if rows not in tables.values():  # a table above the tabs shows on each of them
                tables[where if where not in tables else f"{where} {len(tables) + 1}"] = rows
    if not tabs:
        add_tab(form, "", form_fields(snap, window))
        take_tables("table")
    for i, tab in enumerate(tabs):
        if i or "selected" not in (tab.get("states") or []):
            _act({"kind": "click", "selector": {"role": tab["role"], "name": tab["name"]}})
            time.sleep(0.2)
            snap = snapshot()
        add_tab(form, tab["name"], form_fields(snap, snap.get("window_title") or window))
        take_tables(tab["name"])
    return {**{name: value for name, (value, _) in form.items()}, **tables}


def _content_texts(snap: dict[str, Any], limit: int = 40) -> list[str]:
    """The page's texts without its menus: a text that is only the name of a link, a button or a menu entry
    (Home, Accounts, Log Out) is navigation."""
    nav = {(e.get("name") or "").strip() for e in snap.get("elements", [])
           if e.get("role") in ("link", "button", "menuitem", "menu item", "tab", "page tab")}
    return [t for t in snap.get("texts") or [] if t.strip() and t.strip() not in nav][:limit]


def _page(snap: dict[str, Any]) -> dict[str, Any]:
    """What a page shows, as data: its confirmations, its fields and its table rows. Empty parts are left out."""
    out: dict[str, Any] = {"title": snap.get("window_title", "")}
    if snap.get("messages"):
        out["messages"] = snap["messages"]
    records = _records(snap)
    fields = _fields(snap) if not records or not snap.get("messages") else {}
    if fields and any(v not in ("", None, False) for v in fields.values()):
        out["fields"] = fields
    items = [] if records else _items(snap)
    if records:
        out["rows"] = records
    elif items:
        out["items"] = items
    # Counters and totals ("2 items left", "3 results (10 total)"): short texts with a number in them that are
    # not already a row or an entry. A page's other text is its header and menus.
    shown = set(items) | {v for r in records or [] for v in r.values()}
    status = [t for t in snap.get("texts") or [] if re.search(r"\d", t) and len(t) <= 80 and t not in shown
              and t not in (snap.get("messages") or [])][:8]
    if status:
        out["status"] = status
    if not (out.get("fields") or records or items or status or snap.get("messages")):
        out["text"] = _content_texts(snap, 20) or (snap.get("texts") or [])[:20]
    return out


TEXT_ROLES = ("textbox", "entry", "text", "searchbox", "combobox")


def _written(steps: list[dict[str, Any]]) -> int | None:
    """The step of a tool that sends which writes the message: the last one typed before the key or click that sends. What
    is typed to find an item that is then deleted is no message."""
    last = max((i for i, st in enumerate(steps) if st.get("op") == "type"), default=None)
    if last is None or steps[last].get("role") == "searchbox":
        return None
    after = [st for st in steps[last + 1:] if st.get("op") in ("key", "click")]
    deletes = any(st["op"] == "click" and _DESTROY_RX.search(re.sub(r"\{\w+\}", " ", st.get("name") or "")) for st in after)
    return last if after and not deletes else None


def _holds(text: Any, message: str) -> bool:
    """Whether a text of the app has the message in it, by its letters and digits: an app shows "*hi*  there" in bold,
    draws an emoji as a picture and cuts a long text."""
    letters = re.sub(r"[\W_]+", "", _plain(message))[:80]
    if letters:
        return letters in re.sub(r"[\W_]+", "", _plain(text))
    return bool(message.strip()) and message.strip() in str(text or "")


def _receipt(step: dict[str, Any], params: dict[str, Any], before: dict[str, Any]) -> dict[str, Any]:
    """Whether the message went, from what the app shows: the agent has to know that it is done, and a second call
    would send it twice. "sent" is said only when the message is on the page and no longer in its box."""
    message, box = _fill(step.get("text"), params) or "", _selector(step, params)

    def shown(snap: dict[str, Any]) -> int:
        names = [e.get("name") for e in snap.get("elements", []) if e.get("role") not in TEXT_ROLES]
        return sum(_holds(t, message) for t in [*names, *(snap.get("texts") or [])])

    there, named, waiting, seen = shown(before), False, False, False
    for wait in (0, 0.5, 1, 1.5, 2):  # the app draws the sent message a moment later
        time.sleep(wait)
        snap = snapshot()
        mine = [e for e in snap.get("elements", []) if e.get("role") in TEXT_ROLES and (
            _plain(e.get("name")) == _plain(box["name"]) or (box.get("css") and (e.get("attrs") or {}).get("css") == box["css"]))]
        named = any(_plain(e.get("name")) == _plain(box["name"]) for e in mine)
        waiting, seen = any(_holds(e.get("value"), message) for e in mine), shown(snap) > there
        if seen and not waiting:
            break
    out = {"status": "sent" if seen and not waiting else "not confirmed", "message": message}
    to = [p for p in re.findall(r"\{(\w+)\}", step.get("name") or "") if p in params]
    if to and named:  # the open chat's own box took it ("Message Ada")
        out["to"] = _fmt(params[to[0]])
    if out["status"] == "sent":
        out["detail"] = "Done: the app shows the message as sent. Do not call the tool again for it. " \
                        "Whether it was delivered or read is not known."
    elif waiting:
        out["detail"] = "The text is still in its box, so it does not look sent. Tell the user."
    else:
        out["detail"] = "Every step ran, but the message was not seen on the page. Read the chat before you try again: " \
                        "it may have been sent."
    return out


def run_outward(steps: list[dict[str, Any]], params: dict[str, Any]) -> str:
    """A tool that acts for real (a message, a post): what it did first, then what its last step read."""
    at = _written(steps)
    if at is None:
        shown = run_steps(steps, params)
        return _json({"status": "not confirmed", "detail": asks}) if (asks := human_check()) else shown
    run_steps(steps[:at], params)
    try:
        before = snapshot()
    except Exception:  # noqa: BLE001 - only an observation
        before = {}
    shown = run_steps(steps[at:], params)
    if asks := human_check():
        return _json({"status": "not confirmed", "detail": asks})
    try:
        receipt = _receipt(steps[at], params, before)
    except Exception:  # noqa: BLE001 - the steps ran: a page that cannot be read now is no failure of the tool
        receipt = {"status": "not confirmed", "detail": "Every step ran, but the page could not be read afterwards. "
                                                        "Read the chat before you try again: it may have been sent."}
    try:
        screen = json.loads(shown)
    except ValueError:
        screen = shown
    return _json({**receipt, "screen": screen})


# The last menu path each top menu ran through in this process ("Tools" > "Paint Tools" > "Paintbrush"). A tool
# that opens the same path again while what it leads to is still on the screen skips it: the paint tool is still
# the active one, the color field still open. Anything that may have changed what is chosen forgets them.
_menu_paths: dict[str, tuple[tuple[str, str], ...]] = {}
SAFE_KEYS = {"escape", "tab", "return", "enter", "kp_enter"}


def _menu_path(steps: list[dict[str, Any]], i: int) -> int | None:
    """The end (exclusive) of the menu path that starts at steps[i]: clicks on menus, then one menu item."""
    j = i
    while j < len(steps) and steps[j].get("op") == "click" and steps[j].get("role") == "menu":
        j += 1
    if j == i or j >= len(steps):
        return None
    last = steps[j]
    if last.get("op") != "click" or last.get("role") != "menu item" or last.get("optional") or last.get("state"):
        return None
    return j + 1


def _shown(step: dict[str, Any], params: dict[str, Any]) -> bool:
    """Whether the element a step works on is on the screen now (a name the screens cut short matches its start)."""
    if step.get("op") == "draw":
        return True  # the draw finds the canvas itself, and says so when there is none
    if not step.get("role") or step.get("op") not in ("type", "click", "select", "read"):
        return False
    want = _selector(step, params)
    snap = snapshot()
    if _menu_open(snap):
        return False  # keys typed now would go to the open menu (or to the canvas as shortcuts)
    if _find(snap, want) is not None:
        return True
    cut = want["name"].rstrip()
    return len(cut) >= 59 and any(e["role"] == want["role"] and (e.get("name") or "").startswith(cut)
                                  for e in snap.get("elements", []))


def _menu_open(snap: dict[str, Any]) -> bool:
    """Whether a menu is open: its items show only then (the menu bar's own entries are menus)."""
    return any(e.get("role") in ("menu item", "radio menu item", "check menu item") for e in snap.get("elements", []))


def _leaves_menu(steps: list[dict[str, Any]]) -> bool:
    """Whether the last thing a tool did to the app was to open a menu, or to pick an item that may not have closed it.
    A tool that reads which item is ticked leaves the menu open, and the next click on it would only close it."""
    last = next((st for st in reversed(steps) if st.get("op") not in ("read", "wait")), {})
    return last.get("op") == "click" and last.get("role") in ("menu", "menu item", "radio menu item", "check menu item")


def _close_menus() -> None:
    """A menu a tool left open (its last item was disabled, so the click did nothing) is closed: the next tool's
    keys would go to it, or reach the canvas as shortcuts."""
    for _ in range(3):
        try:
            if not _menu_open(snapshot()):
                return
            _act({"kind": "key", "keys": "Escape"}, wait=0)
        except Exception:  # noqa: BLE001 - only tidying up
            return


def _menu_mark(steps: list[dict[str, Any]], params: dict[str, Any]) -> str:
    """Whether a menu item has its mark: "checked" or "unchecked". Its menu closed with the click that chose it, so the
    menu is opened again on the way the tool's own steps opened it, read, and closed."""
    read = steps[-1]
    if _is_on(read, params) is None:
        last = max((n for n, st in enumerate(steps[:-1]) if st.get("op") == "click" and "menu item" in (st.get("role") or "")), default=None)
        if last is None:
            return _read(read, params)
        first = last
        while first and steps[first - 1].get("op") in ("click", "double_click", "wait") and (steps[first - 1].get("role") or "menu") in ("menu", "menu item"):
            first -= 1
        if first and (steps[first - 1].get("role") in ("push button", "toggle button")  # a menu bar made of buttons
                      or (steps[first - 1].get("op") == "key" and str(steps[first - 1].get("keys") or "").lower().startswith("alt+"))):
            first -= 1
        time.sleep(0.4)
        for st in steps[first:last]:
            if st["op"] == "wait":
                continue
            _act({"kind": "key", "keys": _fill(st.get("keys"), params)} if st["op"] == "key" else {"kind": "click", "selector": _selector(st, params)})
            time.sleep(0.3)
    try:
        return _read(read, params)
    finally:
        _close_menus()


def _skips_menu(steps: list[dict[str, Any]], i: int, params: dict[str, Any]) -> int | None:
    """Where to go on from when the menu path at steps[i] need not run again, else None."""
    end = _menu_path(steps, i)
    if end is None or end >= len(steps) or steps[end].get("op") not in ("type", "click", "select", "read", "draw") \
            or (steps[end].get("op") == "click" and steps[end].get("role") in ("menu", "menu item")):
        return None
    path = tuple((st.get("role") or "", _fill(st.get("name"), params) or "") for st in steps[i:end])
    if _menu_paths.get(path[0][1]) != path:
        return None
    try:
        return end if _shown(steps[end], params) else None
    except Exception:  # noqa: BLE001 - the screen could not be read: the path runs
        return None


CAPTCHA_TRIES = 2  # failures in a row on a page: after two that did not get through, a person does it
CAPTCHA_WAIT = 150.0  # seconds a tool waits for the solver: a puzzle can take a few rounds of model calls
_captcha_runs: dict[str, int] = {}
_app: dict[str, Any] = {}  # the app this process works in (set by launch)
_web_app = False  # the app this process works in is a web app (set by launch)


class _PageOps:
    """The browser of the slot daemon, as nightskill.agents.captcha reads it: an async `page_op`."""

    async def page_op(self, op: str, **args: Any) -> dict[str, Any]:
        import asyncio

        def call() -> dict[str, Any]:
            with _client() as c:
                r = c.post("/page/op", json={"op": op, "args": args}, timeout=120)
            if r.status_code >= 400:
                raise RuntimeError(f"/page/op failed ({r.status_code})")
            return r.json()
        return await asyncio.to_thread(call)


def solve_captchas() -> bool:
    """The CAPTCHA solver of nightskill.agents.captcha on the web page the tool is on: the same one `learn` and `teach` use,
    under the same NIGHTSKILL_CAPTCHA_* settings. True when a CAPTCHA was there, so the screen is read again. It needs the
    nightskill package and a model key on this computer, as _ask_model does; without them nothing is solved."""
    if not _web_app:
        return False  # a desktop app: no page, and no extra snapshot for each step
    try:
        snap = snapshot()
    except Exception:  # noqa: BLE001 - the page cannot be read: the step says what went wrong
        return False
    url = (snap.get("url") or "").split("#")[0]
    if snap.get("platform") != "web" or not url or _captcha_runs.get(url, 0) >= CAPTCHA_TRIES:
        return False
    result: dict[str, Any] = {}

    def run() -> None:
        try:
            import asyncio
            import uuid

            from nightskill.agents import captcha
            from nightskill.models.llm import CallContext
        except ImportError:
            return

        async def go() -> dict[str, Any]:
            page = _PageOps()
            if not await captcha.has_captcha(page):
                return {"found": False}
            ctx = CallContext(run_id=f"tool-{uuid.uuid4().hex[:8]}", agent_id="runtime", role="captcha", persist=False)
            res = await captcha.solve_page(page, ctx, url)
            return {**res, "through": bool(res.get("solved")) and not await captcha.has_captcha(page)}

        try:
            with contextlib.redirect_stdout(sys.stderr):  # stdout is the MCP server's line to the agent
                result.update(asyncio.run(go()))
        except Exception:  # noqa: BLE001 - no key, no network, a budget: the person answers the check instead
            pass

    t = threading.Thread(target=run, daemon=True)  # a tool may be called from a running event loop: its own thread has none
    t.start()
    t.join(CAPTCHA_WAIT)
    if not result.get("found"):
        return False
    # A CAPTCHA that is gone is no failure: the site may ask again tomorrow, and the tool may still be running then.
    _captcha_runs[url] = 0 if result.get("through") else _captcha_runs.get(url, 0) + 1
    return True


def run_steps(steps: list[dict[str, Any]], params: dict[str, Any]) -> str:
    _changes.clear()
    solve_captchas()  # a CAPTCHA the page shows before the steps: answered first, as `learn` answers it
    try:
        return _run_steps(steps, params)
    except BaseException as exc:
        _menu_paths.clear()  # a tool that stopped half way may have left anything chosen
        if isinstance(exc, ToolError):
            _trace_step(str(exc))
            if asks := human_check():
                raise ToolError(f"stopped: {asks}. It stopped at: {exc}") from exc
            if _app and sign_in(_app):  # the site had ended the session: renewed with the saved login
                acted = _acted
                launch(_app, force=True)
                if not acted:
                    return _run_steps(steps, params)
                raise ToolError("the site had signed you out, and nightskill logged in again. Look whether the last action "
                                f"went through before you call this tool again. It stopped at: {exc}") from exc
        raise


def human_check() -> str:
    """What to tell the user when the page asks to prove that a person is there, or "". The CAPTCHA solver answers it first;
    a person answers what is left."""
    try:
        asks = snapshot().get("human_check")
    except Exception:  # noqa: BLE001 - the page cannot be read: the caller has its own error
        return ""
    if asks and solve_captchas():
        try:
            asks = snapshot().get("human_check")
        except Exception:  # noqa: BLE001
            return ""
    return (f"the site asks to prove that a person is there ({asks!r}). Do not try to answer it. Ask the user to do it in "
            "nightskill's browser window, and to say when it is done. Then look whether the last action went through "
            "before you call a tool again") if asks else ""


def _answers(steps: list[dict[str, Any]]) -> bool:
    """Whether the tool's next step answers the question about the file itself (its own "Replace", learned with it)."""
    after = next((st for st in steps if st.get("op") != "wait"), {})
    return after.get("op") == "click" and bool(_REPLACE_RX.match(str(after.get("name") or "")))


def _open_already(steps: list[dict[str, Any]], i: int, params: dict[str, Any]) -> bool:
    """The button that opens a window cannot be reached, and the field the tool fills in next is there: the window is still
    open from the last call and covers its own button (the search window of a PDF viewer). Only for the first click of a tool."""
    after = next((st for st in steps[i:] if st.get("op") != "wait"), {})
    if after.get("op") != "type" or not after.get("name") or any(st.get("op") not in ("wait", "key") for st in steps[:i - 1]):
        return False
    want = _selector(after, params)
    return sum(e.get("role") == want.get("role") and e.get("name") == want.get("name") for e in snapshot().get("elements") or []) == 1


def _open_again(clicks: list[dict[str, Any]], after: dict[str, Any], params: dict[str, Any]) -> None:
    """A menu item or a button that shows a page and hides it again was on already, from the last call: the click hid the page.
    When what the next step works on is not there, the same clicks show it again."""
    if after.get("op") not in ("click", "double_click", "select", "type", "read") or not after.get("name"):
        return
    want, end = _selector(after, params), time.monotonic() + 1.0
    while _find(snapshot(), want) is None:
        if time.monotonic() > end:
            for st in clicks:
                _act({"kind": "click", "selector": _selector(st, params)})
            return
        time.sleep(0.2)


def _next_of_this_name(steps: list[dict[str, Any]], i: int, params: dict[str, Any]) -> dict[str, Any] | None:
    """The field a step types into, when the steps right before it typed into one of the same name: a password is asked for twice,
    and both fields are called alike. None when that name is there only once."""
    want, n = _selector(steps[i], params), 0
    for st in reversed(steps[:i]):
        if st.get("op") != "type":
            break
        n += _selector(st, params) == want
    if not n or not want["name"]:
        return None
    alike = [e for e in _same_role(snapshot(), want) if _called(e, want["name"])]
    return alike[n] if len(alike) > n else None


def _run_steps(steps: list[dict[str, Any]], params: dict[str, Any]) -> str:
    output = "ok"
    global _uploading
    measure = False  # a draw's note is what the tool returns, and steps came after the draw
    turned_off: list[dict[str, Any]] = []  # the clicks that led to an item that was on, and is off now
    i, path_end, path = 0, -1, ()
    while i < len(steps):
        step = steps[i]
        if i > path_end and (end := _menu_path(steps, i)) is not None:
            if (skip := _skips_menu(steps, i, params)) is not None:
                for n in range(i + 1, skip + 1):  # the menu is open already: as good as clicked
                    _trace_at(n, steps[n - 1], params)
                    _trace_step()
                i = skip
                continue
            path_end = end - 1
            path = tuple((st.get("role") or "", _fill(st.get("name"), params) or "") for st in steps[i:end])
        i += 1
        if turned_off and step["op"] != "wait":
            _open_again(turned_off, step, params)
            turned_off = []
        if step.get("state_from"):  # the caller says whether it is to be on or off
            step = {**step, "state": "off" if str(params.get(step["state_from"])).lower() in ("off", "false", "no") else "on"}
        _trace_at(i, step, params)
        op = step["op"]
        if op == "read":
            measure = False
        if op == "key" and str(_fill(step.get("keys"), params) or "").lower() not in SAFE_KEYS:
            _menu_paths.clear()  # a shortcut may choose another tool
        elif op in ("click", "double_click", "select", "drag", "click_each_char") and \
                step.get("role") not in ("menu", "menu item"):
            _menu_paths.clear()  # a button or a list may choose another tool
        if op == "click" and step.get("record"):
            _open_record(step, params)
        elif op == "click" and step.get("any_row"):
            _any_row(step, params)
        elif op == "click" and step.get("state") in ("on", "off") and _is_on(step, params, wait=True) == (step["state"] == "on"):
            # The toggle is already as the tool wants it: a click would turn it back.
            _changes.append(f"{_fill(step.get('name'), params)} was {step['state']} already")
        elif op == "click" and step.get("optional"):
            # A question the app asks only sometimes ("Replace?" when the file is there already): answered when
            # it shows, else the tool goes on.
            try:
                _act({"kind": op, "selector": _selector(step, params)}, wait=OPTIONAL_WAIT)
            except ToolError as exc:
                if "not found" not in str(exc):
                    raise
        elif op == "upload":  # web: gives a file of this computer to a control that asks for one
            _act({"kind": "upload", "selector": _selector(step, params), "text": _fill(step.get("text"), params)})
            _uploading = True
        elif op in ("click", "double_click", "select", "drag"):
            sel = _selector(step, params)
            if _uploading and op == "click":
                wait_enabled(sel)
                _uploading = False
            if op == "select" and step.get("choices"):
                sel = _shown_as(sel, step["choices"])
            asks = _answer and op == "click" and not any(st.get("op") == "click" for st in steps[i:])
            shown = snapshot() if asks else {}
            try:
                res = _dialog_answer(step, {"kind": op, "selector": sel, "text": _fill(step.get("text"), params)})
            except ToolError as exc:
                if op != "click" or "not found" not in str(exc) or not _open_already(steps, i, params):
                    raise
                res = {"ok": True}
            if op == "click" and not step.get("state") and step.get("role") in ("menu item", "check menu item", "check box") and (
                    "checked" in ((res.get("target") or {}).get("states") or [])):
                turned_off = steps[path_end - len(path) + 1:path_end + 1] if path_end == i - 1 and path else [step]
            if op == "click" and step.get("role") == "table row" and "{" in (step.get("name") or ""):
                _keep_tables()
            if asks:
                _see_it_through(shown, sel["name"], _item_of(steps[:i], params))
            if op == "select" or step.get("state"):
                _note_change(step, res, step.get("state") or _fill(step.get("text"), params))
        elif op == "type":
            field = _next_of_this_name(steps, i - 1, params)
            what = {"element_id": field["id"]} if field else {"selector": _selector(step, params)}
            res = _act({"kind": "type", **what, "text": _fill(step.get("text"), params), "clear": bool(step.get("clear"))})
            _note_change(step, res, _fill(step.get("text"), params))
        elif op == "key":
            _act({"kind": "key", "keys": _fill(step.get("keys"), params)})
        elif op == "draw":  # an image editor's canvas: points in the image's own pixels ("x,y x,y; x,y x,y")
            res = _act({"kind": "draw", "text": _points(_fill(step.get("text"), params)),
                        "mode": step.get("mode") or "drag"})
            output = res.get("note") or output  # "the canvas changed: 2.1% of it", unless a read follows
            measure = bool(res.get("note"))
        elif op == "navigate":  # web: open a page of the app by its path ("/docs/api/{module}.html")
            _act({"kind": "navigate", "text": _fill(step.get("text"), params)})
        elif op == "click_each_char":
            value = _fmt(params[step["param"]])
            for ch in value:
                _act({"kind": "click", "selector": {"role": step.get("role"), "name": ch}})
        elif op == "wait":
            time.sleep(min(float(step.get("seconds") or 0.5), 5))
        elif op == "read":
            output = _menu_mark(steps[:i], params) if step.get("source") == "state" and "menu item" in (step.get("role") or "") else _read(step, params)
        else:
            raise ToolError(f"unknown step op {op}")
        _trace_step()
        if _replaces and op in ("click", "key") and i > 1 and not _answers(steps[i:]) and any(
                st.get("op") == "type" and any(_fill(st.get("text"), params) in (p, Path(p).name) for p in _replaces)
                for st in steps[:i]):
            _replace_file()
        if not _settled:
            time.sleep(float(os.environ.get("NIGHTSKILL_STEP_DELAY", "0.15")))
        if i - 1 == path_end and path:
            _menu_paths[path[0][1]] = path  # the path ran to its end
    if _leaves_menu(steps):
        _close_menus()
    if measure and steps[-1]["op"] != "draw":
        # Steps after the draw (fill the selection it drew, close the shape) changed the canvas too: the tool
        # says how much the whole tool changed it, not the clicks alone.
        try:
            output = _act({"kind": "canvas_change"}, wait=0).get("note") or output
        except Exception:  # noqa: BLE001 - a daemon that cannot measure it: the draw's own note stays
            pass
    return output


POINT_RX = re.compile(r"(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)")


def _points(text: str | None) -> str:
    """Strokes as the driver takes them, '10,20 30,40; 50,60', from what an agent may send: that, JSON lists
    ([[10,20],[30,40]] or [[[10,20],[30,40]],[[50,60]]]) or points split by other marks."""
    raw = (text or "").strip()
    if raw.startswith("["):
        try:
            data = json.loads(raw)
        except ValueError:
            data = None
        if isinstance(data, list) and data:
            strokes = data if isinstance(data[0], list) and data[0] and isinstance(data[0][0], list) else [data]
            return "; ".join(" ".join(f"{_fmt(p[0])},{_fmt(p[1])}" for p in st if isinstance(p, list) and len(p) >= 2)
                             for st in strokes)
    strokes = [" ".join(f"{a},{b}" for a, b in POINT_RX.findall(part)) for part in re.split(r"[;\n|]", raw)]
    strokes = [s for s in strokes if s]
    if not strokes:
        raise ToolError(f"no points in {raw[:60]!r}: give them in the image's pixels as 'x,y x,y', strokes split by ';'")
    return "; ".join(strokes)


def _any_row(step: dict[str, Any], params: dict[str, Any]) -> None:
    """A click that only brings the keyboard to a list, for the ctrl+a after it: on the row of the lesson, or on the
    first one when the list holds other rows now."""
    sel = _selector(step, params)
    try:
        _act({"kind": "click", "selector": sel}, wait=OPTIONAL_WAIT)
    except ToolError as exc:
        first = next((e for e in snapshot().get("elements") or [] if e.get("role") == sel["role"] and e.get("name")), None)
        if "not found" not in str(exc) or first is None:
            raise
        _act(_this_one(first))


OPTIONAL_WAIT = 1.0  # seconds an optional step looks for its control before the tool goes on without it
WRITE_WAIT = 15.0  # seconds a tool that saves a file has to have written it, once its steps ran
WINDOW_WAIT = 3.0  # seconds a window the tool opened has to close, once its steps ran and its files are written
WRITES_RX = re.compile(r"\b(export|save|write|download)", re.I)


def _shown_as(sel: dict[str, Any], choices: list[str]) -> dict[str, Any]:
    """The combo box a select step means, by what it shows now. A combo box is named after its current value
    (GIMP's Interpolation box is "Cubic" until a call picks "LoHalo", then it is "LoHalo"): a step learned as
    "Cubic" finds it by any value it can hold."""
    deadline = time.monotonic() + float(os.environ.get("NIGHTSKILL_FIND_WAIT", "6"))
    folded = {c.strip().lower() for c in choices}
    while True:
        try:
            snap = snapshot()
        except Exception:  # noqa: BLE001 - the step itself says what is wrong
            return sel
        if _find(snap, sel) is not None:
            return sel
        alike = [e for e in snap.get("elements", []) if e.get("role") == sel["role"]
                 and (e.get("name") or "").strip().lower() in folded]
        if alike:
            front = [e for e in alike if e.get("window") == snap.get("window_title")]
            return {**sel, "name": (front or alike)[0]["name"]}
        if time.monotonic() > deadline:
            return sel
        time.sleep(0.5)


_TICKS = ("check box", "checkbox", "switch")
_OFF_NAME = re.compile(r"(?:^|_)(?:un(?:done|check|tick|mark|select|complete|finish)\w*|not|in(?:complete|active)\w*|reopen\w*|disable\w*|deactivate\w*|clear|off)(?:_|$)", re.I)
_ON_NAME = re.compile(r"(?:^|_)(?:done|complete[ds]?|finish(?:ed)?|check(?:ed)?|tick(?:ed)?|enable[ds]?|activate[ds]?|select(?:ed)?|on)(?:_|$)", re.I)


def tick(name: str) -> str | None:
    """How a tool of this name leaves a check box: "todo_mark_done" on, "todo_mark_undone" off. None when the name does
    not say, or says both ("toggle_done"), and the box is just clicked."""
    if re.search(r"toggle|switch|flip|change|set_|update", name, re.I):
        return None
    if _OFF_NAME.search(name):
        return "off"
    return "on" if _ON_NAME.search(name) else None


def prepared(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """The steps of a tool, each select step with every value its combo box can show: the options of the
    argument it picks and the value seen when the tool was learned. The one check box that "mark as done" clicks is
    left ticked: a second call must not take the tick away."""
    options = {p["name"]: p.get("options") or [] for p in spec.get("params", [])}
    boxes = [st for st in spec["steps"] if st.get("op") == "click" and st.get("role") in _TICKS]
    want = tick(spec.get("name") or "") if len(boxes) == 1 and not (boxes[0].get("state") or boxes[0].get("when")) else None
    steps = []
    for st in spec["steps"]:
        if want and st is boxes[0]:
            st = {**st, "state": want}
        if st.get("op") == "select":
            picks = [o for m in re.findall(r"\{(\w+)\}", st.get("text") or "") for o in options.get(m, [])]
            if picks:
                st = {**st, "choices": [*picks, *([st["name"]] if st.get("name") else [])]}
        steps.append(st)
    return steps


_SLOT = re.compile(r"\{(\w+)\}")


def chosen(spec: dict[str, Any], steps: list[dict[str, Any]], params: dict[str, Any]) -> list[dict[str, Any]]:
    """The steps a call runs: a step of an optional argument the call left out is skipped (one tool sets any of a
    form's fields), and a check box is clicked only when it is not yet as its argument says."""
    optional = {p["name"] for p in spec.get("params", []) if p.get("optional") and p.get("default") is None}
    if not optional:
        return steps
    if not optional & set(params) and spec.get("form") == "set":
        raise ToolError(f"nothing to do: give at least one of {', '.join(sorted(optional))}")
    out = []
    for st in steps:
        uses = set(_SLOT.findall(" ".join(str(st.get(k) or "") for k in ("name", "row", "text", "keys"))))
        if st.get("param"):
            uses.add(st["param"])
        if (uses & optional) - set(params) or (st.get("when") and not set(st["when"]) & set(params)):
            continue
        if st.get("op") == "click" and isinstance(params.get(st.get("param") or ""), bool):
            st = {**st, "state": "on" if params[st["param"]] else "off"}
        out.append(st)
    return out


_hosts: dict[str, bool] = {}


def _same_machine() -> bool:
    """Whether the app runs on this computer, so a path it opens or saves is a path here (not in a container)."""
    url = _base_url()
    if url not in _hosts:
        h = health()
        if not h:
            return False
        _hosts[url] = h.get("host") == socket.gethostname()
    return _hosts[url]


def full_paths(spec: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    """The arguments with a relative path made full, from the folder the agent works in (where it started this
    server): `photos/a.jpg` is enough, the agent need not look up where it is. Only for an argument described as a
    path, and only when the app runs on this computer."""
    paths = [p["name"] for p in spec.get("params", []) if re.search(r"\bpath\b", p.get("description") or "", re.I)]
    rel = [n for n in paths if isinstance(params.get(n), str) and params[n].strip()
           and not Path(params[n].strip()).expanduser().is_absolute()]
    if not rel or not _same_machine():
        return params
    return {**params, **{n: str(Path(params[n].strip()).expanduser().resolve()) for n in rel}}


def _pixels(path: Path) -> str:
    """The width x height of a PNG, JPEG or GIF, read from its header, else ""."""
    try:
        with path.open("rb") as f:
            head = f.read(32)
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                return f"{int.from_bytes(head[16:20], 'big')}x{int.from_bytes(head[20:24], 'big')}"
            if head[:6] in (b"GIF87a", b"GIF89a"):
                return f"{int.from_bytes(head[6:8], 'little')}x{int.from_bytes(head[8:10], 'little')}"
            if head[:2] == b"\xff\xd8":
                f.seek(2)
                while (marker := f.read(2)) and marker[0] == 0xFF:
                    size = int.from_bytes(f.read(2), "big")
                    if 0xC0 <= marker[1] <= 0xCF and marker[1] not in (0xC4, 0xC8, 0xCC):
                        sof = f.read(5)
                        return f"{int.from_bytes(sof[3:5], 'big')}x{int.from_bytes(sof[1:3], 'big')}"
                    f.seek(size - 2, 1)
    except OSError:
        pass
    return ""


HUES = [(15, "red"), (45, "orange"), (70, "yellow"), (160, "green"), (200, "cyan"), (260, "blue"), (300, "purple"),
        (345, "pink"), (360, "red")]


def color_name(r: int, g: int, b: int) -> str:
    import colorsys

    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    if v < 0.12:
        return "black"
    if s < 0.15:
        return "white" if v > 0.9 else "gray"
    return next(name for top, name in HUES if h * 360 < top)


def _colors(path: Path) -> str:
    """The average color of a saved image and whether it is one flat color (an empty or black export), so the agent
    can tell the edit took without opening the file. "" when Pillow is not there or the file is no image."""
    try:
        from PIL import Image, ImageStat
    except ImportError:
        return ""
    try:
        with Image.open(path) as im:
            small = im.convert("RGB")
            small.thumbnail((96, 96))
    except Exception:  # noqa: BLE001 - not an image Pillow reads
        return ""
    stat = ImageStat.Stat(small)
    r, g, b = (round(x) for x in stat.mean)
    flat = ", all one flat color: it may be empty" if max(stat.stddev) < 3 else ""
    return f"average color #{r:02x}{g:02x}{b:02x} ({color_name(r, g, b)}){flat}"


def _pages(path: Path) -> str:
    """How many pages a saved PDF has: "one page" was asked for, and the chart was on the second one. "" when it is no
    PDF or does not tell."""
    try:
        if path.stat().st_size > 50_000_000 or not (data := path.read_bytes()).startswith(b"%PDF"):
            return ""
    except OSError:
        return ""
    import zlib

    for m in re.finditer(rb"/ObjStm\b.*?stream\r?\n", data, re.S):  # newer files keep their page objects compressed
        with contextlib.suppress(zlib.error):
            data += zlib.decompressobj().decompress(data[m.end():])
    n = len(re.findall(rb"/Type\s*/Page\b", data))
    return f"{n} page{'s' if n != 1 else ''}" if n else ""


WRITTEN = "written just now (checked by nightskill)."


def saved_note(files: dict[str, int | None]) -> str:
    """What the tool's check found for each file it saved: the agent need not look at the file itself."""
    lines = []
    for path in files:
        p = Path(path)
        size, px, colors = p.stat().st_size, _pixels(p) or _pages(p), _colors(p)
        lines.append(f"Saved {path}: {px + ', ' if px else ''}{size:,} bytes, {colors + ', ' if colors else ''}"
                     + WRITTEN)
    return "\n".join(lines)


CHECKED = "(checked by nightskill)."
_REMOVES = re.compile(r"(?<![a-z])(delete|remove|discard|erase)", re.I)


def gone_note(spec: dict[str, Any], params: dict[str, Any], before: dict[str, Any] | None, after: dict[str, Any] | None) -> str:
    """What a tool that deletes took away: a value of the call that was on the screen before it and is nowhere on it now."""
    if not before or not after or not _REMOVES.search(spec.get("name") or ""):
        return ""
    gone = [v for v in params.values() if isinstance(v, str) and len(v.strip()) > 1 and _shows(before, v) and not _shows(after, v)]
    return "\n".join(f"{v!r} is gone {CHECKED}" for v in gone)


def files_to_write(spec: dict[str, Any], params: dict[str, Any]) -> dict[str, int | None]:
    """The files a tool that saves or exports types the path of, with their change time before it runs (None:
    not there yet). Only full paths on this computer: a bare name lands in the dialog's folder. That folder may be
    typed as well, in a field of its own (Audacity's "Folder" and "File Name")."""
    if not WRITES_RX.search(f"{str(spec.get('name', '')).replace('_', ' ')} {spec.get('description', '')}"):
        return {}
    typed = {m for st in spec["steps"] if st.get("op") == "type" for m in re.findall(r"\{(\w+)\}", st.get("text") or "")}
    out: dict[str, int | None] = {}
    paths = [Path(str(params.get(name) or "")).expanduser() for name in typed]
    folders = [p for p in paths if p.is_absolute() and p.is_dir()]
    if len(folders) == 1:
        paths = [folders[0] / p if len(p.parts) == 1 and p.suffix else p for p in paths if p != folders[0]]
    for path in paths:
        if path.is_absolute() and path.parent.is_dir():
            out[str(path)] = path.stat().st_mtime_ns if path.exists() else None
    if out and not _same_machine():
        return {}
    return out


def open_files(titles: list[str]) -> dict[str, int]:
    """The files the app was started with, with their change time: a full path on its command line, whose name is in
    the title of a window ("My rocket (rocket.ork)"). Only on Linux, where /proc has the command lines."""
    if not titles or not _same_machine():
        return {}
    out: dict[str, int] = {}
    for line in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            words = line.read_bytes().decode(errors="replace").split("\0")
            out.update({w: Path(w).stat().st_mtime_ns for w in words
                        if w.startswith("/") and Path(w).suffix and any(Path(w).name in t for t in titles) and Path(w).is_file()})
        except OSError:  # a process that just ended, or one of another user
            continue
    return out


def saved_again(files: dict[str, int], wait: float = 2.0) -> dict[str, int]:
    """Those of the open files that were written since. Saving with ctrl+s shows nothing on the screen."""
    deadline = time.monotonic() + wait
    while files and not (new := {p: was for p, was in files.items() if _file_new(p, was)}):
        if time.monotonic() > deadline:
            return {}
        time.sleep(0.2)
    return new if files else {}


_files: dict[str, int | None] = {}  # what the running call writes, as files_to_write found it


def _file_new(path: str, was: int | None) -> bool:
    p = Path(path)
    return p.exists() and p.stat().st_size > 0 and (was is None or p.stat().st_mtime_ns > was)


def _dialog_answer(step: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """Clicks a button. When it does not come up and the file of the call is written already, the app had nothing to ask
    this time: LibreOffice asks which format to keep once, and not when the table is a CSV file already."""
    saved = bool(_files) and step.get("role") in ("push button", "button") and all(_file_new(p, was) for p, was in _files.items())
    try:
        return _act(action, wait=OPTIONAL_WAIT) if saved else _act(action)
    except ToolError as exc:
        if "not found" in str(exc) and saved:
            return {"ok": True}
        if "not found" in str(exc) and _files and _replace_file(0, list(_files)):
            return _dialog_answer(step, action)
        raise


def _just_seen() -> dict[str, Any] | None:
    """The last look at the screen, when it was a moment ago and nothing was done since."""
    return _seen[1] if _seen and time.monotonic() - _seen[0] < 0.25 else None


def _windows() -> tuple[list[str], str] | None:
    try:
        snap = _just_seen() or snapshot()
    except Exception:  # noqa: BLE001 - only an observation
        return None
    return list(snap.get("windows") or []), snap.get("window_title") or ""


def _bare(title: str) -> str:
    """A window's title without the mark of unsaved changes ("*A rocket (a.ork)")."""
    return title.strip().lstrip("*").strip()


def left_open(before: tuple[list[str], str] | None) -> str | None:
    """The window a tool opened and left open (a dialog still asking something), else None. A window whose title
    changed (the image's, after a save) is the same window: only one more than before counts. So is the main window
    with a '*' for unsaved changes, and a window without a title is a tooltip: an edited document and a tooltip
    together read as "the app did not finish", and six tools that worked failed their tests."""
    after = _windows()
    if before is None or after is None:
        return None
    was, now = ([_bare(w) for w in windows if _bare(w)] for windows in (before[0], after[0]))
    front = after[1]
    return front if len(now) > len(was) and _bare(front) and _bare(front) not in was else None


def _asks(window: str) -> str:
    """The buttons and the fields of a window that waits, for the error: "Save" with "Overwrite" and "Cancel" is a question, and
    a window with the field "File name:" waits for a file. Whoever fixes the tool learns how to answer it."""
    try:
        its = [e for e in snapshot().get("elements", []) if e.get("window") == window and e.get("name")]
    except Exception:  # noqa: BLE001 - only a hint
        return ""
    buttons = [e["name"] for e in its if e["role"] in ("push button", "button")]
    if len(buttons) > 6:  # a file window has buttons to go back, up and so on: only those that end it
        buttons = [b for b in dict.fromkeys(buttons) if _WAITS.match(b)]
    fields = [e for e in its if e["role"] in ("text", "entry") and "editable" in (e.get("states") or ["editable"])]
    told = f", with the buttons {', '.join(map(repr, buttons))}" if 0 < len(buttons) <= 6 else ""
    if 0 < len(fields) <= 4:
        told += f"{' and' if told else ', with'} the fields " + ", ".join(
            repr(e["name"]) + (f" ({str(e['value'])[:60]})" if e.get("value") else "") for e in fields)
    return told


def message_in_front(seen: dict[str, Any] | None) -> str:
    """What a message box on the screen says: a window with text and a button or two, and nothing to fill in or choose."""
    seen = seen or {}
    controls = [e for e in seen.get("elements") or [] if e.get("role") not in ("icon", "image", "label", "static")]
    texts = [str(t).strip() for t in seen.get("texts") or [] if str(t).strip()]
    if not texts or not 0 < len(controls) <= 3 or any(e["role"] not in ("push button", "button") for e in controls):
        return ""
    return f"{seen.get('window_title') or 'A window'}: {' '.join(texts)[:600]}"


_WAITS = re.compile(r"^_?(ok|apply|save|cancel|dismiss|yes|no|continue|next(?!\s+\w)|finish|discard|replace|overwrite|open|create|"
                    r"insert|import|export|add|delete|print|submit|send|run|start|go|rename|convert)\b", re.I)


def sets_at_once(window: str) -> bool:
    """Whether a window that is still open waits for nothing: it has fields or a list, and no button that would confirm or cancel
    them. What is set in it is in effect at once (Inkscape's Document Properties), or it lists what was found, so the tool is
    done and closes it."""
    try:
        controls = [e for e in snapshot().get("elements", []) if e.get("window") == window]
    except Exception:  # noqa: BLE001 - then it counts as one that waits
        return False
    fields = [e for e in controls if e["role"] in (*_VALUE_ROLES, "check box", "checkbox", "radio button", "radio", "slider",
                                                    "table row", "list item", "tree item", "table cell")]
    return bool(fields) and not any("button" in e["role"] and _WAITS.match((e.get("name") or "").strip()) for e in controls)


_WRONG_WORDS = re.compile(r"\b(error|failed|failure|couldn'?t|could not|cannot|can'?t|unable to|went wrong|warning)\b", re.I)
_NOT_AGAIN = re.compile(r"(don'?t|do not|never) (show|display|tell|remind)|show (this )?(again|at start)", re.I)


def only_tells(window: str) -> bool:
    """Whether a window that is still open only says something (the news after a match in Bygfoot)."""
    return _its_close(window) is not None


def _its_close(window: str) -> tuple[str, str] | None:
    """The one button (role and name) of a window that only says something, else None: that button is Close, and there is
    nothing to fill in or choose (the news after a match in Bygfoot). The tool is done and closes it. An OK alone may be an
    error's."""
    try:
        snap = snapshot()
        controls, texts = [e for e in snap.get("elements", []) if e.get("window") == window], [str(t) for t in snap.get("texts") or []]
    except Exception:  # noqa: BLE001 - then it counts as one that waits
        return None
    pressed = [(e["role"], str(e.get("name") or "")) for e in controls if "button" in e["role"]]
    buttons = [name.strip().lstrip("_").lower() for _, name in pressed]
    asks = [e for e in controls if e["role"] in (*_VALUE_ROLES, "check box", "checkbox", "radio button", "radio", "slider")
            and "editable" in (e.get("states") or ["editable"])]
    if set(buttons) == {"ok"} and asks and all("check" in e["role"] and _NOT_AGAIN.search(e.get("name") or "") for e in asks):
        return None if _WRONG_WORDS.search(" ".join([window, *texts])) else pressed[0]  # an OK beside "Don't show again": an advertisement, a tip
    return pressed[0] if set(buttons) == {"close"} and not asks else None


def is_a_document(window: str) -> bool:
    """Whether a new window is another document and no question: it has menus of its own (File, Edit), which no dialog has.
    "New" in Gnumeric and LibreOffice opens one, and it is what the tool was asked for."""
    try:
        menus = {e.get("name") for e in snapshot().get("elements", []) if e.get("window") == window and e["role"] == "menu"}
    except Exception:  # noqa: BLE001 - then it counts as one that waits
        return False
    return len(menus - {None, ""}) >= 3


def _said(window: str, spec: dict[str, Any]) -> str:
    """What the message box a tool that acts ended at says, else "". HomeBank answers a payee that is there already with
    an "Error" box: it was closed as if it were the list the tool had opened, and the call reported success."""
    if hints(spec)[0]:
        return ""
    snap = _just_seen() or _look() or {}
    says = [m for m in snap.get("messages") or [] if m != window] if snap.get("window_title") == window else []
    return " ".join(says).rstrip(". ")


# What closed a window that a tool only read: the next call of the tool closes it at once with the same key, instead of
# waiting whether it closes by itself and trying the others first. 5 of 15 seconds of each row in HomeBank.
_closed_by: dict[str, str] = {}


# What the message boxes said that this call closed ("Ann's contract expires in 1 year."): its answer tells it.
_told: list[str] = []


def close_opened(before: tuple[list[str], str] | None) -> bool:
    """Closes the windows a tool left open, so the next call starts from the window it expects. An app may show several
    after each other (Bygfoot: a box for each contract that ends, then the news), so it goes on while they change.
    Whether they are gone."""
    if left_open(before) is None:
        return False
    for _ in range(12):
        was = _look() or {}
        if tells := _its_close(str(was.get("window_title") or "")):
            with contextlib.suppress(Exception):  # the keys below are tried next
                _act({"kind": "click", "selector": {"role": tells[0], "name": tells[1]}})
                time.sleep(0.4)
        now = _look() or {}
        if tells and (said := asked_in(was.get("texts") or [], now.get("texts") or [], 400)) and len(said) <= 200:
            _told.append(said)
        if left_open(before) is None:
            _closed_by.setdefault(_bare(str(was.get("window_title") or "")), "Escape")
            return True
        if _screen_of(now) != _screen_of(was):
            continue
        if _close_with_keys(before):
            return True
        if _screen_of(_look() or {}) == _screen_of(was):
            return False
    return False


def _screen_of(snap: dict[str, Any]) -> tuple[Any, ...]:
    return tuple(snap.get("windows") or []), snap.get("window_title"), tuple(map(str, snap.get("texts") or []))


def _close_with_keys(before: tuple[list[str], str] | None) -> bool:
    """Escape, and for a window that does not take it (a report, a list in a window of its own) the window's own close."""
    window = left_open(before)
    if window is None:
        return True
    if known := _closed_by.get(_bare(window)):
        with contextlib.suppress(Exception):  # only a clean up
            _act({"kind": "key", "keys": known})
            if left_open(before) is None:
                return True
    for keys in ("Escape", "Escape", "alt+F4", "Escape", "alt+F4"):
        try:
            _act({"kind": "key", "keys": keys})
        except Exception:  # noqa: BLE001 - only a clean up
            return False
        time.sleep(0.4)
        if left_open(before) is None:
            _closed_by[_bare(window)] = keys
            return True
    return False


def asked_in(texts: list[Any], after: list[Any], most: int = 300) -> str:
    """What a window said that is closed now: the texts that went away with it. An agent that hears "There are injured
    players in your team. Continue?" can change the team; one that only hears of a window tries the same again."""
    gone = [t for t in dict.fromkeys(" ".join(str(x).split()) for x in texts) if t and t not in {" ".join(str(x).split()) for x in after}]
    return " ".join(t for t in gone if len(re.findall(r"[^\W\d_]{2,}", t)) >= 2)[:most]


# A question that no step of a tool answers ("The owners are satisfied with your offer. Do you still want to buy the player?").
# It is cancelled, so the next call finds the window it expects, and the agent gets the question. Its answer runs the same call
# again and presses the button when the same question comes up, and no other.
_question: dict[str, Any] | None = None  # the last call ended with it: its spec, params, texts and buttons
_reply = ""  # the button the running call presses when the question comes up


def _question_now(spec: dict[str, Any], params: dict[str, Any], before: tuple[list[str], str] | None,
                  first: dict[str, Any] | None) -> dict[str, Any] | None:
    """The question on the screen: a window the call opened, with a text and two buttons or more, and nothing to fill in."""
    window = left_open(before)
    seen = (_look() or {}) if window else {}
    inside = [e for e in seen.get("elements") or [] if e.get("window") == window and e.get("role") not in ("icon", "image", "label", "static")]
    buttons = [e for e in inside if e.get("role") in ("push button", "button") and e.get("name")]
    said = asked_in(seen.get("texts") or [], (first or {}).get("texts") or [], 600)
    if not said or not 2 <= len(buttons) <= 5 or len(inside) != len(buttons):
        return None
    return {"spec": spec, "params": params, "said": said, "buttons": buttons}


def _press_reply(app: dict[str, Any], before: tuple[list[str], str] | None, first: dict[str, Any] | None) -> str:
    """Presses the button the agent chose, when the question is the one it was told about, and returns the screen after it."""
    global _explanation, _question
    asked, now = _question or {}, _question_now({}, {}, before, first)
    if not now or now["said"] != asked.get("said"):
        raise ToolError("nothing was pressed: the app asks something else now")
    was = _look()
    _question = None
    _act(_this_one(next(b for b in now["buttons"] if b["name"] == _reply)))
    end = time.monotonic() + WINDOW_WAIT
    while (still := _question_now({}, {}, before, first)) and still["said"] == now["said"] and time.monotonic() < end:
        time.sleep(0.3)
    if still and still["said"] == now["said"]:
        raise ToolError(f"{_reply!r} was pressed, and the question is still open")
    check_done({"name": "answer", "steps": []}, before, {})
    out = with_window(_read({"op": "read", "source": "texts"}, {}))
    if explaining():
        _explanation = explain({**(first or was or {})}, _look())
    return f"The app said: {' '.join(dict.fromkeys(_told))[:1200]}\n{out}" if _told else out


def _answer_tool(app: dict[str, Any]) -> str:
    """The name of the tool that answers a question, in the server of this app. A server of another app has one of its own."""
    here = [vars(m) for m in (sys.modules.get("__main__"), sys.modules.get("server")) if m]
    here = [names for names in here if isinstance(names.get("APP"), dict) and names["APP"].get("name") == app.get("name")]
    return next((n for names in here for n in names if n.endswith("_answer_question")), "")


def answer_question(app: dict[str, Any], button: str) -> dict[str, str]:
    """Answers the question the last call ended with, as an agent asks for it."""
    global _reply
    with _turns:
        if _question is None:
            raise ToolError("nothing was done: the last call did not end with a question of the app")
        names = [b["name"] for b in _question["buttons"]]
        verdict, why = decide({"name": _answer_tool(app) or "answer_question", "read_only": False, "destructive": True})
        if verdict == "deny":
            raise ToolError(f"nothing was done: {why}")
        plain = {n.strip().strip("_").lower(): n for n in names}
        if button.strip().strip("_").lower() not in plain:
            raise ToolError(f"nothing was done: the question has the buttons {', '.join(map(repr, names))}, and not {button!r}")
        asked = _question
        _reply = plain[button.strip().strip("_").lower()]
        try:
            out = run_tool(app, asked["spec"], asked["params"])
            note = "" if _question is None else "The question did not come up this time, so no button was pressed. "
        finally:
            _reply = ""
        return {"result": note + out, **({"explanation": _explanation} if _explanation else {}),
                **({"warning": _warning} if _warning else {})}


_CLOSES = re.compile(r"^_?(close|cancel|dismiss|done)$", re.I)


def promised(spec: dict[str, Any]) -> str:
    """The label a tool that only reads says it reads ("Your next opponent"), "" when there is none to check. It is in the
    tool's description, and its tests found it in the answer each time, so an answer without it is of another page."""
    if not hints(spec)[0] or spec.get("params"):
        return ""
    says = f"{spec.get('description', '')} {spec.get('returns', '')}"
    labels = {(t.get("expect_contains") or "").strip() for t in spec.get("tests") or []}
    label = labels.pop() if len(labels) == 1 else ""
    # Quoted, so it is a label of the app and not a word of the sentence. With a digit it is a value that changes.
    quoted = any(f"{q}{label}{q}" in says for q in ("'", '"', "`"))
    return label if len(label) >= 5 and quoted and not re.search(r"\d", label) else ""


def only_looked(spec: dict[str, Any]) -> bool:
    """Whether the window a tool left open was only there to be read: the tool has its answer, then tried to leave
    (Escape, Close), or it changes nothing at all. A form that did not take its OK is not that."""
    steps = [st for st in spec.get("steps") or [] if st.get("op") != "wait"]
    last = max((i for i, st in enumerate(steps) if st.get("op") == "read"), default=None)
    if last is None:
        return False
    leaves = steps[last + 1:]
    if leaves:
        return all((st.get("op") == "key" and (st.get("keys") or "") in ("Escape", "ctrl+w", "alt+F4"))
                   or (st.get("op") == "click" and _CLOSES.match((st.get("name") or "").strip())) for st in leaves)
    return hints(spec)[0]


# What a call did, for the agent that made it -------------------------------------------------------------------
#
# A tool's result says what it read, which is not always what it changed: a form closes, and the window title is
# all there is to return. The app's controls before and after the call say it exactly and at no cost (no model, no
# screenshot, no key), so each tool that acts answers {"result": ..., "explanation": "Length: 10 -> 5 cm; ..."}.

_changes: list[str] = []  # what the steps of the running call set, with what was there before
EXPLAIN_MAX = 700
_VALUE_ROLES = ("text", "textbox", "entry", "spin button", "spinbutton", "combo box", "combobox")
_LIST_ROLES = ("tree item", "list item", "listitem")


def explaining() -> bool:
    return os.environ.get("NIGHTSKILL_EXPLAIN", "").strip().lower() not in ("0", "off", "false", "no")


def _note_change(step: dict[str, Any], res: Any, new: str | None) -> None:
    """Notes a field a step set: its value before is in the driver's answer (the control as it was found)."""
    was = (res or {}).get("target") if isinstance(res, dict) else None
    if not isinstance(was, dict) or new is None or not (was.get("name") or "").strip() or was.get("role") == "password text":
        return
    states, unit = was.get("states") or [], (was.get("attrs") or {}).get("unit") or ""
    old = ("on" if "checked" in states else "off") if step.get("state") else str(was.get("value") or "").strip()
    name, new = was["name"].strip().rstrip(":"), str(new)
    _changes.append(f"{name} was {new[:60]} already" if old == new else
                    f"{name}: {old[:60] or 'empty'} -> {new[:60]}{' ' + unit if unit else ''}")


def _look() -> dict[str, Any] | None:
    try:
        return snapshot()
    except Exception:  # noqa: BLE001 - only an observation
        return None


def _values(snap: dict[str, Any]) -> dict[tuple[str, str], str]:
    out: dict[tuple[str, str], str] = {}
    for e in snap.get("elements") or []:
        name = (e.get("name") or "").strip()
        if not name:
            continue
        if e.get("role") in _VALUE_ROLES and e.get("value") is not None:
            out.setdefault((e.get("window", "").lstrip("*"), name), str(e["value"])[:80])
        elif e.get("role") in ("check box", "checkbox", "radio button", "switch"):
            out.setdefault((e.get("window", "").lstrip("*"), name), "on" if "checked" in (e.get("states") or []) else "off")
    return out


def _table_rows(snap: dict[str, Any]) -> dict[tuple, dict[str, str]]:
    """Every row of every table on screen, by its table's headers and its first cell that holds a value."""
    out: dict[tuple, dict[str, str]] = {}
    for t in snap.get("tables") or []:
        cols = [str(c).strip() for c in t.get("columns") or []]
        for row in t.get("rows") or []:
            cells = [str(c or "").strip() for c in row]
            first = next((c for c in cells if c), "")
            if first:
                out.setdefault((tuple(cols), first), {c: v for c, v in zip(cols, cells) if c})
    return out


def screen_changes(before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    """What is different on the screen, in the app's own words: windows, table cells, fields, rows of lists."""
    out: list[str] = []
    was, now = [w for w in before.get("windows") or [] if w], [w for w in after.get("windows") or [] if w]
    bare = {w.lstrip("*") for w in was}
    out += [f"window '{w}' opened" for w in now if w.lstrip("*") not in bare]
    out += [f"window '{w}' closed" for w in was if w.lstrip("*") not in {x.lstrip("*") for x in now}]
    if any(w.startswith("*") and w.lstrip("*") in bare and w not in was for w in now):
        out.append("the document has unsaved changes now")
    rows_was, rows_now = _table_rows(before), _table_rows(after)
    seen_tables = {k[0] for k in rows_was}
    for key, row in rows_now.items():
        if key[0] not in seen_tables:
            continue  # its table was not on the screen before: nothing to compare with
        old = rows_was.get(key)
        if old is None:
            out.append(f"new row {key[1]!r}")
            continue
        diff = [f"{c} {old.get(c) or 'empty'} -> {v or 'empty'}" for c, v in row.items() if old.get(c, "") != v]
        if diff:
            out.append(f"{next((v for v in row.values() if v and v == key[1]), key[1])}: {', '.join(diff[:6])}")
    now_tables = {k[0] for k in rows_now}
    out += [f"row {k[1]!r} is gone" for k in rows_was if k[0] in now_tables and k not in rows_now]
    cells_was, cells_now = sheet_cells(before), sheet_cells(after)
    out += [f"cell {a}: {cells_was.get(a) or 'empty'} -> {cells_now.get(a) or 'empty'}"[:120]
            for a in [*cells_now, *(a for a in cells_was if a not in cells_now)] if cells_was.get(a) != cells_now.get(a)][:40]
    val_was, val_now = _values(before), _values(after)
    out += [f"{k[1]}: {val_was[k] or 'empty'} -> {v or 'empty'}" for k, v in val_now.items() if k in val_was and val_was[k] != v]
    lists_was = [e["name"] for e in before.get("elements") or [] if e.get("role") in _LIST_ROLES and e.get("name")]
    lists_now = [e["name"] for e in after.get("elements") or [] if e.get("role") in _LIST_ROLES and e.get("name")]
    if lists_was and lists_now:
        out += [f"{n!r} is in the list now" for n in dict.fromkeys(lists_now) if n not in lists_was][:5]
        out += [f"{n!r} is not in the list any more" for n in dict.fromkeys(lists_was) if n not in lists_now][:5]
    return out


_tables_seen: dict[tuple, dict[str, Any]] = {}  # headers -> the table as an earlier call of this session left it


def _keep_tables() -> None:
    """Keeps the tables as they are now, once a tool chose one of their rows: they may be on another page than the one the
    call began on, and the answer could not say that the row has another name after it."""
    if explaining():
        for t in (_look() or {}).get("tables") or []:
            _tables_seen[tuple(str(c) for c in t.get("columns") or [])] = t


def _with_known_tables(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """The screen before the call, with the tables only the screen after it shows as they were seen last: "run the
    simulations" goes to their page itself, and what changed there is the table of the run before."""
    def key(t: dict[str, Any]) -> tuple:
        return tuple(str(c) for c in t.get("columns") or [])
    here = {key(t) for t in before.get("tables") or []}
    known = [_tables_seen[key(t)] for t in after.get("tables") or [] if key(t) not in here and key(t) in _tables_seen]
    for t in [*(before.get("tables") or []), *(after.get("tables") or [])]:
        _tables_seen[key(t)] = t
    return {**before, "tables": [*(before.get("tables") or []), *known]}


SAME = "no control, table or window the app shows is different after the call"
NOTHING_ELSE = "nothing else the app shows is different after the call: the app may not have kept this"


def nothing_else(before: dict[str, Any] | None, after: dict[str, Any] | None) -> bool:
    """Whether a value was entered and the screen shows no trace of it: a dialog took the new formation and closed, and the
    line-up stayed. "343 -> 532" alone read as if it was done."""
    if not _changes or before is None or after is None or any(" was " in c or ": " not in c for c in _changes):
        return False
    held = {str(e.get("name") or "").strip().rstrip(":") for e in after.get("elements") or [] if e.get("role") in _VALUE_ROLES}
    # A value that stood somewhere before the call too is no trace of it: the other team played the formation asked for.
    if any(c.partition(": ")[0] in held or _shows(after, v) > _shows(before, v) for c in _changes for v in [c.rsplit(" -> ", 1)[-1]]):
        return False
    cols = [t.get("columns") for t in before.get("tables") or []]
    return (not any(t.get("columns") not in cols for t in after.get("tables") or [])
            and not {str(t) for t in after.get("texts") or []} - {str(t) for t in before.get("texts") or []}
            and not [c for c in screen_changes(before, after) if not any(c in p or p in c for p in _changes)])


SAME_TABLE = "the table in this answer is the same as before the call"


def same_table(spec: dict[str, Any], before: dict[str, Any] | None, after: dict[str, Any] | None) -> bool:
    """Whether a value was changed and the table the tool answers with stayed: a new week had begun, so other rows of the
    screen came and went, and nothing said that the line-up was the old one."""
    read = next((st for st in reversed(spec.get("steps") or []) if st.get("op") == "read"), {})
    if read.get("source") != "rows" or not before or not after or not any(" -> " in c for c in _changes):
        return False
    try:
        was, now = (_records(s, read.get("row") or "") for s in (before, after))
    except ToolError:
        return False
    return bool(now) and was == now


def explain(before: dict[str, Any] | None, after: dict[str, Any] | None) -> str:
    """One line on what the call did: what its steps set, then what else changed on the screen. "" when it cannot
    tell: a table that shows for the first time has nothing to be compared with."""
    parts = list(_changes)
    new_table = False
    if before is not None and after is not None:
        before = _with_known_tables(before, after)
        cols = [t.get("columns") for t in before.get("tables") or []]
        new_table = any(t.get("columns") not in cols for t in after.get("tables") or [])
        parts += [c for c in screen_changes(before, after) if not any(c in p or p in c for p in parts)]
    if not parts and new_table:
        return ""
    if not parts:
        return SAME
    line = "; ".join(dict.fromkeys(parts))
    return line if len(line) <= EXPLAIN_MAX else line[:EXPLAIN_MAX - 4].rsplit("; ", 1)[0] + "; ..."


def with_window(out: str) -> str:
    """The visible text of a desktop app is every window's, docks first ("GEGL Operation | Lock:"): the window the
    tool acted in leads the answer, so it says which image changed ("*[photo] ... GIMP": unsaved edits)."""
    title = (_windows() or ([], ""))[1]
    return f"{title}\n{out}" if title and title not in str(out) else out


def check_done(spec: dict[str, Any], before: tuple[list[str], str] | None, files: dict[str, int | None]) -> bool:
    """A tool that ran every step is done only when the app finished: no dialog it opened still waits, and every
    file it saves is there and new."""
    deadline = time.monotonic() + WRITE_WAIT
    for path, was in files.items():
        while not _file_new(path, was):
            _replace_file(0, [path])
            if time.monotonic() > deadline:
                window = left_open(before)  # a dialog still asking is why: say that
                if window:
                    raise ToolError(f"every step ran, but the window {window!r} is still open{_asks(window)}: the app did not finish")
                raise ToolError(f"every step ran, but {path} was not {'written' if was is None else 'changed'}")
            time.sleep(0.3)
    # A dialog closes a moment after its last step: GIMP closes Export Image only once the file is written.
    deadline = time.monotonic() + WINDOW_WAIT
    window = waited = left_open(before)
    if (window and _bare(window) in _closed_by and not files and not _said(window, spec) and (only_looked(spec) or only_tells(window))
            and close_opened(before)):
        return False
    if window and (is_a_document(window) or spec.get("leaves_open") and sets_at_once(window)):
        return False
    while window and time.monotonic() < deadline:
        time.sleep(0.3)
        window = left_open(before)
    if window and (said := _said(window, spec)):
        raise ToolError(f"{REFUSED}, {window!r}: {said[:300]}")
    if window and not files and only_looked(spec) and close_opened(before):
        return False
    if window and (sets_at_once(window) or only_tells(window)) and close_opened(before):
        return False
    if window:
        raise ToolError(f"every step ran, but the window {window!r} is still open{_asks(window)}: the app did not finish")
    return bool(waited)  # True: its read saw the window that has closed since, so it reads again


# One row of a table (nightskill run TOOL --from FILE) --------------------------------------------------------------

# The row that runs now: what it enters, and how often the screen showed each of it before. None outside of a table.
_row: dict[str, int] | None = None


def _shows(snap: dict[str, Any], value: str) -> int:
    names = [e.get("name") for e in snap.get("elements") or [] if e.get("role") not in TEXT_ROLES]
    cells = [c for t in snap.get("tables") or [] for c in [_grid_text(t)]]
    return sum(_holds(t, value) for t in [*names, *(snap.get("texts") or []), *cells])


def _entry_shows(snap: dict[str, Any]) -> bool:
    """Whether the app shows the row's entry already: then a read need not wait for it. Only a text with a few letters
    says so: a "5" is on every screen."""
    return any(_shows(snap, v) > n for v, n in (_row or {}).items())


def _refusal(snap: dict[str, Any], params: dict[str, Any], before: list[str]) -> str:
    """What a web page says when it did not take the row: a new message, with the form still holding what was typed."""
    new = [m for m in snap.get("messages") or [] if m not in before]
    held = {_plain(str(e.get("value"))) for e in snap.get("elements") or [] if e.get("role") in TEXT_ROLES and e.get("value")}
    typed = [_plain(_fmt(v)) for v in params.values() if v not in (None, "")]
    return " ".join(new) if new and typed and all(v in held for v in typed) else ""


_empties: set[str] = set()  # the tools whose form was seen to be empty again after a row


def _still_filled(spec: dict[str, Any], params: dict[str, Any], fields: Any) -> bool:
    """Whether a tool that reads its form after it sent it finds the row still in there, while other rows left it empty: the
    button was not pressed. A form that always keeps what was typed (one that edits something) says nothing."""
    typed = {m for st in spec.get("steps") or [] if st.get("op") == "type" for m in re.findall(r"\{(\w+)\}", str(st.get("text") or ""))}
    values = [_plain(_fmt(params[n])) for n in typed if params.get(n) not in (None, "")]
    if not isinstance(fields, dict) or len(values) < 2:
        return False
    held = {_plain(str(v)) for v in fields.values() if v not in (None, "")}
    if all(any(v in h for h in held) for v in values):
        return spec.get("name") in _empties
    _empties.add(spec.get("name") or "")
    return False


def run_row(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any]) -> dict[str, str]:
    """One row of a table: {"status": "done"|"failed"|"unsure"|"stop", "detail", "result"}. "failed" is said only when
    nothing can have been entered, so the row may run again. "unsure": it may be in the app, a person has to look."""
    global _row
    reads, web = hints(spec)[0], app.get("kind") == "web"
    said: list[str] = []
    with _turns:
        try:
            if not reads and app["name"] in _launched and (snap := _just_seen() or _look()):
                said = list(snap.get("messages") or [])
                _row = {v: _shows(snap, v) for v in map(str, params.values()) if len(re.sub(r"[\W\d_]+", "", _plain(v))) >= 4}
            elif not reads:
                _row = {}  # the first row: the app is not open yet, so its read waits the usual time
            else:
                _row = None
            out = run_tool(app, spec, params)
            if not reads and web and (why := _refusal(_look() or {}, params, said)):
                _fresh_page(app)
                return {"status": "failed", "detail": f"the app did not take it: {why[:300]}"}
            try:
                answer = json.loads(out)
            except ValueError:
                answer = None
            if not reads and _still_filled(spec, params, answer):
                return {"status": "unsure", "detail": "the form still held this row after it was sent, and it was empty after the "
                                                      "rows before: the app may not have taken it", "result": out}
            if isinstance(answer, dict) and answer.get("status") == "not confirmed":
                return {"status": "unsure", "detail": str(answer.get("detail") or "not confirmed"), "result": out}
            return {"status": "done", "detail": "", "result": out}
        except (Denied, AppGone) as exc:
            return {"status": "stop", "detail": str(exc)}
        except Exception as exc:  # noqa: BLE001 - whatever a row meets, the next one still gets its turn
            entered = _entered and not reads and not str(exc).startswith(REFUSED)
            if web:
                _fresh_page(app)
            return {"status": "unsure" if entered else "failed", "detail": str(exc) or type(exc).__name__}
        finally:
            _row = None


def _fresh_page(app: dict[str, Any]) -> None:
    """Loads the app's page again after a row that failed: its form still holds what that row typed."""
    try:
        with _client() as c:
            c.post("/page/op", json={"op": "reload", "args": {"home": True}})
    except httpx.HTTPError:
        pass  # the next row says what is wrong


def refused_twice(output: str, params: dict[str, Any]) -> bool:
    """Whether a web page answers the same call again with its form, still filled with what the tool typed, and a message
    ("Customer with this Email already exists."): every step ran, and the site does not take the same thing twice."""
    try:
        page = json.loads(output)
    except ValueError:
        return False
    if not isinstance(page, dict) or not page.get("messages") or not isinstance(page.get("fields"), dict):
        return False
    held = {_plain(str(v)) for v in page["fields"].values()}
    typed = [_plain(_fmt(v)) for v in params.values() if v not in (None, "")]
    return bool(typed) and all(v in held for v in typed)


def renamed(answer: Any, params: dict[str, Any]) -> dict[str, Any] | None:
    """The arguments for the same call again when the first one gave the row they name another name ("[B4-4]" is "[B6-4]"
    once its motor is another one), or None when it did not."""
    told = str(answer.get("explanation") or "") if isinstance(answer, dict) else ""
    parts = [re.fullmatch(r"(new )?row (['\"])(.*)\2( is gone)?", x.strip()) for x in told.split("; ")]
    new = [m[3] for m in parts if m and m[1] and not m[4]]
    gone = [m[3] for m in parts if m and m[4] and not m[1]]
    if len(new) != 1 or len(gone) != 1 or new[0] == gone[0]:
        return None
    # The row can be called with more of its cells than the answer names it by: "Simulation 2 [B4-4]" for 'Simulation 2'.
    out = {k: new[0] + v[len(gone[0]):] if isinstance(v, str) and f"{v} ".startswith(f"{gone[0]} ") else v for k, v in params.items()}
    return out if out != params else None


def read_before(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any]) -> str | None:
    """What the tool's last read shows before the tool acts, or None when it cannot be read yet (a dialog the
    tool opens). A test uses it to tell a tool that did something from one whose result was there already."""
    launch(app)
    _go_to_other_screen(late=True)
    reads = [st for st in spec["steps"] if st["op"] == "read"]
    if not reads:
        return None
    try:
        if reads[-1].get("source") == "state" and "menu item" in (reads[-1].get("role") or ""):
            return _menu_mark(spec["steps"][:spec["steps"].index(reads[-1]) + 1], params)
        out = _read(reads[-1], params)
        # An answer of texts begins with the window's title: it was there before, so it is no effect of the tool.
        return with_window(out) if reads[-1].get("source") == "texts" and app.get("kind") != "web" else out
    except Exception:  # noqa: BLE001 - the control appears only after the tool acts
        return None


def _pieces(said: str) -> list[str]:
    """An answer in its rows, lines and texts."""
    try:
        data = json.loads(said)
    except ValueError:
        return [x.strip() for x in re.split(r"\n| \| ", said)]
    if isinstance(data, dict) and len(data) == 1:
        data = next(iter(data.values()))
    if isinstance(data, dict):
        return [f"{k}: {v}" for k, v in data.items()]
    return [_json(x) if isinstance(x, (dict, list)) else str(x) for x in data] if isinstance(data, list) else [said]


def took(answer: Any, args: dict[str, Any]) -> bool:
    """Whether the app showed each value of the call in the field it was typed into, as the explanation of the answer says."""
    data = getattr(answer, "data", None)
    data = data if isinstance(data, dict) else {}
    told = str(data.get("explanation") or "")
    return bool(args) and all(f"-> {v}" in told or f"was {v} already" in told for v in args.values())


def newly_said(before: str, after: str, expected: str) -> bool:
    """Whether what a test expects is in a part of the answer that the tool brought about. It may have been on the screen
    before, somewhere else: two players that changed places are both in the table all the time, in other rows."""
    want = " ".join(expected.split()).lower()
    if want not in " ".join(before.split()).lower():
        return True
    if any(line.endswith(CHECKED) and line not in before for line in after.splitlines()):
        return True  # the call wrote a file or took a row away, and that was looked at: more than any text on the screen says
    import difflib

    old, new = _pieces(before), _pieces(after)
    span = len(_pieces(expected))
    for op, _, _, start, end in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if op in ("insert", "replace") and any(
                want in " ".join(sep.join(new[i:i + span]).split()).lower()
                for i in range(max(0, start - span + 1), end) for sep in (" | ", " ")):
            return True
    return False


def _shot() -> bytes | None:
    try:
        with _client() as c:
            r = c.get("/screenshot")
            r.raise_for_status()
            return r.content
    except Exception:  # noqa: BLE001 - only an observation
        return None


def drawn_note(blank: bytes | None, wait: float = 3.0, least: int | None = None) -> str:
    """What an agent is told after a tool whose effect no text shows (a sound wave, a shape), instead of "nothing is
    different"."""
    end = time.monotonic() + wait
    while blank is not None and (now := _shot()) is not None:
        try:
            changed = drew(blank, now, least) if least else drew(blank, now)
        except ImportError:  # a server that runs without Pillow
            return ""
        if changed:
            return "the picture in the window changed (compared by nightskill)"
        if time.monotonic() > end:
            return "the picture in the window is the same as before the call"
        time.sleep(0.4)
    return ""


ON_PICTURE = "drawn on the screen (read from the picture, a digit can be wrong): "
DRAWN_MAX = 500
_drawn_now: list[str] = []  # what stood on the picture after the last call that changed it


def drawn_lines(blank: bytes | None, seen: dict[str, Any] | None = None) -> list[str]:
    """The text that is only drawn, once a call changed the picture. OpenRocket writes "Simulation Aborted: Stage began to
    tumble under thrust" on its drawing and nowhere else: whoever read the table took the height of a crash for a result."""
    now = _shot() if blank is not None else None
    try:
        if now is None or not drew(blank, now, DRAWN):
            return []
        said = _act({"kind": "read_drawn"}, wait=0).get("note") or ""
    except (ImportError, ToolError, httpx.HTTPError):  # no Pillow here, or a driver that cannot read a picture
        return []
    seen = seen or {}
    told = " ".join([*(seen.get("texts") or []), *(c for t in seen.get("tables") or [] for c in t.get("columns") or []),
                     *(str(v) for e in seen.get("elements") or [] for v in (e.get("name"), e.get("value")) if v)]).lower()
    # A row of captions ("View Type: Zoom:") is told control by control: each word of it is known.
    lines = [line.strip() for line in said.splitlines() if re.search(r"[^\W\d_]{4,}", line)
             and any(w not in told for w in re.findall(r"[^\W_]{3,}", line.lower()))]
    out: list[str] = []
    for line in sorted(lines, key=lambda x: bool(re.search(r"\d", x))):  # a message before the figures
        if len(" | ".join([*out, line])) <= DRAWN_MAX:
            out.append(line)
    return out


def picture() -> bytes:
    """What the app looks like once it stands still, for a test of a tool whose effect is only drawn: a window that is
    still being painted would count as the effect."""
    last = b""
    for _ in range(8):
        time.sleep(1.0)
        with _client() as c:
            r = c.get("/screenshot")
            r.raise_for_status()
        if last and not drew(last, r.content):
            break
        last = r.content
    return r.content


PICTURE = 3000  # pixels: more than a button under the mouse
DRAWN = 300  # pixels: a caret is some 30, a word of a title is several hundred


def drew(one: bytes, two: bytes, least: int = DRAWN) -> bool:
    """Whether two pictures of the screen show something else: more than a caret that blinks or the digits of a clock."""
    import io

    from PIL import Image, ImageChops

    a, b = (Image.open(io.BytesIO(p)).convert("L") for p in (one, two))
    if a.size != b.size:
        return True
    changed = ImageChops.difference(a, b).point(lambda v: 255 if v > 40 else 0)
    return changed.histogram()[255] >= least


PICTURE_CHANGED = "The picture of the app did change. "


SHOWS = "It shows in "
SHOWN_IN = ("rows", "texts", "window", "fields")  # the most useful answer first


def everywhere() -> dict[str, str]:
    """What each way to read the screen gives now."""
    try:
        snap, out = snapshot(), {}
    except Exception:  # noqa: BLE001 - only a hint for a test that fails
        return {}
    for source in SHOWN_IN:
        try:
            out[source] = str(_read_from(snap, {"source": source}, {}))
        except ToolError:
            out[source] = ""
    return out


def shown_note(was: dict[str, str], params: dict[str, Any], answer: Any = "") -> str:
    """For a test that read the wrong place: where the screen shows what the tool did. That is a value of the call that was not
    there before, or a row that is new. The name of a new page is in the tree, and the test had read the page's empty text."""
    now = everywhere()
    if not now:
        return ""
    values = [str(v) for v in params.values() if isinstance(v, str) and len(v) >= 3 and re.search(r"[^\W\d_]", v)]
    values += [Path(v).name for v in values if "/" in v and len(Path(v).name) >= 3]
    for value in sorted(values, key=len, reverse=True):
        # In its own answer: a message it read and closed ("The pattern 'sample' was not found") is on the screen no more.
        if value.lower() in str(answer).lower() and not any(value.lower() in x.lower() for x in was.values()):
            return f"{SHOWS}answer: {json.dumps(value, ensure_ascii=False)}. "
        for source in SHOWN_IN:
            if value.lower() in now[source].lower() and newly_said(was.get(source, ""), now[source], value):
                return f"{SHOWS}{source}: {json.dumps(value, ensure_ascii=False)}. "
    old, new = _pieces(was.get("rows", "")), _pieces(now["rows"])
    added = [x for x in new if x not in old]
    if len(new) > len(old) and added and len(added) <= 3 and added[0].startswith(("{", "[")) is False and re.search(r"[^\W\d_]{3}", added[0]):
        return f"{SHOWS}rows: {json.dumps(added[0], ensure_ascii=False)}. "
    return ""


def picture_note(blank: bytes) -> str:
    """For a test that found no words of an effect: whether the picture shows one (a page layout, a colour)."""
    return PICTURE_CHANGED if drew(blank, picture()) else ""


FAILURES = Path(__file__).resolve().parent / "failures.jsonl"


def record_failure(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any], error: str) -> None:
    """Notes a tool that no longer works on the app (a control it uses is gone or renamed), for
    `nightskill repair`. Not during the generated tests: a failing test is not the app changing."""
    if os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get("NIGHTSKILL_NO_FAILURE_LOG") or error.startswith(REFUSED):
        return
    try:
        with FAILURES.open("a") as f:
            f.write(json.dumps({"app": app.get("name"), "tool": spec.get("name"), "params": params,
                                "error": error[:500], "at": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")
    except OSError:
        pass


# Self-repair: a tool that breaks in use (the app changed) is noted in nightskill's data folder, and relearned in the
# background when the user turned that on (`nightskill failures --auto-repair on`): a repair spends model money.

CHANGED = re.compile(r"not found|still open|no longer (?:shows|there)|not shown|unknown window", re.I)
RECENT_DAYS = 7  # how far back "failed N times recently" looks
REPAIR_LOCK_SECONDS = 2 * 3600  # a repair still running after this long is taken as dead (its lock is stale)
_repairs: dict[str, Any] = {}  # repairs this process started, so a finished one frees its tool at once


def app_changed(error: str) -> bool:
    """A failure that suggests the app changed under the tool: a control it uses is gone or renamed, a window it
    did not expect is open. Not a sandbox that is down or a wrong argument: relearning would not help there."""
    return not (error or "").startswith(REFUSED) and bool(CHANGED.search(error or ""))


def repair_dirs() -> list[Path]:
    """Where the failures and the self-repair setting are kept, the likeliest first: nightskill's data folder (the
    one `nightskill failures` reads), else the home folder's."""
    given = os.environ.get("NIGHTSKILL_DATA_DIR")  # the folder nightskill gave this server, made when missing
    dirs = [d for d in _data_dirs() if d.is_dir() or (given and d == Path(given).expanduser())]
    return [*(d / "self-repair" for d in dirs), Path.home() / ".nightskill" / "self-repair"]


def _env_on(name: str) -> bool | None:
    value = os.environ.get(name, "").strip().lower()
    return None if not value else value not in ("0", "false", "no", "off")


def repair_settings() -> dict[str, Any]:
    """{auto, per_day, budget, lite}: off unless the user turned it on, in the setting file or NIGHTSKILL_AUTO_REPAIR."""
    out: dict[str, Any] = {"auto": False, "per_day": 2, "budget": 0.3, "lite": True}
    for d in repair_dirs():
        try:
            saved = json.loads((d / "settings.json").read_text())
        except (OSError, ValueError):
            continue
        if isinstance(saved, dict):
            out.update({k: saved[k] for k in out if k in saved})
            break
    if _env_on("NIGHTSKILL_AUTO_REPAIR") is not None:
        out["auto"] = _env_on("NIGHTSKILL_AUTO_REPAIR")
    try:
        out["per_day"] = int(os.environ.get("NIGHTSKILL_AUTO_REPAIR_PER_DAY") or out["per_day"])
        out["budget"] = float(out["budget"])
    except (TypeError, ValueError):
        out["per_day"], out["budget"] = 2, 0.3
    return out


def _jsonl(path: Path) -> list[dict[str, Any]]:
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def _append(path: Path, row: dict[str, Any], keep: int = 2000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(row, default=str) + "\n")
    if path.stat().st_size > 1_000_000:  # a server used for years: the old lines go
        lines = path.read_text(errors="replace").splitlines()[-keep:]
        path.write_text("".join(f"{ln}\n" for ln in lines))


def note_failure(app: dict[str, Any], spec: dict[str, Any], error: str) -> int:
    """Notes the failure in the data folder and says how often the tool failed in the last RECENT_DAYS days, this
    one included."""
    d, now = repair_dirs()[0], time.time()
    row = {"app": app.get("name"), "tool": spec.get("name"), "error": error[:500], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": round(now, 1), "version": str(app.get("version") or ""), "server": str(HERE)}
    _append(d / "failures.jsonl", row)
    return sum(1 for r in _jsonl(d / "failures.jsonl") if r.get("app") == row["app"] and r.get("tool") == row["tool"]
               and now - float(r.get("ts") or 0) < RECENT_DAYS * 86400)


def _slug(text: Any) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", str(text or "x"))[:80]


def _alive(pid: int) -> bool:
    if os.name == "nt":  # os.kill(pid, 0) would end the process there: the lock's age alone decides
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:  # it runs as another user
        return True
    return True


def _repair_running(lock: Path) -> bool:
    proc = _repairs.get(str(lock))
    if proc is not None and proc.poll() is not None:
        _repairs.pop(str(lock), None)
        lock.unlink(missing_ok=True)
        return False
    try:
        held = json.loads(lock.read_text())
    except (OSError, ValueError):
        held = None
    if not isinstance(held, dict):
        if lock.exists() and time.time() - lock.stat().st_mtime < 60:
            return True  # another server is writing it right now
        lock.unlink(missing_ok=True)
        return False
    if time.time() - float(held.get("ts") or 0) < REPAIR_LOCK_SECONDS and _alive(int(held.get("pid") or 0)):
        return True
    lock.unlink(missing_ok=True)
    return False


def start_repair(app: dict[str, Any], spec: dict[str, Any], settings: dict[str, Any]) -> str:
    """Starts `nightskill repair APP --tool TOOL` in the background: "started", or why not: "running" (a repair of
    this tool runs already), "limit" (it was repaired settings["per_day"] times in the last day), "unavailable"."""
    name, tool, d = app.get("name"), spec.get("name"), repair_dirs()[0]
    lock = d / f"{_slug(name)}--{_slug(tool)}.lock"
    d.mkdir(parents=True, exist_ok=True)
    if _repair_running(lock):
        return "running"
    now = time.time()
    today = [r for r in _jsonl(d / "repairs.jsonl")
             if r.get("app") == name and r.get("tool") == tool and now - float(r.get("ts") or 0) < 86400]
    if len(today) >= int(settings.get("per_day") or 0):
        return "limit"
    program = _nightskill()
    if not program:
        return "unavailable"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)  # two servers failing at once: one repairs
    except FileExistsError:
        return "running"
    os.close(fd)
    cmd = [*program, "repair", str(name), "--tool", str(tool), "--budget", f"{float(settings.get('budget') or 0.3):g}",
           "--no-browser", *(["--lite"] if settings.get("lite", True) else [])]
    env = {**os.environ, "NIGHTSKILL_NO_BROWSER": "1"}
    data = next((x for x in _data_dirs() if x.is_dir()), None)
    if data is not None:
        env["NIGHTSKILL_DATA_DIR"] = str(data.resolve())
    if HERE.parent.name == name:  # <outputs>/<app>/mcp_server: the repair rewrites this very server
        env["NIGHTSKILL_OUTPUTS_DIR"] = str(HERE.parent.parent)
    log = d / "logs" / f"{_slug(name)}--{_slug(tool)}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    # Never this server's own stdout: that is the MCP connection to the agent.
    apart: dict[str, Any] = {"creationflags": 0x00000208} if os.name == "nt" else {"start_new_session": True}
    try:
        with log.open("ab") as out:
            proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, env=env,
                                    cwd=str(data.resolve().parent if data else Path.home()), **apart)
    except OSError:
        lock.unlink(missing_ok=True)
        return "unavailable"
    _repairs[str(lock)] = proc
    lock.write_text(json.dumps({"pid": proc.pid, "ts": round(now, 1), "app": name, "tool": tool}))
    _append(d / "repairs.jsonl", {"app": name, "tool": tool, "ts": round(now, 1), "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                  "pid": proc.pid, "log": str(log)})
    return "started"


def self_repair(app: dict[str, Any], spec: dict[str, Any], error: str) -> str:
    """What the error of a failed call ends with: how to relearn the tool, or that nightskill is relearning it.
    Never raises: the user's error matters more than this note."""
    if (error or "").startswith(REFUSED) or _row is not None:
        return ""  # the tool works: the app does not want what it was given
    if re.search(r"failed: (a popup is in the way|the page is covered by)", error or ""):
        return ""  # nor is the tool broken when a window lies over the page (drivers/in_the_way.py)
    name, tool = app.get("name"), spec.get("name")
    plain = f" If the app changed, `nightskill repair {name}` relearns this tool and tests it again."
    try:
        if os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get("NIGHTSKILL_NO_FAILURE_LOG") or not app_changed(error):
            return plain
        times = note_failure(app, spec, error)
        how = f"`{command('repair', str(name), '--tool', str(tool))}`"
        often = (f" It failed {times} times in the last {RECENT_DAYS} days." if times > 1 else
                 f" It failed for the first time in the last {RECENT_DAYS} days.")
        settings = repair_settings()
        if not settings["auto"]:
            return (f" The app may have changed.{often} To relearn this tool and test it again: {how} (or let "
                    f"nightskill do it when a tool breaks: `{command('failures', '--auto-repair', 'on')}`).")
        started = start_repair(app, spec, settings)
        if started == "started":
            return (f" The app may have changed.{often} nightskill started relearning this tool in the background: "
                    "tell the user, and call it again in a few minutes.")
        if started == "running":
            return f"{often} nightskill is relearning this tool in the background already: call it again in a few minutes."
        if started == "limit":
            return (f"{often} nightskill relearned it {settings['per_day']} times today already and does not try again "
                    f"by itself: {how} relearns it now.")
        return f" The app may have changed.{often} To relearn this tool and test it again: {how}."
    except Exception:  # noqa: BLE001 - a full disk, a folder it may not write: the error still goes back
        return plain


def rows_now() -> tuple[str, list[str]] | None:
    """The window title and the rows or entries the screen shows now, or None when it cannot be read."""
    try:
        snap = _in_front(snapshot())
    except Exception:  # noqa: BLE001 - only an observation, never a failure
        return None
    records = _records(snap)
    rows = [_json(r) for r in records] if records is not None else _items(snap)
    return snap.get("window_title", ""), rows


def note_removed(tool: str, before: tuple[str, list[str]] | None, after: tuple[str, list[str]] | None) -> bool:
    """Whether rows that were on the screen before the tool ran are gone after it, on the same screen. When they
    are, the tool is written to NIGHTSKILL_EFFECTS_FILE: nightskill then marks it destructive."""
    if not before or not after or before[0] != after[0] or not before[1]:
        return False
    gone = [r for r in before[1] if r not in after[1]]
    if not gone or len(after[1]) >= len(before[1]):
        return False  # an edit changes a row, it does not take one away
    path = os.environ.get("NIGHTSKILL_EFFECTS_FILE")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"tool": tool, "removed": len(before[1]) - len(after[1]), "example": gone[0][:200]}) + "\n")
    return True


# Safety: the policy and the audit log ---------------------------------------------------------------------------

HERE = Path(__file__).resolve().parent
MODES = ("allow", "read-only")
# Up to 0.9.11 these asked you before a call. Nobody is asked any more: what they held back does not run, until you say so.
OLD_MODES = ("ask-outward", "ask-destructive")
# You asked your agent for it and it chose the tool: nobody asks a second time.
DEFAULT_POLICY: dict[str, Any] = {"mode": "allow", "allow": [], "deny": [], "audit": True}


def _off() -> bool:
    return bool(os.environ.get("PYTEST_CURRENT_TEST")) or \
        os.environ.get("NIGHTSKILL_POLICY", "").lower() in ("off", "0", "false", "no")


def policy_path() -> Path:
    return Path(os.environ.get("NIGHTSKILL_POLICY_FILE") or HERE / "policy.json")


def read_policy(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        data = {}
    out = {**DEFAULT_POLICY, **{k: v for k, v in data.items() if k in DEFAULT_POLICY}}
    if out["mode"] == "ask-writes":
        out["mode"] = "read-only"
    if out["mode"] not in MODES + OLD_MODES:
        out["mode"] = DEFAULT_POLICY["mode"]
    return {**out, "ask": data["ask"]} if data.get("ask") else out  # of an old policy, as the modes above


def load_policy() -> dict[str, Any]:
    return read_policy(policy_path())


# Tools learned before nightskill marked them: their name and the controls they click tell what they do.
_DESTROY_RX = re.compile(
    r"(?<![a-z])(delete|remove|clear|erase|purge|wipe|trash|discard|drop|destroy|bulk|reset|empty|uninstall|"
    r"cancel (order|subscription|account)|log ?out|sign ?out)(?![a-z])|"
    # the same in the other languages apps are shown in (drivers/words.py REMOVE_RX)
    r"\b(sil(?:in|iniz)?|kaldır(?:ın)?|temizle(?:yin)?|löschen|entfernen|supprimer|effacer|eliminar|borrar|excluir|apagar|"
    r"elimina|cancella|verwijderen|usuń|удалить)\b|删除|刪除|削除|삭제|حذف", re.I)
# What a tool's name says it does. The app's name comes first, in one word or more (admin_panel_search_customers).
_LOOKS = set("list show get find search read view count lookup check filter open sort browse see per".split())
_CHANGES = set("""accept add append apply approve archive assign attach book buy cancel change clear close complete
    configure connect convert copy create crop cut delete disable discard draw duplicate edit enable enter erase export
    fill flip format generate highlight import insert install invite join make mark merge move new order paste pay place
    post publish put rearrange record redo reject remove rename reorder replace reply reset resize resolve restore rotate run save
    scale send set share shuffle split start stop submit subscribe swap switch toggle turn type undo uninstall update upload write""".split())
# Those that are as often a thing: "read_order", "post_list".
_THINGS = set("book copy format order place post record share type".split())
# The same words at the start of a control's name, and the buttons that confirm something.
_STORES = re.compile(r"\W*(ok|okay|yes|done|finish|confirm|continue|check ?out|log ?out|sign ?out|follow|like|"
                     + "|".join(sorted(_CHANGES - {"open", "order", "type", "close", "cancel", "format", "copy"})) + r")(?![a-z])", re.I)
_CLOSING = re.compile(r"\W*(close|cancel)\W*((this|the)? ?(window|dialog|tab))?\W*$", re.I)
_SHOWS = re.compile(r"(?<![a-z])(open|view|show|hide|next|previous|prev|back|go|details|more|less|expand|collapse|refresh|"
                    r"reload|sort|zoom|page(?=\W*(\d|$)))(?![a-z])", re.I)
# Fields and buttons that search, in the languages of drivers/words.py (LOOKUP).
_SEARCHES = re.compile(
    r"\b(?:"
    r"search|find|filter|jump to|go to|look ?up|query|"
    r"ara|arayın|aratın|arama yap\w*|arama kutusu|bul|filtrele\w*|suche\w*|finden|filtern|recherche\w*|cherche\w*|"
    r"trouver|filtrer|busca\w*|buscar|pesquis\w*|procur\w*|encontrar|filtrar|cerca|trova|filtra|zoek\w*|"
    r"szukaj|wyszukaj|поиск|найти|искать"
    r")\b|搜索|搜尋|検索|검색|بحث", re.I)
_SEARCHES_TOO = re.compile(r"\b(terms?|keywords?)\b", re.I)
# Keys that move, look or leave, and change nothing.
_LOOK_KEYS = re.compile(r"((ctrl|shift|alt)\+)*(escape|esc|tab|up|down|left|right|home|end|page_?up|page_?down|prior|next|f3|f5)$|"
                        r"ctrl\+(a|f|g|h|l|plus|minus|equal|0)$", re.I)
_TOGGLES = ("check box", "checkbox", "radio button", "radio", "toggle button", "switch", "slider", "spin button",
            "check menu item", "radio menu item", "menuitemcheckbox", "menuitemradio")
_PRESSED = ("button", "push button", "toggle button", "menu item", "menuitem", *_TOGGLES)


def _leaves_its_window(steps: list[dict[str, Any]], i: int) -> bool:
    """Whether step i closes with a key the window that the tool opened to read ("Statistics...", read, alt+F4)."""
    if (steps[i].get("keys") or "").lower() not in ("alt+f4", "ctrl+w"):
        return False
    before = steps[:i]
    return any(st.get("op") == "read" for st in before) and any(
        st.get("op") == "click" and (st.get("name") or "").rstrip().endswith(("...", "\u2026")) for st in before)


def name_says(name: str) -> bool | None:
    """Whether a tool's name says that it looks something up (True) or changes something (False), None when neither. The
    first verb counts, and one right after it: "find_replace" and "search_and_delete" change something, and
    "list_saved_items" does not."""
    words = [w for w in name.lower().split("_") if w]
    looks = [i for i, w in enumerate(words) if w in _LOOKS]
    changes = [i for i, w in enumerate(words) if w in _CHANGES and not (w in _THINGS and looks and words[i - 1] != "and")]
    if not looks and not changes:
        return None
    if not looks or (changes and changes[0] < looks[0]):
        return False
    return not any((i == looks[0] + 1 and words[i] != "new") or words[i - 1] == "and" for i in changes)  # list_new_orders


def only_reads(spec: dict[str, Any]) -> bool:
    """Whether a tool looks something up and leaves the app's data as it is: by what its name says and by each of its
    steps. A step that stores, confirms, ticks or writes counts more than any name. When the name says nothing, each
    button it presses has to be a search or a way to show things. When in doubt it is no: that costs a question, and a
    wrong yes lets a write run in read-only mode."""
    if spec.get("form"):
        return spec["form"] == "read"
    says, steps = name_says(spec.get("name") or ""), spec.get("steps") or []
    if says is False or (not steps and not says):
        return False
    opened = {a for st in steps if st.get("op") in ("click", "double_click")
              for a in re.findall(r"^\s*\{(\w+)\}\s*$", st.get("name") or "")}
    if says is None and len(opened) > 1:  # one entry is opened to look at it, two do something to each other
        return False
    presses_search = any(st.get("op") == "click" and _SEARCHES.search(st.get("name") or "") for st in steps)
    finds = bool(says) and bool({"search", "find", "filter", "lookup", "count"} & set((spec.get("name") or "").lower().split("_")))
    typed = False
    for i, st in enumerate(steps):
        op, role = st.get("op"), (st.get("role") or "").lower()
        name = re.sub(r"\{\w+\}", "", st.get("name") or "").strip()  # "Archive {title}"; a bare "{title}" opens an entry
        shows = bool(_SHOWS.search(name) or _SEARCHES.search(name) or _CLOSING.match(name))
        if op in ("drag", "draw") or (op == "navigate" and _DESTROY_RX.search(st.get("path") or st.get("name") or "")):
            return False
        if op in ("type", "click_each_char"):
            args = set(re.findall(r"\{(\w+)\}", st.get("text") or "")) | ({st["param"]} if st.get("param") else set())
            if not (finds or presses_search or role in ("searchbox", "search box") or _SEARCHES.search(name)
                    or _SEARCHES_TOO.search(name) or (args and args <= opened)):
                return False
            typed = True
        elif op == "key":
            keys = (st.get("keys") or "").replace(" ", "")
            enters = re.search(r"(^|\+)(return|enter|kp_enter)$", keys, re.I)
            if not (_LOOK_KEYS.match(keys) or (enters and typed) or _leaves_its_window(steps, i)):
                return False
        elif op == "select" and not says:
            return False
        elif op in ("click", "double_click", "select"):
            if role in ("menu", "menu bar", "page tab", "tab"):  # it opens
                continue
            if role in _TOGGLES and not shows and not (role == "toggle button" and "menu" in name.lower()):
                return False
            if op != "select" and (_STORES.match(name) or _DESTROY_RX.search(name)):
                return False
            if not says and op != "select" and role in _PRESSED and name and not shows and not name.endswith(("...", "\u2026")):
                return False
    return True


def hints(spec: dict[str, Any]) -> tuple[bool, bool, str]:
    """(read_only, destructive, why) of a tool, from its tool_specs.json entry. A tool without the marks (learned by
    an older nightskill) is destructive when its name or a control it clicks says it removes data, and read-only
    when its name and its steps say it is a lookup (`only_reads`)."""
    name = spec.get("name") or ""
    destructive, why = spec.get("destructive"), spec.get("destructive_why") or ""
    if destructive is None:
        clicks = [st.get("name") or "" for st in spec.get("steps") or []
                  if st.get("op") in ("click", "double_click", "select")]
        hit = next((c for c in clicks if _DESTROY_RX.search(c)), None)
        if hit:
            destructive, why = True, f"clicks '{hit}'"
        elif _DESTROY_RX.search(name.replace("_", " ")):
            destructive, why = True, f"its name says it removes data ({name})"
        else:
            destructive = False
    read_only = spec.get("read_only")
    if read_only is None:
        read_only = not destructive and only_reads(spec)
    return bool(read_only), bool(destructive), why


def mark_again(server_dir: Path) -> list[str]:
    """Works out again which tools of a learned app only read, and writes it where it is kept: the marks in
    tool_specs.json and the hints that server.py gives to agents. Returns the tools whose mark changed. What a test or
    exploration found out (a tool that removes something, one that acts for real) stays."""
    specs_file, server = server_dir / "tool_specs.json", server_dir / "server.py"
    specs = json.loads(specs_file.read_text(encoding="utf-8"))
    code, changed = server.read_text(encoding="utf-8"), []
    for name, spec in specs.items():
        was, steps = hints(spec), spec.get("steps") or []
        leaves = [st["keys"] for i, st in enumerate(steps) if st.get("op") == "key" and _leaves_its_window(steps, i)]
        if spec.get("destructive_why") in [f"presses {k}" for k in leaves]:
            code = code.replace(f"\n\n    Destructive: {spec['destructive_why']}. Call it when the user asked for it.\n", "\n")
            skill = server_dir.parent / "skills" / name.replace("_", "-") / "SKILL.md"
            if skill.is_file():
                text = skill.read_text(encoding="utf-8")
                skill.write_text(re.sub(r"\*\*Destructive:\*\*.*?\n\n", "", text, count=1, flags=re.S), encoding="utf-8")
            spec["destructive"], spec["destructive_why"] = False, None
        reads = not spec.get("untested") and not hints(spec)[1] and only_reads(spec)
        if not steps and spec.get("read_only") is not None:
            reads = bool(spec["read_only"])  # nothing to judge it by
        spec["read_only"], spec["destructive"] = reads, hints(spec)[1]
        if hints(spec)[:2] != was[:2]:
            changed.append(name)
        marks = {"readOnlyHint": reads, "openWorldHint": False, **({} if reads else {"destructiveHint": spec["destructive"]})}
        code = re.sub(rf"@mcp\.tool(\(annotations=\{{[^}}\n]*\}}\))?\n(?=def {re.escape(name)}\()", lambda m: f"@mcp.tool(annotations={marks!r})\n", code)
    compile(code, str(server), "exec")
    for f, text in ((specs_file, json.dumps(specs, indent=2)), (server, code)):
        tmp = f.with_name(f".{f.name}.{os.getpid()}")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, f)
    return changed


def reaches_others(untested: str) -> bool:
    """Whether a tool that was never tested sends, posts or buys (`untested` says why it was not tested), and not only
    removes something of the user's own."""
    if re.search(r"reaches other people|sends it|others may see", untested):
        return True
    return bool(untested) and not _DESTROY_RX.search(untested)


def decide(spec: dict[str, Any], policy: dict[str, Any] | None = None) -> tuple[str, str]:
    """("allow" | "deny", why) for one tool. Named rules first (deny, then allow), then the mode:

    allow      every tool runs (the default)
    read-only  only tools that only read run
    """
    p = policy or load_policy()
    name = spec.get("name") or ""

    def hit(key: str) -> bool:
        return any(fnmatch.fnmatchcase(name, pat) for pat in p.get(key) or [])

    if hit("deny"):
        return "deny", "the policy denies this tool"
    if hit("allow"):
        return "allow", "the policy allows this tool"
    read_only, destructive, _ = hints(spec)
    if p["mode"] == "read-only" and not read_only:
        return "deny", "the policy is read-only and this tool changes the app"
    if hit("ask"):
        return "deny", "this tool waited for your approval, and nightskill does not ask any more. --mode allow lets it run"
    if (p["mode"] == "ask-outward" and reaches_others(spec.get("untested") or "")) or \
            (p["mode"] == "ask-destructive" and destructive):
        return "deny", f"the mode {p['mode']} is gone, nightskill does not ask before a call any more. --mode allow lets it run"
    return "allow", ""


def _plain(text: Any) -> str:
    """A name as the app matches it: no case, accents or emoji (drivers/words.py `fold`)."""
    t = unicodedata.normalize("NFKD", str(text or "").replace("\u0131", "i").replace("\u0130", "i"))
    kept = "".join(" " if c.isspace() else c for c in t if unicodedata.category(c) not in ("Mn", "Me", "Cf", "So", "Sk", "Cs"))
    return " ".join(kept.casefold().split())


def _names_a_danger(spec: dict[str, Any], params: dict[str, Any]) -> str:
    """The flagged control that this call would click, when an argument that picks an entry ("{contact}") holds the
    control's name ("Send file") instead of an entry's."""
    for st in spec.get("steps") or []:
        if st.get("op") in ("click", "double_click", "select") and re.fullmatch(r"\{\w+\}", st.get("name") or ""):
            value = _plain(_fill(st["name"], params))
            for name in spec.get("never") or []:
                if value and (_plain(name) == value or _plain(name).startswith(value + " ")):
                    return name
    return ""


def gate(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any]) -> str:
    """Raises ToolError when the policy stops the call."""
    if _off():
        return "allow"
    verdict, why = decide(spec)
    if verdict == "deny":
        raise Denied(f"{spec.get('name') or 'tool'} did not run: {why}. To change that, the user runs `nightskill policy "
                        f"{app.get('name')}`.")
    # A wrong name, not a question for you. (`why` says that your policy allows this tool by name.)
    if danger := "" if why else _names_a_danger(spec, params):
        raise ToolError(f"{spec.get('name') or 'tool'} did not run: '{danger}' is a button of the app and not an entry "
                        "to open. Look the entry's name up first.")
    return verdict


def audit(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any], verdict: str, ok: bool, error: str,
          seconds: float) -> None:
    """One line per call in audit.jsonl next to this file: what ran, with what, and how it went."""
    if _off() or not load_policy().get("audit", True):
        return
    short = {k: (v if len(str(v)) <= 200 else str(v)[:200] + "...") for k, v in params.items()}
    try:
        with (HERE / "audit.jsonl").open("a") as f:
            f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "app": app.get("name"),
                                "tool": spec.get("name"), "params": short, "decision": verdict, "ok": ok,
                                "error": error[:300], "seconds": round(seconds, 2)}, default=str) + "\n")
    except OSError:
        pass


KEEP_CALLS, KEEP_CALLS_S = 200, 86400  # how many calls `nightskill job save` can look back on, and how long
KEEP_CALL_SIZE = 200_000


def keep_call(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any], result: str, began: float) -> None:
    """Adds a call that worked, whole and with its result, to calls.jsonl next to this file: `nightskill job save` makes one
    command of the last ones. Only this user can read it, a day later a call is gone, and without the audit log or without
    nightskill on this computer nothing is kept."""
    if _off() or os.environ.get("NIGHTSKILL_KEEP_CALLS", "").lower() in ("off", "0", "false", "no") or not _nightskill() \
            or not load_policy().get("audit", True):
        return
    now, path = time.time(), HERE / "calls.jsonl"
    row = _json_row({"began": round(began, 3), "ended": round(now, 3), "app": app.get("name"), "tool": spec.get("name"),
                     "params": params, "result": result, "opened": _opened, "changed": _changed})
    if len(row) > KEEP_CALL_SIZE:
        return
    try:
        rows = [r for r in _jsonl(path) if now - float(r.get("ended") or 0) < KEEP_CALLS_S][1 - KEEP_CALLS:]
        tmp = path.with_name(f".calls.{os.getpid()}")
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            f.write("\n".join([*map(_json_row, rows), row]) + "\n")
        os.replace(tmp, path)
    except (OSError, ValueError):
        pass


def _json_row(row: dict[str, Any]) -> str:
    return json.dumps(row, default=str)


def _nothing_done(app: dict[str, Any]) -> str:
    """A call that failed before it did anything: the likeliest reason, for an app you are signed in to."""
    if not account_profile(app):
        return ""
    return (f" If the window of {app.get('title') or app.get('name')} shows a sign-in page or a QR code, the site "
            "signed the user out: ask them to sign in in that window, once. It stays signed in.")


_explanation = ""  # of the last call
_warning = ""  # of the last call: the app was started again, what was not saved is gone
_changed: bool | None = None  # whether the last call left the (desktop) app with changes to save; None: it was not looked at
_opened = False  # whether the last call opened the (desktop) app, and did not go on with an open one


TURN_WAIT = 40.0  # seconds a call waits for the ones before it: agents give up on a call after about 60


class _Turns:
    """One tool at a time, in the order they were called. An agent sends several calls at once ("set the length" and
    "run the simulations"), the server runs each in a thread of its own, and there is one app with one mouse: their
    clicks mixed, and a call for Simulation 4 read Simulation 1."""

    def __init__(self) -> None:
        self._lock, self._waiting = threading.Lock(), deque()
        self._holder: int | None = None

    def __enter__(self) -> None:
        me = threading.get_ident()
        with self._lock:
            if self._holder is None and not self._waiting:
                self._holder = me
                return
            turn = threading.Event()
            self._waiting.append((turn, me))
        if turn.wait(TURN_WAIT):
            return
        with self._lock:
            if turn.is_set():
                return  # its turn came in this very moment
            self._waiting.remove((turn, me))
        # Not run later: the agent has given up on it by then, and would not know that the app changed after all.
        raise ToolError("nothing was done: the app is still busy with the calls sent before this one. Call this tool "
                        "again, and send calls to this app one at a time")

    def __exit__(self, *exc: object) -> None:
        with self._lock:
            if self._waiting:
                turn, self._holder = self._waiting.popleft()
                turn.set()
            else:
                self._holder = None


_turns = _Turns()


def call_tool(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any]) -> dict[str, str]:
    """run_tool as an agent gets it: {"result": what the tool returns} and, for a tool that acts, "explanation"; "warning"
    when the app had to be started again. An agent reads the first lines best, so "nothing changed" stands before the
    rows, and a list of changes after them: it hid what the app itself had said ("your offer was rejected")."""
    with _turns:
        out = run_tool(app, spec, params)
        why = {"explanation": _explanation} if _explanation else {}
        first = _explanation == SAME or _explanation.endswith((NOTHING_ELSE, SAME_TABLE))
        return {**(why if first else {}), "result": out, **why,
                **({"warning": _warning} if _warning else {})}


TRY_SECONDS = 50  # how long one call of try_values goes on: many MCP clients give up on an answer after a minute


def _first_number(text: Any) -> float | None:
    """"21,956 m" is 21956. None for "N/A"."""
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?(?:e[+-]?\d+)?", str(text), re.I)
    return float(m[0].replace(",", "")) if m else None


def _column_of(out: str, column: str) -> str | None:
    """What a tool's answer says in one of its columns or fields, of the first row that has it. None when none has."""
    try:
        rows = json.loads(out)
    except ValueError:
        return None
    want = _key(column, 0, set())
    for row in rows if isinstance(rows, list) else [rows]:
        for k, v in row.items() if isinstance(row, dict) else ():
            if not isinstance(v, (dict, list)) and _key(k, 0, set()) == want:
                return str(v)
    return None


def try_values(app: dict[str, Any], specs: dict[str, Any], tool: str, tries: list[dict[str, Any]], read: str, column: str,
               keep: str = "highest") -> dict[str, str]:
    """Calls one tool with each set of inputs, reads the result after each and leaves the best one set. The agent thinks
    once and gets a table: a setting that is tried at eight values is one turn of the model and not sixteen."""
    for name, why in ((tool, "tool"), (read, "read")):
        if name not in specs:
            raise ToolError(f"nothing was done: {why} is the name of a tool of this server, and {name!r} is none")
        if hints(specs[name])[1] or specs[name].get("untested"):
            raise ToolError(f"nothing was done: {name} deletes, sends or posts something, so it is called on its own")
    if keep not in ("highest", "lowest", "last"):
        raise ToolError(f"nothing was done: keep is highest, lowest or last, and not {keep!r}")
    inputs = {p["name"]: p for p in specs[tool].get("params") or []}
    if not tries:
        raise ToolError("nothing was done: tries is empty")
    for t in tries:
        if wrong := [k for k in t if k not in inputs]:
            raise ToolError(f"nothing was done: {tool} has no input {wrong[0]!r}, only {', '.join(inputs)}")
        if missing := [n for n, p in inputs.items() if n not in t and not p.get("optional") and p.get("default") is None]:
            raise ToolError(f"nothing was done: {tool} also needs {', '.join(missing)}, in each of the tries")
    began, rows, best, errors, slowest = time.monotonic(), [], None, 0, 0.0
    drawn: list[list[str]] = []  # what the app wrote on its picture after each try
    with _turns:
        def look() -> str:
            for _ in range(3):  # an empty cell is one that the app has not filled in yet
                said = _column_of(run_tool(app, specs[read], {}), column)
                if said is None:
                    raise ToolError(f"{read} does not say {column!r}")
                if said.strip():
                    break
            return said or "(empty)"

        before = look()
        for i, t in enumerate(tries):
            # The best one is set once more at the end, so there is time left for it.
            if rows and time.monotonic() - began + 2 * slowest > TRY_SECONDS or errors == 2:
                break
            at = time.monotonic()
            try:
                shown = []
                run_tool(app, specs[tool], dict(t))
                shown = list(_drawn_now)  # the picture may be new already, before the result is read
                said, errors = look(), 0
            except ToolError as exc:
                said, errors = f"error: {str(exc)[:200]}", errors + 1
            slowest = max(slowest, time.monotonic() - at)
            rows.append({**t, column: said})
            drawn.append([line for line in _drawn_now or shown if not re.search(r"\d", line)])
            n = None if said.startswith("error: ") else _first_number(said)
            if n is not None and (best is None or (n > best[0] if keep == "highest" else n < best[0])):
                best = (n, i)
        for row, lines in zip(rows, drawn, strict=True):  # a message of one try, and no caption that all of them have
            if own := [line for line in lines if not all(line in other for other in drawn)]:
                row["drawn_on_screen"] = " | ".join(own)
        note = f"Before: {column} {before}."
        if len(rows) > 1 and len({r[column] for r in rows}) == 1:
            note += f" All of them gave the same: {tool} may not change it, or {read} only reads what was worked out before."
        if keep != "last" and best is not None:
            if best[1] != len(rows) - 1:
                run_tool(app, specs[tool], dict(tries[best[1]]))
                note += f" Set now: {json.dumps(tries[best[1]], ensure_ascii=False)}, the {keep}: {column} {look()}."
            else:
                note += f" Set now: the last one, the {keep}."
            was = _first_number(before)
            if was is not None and (best[0] <= was if keep == "highest" else best[0] >= was):
                note += " None of them is better than before: set the values from before again."
        elif rows:
            note += " Set now: the last one."
        if len(rows) < len(tries):
            note += f" Not tried yet: {json.dumps(tries[len(rows):], ensure_ascii=False)}."
        if _drawn_now:
            note += f" {ON_PICTURE[0].upper()}{ON_PICTURE[1:]}{' | '.join(_drawn_now)}."
    return {"result": _json(rows), "explanation": note}


def run_tool(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any], keep: bool = True) -> str:
    """What a tool returns, as text. Servers that an older nightskill wrote call this one, so the call is kept here."""
    global _trace, _explanation, _warning, _sure, _answer, _opened, _changed
    _explanation, _warning, _opened, _changed = "", "", False, None
    _drawn_now.clear()
    tracing = bool(os.environ.get("NIGHTSKILL_TRACE_FILE"))
    _trace = {"tool": spec.get("name"), "steps": [], "seen": [], "done": 0} if tracing else None
    error, began = "", time.time()
    try:
        out = _run_tool(app, spec, params)
        if app.get("kind") != "web" and _seen:
            _changed = any(w.strip().startswith("*") for w in _seen[1].get("windows") or [])
        if keep:
            keep_call(app, spec, params, out, began)
        return out
    except BaseException as exc:
        error = str(exc)
        raise
    finally:
        if _trace is not None:
            _trace["changed"] = _explanation
        _write_trace(error)
        _trace, _sure, _answer = None, False, False  # what a deleting tool may say yes to ends with it


# Reading without the screen. A page that lists data asks its server for it, as JSON. A tool that only reads such a list
# can ask the same address: tens of milliseconds, where opening the page takes seconds.
_not_direct: set[str] = set()  # tools whose address did not answer as learned: this session reads their screen
_unseen: tuple[dict[str, Any], dict[str, Any]] | None = None  # the last call read that way: the app does not show its list


def _show_unseen(spec: dict[str, Any]) -> None:
    """Goes where the last direct read would have gone, for a tool that starts from the page as it is ("read this page",
    "open the first result"). One that opens its own page first does not need it."""
    global _unseen, _sure, _answer
    last, _unseen = _unseen, None
    if last is None or (spec["steps"] and spec["steps"][0].get("op") == "navigate"):
        return
    was, _sure, _answer = (_sure, _answer), False, False  # these steps only look: nothing they meet is said yes to
    try:
        run_steps(chosen(last[0], prepared(last[0]), last[1]), last[1])
    except ToolError:
        pass  # the tool itself says what it does not find
    finally:
        _sure, _answer = was


def direct_url(direct: dict[str, Any], params: dict[str, Any]) -> str | None:
    """The address with the call's arguments in it, or None when one is missing or could lead to another address."""
    from urllib.parse import quote

    out = str(direct["url"])
    for slot, name, lower in set(re.findall(r"(\{(\w+)(\|lower)?\})", out)):
        value = _fmt(params[name]) if params.get(name) is not None else ""
        if value.strip() in ("", ".", ".."):
            return None
        out = out.replace(slot, quote(value.lower() if lower else value, safe=""))
    return out


def direct_records(direct: dict[str, Any], body: Any) -> list[dict[str, Any]] | None:
    """The list in the answer, each entry with the fields the page shows. None when the answer has another shape."""
    for key in direct["path"]:
        body = body.get(key) if isinstance(body, dict) else None
    if not isinstance(body, list) or not all(isinstance(x, dict) for x in body):
        return None
    names = {tuple(f): f[-1] if [g[-1] for g in direct["fields"]].count(f[-1]) == 1 else "_".join(f) for f in direct["fields"]}
    out = []
    for entry in body:
        rec = {}
        for field, name in names.items():
            value: Any = entry
            for key in field:
                value = value.get(key) if isinstance(value, dict) else None
            if value is not None and not isinstance(value, (dict, list)):
                rec[name] = value
        out.append(rec)
    key = names[tuple(direct["key"])]
    return out if all(rec.get(key) for rec in out) else None


def read_direct(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any]) -> str | None:
    """What the tool reads, from the site's own data address. None when that did not work or found nothing: then the
    screen is read, which also shows why there is nothing."""
    direct = spec.get("direct")
    if not direct or not hints(spec)[0] or spec.get("name") in _not_direct \
            or os.environ.get("NIGHTSKILL_DIRECT", "1").lower() in ("0", "false", "no", "off"):
        return None
    url = direct_url(direct, params)
    if url is None:
        return None
    try:
        if direct.get("signed_in"):  # only the browser has the sign-in, and it stays there
            launch(app)
            with _client() as c:
                r = c.post("/fetch", json={"url": url})
                r.raise_for_status()
                status, text = r.json()["status"], r.json()["body"]
        else:
            r = httpx.get(url, headers={"accept": "application/json", "user-agent": f"nightskill/{VERSION}"}, timeout=8)
            status, text = r.status_code, r.text
        records = direct_records(direct, json.loads(text)) if status == 200 else None
    except (httpx.HTTPError, ToolError, ValueError, KeyError):
        records = None
    if records is None:
        _not_direct.add(spec.get("name") or "")
    return _json(records) if records else None


def _run_tool(app: dict[str, Any], spec: dict[str, Any], params: dict[str, Any]) -> str:
    global _acted, _began, _entered, _explanation, _warning, _sure, _answer, _unseen, _question, _page_left
    started, _acted, _began, _entered, _sure = time.monotonic(), False, False, False, hints(spec)[1]
    _first_field.clear()
    _answer = _sure and bool(spec.get("untested")) and not reaches_others(spec["untested"])
    if not _reply:
        _question = None  # any other call leaves the question as it was closed
    tell = explaining() and not hints(spec)[0] and not spec.get("untested")
    try:
        verdict = gate(app, spec, params)
    except ToolError as exc:
        audit(app, spec, params, "denied", False, str(exc), 0)
        raise
    if spec.get("direct"):
        given = {**{p["name"]: p["default"] for p in spec.get("params", []) if p.get("default") is not None},
                 **{k: v for k, v in params.items() if v is not None}}
        if (found := read_direct(app, spec, given)) is not None:
            _unseen = (spec, given)
            audit(app, spec, params, verdict, True, "", time.monotonic() - started)
            return found
    try:
        again = launch(app)
        if (start := spec.get("first_page")) and _elsewhere(start):
            launch(app, force=True)  # a taught tool begins where its lesson did: a post that was sent opened its own page
    except Exception as exc:  # the sandbox is down, the app did not start: the audit log still has the call
        audit(app, spec, params, verdict, False, str(exc), time.monotonic() - started)
        raise ToolError(f"{str(exc).rstrip('.')}.{_nothing_done(app)}") from exc
    if again:
        _warning = (f"{app.get('title') or app.get('name')} had closed since the last call (a crash, or its window was "
                    "closed) and was started again: changes that were not saved are gone.")
        if not hints(spec)[0]:  # it would act on another state than the agent has in mind
            audit(app, spec, params, verdict, False, _warning, time.monotonic() - started)
            raise AppGone(f"nothing was done: {_warning} Look at what is there now, make the lost changes again if "
                            f"they are needed, then call this tool again.{_nothing_done(app)}")
    before: tuple[list[str], str] | None = None
    try:
        _show_unseen(spec)
        defaults = {p["name"]: p["default"] for p in spec.get("params", []) if p.get("default") is not None}
        params = full_paths(spec, {**defaults, **{k: v for k, v in params.items() if v is not None}})
        first = _just_seen() or _look()
        before = (list(first.get("windows") or []), first.get("window_title") or "") if first else None
        if _trace is not None:  # what the app says before and after, for a test on another screen
            _trace["said"] = [list((first or {}).get("texts") or []), []]
        files = files_to_write(spec, params)
        saves = not files and WRITES_RX.search(f"{spec.get('name', '')} {spec.get('description', '')}")
        opened = open_files([*before[0], before[1]]) if saves and before and app.get("kind") != "web" else {}
        _replaces[:] = [p for p, was in files.items() if was is not None]
        _told.clear()
        _files.clear()
        _files.update(files)
        desktop = tell and app.get("kind") != "web"
        drawn = desktop and any(t.get("drawn") for t in spec.get("tests") or [])
        blank = _shot() if desktop else None
        steps = chosen(spec, prepared(spec), params)
        out = run_outward(steps, params) if spec.get("untested") else _in_the_right_view(lambda: run_steps(steps, params))
        if app.get("kind") != "web" and (label := promised(spec)) and label.lower() not in str(out).lower():
            # Another tool left another page open. Escape goes back in many apps, then the tool looks once more.
            with contextlib.suppress(ToolError):
                _act({"kind": "key", "keys": "Escape"}, 0)
                time.sleep(0.3)
                out = run_steps(chosen(spec, prepared(spec), params), params)
            if label.lower() not in str(out).lower():
                _warning = f"{label!r}, which this tool reads, is not on the screen now: the answer is only what the app shows instead."
        reads = [st for st in spec["steps"] if st.get("op") == "read"]
        if check_done(spec, before, files) and reads and (reads[-1].get("source") or "text0") in ("window", "text0"):
            out = _read(reads[-1], params)  # the window title now, not the dialog's that was closing
        if reads and reads[-1].get("source") == "texts" and app.get("kind") != "web":
            out = with_window(out)
        if _told:
            said = f"The app said: {' '.join(dict.fromkeys(_told))[:1200]}"
            # Rows stay readable as data; before a screen's text the message comes first, where an agent does not miss it.
            out = f"{out}\n{said}" if str(out)[:1] in ("[", "{") else f"{said}\n{out}"
        if files:
            out = f"{out}\n{saved_note(files)}"
        elif written := saved_again(opened):
            out = f"{out}\n{saved_note(written)}"
        if app.get("kind") != "web" and (note := gone_note(spec, params, first, _look())):
            out = f"{out}\n{note}"
        if _trace is not None:
            _trace["said"][1] = list((_look() or {}).get("texts") or [])
        if app.get("kind") != "web" and not any(st.get("op") in ("type", "select") for st in spec["steps"]):
            back = _way_back(_seen[1] if _seen and time.monotonic() - _seen[0] < 0.5 else _look())
            _page_left = back if back != _way_back(first) else ""
        if app.get("kind") != "web":
            _views.extend(v for v in _switched(first, _seen[1] if _seen and time.monotonic() - _seen[0] < 0.5 else _look()) if v not in _views)
        if tell:
            # The look for a window left open was a moment ago, and nothing was done since: the same screen.
            now = _seen[1] if _seen and time.monotonic() - _seen[0] < 0.5 else _look()
            unseen = desktop and nothing_else(first, now)
            _explanation = explain(first, now)
            if drawn and (note := drawn_note(blank)):
                _explanation = note if _explanation == SAME else f"{_explanation}; {note}"
            elif _explanation == SAME and (note := drawn_note(blank, 0, PICTURE)) and "same" not in note:
                _explanation = note  # a page that was resized: no text says so, and "nothing is different" was wrong
            elif unseen and "same" in drawn_note(blank, 0, PICTURE):
                _explanation = f"{_explanation}; {NOTHING_ELSE}"
            elif desktop and same_table(spec, first, now):
                _explanation = f"{_explanation}; {SAME_TABLE}"
            if desktop and not drawn and (lines := drawn_lines(blank, now)):
                _drawn_now[:] = lines
                _explanation = f"{_explanation}; {ON_PICTURE}{' | '.join(lines)}"
    except ToolError as exc:
        if closed_now(app):
            _launched.discard(app["name"])  # told here: the next call opens it and does its work
            why = (f"{app.get('title') or app.get('name')} closed while this tool ran (a crash, or its window was closed): "
                   "changes that were not saved are gone. The next call opens it again")
            if note := (health() or {}).get("note"):
                why += f". {note}"
            audit(app, spec, params, verdict, False, why, time.monotonic() - started)
            raise AppGone(why) from exc
        # The sandbox answered, the app did not do what the tool expects: the app may have changed.
        if _trace is not None:
            _trace["frozen"] = True  # the screen as the tool left it, not as the clean up below leaves it
        if _reply:
            try:
                out = _press_reply(app, before, first)
                audit(app, spec, params, verdict, True, "", time.monotonic() - started)
                return out
            except ToolError as again:
                exc = again
        _question = _question_now(spec, params, before, first) if before and app.get("kind") != "web" else None
        asked = (_look() or {}).get("texts") or [] if left_open(before) else []
        closed = " The window it left open was cancelled." if close_opened(before) else ""
        said = asked_in(asked, (_look() or {}).get("texts") or []) if closed else ""
        if said and said[:60] not in str(exc):
            closed = f" The window it left open said {said!r} and was cancelled."
        # A message that was there before the tool began (a warning about the file that was opened) is no broken tool.
        if app.get("kind") != "web" and not _acted and not closed and (front := message_in_front(_look())):
            why = f"nothing was done: a message is in front of the app. {front}"
            audit(app, spec, params, verdict, False, why, time.monotonic() - started)
            raise ToolError(f"{why}\nClose it in the app, then call the tool again.") from exc
        if not _question:  # an app that asks is no broken tool
            record_failure(app, spec, params, str(exc))
        audit(app, spec, params, verdict, False, str(exc), time.monotonic() - started)
        told = "" if _acted else _nothing_done(app)
        repair = "" if _question else self_repair(app, spec, str(exc))
        if _question or (said.endswith("?") and " To relearn this tool" in repair):  # the app wants to know something first
            repair = " Settle what it asks about, then call the tool again."
        if _question and (tool := _answer_tool(app)):
            repair = (f"{repair[:-1]}, or answer it: {tool} with one of its buttons, "
                      f"{' or '.join(repr(b['name']) for b in _question['buttons'])}.")
        raise ToolError(f"{exc}.{closed}{told}{repair}") from exc
    except Exception as exc:  # the sandbox is down, a timeout: the audit log still says the call was tried
        audit(app, spec, params, verdict, False, str(exc), time.monotonic() - started)
        raise
    audit(app, spec, params, verdict, True, "", time.monotonic() - started)
    return out


if _renew_myself():  # nightskill was updated: this session already runs the new file
    exec(compile(Path(__file__).read_text(encoding="utf-8"), __file__, "exec"), globals())
