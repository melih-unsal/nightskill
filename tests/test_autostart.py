"""The learned tools start what they need: the first call finds nothing running and starts a daemon in the background,
with the sign-in you made, whichever folder or nightskill it runs from; and your own account's page is not loaded again
for every launch."""

from __future__ import annotations

import http.server
import json
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Iterator

import httpx
import pytest

from nightskill.drivers.base import Action
from nightskill.runtime import ns_runtime as rt

PAGE = (Path(__file__).parent / "fixtures" / "messenger.html").read_bytes()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def site() -> Iterator[tuple[str, list[str]]]:
    loads: list[str] = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            page = self.path.split("?")[0] == "/"
            if page:
                loads.append(self.path)
            self.send_response(200 if page else 404)
            self.send_header("content-type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(PAGE if page else b"")

        def log_message(self, *a: Any) -> None:
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/", loads
    srv.shutdown()


@pytest.fixture
def machine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """A computer with nothing running, a data folder of its own, and the default settings of a registered server."""
    url = f"http://127.0.0.1:{free_port()}"
    (tmp_path / "data").mkdir()
    monkeypatch.setenv("NIGHTSKILL_SANDBOX_URL", url)
    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("NIGHTSKILL_BROWSER_HEADLESS", "1")
    monkeypatch.setenv("NIGHTSKILL_HUMAN_MOUSE", "off")
    for name in ("NIGHTSKILL_AUTOSTART", "NIGHTSKILL_DAEMON", "NIGHTSKILL_DAEMON_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(rt, "_launched", set())
    monkeypatch.setattr(rt, "_moved_to", "")
    started: list[subprocess.Popen] = []
    popen = subprocess.Popen
    monkeypatch.setattr(rt.subprocess, "Popen", lambda *a, **k: started.append(popen(*a, **k)) or started[-1])
    yield url
    for p in started:
        p.terminate()
        p.wait(20)


def sign_in(tmp_path: Path, site_url: str) -> Path:
    d = tmp_path / "data" / "accounts" / "127.0.0.1"
    (d / "browser").mkdir(parents=True)
    (d / ".signed-in").write_text("1")
    return d / "browser"


def test_the_first_call_starts_the_daemon_with_your_sign_in(machine: str, site: Any, tmp_path: Path, chromium: None) -> None:
    url, loads = site
    profile = sign_in(tmp_path, url)
    app = {"name": "chat", "title": "Chat", "kind": "web", "url": url}
    assert rt.health() is None
    rt.launch(app)
    h = rt.health()
    assert h["app"] == "chat" and h["open"] and Path(h["profile"]) == profile.resolve() and len(loads) == 1
    log = tmp_path / "data" / "daemon" / f"{machine.rsplit(':', 1)[1]}.log"
    assert log.exists()

    rt._launched.clear()  # the agent's next session, a new process: the page goes on as it was
    rt._act({"kind": "click", "selector": {"role": "button", "name": "Canım Ablacığım"}})
    rt.launch(app)
    assert len(loads) == 1 and any("bir mesaj yazın" in e["name"] for e in rt.snapshot()["elements"])
    rt.launch(app, force=True)  # a test starts from the first screen, without loading the site again
    assert len(loads) == 1

    httpx.post(f"{machine}/close", timeout=20)  # a learning run takes the window
    assert rt.health()["open"] is False
    rt.launch(app)
    assert rt.health()["open"] and len(loads) == 2


def test_the_window_of_a_signed_in_app_is_used_whichever_nightskill_runs_the_daemon(
        machine: str, site: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, chromium: None) -> None:
    url, _ = site
    profile = sign_in(tmp_path, url)
    (tmp_path / "other").mkdir()
    # started by hand from another install: its own data folder knows no sign-in, and it showed the QR code again
    env = {**os.environ, "NIGHTSKILL_DATA_DIR": str(tmp_path / "other")}
    with subprocess.Popen([sys.executable, "-m", "nightskill", "daemon", "--web-only", "--port", machine.rsplit(":", 1)[1]],
                          env=env, stdout=subprocess.DEVNULL) as p:
        try:
            deadline = time.monotonic() + 40
            while rt.health() is None and time.monotonic() < deadline:
                time.sleep(0.2)
            rt.launch({"name": "chat", "kind": "web", "url": url})
            assert Path(rt.health()["profile"]) == profile.resolve()
            rt.launch({"name": "todo", "kind": "web", "url": url.replace("127.0.0.1", "localhost")})
            assert rt.health()["profile"] == ""  # another app never opens in that window
        finally:
            p.terminate()


def test_only_the_sites_own_kept_window_is_taken_from_a_launch(tmp_path: Path) -> None:
    from nightskill.drivers.browser import BrowserDriver

    d = BrowserDriver(headless=True, profile_dir="", cdp_url="")
    ok = tmp_path / "accounts" / "chat.example" / "browser"
    assert d._sent_profile(str(ok), "https://web.chat.example/") == ok and ok.is_dir()
    for path, url in ((str(ok), "https://evil.example/"), (str(ok), "https://notchat.example/"),
                      (str(tmp_path / "home" / "chat.example" / "browser"), "https://chat.example/"), ("", "https://chat.example/")):
        assert d._sent_profile(path, url) is None


def test_an_app_learned_signed_in_never_opens_in_a_window_that_forgets(machine: str, tmp_path: Path) -> None:
    app = {"name": "chat", "kind": "web", "url": "https://chat.example/"}
    assert rt.account_profile(app) == ""
    want = (tmp_path / "data" / "accounts" / "chat.example" / "browser").resolve()
    assert rt.account_profile({**app, "account": True}) == str(want)


def test_a_taken_port_is_left_alone_and_the_next_one_is_used(machine: str, site: Any, monkeypatch: pytest.MonkeyPatch,
                                                              chromium: None) -> None:
    url, _ = site
    monkeypatch.setenv("NIGHTSKILL_SANDBOX_URL", url.rstrip("/"))  # something else answers there
    rt.launch({"name": "chat", "kind": "web", "url": url})
    assert rt._base_url() != url.rstrip("/") and rt.health()["app"] == "chat"


def test_when_it_cannot_start_one_the_agent_is_told_what_to_say(machine: str, monkeypatch: pytest.MonkeyPatch) -> None:
    chat = {"name": "chat", "title": "Chat", "kind": "web", "url": "https://chat.example/"}
    monkeypatch.setenv("NIGHTSKILL_AUTOSTART", "0")
    with pytest.raises(rt.ToolError, match=r"daemon --web-only --port \d+.*Opening the app themselves does not help"):
        rt.launch(chat)
    monkeypatch.delenv("NIGHTSKILL_AUTOSTART")
    monkeypatch.setattr(rt.sys, "platform", "darwin")
    with pytest.raises(rt.ToolError, match="Ask the user to start one"):  # it would take over the screen
        rt.launch({"name": "notes", "kind": "desktop", "platform": "macos"})
    monkeypatch.setenv("NIGHTSKILL_SANDBOX_URL", "http://desk.invalid:7001")
    with pytest.raises(rt.ToolError, match="start the nightskill daemon there"):
        rt.launch(chat)


def test_a_desktop_app_gets_its_options(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NIGHTSKILL_DAEMON", raising=False)
    monkeypatch.setattr(rt.sys, "platform", "linux")
    assert rt._daemon_options({"kind": "web"}) == ["--web-only"]
    assert rt._daemon_options({"kind": "desktop", "launch": "gedit"}) == ["--private"]
    assert rt._daemon_options({"kind": "desktop", "platform": "windows"}) is None
    monkeypatch.setenv("NIGHTSKILL_DAEMON", "--private --account")
    assert rt._daemon_options({"kind": "desktop"}) == ["--private", "--account"]


def test_a_daemon_nobody_uses_stops_and_asking_for_its_health_is_not_using_it(tmp_path: Path) -> None:
    port = free_port()
    p = subprocess.Popen([sys.executable, "-m", "nightskill", "daemon", "--web-only", "--port", str(port), "--idle", "0.05"],
                         env={**os.environ, "NIGHTSKILL_BROWSER_HEADLESS": "1"}, stdout=subprocess.DEVNULL)
    try:
        seen = False
        deadline = time.monotonic() + 60
        while p.poll() is None and time.monotonic() < deadline:
            seen = seen or rt.health(f"http://127.0.0.1:{port}") is not None
            time.sleep(0.2)
        assert seen and p.poll() == 0
    finally:
        if p.poll() is None:
            p.kill()


async def test_a_run_in_your_account_loads_the_site_once(site: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                         chromium: None) -> None:
    from nightskill.drivers.browser import BrowserDriver

    url, loads = site
    profile = sign_in(tmp_path, url)
    app = {"name": "chat", "kind": "web", "url": url, "account_profile": str(profile)}
    d = BrowserDriver(headless=True, profile_dir="", cdp_url="", human_mouse="off")
    try:
        await d.launch(app)  # the first look
        await d.launch(app)  # the task
        assert (await d.act(Action(kind="click", selector={"role": "button", "name": "Komşular"}))).ok
        await d.launch(app)  # the test
        assert len(loads) == 1
        await d.launch({**app, "reload": True})  # the page broke
        assert len(loads) == 2
        await d._context.close()  # you closed the window
        assert not d.is_open
        await d.launch(app)
        assert d.is_open and len(loads) == 3
    finally:
        await d.close()


def test_the_registered_server_knows_where_the_sign_ins_are() -> None:
    import shlex

    from nightskill.generation.install import mcp_setup

    cmd = shlex.split(mcp_setup("chat", "claude", "/a b/server.py", python="/py", data_dir="/my data", daemon="--private --account"))
    assert "NIGHTSKILL_DATA_DIR=/my data" in cmd and "NIGHTSKILL_DAEMON=--private --account" in cmd
    assert cmd[-2:] == ["/py", "/a b/server.py"]
    assert "NIGHTSKILL_DAEMON" not in mcp_setup("chat", "claude", "/server.py")
    assert json.loads(mcp_setup("chat", "copilot", "/s.py", data_dir="/d").split("\n", 1)[1])


async def test_a_window_open_elsewhere_says_so_and_a_learning_run_takes_it_back(
        site: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, chromium: None) -> None:
    from nightskill import accounts
    from nightskill.drivers.browser import BrowserDriver

    url, _ = site
    profile = sign_in(tmp_path, url)
    app = {"name": "chat", "kind": "web", "url": url, "account_profile": str(profile)}
    one, two = (BrowserDriver(headless=True, profile_dir="", cdp_url="") for _ in range(2))
    try:
        await one.launch(app)
        with pytest.raises(RuntimeError, match="open in another nightskill"):
            await two.launch(app)
    finally:
        await one.close()
        await two.close()

    closed: list[str] = []
    monkeypatch.setattr(rt, "health", lambda u=None: {"slot": 1, "profile": str(profile)} if str(u).endswith(":7002") else (
        {"slot": 1, "profile": ""} if str(u).endswith(":7001") else None))
    monkeypatch.setattr(httpx, "post", lambda u, **k: closed.append(u))
    accounts.release(profile)
    assert closed == ["http://127.0.0.1:7002/close"]  # only the daemon that has this window


def test_a_signed_out_site_is_named_as_the_reason(machine: str) -> None:
    app = {"name": "chat", "title": "Chat", "kind": "web", "url": "https://chat.example/", "account": True}
    assert "QR code" in rt._nothing_done(app)
    assert rt._nothing_done({**app, "account": None}) == ""


def send_tool(*ending: dict[str, Any]) -> dict[str, Any]:
    box = {"op": "type", "role": "textbox", "name": "{contact} sohbetine bir mesaj yazın", "text": "{message}",
           "css": '[data-testid="compose-box-input"]'}
    return {"name": "chat_send", "untested": "writes to others", "steps": [
        {"op": "type", "role": "textbox", "name": "Aratın veya yeni sohbet başlatın", "text": "{contact}", "clear": True},
        {"op": "click", "role": "button", "name": "{contact}"}, box, *ending, {"op": "read", "source": "page"}]}


def test_a_tool_that_sends_says_whether_it_did(machine: str, site: Any, monkeypatch: pytest.MonkeyPatch, chromium: None) -> None:
    monkeypatch.setenv("NIGHTSKILL_POLICY", "off")
    app = {"name": "chat", "title": "Chat", "kind": "web", "url": site[0]}
    send, forgot = send_tool({"op": "key", "keys": "Return"}), send_tool({"op": "key", "keys": "Shift"})

    def call(tool: dict[str, Any], message: str, to: str = "Zeynep Kuzen") -> dict[str, Any]:
        return json.loads(rt.run_tool(app, tool, {"contact": to, "message": message}))

    out = call(send, "Akşam *geliyorum*  ❤️")
    assert (out["status"], out["to"]) == ("sent", "Zeynep Kuzen") and "Do not call the tool again" in out["detail"]
    assert list(out)[0] == "status" and any("geliyorum" in i for i in out["screen"]["items"])
    assert call(send, "Akşam geliyorum")["status"] == "sent"  # the same words again: counted, not only found
    assert call(send, "Tekin Usta", "Tekin Usta")["status"] == "sent"  # the search field holds these words too
    out = call(forgot, "Tamam")  # already in the chat, from before
    assert out["status"] == "not confirmed" and "still in its box" in out["detail"]


def test_a_send_that_cannot_be_seen_is_not_called_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rt.time, "sleep", lambda s: None)
    monkeypatch.setattr(rt, "_act", lambda a: {"ok": True})
    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": [], "texts": ["Yükleniyor"]})
    tool, args = send_tool({"op": "key", "keys": "Return"}), {"contact": "Ada", "message": "selam"}
    out = json.loads(rt.run_outward(tool["steps"], args))
    assert out["status"] == "not confirmed" and "to" not in out and "Read the chat" in out["detail"]
    # no message typed before the click (a delete, a like): the tool's own reading, as before
    click = [{"op": "click", "role": "button", "name": "Like"}, {"op": "read", "source": "texts"}]
    assert rt.run_outward(click, {}) == "Yükleniyor"


def test_a_daemon_that_was_killed_is_started_again_and_the_agent_hears_it(
        machine: str, site: Any, monkeypatch: pytest.MonkeyPatch, chromium: None) -> None:
    """OpenClaw stops everything its MCP servers started, with SIGKILL when it has to: the next call opens the app
    again."""
    import signal

    url, _ = site
    app = {"name": "chat", "title": "Chat", "kind": "web", "url": url}
    rt.launch(app)
    pid = next(int(p.name) for p in Path("/proc").iterdir() if p.name.isdigit() and _cmdline(p).endswith(
        "\0".join(["--port", machine.rsplit(":", 1)[1], "--idle", "30"])))
    os.kill(pid, signal.SIGKILL)
    deadline = time.monotonic() + 10
    while rt.health() is not None and time.monotonic() < deadline:
        time.sleep(0.1)
    assert rt.health() is None
    rt.launch(app)
    assert rt.health()["app"] == "chat" and rt.snapshot()["elements"]


def _cmdline(p: Path) -> str:
    try:
        return (p / "cmdline").read_text().rstrip("\0")
    except OSError:
        return ""


@pytest.fixture
def desks(monkeypatch: pytest.MonkeyPatch) -> dict[int, dict[str, Any]]:
    """Private desktops by port, without a display: what their daemons would say."""
    up: dict[int, dict[str, Any]] = {}

    def start(app: dict[str, Any], port: int, url: str, slot: int = 101) -> dict[str, Any]:
        up[port] = {"slot": slot, "platform": "linux", "private": True, "for": app["name"], "app": None}
        return up[port]

    for name in ("NIGHTSKILL_AUTOSTART", "NIGHTSKILL_DAEMON"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("NIGHTSKILL_SANDBOX_URL", "http://localhost:7001")
    monkeypatch.setattr(rt.sys, "platform", "linux")
    monkeypatch.setattr(rt, "_moved_to", "")
    monkeypatch.setattr(rt, "_start_daemon", start)
    monkeypatch.setattr(rt, "health", lambda base="": up.get(int((base or rt._base_url()).rsplit(":", 1)[1])))
    return up


def test_a_second_app_gets_a_desktop_of_its_own(desks: dict[int, dict[str, Any]], monkeypatch: pytest.MonkeyPatch) -> None:
    """Two apps at once: on one desktop, opening HomeBank closed Calc with the table that was not saved in it."""
    calc, bank = {"name": "calc", "kind": "desktop"}, {"name": "bank", "kind": "desktop"}

    def session(app: dict[str, Any]) -> str:  # each MCP server is a process of its own
        monkeypatch.setattr(rt, "_moved_to", "")
        assert rt.ensure_daemon(app)["for"] == app["name"]
        desks[int(rt._base_url().rsplit(":", 1)[1])]["app"] = app["name"]
        return rt._base_url()[-4:]

    assert [session(calc), session(bank), session(calc), session(bank)] == ["7001", "7002", "7001", "7002"]
    assert desks[7001]["slot"] != desks[7002]["slot"]  # and a HOME of its own
    del desks[7001]  # Calc's daemon stopped: HomeBank stays where it is, and Calc starts a new one
    assert [session(bank), session(calc)] == ["7002", "7001"]


def test_a_desktop_you_share_is_used_by_every_app(desks: dict[int, dict[str, Any]], monkeypatch: pytest.MonkeyPatch) -> None:
    desks[7001] = {"slot": 1, "platform": "linux", "app": "calc"}  # the Docker desktop, or an older daemon
    assert rt.ensure_daemon({"name": "bank", "kind": "desktop"})["slot"] == 1
    desks[7001]["private"] = True
    monkeypatch.setenv("NIGHTSKILL_AUTOSTART", "0")  # no other one may be started
    assert rt.ensure_daemon({"name": "bank", "kind": "desktop"})["slot"] == 1


def test_an_app_whose_daemon_stopped_is_told_as_gone(monkeypatch: pytest.MonkeyPatch) -> None:
    class Client:
        def __enter__(self) -> Any:
            return self

        def __exit__(self, *a: Any) -> bool:
            return False

        def post(self, *a: Any, **k: Any) -> Any:
            return type("R", (), {"status_code": 200, "text": "", "json": lambda self: {"ok": True}})()

    monkeypatch.setattr(rt, "_client", Client)
    monkeypatch.setattr(rt.time, "sleep", lambda s: None)
    monkeypatch.setattr(rt, "_launched", {"paint"})
    monkeypatch.setattr(rt, "ensure_daemon", lambda a: {"app": None, "open": False})  # a new daemon, with nothing open
    assert rt.launch({"name": "paint", "kind": "desktop"}) is True
