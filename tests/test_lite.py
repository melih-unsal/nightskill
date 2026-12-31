"""Lite mode (nightskill/lite.py): the parts that need no network, no Postgres and no model."""

from __future__ import annotations

import asyncio
import http.server
import io
import os
import socket
import threading
from pathlib import Path
from typing import Any, Iterator

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient
from rich.console import Console
from typer.testing import CliRunner

from nightskill import events, lite
from nightskill.config import _base_settings, get_settings
from nightskill.sandbox import daemon, pool


@pytest.fixture
def clean_env(tmp_path: Path) -> Iterator[Path]:
    """apply_env writes os.environ: put it back, and the cached settings with it."""
    saved = dict(os.environ)
    os.environ["NIGHTSKILL_DATA_DIR"] = str(tmp_path)
    _base_settings.cache_clear()
    try:
        yield tmp_path
    finally:
        os.environ.clear()
        os.environ.update(saved)
        _base_settings.cache_clear()
        events._redis.clear()


# Redis ------------------------------------------------------------------------------------------


async def test_fakeredis_url_gives_an_in_process_redis_shared_by_every_loop() -> None:
    r = events.make_redis("fakeredis://")
    await r.set("nightskill:test:k", "1", ex=20)
    assert await r.exists("nightskill:test:k") == 1
    ps = r.pubsub()
    await ps.subscribe("nightskill:test:c")
    await events.make_redis("fakeredis://").publish("nightskill:test:c", "hi")  # another client, same server
    msg = None
    for _ in range(5):  # the first read may be the (ignored) subscribe confirmation, as with redis-py
        msg = await ps.get_message(ignore_subscribe_messages=True, timeout=0.2)
        if msg:
            break
    assert msg and msg["data"] == "hi"
    await ps.aclose()

    def other_loop() -> Any:
        return asyncio.run(events.make_redis("fakeredis://").get("nightskill:test:k"))

    assert await asyncio.to_thread(other_loop) == "1"


async def test_get_redis_follows_the_lite_setting(clean_env: Path) -> None:
    os.environ["NIGHTSKILL_REDIS_URL"] = "fakeredis://"
    _base_settings.cache_clear()
    events._redis.clear()
    r = events.get_redis()
    assert type(r).__module__.startswith("fakeredis")
    await r.hset(pool.REDIS_KEY, mapping={"lite1": '{"run_id": "r1"}'})
    assert (await pool.current_holders())["lite1"]["run_id"] == "r1"  # pool.py reads the same server
    await r.delete(pool.REDIS_KEY)


def test_a_real_redis_url_still_gives_redis_py() -> None:
    import redis.asyncio as aioredis

    assert isinstance(events.make_redis("redis://:x@localhost:6380/0"), aioredis.Redis)


# Settings -----------------------------------------------------------------------------------------


def test_lite_env_points_everything_at_this_process(clean_env: Path) -> None:
    opts = lite.LiteOptions(api_port=8123, daemon_port=7299)
    os.environ["NIGHTSKILL_EXTRA_SLOTS"] = "win1=http://win:7101"  # a .env of the Docker stack
    os.environ["NIGHTSKILL_EMBEDDING_PROVIDER"] = "voyage"  # the user's own choice stays
    url = "postgresql+psycopg://postgres:@/postgres?host=/tmp/pg"
    lite.apply_env(*lite.lite_env(opts, url, clean_env, ui=False))
    s = get_settings()
    assert s.lite and s.database_url == url and s.redis_url == "fakeredis://" and s.queue_backend == "inline"
    assert s.desktop_slots == 0 and s.extra_slots == "lite1=http://127.0.0.1:7299"
    assert s.api_url == "http://127.0.0.1:8123" and s.ui_url == "" and s.max_parallel_agents == 1
    assert s.embedding_provider == "voyage"
    assert s.log_file == str(clean_env / "lite" / "nightskill.log")
    assert os.environ["NIGHTSKILL_BROWSER_HEADLESS"] == "1" and os.environ["NIGHTSKILL_BROWSER_VIEWPORT"] == "1"
    import dataclasses

    lite.apply_env(*lite.lite_env(dataclasses.replace(opts, show_browser=True), url, clean_env, ui=False))
    assert os.environ["NIGHTSKILL_BROWSER_HEADLESS"] == "0"  # a window, still screenshotted as the page only
    slots = pool.configured_slots()
    assert [(sl.name, sl.api_url, sl.vnc_url) for sl in slots] == [("lite1", "http://127.0.0.1:7299", "")]


def test_lite_env_defaults_to_the_hash_embedder_and_serves_the_ui_on_the_api_port(clean_env: Path) -> None:
    os.environ.pop("NIGHTSKILL_EMBEDDING_PROVIDER", None)
    opts = lite.LiteOptions(api_port=8124)
    lite.apply_env(*lite.lite_env(opts, "postgresql+psycopg://x", clean_env, ui=True))
    assert get_settings().embedding_provider == "hash"
    assert get_settings().ui_url == "http://127.0.0.1:8124"


def test_busy_port_is_reported_with_the_flag_to_change_it() -> None:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        busy = s.getsockname()[1]
        assert not lite.port_free("127.0.0.1", busy)
        with pytest.raises(lite.LiteError, match="in use") as err:
            lite.check_ports(lite.LiteOptions(api_port=0, daemon_port=busy, ports_given=frozenset({"daemon"})))
        assert "--daemon-port" in err.value.fix


def test_a_busy_default_port_moves_to_the_next_free_one() -> None:
    # Another run (or any program) on 8100 used to stop `nightskill learn APP --lite` with "port 8100 is in use".
    with socket.socket() as a, socket.socket() as b:
        a.bind(("127.0.0.1", 0))
        a.listen()
        busy = a.getsockname()[1]
        b.bind(("127.0.0.1", 0))
        b.listen()
        out = io.StringIO()
        opts = lite.LiteOptions(api_port=busy, daemon_port=b.getsockname()[1])
        lite.check_ports(opts, Console(file=out, width=200))
        assert opts.api_port != busy and lite.port_free("127.0.0.1", opts.api_port)
        assert opts.daemon_port not in (busy, b.getsockname()[1], opts.api_port)
        assert f"Port {busy} is in use: the API runs on {opts.api_port}." in out.getvalue()
        assert opts.api_url == f"http://127.0.0.1:{opts.api_port}"


def test_the_cli_pins_only_the_ports_it_was_given() -> None:
    from nightskill.cli import _lite_ports

    assert lite.LiteOptions(**_lite_ports(None, None)).ports_given == frozenset()
    opts = lite.LiteOptions(**_lite_ports(8200, None))
    assert (opts.api_port, opts.daemon_port, opts.ports_given) == (8200, 7201, frozenset({"api"}))


def test_config_dir_falls_back_to_the_copy_in_the_wheel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill import config

    bundled = Path(config.__file__).resolve().parent / "_config"
    monkeypatch.setattr(config, "ROOT", tmp_path)  # a folder without config/, as after pip install
    if (bundled / "models.yaml").exists():
        assert config._default_config_dir() == bundled
    else:  # a checkout: nothing bundled, the (missing) folder config is kept
        assert config._default_config_dir() == tmp_path / "config"


# The app ------------------------------------------------------------------------------------------


@pytest.fixture
def local_site() -> Iterator[str]:
    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            body = b"<html><head><title>Tiny Tasks</title></head><body><button>Add</button></body></html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a: Any) -> None:
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}/"
    finally:
        srv.shutdown()


async def test_a_link_becomes_a_web_app_entry(clean_env: Path, local_site: str) -> None:
    name = await lite.register_app(local_site)
    apps = yaml.safe_load((clean_env / "apps.user.yaml").read_text())["apps"]
    assert name == "tiny-tasks"
    assert apps[name]["kind"] == "web" and apps[name]["url"] == local_site and apps[name]["title"] == "Tiny Tasks"
    assert "Tiny Tasks" in apps[name]["goal"]
    assert await lite.register_app(local_site) == name  # the same link again: the same app, not tiny-tasks-2


async def test_desktop_apps_run_in_lite_mode_only_when_installed_here(clean_env: Path, monkeypatch) -> None:
    import nightskill.sandbox.daemon as daemon

    monkeypatch.setattr(lite, "host_platform", lambda: "linux")
    monkeypatch.setattr(daemon, "missing_programs", lambda launch: ["galculator"])
    with pytest.raises(lite.LiteError, match="not installed on this computer"):
        await lite.register_app("calculator")
    monkeypatch.setattr(daemon, "missing_programs", lambda launch: [])
    assert await lite.register_app("calculator") == "calculator"
    assert lite.app_kind("calculator") == "desktop" and lite.app_kind("https://x.org") == "web"
    monkeypatch.setattr(lite, "host_platform", lambda: "windows")
    with pytest.raises(lite.LiteError, match="linux app and this computer runs windows"):
        await lite.register_app("calculator")
    with pytest.raises(lite.LiteError, match="unknown app"):
        await lite.register_app("no-such-app")
    assert lite.is_url("https://example.org/x") and lite.is_url("www.example.org") and not lite.is_url("todo")


def test_a_desktop_app_needs_a_private_desktop_here_or_a_yes_on_a_mac(clean_env: Path, monkeypatch) -> None:
    import nightskill.private_desktop as PD
    import nightskill.sandbox.daemon as daemon

    monkeypatch.setattr(daemon, "missing_programs", lambda launch: [])
    opts = lite.LiteOptions()
    assert lite.check_slot("https://x.org", opts) is False  # a web app: a browser slot
    monkeypatch.setattr(lite, "host_platform", lambda: "linux")
    monkeypatch.setattr(PD, "problems", lambda: ["xvfb"])
    with pytest.raises(lite.LiteError, match="lacks xvfb") as err:
        lite.check_slot("calculator", opts)
    assert "sudo apt install" in err.value.fix
    monkeypatch.setattr(PD, "problems", lambda: [])
    assert lite.check_slot("calculator", opts) is True
    monkeypatch.setattr(lite, "host_platform", lambda: "macos")
    monkeypatch.setattr(lite, "check_desktop_app", lambda name: {"title": "Calculator"})
    with pytest.raises(lite.LiteError, match="uses this Mac's screen"):
        lite.check_slot("calculator", opts)
    opts.use_screen = True
    assert lite.check_slot("calculator", opts) is True


async def test_an_unreachable_link_is_a_clear_error(clean_env: Path) -> None:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]  # closed again: nothing listens there
    with pytest.raises(lite.LiteError, match="Could not open"):
        await lite.register_app(f"http://127.0.0.1:{port}/")


# The browser slot ----------------------------------------------------------------------------------


def test_web_only_daemon_reports_web_and_refuses_desktop_apps(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NIGHTSKILL_DAEMON_TOKEN", raising=False)
    monkeypatch.setenv("DISPLAY", ":987")  # no X server there: a browser slot does not care
    client = TestClient(daemon.create_app(201, web_only=True))
    h = client.get("/health")
    assert h.status_code == 200 and h.json()["platform"] == "web"
    assert client.post("/check", json={"app": {"kind": "web", "url": "http://x"}}).json()["available"]
    desk = client.post("/check", json={"app": {"kind": "desktop", "launch": "sh"}}).json()
    assert not desk["available"] and "web apps only" in desk["reason"]
    r = client.post("/launch", json={"app": {"name": "calc", "kind": "desktop", "launch": "sh"}})
    assert r.status_code == 400 and "web apps only" in r.json()["detail"]
    assert client.get("/apps/installed").status_code == 501
    assert client.get("/screenshot").status_code == 409


def test_a_browser_without_a_screen_runs_headless_unless_told_otherwise(monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill.drivers import browser

    monkeypatch.setattr(browser.sys, "platform", "linux")
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.delenv("NIGHTSKILL_BROWSER_HEADLESS", raising=False)
    assert browser.headless_default() is True  # `daemon --web-only` on a server: no window to open
    assert browser.BrowserDriver().headless is True
    monkeypatch.setenv("DISPLAY", ":0")
    assert browser.headless_default() is False  # a desktop: a window, as before (--account signs in there)
    monkeypatch.setenv("NIGHTSKILL_BROWSER_HEADLESS", "1")
    assert browser.headless_default() is True
    monkeypatch.delenv("DISPLAY")
    monkeypatch.setenv("NIGHTSKILL_BROWSER_HEADLESS", "0")
    assert browser.headless_default() is False  # asked for, kept


def test_a_web_only_daemon_that_cannot_open_its_window_says_why_first(monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill.drivers import browser

    monkeypatch.delenv("NIGHTSKILL_DAEMON_TOKEN", raising=False)
    monkeypatch.setattr(browser.sys, "platform", "linux")
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.setenv("NIGHTSKILL_BROWSER_HEADLESS", "0")
    client = TestClient(daemon.create_app(201, web_only=True), raise_server_exceptions=False)
    h = client.get("/health")
    assert h.status_code == 503 and "no screen" in h.json()["detail"]

    class Closed(Exception):
        pass

    def broken(app):  # noqa: ANN001, ANN202, ARG001
        class D:
            async def launch(self, app, keep=False):  # noqa: ANN001, ANN202, ARG002
                raise Closed("BrowserType.launch: Target page, context or browser has been closed\nBrowser logs:\n"
                             "[pid=1][err] Missing X server or $DISPLAY\n")
        return D()

    monkeypatch.setattr(daemon, "make_driver", broken)
    r = client.post("/launch", json={"app": {"name": "todo", "kind": "web", "url": "http://x"}})
    assert r.status_code == 500 and r.json()["detail"].startswith("no screen to open the browser window on")


async def test_pool_gives_web_apps_a_browser_slot_and_desktop_apps_never(monkeypatch: pytest.MonkeyPatch) -> None:
    assert pool.app_platform({"kind": "web", "url": "http://x"}) == "web"
    assert pool.slot_serves("web", "web") and pool.slot_serves("linux", "web")
    assert not pool.slot_serves("web", "linux") and not pool.slot_serves("windows", "web")

    web = pool.Slot("lite1", 201, "http://127.0.0.1:7201", "", "unknown")

    async def healthy(slot: pool.Slot) -> bool:
        slot.platform = "web"
        return True

    monkeypatch.setattr(pool, "slot_health", healthy)
    assert (await pool.SandboxPool([web])._take("web")).name == "lite1"
    monkeypatch.setattr(pool, "NO_SLOT_TIMEOUT_S", 0.0)
    with pytest.raises(pool.NoSlotError, match="Linux desktop"):
        await pool.SandboxPool([web])._take("linux")


async def test_apps_availability_with_only_a_browser_slot(monkeypatch: pytest.MonkeyPatch) -> None:
    web = pool.Slot("lite1", 201, "http://127.0.0.1:7201", "", "unknown")
    monkeypatch.setattr(pool, "configured_slots", lambda: [web])

    async def info(slot: pool.Slot) -> dict[str, Any]:
        slot.platform = "web"
        return {"ok": True}

    async def no_http(*a: Any, **k: Any) -> Any:
        raise AssertionError("the desktop app must be refused before asking the slot")

    monkeypatch.setattr(pool, "slot_info", info)
    res = await pool.apps_availability({"calc": {"kind": "desktop", "launch": "galculator"}})
    assert not res["calc"]["available"] and "no linux sandbox slot" in res["calc"]["reason"]


# The control room and the terminal ----------------------------------------------------------------------


def test_ui_is_served_with_a_fallback_for_its_own_routes(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<html>control room</html>")
    (tmp_path / "app.js").write_text("console.log(1)")
    api = FastAPI()

    @api.get("/api/health")
    def health() -> dict[str, bool]:
        return {"ok": True}

    lite.mount_ui(api, tmp_path)
    lite.mount_ui(api, tmp_path)  # once is enough
    c = TestClient(api)
    assert c.get("/api/health").json() == {"ok": True}
    assert c.get("/app.js").text == "console.log(1)"
    assert "control room" in c.get("/live/run-123").text
    assert "control room" in c.get("/").text
    assert c.get("/api/nope").status_code == 404


def test_find_ui_dist_reads_the_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "index.html").write_text("x")
    monkeypatch.setenv("NIGHTSKILL_UI_DIST", str(tmp_path))
    assert lite.find_ui_dist() == tmp_path


def test_progress_prints_what_happens() -> None:
    from rich.console import Console

    console = Console(record=True, width=200)
    p = lite.Progress(console, "r1")
    p({"run_id": "r1", "type": "plan", "payload": {"iteration": 1, "groups": [
        {"id": "g1", "title": "Add a task", "status": "pending"}]}})
    p({"run_id": "r1", "type": "group_status", "group_id": "g1", "payload": {"status": "running"}})
    p({"run_id": "r1", "type": "action", "payload": {"step": 3, "describe": "click 'Add'", "ok": False, "error": "gone"}})
    p({"run_id": "other", "type": "action", "payload": {"step": 1, "describe": "not mine"}})
    p({"run_id": "r1", "type": "budget_reached", "payload": {"cost_usd": 0.29, "budget_usd": 0.3}})
    p({"run_id": "r1", "type": "generation", "payload": {"phase": "done", "verified": 4, "failed": 1}})
    p({"run_id": "r1", "type": "observe", "payload": {}})
    text = console.export_text()
    assert "round 1: Add a task" in text and "Add a task: running" in text
    assert "step 3: click 'Add'  failed gone" in text and "not mine" not in text
    assert "4 verified, 1 failed" in text and p.budget_reached.is_set()


# The command line ----------------------------------------------------------------------------------------


def test_learn_lite_runs_in_process(monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill import cli

    seen: dict[str, Any] = {}

    def fake_run_lite(target: str, opts: lite.LiteOptions, console: Any) -> dict[str, Any]:
        seen.update(target=target, opts=opts)
        return {"status": "done"}

    def no_api(*a: Any, **k: Any) -> Any:
        raise AssertionError("--lite must not call a running API")

    monkeypatch.setattr(lite, "run_lite", fake_run_lite)
    monkeypatch.setattr(cli, "_req", no_api)
    res = CliRunner().invoke(cli.app, ["learn", "https://x.test/", "--lite", "--budget", "0.5", "--api-port", "8111",
                                       "--daemon-port", "7222", "--no-browser"])
    assert res.exit_code == 0, res.output
    assert seen["target"] == "https://x.test/"
    o = seen["opts"]
    assert (o.budget_usd, o.api_port, o.daemon_port, o.open_browser) == (0.5, 8111, 7222, False)


def test_learn_without_lite_still_talks_to_the_api(monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill import cli

    calls: list[tuple[str, str, Any]] = []

    def fake_req(method: str, path: str, **kw: Any) -> Any:
        calls.append((method, path, kw.get("json")))
        return {"id": "calc-1", "budget_usd": 0.5}

    monkeypatch.setattr(cli, "_req", fake_req)
    monkeypatch.setattr(lite, "run_lite", lambda *a, **k: pytest.fail("lite mode without --lite"))
    res = CliRunner().invoke(cli.app, ["learn", "calculator", "--no-browser", "--detach"])
    assert res.exit_code == 0, res.output
    assert calls == [("POST", "/api/runs", {"app": "calculator", "budget_usd": None, "goal": None})]
    assert "Started run calc-1" in res.output


def test_learn_lite_prints_fixable_problems_without_a_traceback(monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill import cli

    def busy(*a: Any, **k: Any) -> Any:
        raise lite.LiteError("port 8100 for the API is in use: pick another one with --api-port")

    monkeypatch.setattr(lite, "run_lite", busy)
    res = CliRunner().invoke(cli.app, ["learn", "https://x.test/", "--lite"])
    assert res.exit_code == 1 and "--api-port" in res.output and "Traceback" not in res.output


def test_with_the_control_room_up_a_login_question_is_answered_there_not_in_the_terminal(monkeypatch) -> None:
    import io

    from rich.console import Console

    from nightskill.lite import ask_in_terminal

    out = io.StringIO()
    monkeypatch.setattr("builtins.input", lambda *a: pytest.fail("asked in the terminal"))
    q = {"request_id": "r1", "kind": "otp", "host": "desk.example"}
    assert ask_in_terminal(Console(file=out), q, ui=True) is None
    assert "answer in the control room" in out.getvalue()


# An interrupted run continues ------------------------------------------------------------------------


def _fake_api(monkeypatch: pytest.MonkeyPatch, calls: list[tuple[str, str, Any]]) -> None:
    async def api(c: Any, method: str, path: str, **kw: Any) -> Any:
        calls.append((method, path, kw.get("json")))
        if method == "POST" and path == "/api/runs":
            return {"id": "new-run", "budget_usd": 1.0}
        return {"run": {"id": path.split("/")[3], "status": "running", "budget_usd": 2.0, "cost_usd": 0.4}}

    monkeypatch.setattr(lite, "_api", api)


async def test_the_same_command_continues_the_apps_unfinished_run(monkeypatch: pytest.MonkeyPatch) -> None:
    import io

    from rich.console import Console

    calls: list[tuple[str, str, Any]] = []
    _fake_api(monkeypatch, calls)

    async def unfinished(app_name: str) -> dict[str, Any]:
        return {"id": "old-run", "app": app_name, "budget_usd": 2.0, "cost_usd": 0.4}

    monkeypatch.setattr(lite, "unfinished_run", unfinished)
    out = io.StringIO()
    run = await lite._start_run(None, "espocrm", lite.LiteOptions(), Console(file=out, width=200))  # type: ignore[arg-type]
    assert run["id"] == "old-run"
    assert ("POST", "/api/runs/old-run/control", {"action": "resume"}) in calls
    assert not any(p == "/api/runs" for _, p, _ in calls)
    assert "Continuing run old-run" in out.getvalue() and "--new" in out.getvalue()


async def test_new_starts_over_and_a_finished_app_gets_a_new_run(monkeypatch: pytest.MonkeyPatch) -> None:
    import io

    from rich.console import Console

    async def unfinished(app_name: str) -> dict[str, Any] | None:
        return {"id": "old-run", "budget_usd": 2.0, "cost_usd": 0.4} if app_name == "espocrm" else None

    monkeypatch.setattr(lite, "unfinished_run", unfinished)
    for app_name, opts in (("espocrm", lite.LiteOptions(new_run=True)), ("tiny-tasks", lite.LiteOptions())):
        calls: list[tuple[str, str, Any]] = []
        _fake_api(monkeypatch, calls)
        run = await lite._start_run(None, app_name, opts, Console(file=io.StringIO()))  # type: ignore[arg-type]
        assert run["id"] == "new-run"
        assert [p for _, p, _ in calls] == ["/api/runs"]


def test_learn_lite_new_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill import cli

    seen: dict[str, Any] = {}
    monkeypatch.setattr(lite, "run_lite", lambda target, opts, console: seen.update(opts=opts) or {"status": "done"})
    assert CliRunner().invoke(cli.app, ["learn", "https://x.test/", "--lite", "--no-browser"]).exit_code == 0
    assert seen["opts"].new_run is False
    assert CliRunner().invoke(cli.app, ["learn", "https://x.test/", "--lite", "--no-browser", "--new"]).exit_code == 0
    assert seen["opts"].new_run is True


@pytest.mark.db
async def test_unfinished_run_finds_the_newest_run_a_killed_process_left(db: Any) -> None:  # noqa: ARG001
    from datetime import datetime, timedelta, timezone

    from sqlalchemy import delete, insert, select

    from nightskill.db.engine import get_engine
    from nightskill.db.tables import runs

    now = datetime.now(timezone.utc)
    rows = [("r-done", "done", 3), ("r-killed", "running", 2), ("r-old", "paused", 5), ("r-other", "running", 0)]
    async with get_engine().begin() as conn:
        await conn.execute(delete(runs).where(runs.c.id.in_([r[0] for r in rows])))
        for rid, status, age in rows:
            await conn.execute(insert(runs).values(id=rid, app="other" if rid == "r-other" else "resume-app",
                                                   status=status, budget_usd=1.0, created_at=now - timedelta(hours=age)))
    row = await lite.unfinished_run("resume-app")
    assert row is not None and row["id"] == "r-killed"
    async with get_engine().connect() as conn:
        st = dict((await conn.execute(select(runs.c.id, runs.c.status).where(runs.c.id.like("r-%")))).all())
    assert st["r-killed"] == "paused" and st["r-done"] == "done"  # nothing holds it now: resume continues it
    assert st["r-other"] == "running"  # another app's run is not this command's business
    assert await lite.unfinished_run("never-ran") is None


def test_a_pgvector_that_crashes_postgres_stops_with_the_fix(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import psycopg

    from nightskill import lite as L

    def crash(*a: Any, **kw: Any) -> Any:
        raise psycopg.OperationalError("consuming input failed: server closed the connection unexpectedly")

    monkeypatch.setattr(psycopg, "connect", crash)
    (tmp_path / "log").write_text("LOG:  server process (PID 9) was terminated by signal 4: Illegal instruction\n")
    with pytest.raises(L.LiteError) as err:
        L.check_pgvector("postgresql://x", tmp_path)
    assert "AVX-512" in err.value.what and "!=0.7.2" in err.value.fix
    (tmp_path / "log").write_text("FATAL: something else\n")
    monkeypatch.setattr("importlib.metadata.version", lambda name: "0.7.1")
    with pytest.raises(L.LiteError) as err:
        L.check_pgvector("postgresql://x", tmp_path)
    assert "could not load pgvector" in err.value.what and str(tmp_path / "log") in err.value.fix


def test_as_root_postgres_must_reach_its_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill import lite as L

    closed = tmp_path / "closed"
    (closed / "venv").mkdir(parents=True)
    closed.chmod(0o700)
    open_dir = tmp_path / "open"
    open_dir.mkdir()
    tmp_path.chmod(0o755)
    above = L.unreachable_for_others(tmp_path)  # pytest's own temp root may be closed: what is below it then
    assert L.unreachable_for_others(closed / "venv") == (above or closed)
    assert L.unreachable_for_others(open_dir / "data" / "pgdata") == above
    monkeypatch.setattr(L.os, "geteuid", lambda: 0)
    with pytest.raises(L.LiteError) as err:
        L.check_postgres_user_access(open_dir / "data" / "pgdata", closed / "venv")
    assert "pgserver" in err.value.what and str(above or closed) in err.value.what
    monkeypatch.setattr(L.os, "geteuid", lambda: 1000)
    L.check_postgres_user_access(open_dir / "data" / "pgdata", closed / "venv")  # not root: nothing to check


def test_file_choosers_of_the_private_desktop_open_in_its_home(tmp_path) -> None:
    """GIMP's Export opened on "Recently Used", which holds no folder on a fresh desktop: the file was never saved."""
    from nightskill.private_desktop import file_chooser_in_home

    file_chooser_in_home(tmp_path)
    ini = tmp_path / ".config" / "gtk-2.0" / "gtkfilechooser.ini"
    assert "StartupMode=cwd" in ini.read_text()
    ini.write_text("[Filechooser Settings]\nStartupMode=recent\n")
    file_chooser_in_home(tmp_path)  # a choice made on that desktop is kept
    assert "recent" in ini.read_text()


def test_file_choosers_of_the_private_desktop_always_show_the_path_box(tmp_path) -> None:
    """GIMP's Open learned to type a path into the Location box, which a fresh GTK hides: on the desktop that
    served the tool to Claude Code, it found no box and failed every time."""
    from nightskill.private_desktop import file_chooser_in_home

    file_chooser_in_home(tmp_path)
    ini = tmp_path / ".config" / "gtk-2.0" / "gtkfilechooser.ini"
    assert "LocationMode=filename-entry" in ini.read_text()
    ini.write_text("[Filechooser Settings]\nStartupMode=recent\nLocationMode=path-bar\nShowHidden=false\n")
    file_chooser_in_home(tmp_path)  # GTK saved the folder buttons when its dialog closed: the box comes back
    text = ini.read_text()
    assert "LocationMode=filename-entry" in text and "path-bar" not in text
    assert text.startswith("[Filechooser Settings]\n") and "StartupMode=recent" in text and "ShowHidden=false" in text


def test_a_run_stopped_at_the_spend_limit_over_all_runs_ends_the_command_with_the_fix() -> None:
    from nightskill.lite import over_global_spend

    reason = "global budget: Global spend $4.64 reached NIGHTSKILL_GLOBAL_MAX_USD=$4.50. Raise the limit to continue."
    told = over_global_spend({"status": "paused", "pause_reason": reason})
    assert told is not None and told.startswith(reason) and "same command again" in told
    assert over_global_spend({"status": "paused", "pause_reason": "budget"}) is None  # wrapped up instead
    assert over_global_spend({"status": "running", "pause_reason": None}) is None


def test_every_user_gets_a_lock_folder_of_their_own(tmp_path, monkeypatch) -> None:
    import platformdirs

    monkeypatch.setattr(platformdirs, "user_runtime_path", lambda name: tmp_path / "run" / name)
    monkeypatch.setattr(lite.os, "geteuid", lambda: 0, raising=False)
    lite.make_runtime_dir()
    assert not (tmp_path / "run").exists()  # as root, Postgres runs as a user who could not enter it
    monkeypatch.setattr(lite.os, "geteuid", lambda: 1000, raising=False)
    lite.make_runtime_dir()
    assert (tmp_path / "run" / "python_PostgresServer").is_dir()


def test_a_desktop_app_gets_more_desktops_only_where_two_copies_can_run(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(lite, "host_platform", lambda: "linux")
    monkeypatch.setattr(lite.os, "cpu_count", lambda: 8)
    opts = lite.LiteOptions(desktops=3)
    assert lite.desktops_for(opts, True) == 3 and lite.desktops_for(opts, False) == 1
    assert 1 <= lite.desktops_for(lite.LiteOptions(), True) <= 3
    for own in ({"account": True}, {"sandbox": True}, {"repair": {"a": "b"}}):
        assert lite.desktops_for(lite.LiteOptions(desktops=3, **own), True) == 1
    monkeypatch.setattr(lite.os, "cpu_count", lambda: 1)
    assert lite.desktops_for(lite.LiteOptions(), True) == 1

    opens: list[str] = []
    stopped: list[str] = []

    class Driver:
        def __init__(self, url: str) -> None:
            self.url = url

        async def launch(self, app) -> None:  # noqa: ANN001, ARG002
            opens.append(self.url)
            if len(opens) > only:
                raise RuntimeError("it is open already")

        async def snapshot(self):  # noqa: ANN202
            return type("S", (), {"elements": [1]})()

        async def close(self) -> None:
            return None

    monkeypatch.setattr("nightskill.drivers.remote.RemoteDriver", Driver)
    monkeypatch.setattr("nightskill.config.get_app", lambda name: {"name": name})
    monkeypatch.setattr(lite, "start_slot", lambda o, *a, number, **k: (f"d{number}", f"x{number}", ""))
    monkeypatch.setattr(lite, "stop_slot", lambda daemon, desk: stopped.append(daemon))
    only = 3
    assert [d for d, _, _ in lite.more_slots(opts, tmp_path, "app", 3)] == ["d2", "d3"] and len(set(opens)) == 3
    only = 1  # an app that opens once on a computer: one desktop, and what was started for the second one is stopped
    opens.clear()
    assert lite.more_slots(opts, tmp_path, "app", 3) == [] and stopped == ["d2"]


def test_an_app_on_a_private_desktop_has_temporary_files_of_its_own(tmp_path, monkeypatch) -> None:
    import tempfile

    from nightskill.drivers.atspi import own_tmp

    short = Path(tempfile.mkdtemp(prefix="ns-"))  # a socket's path is short: pytest's own folder is too long
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(short))
    monkeypatch.delenv("NIGHTSKILL_OWN_HOME", raising=False)
    assert own_tmp() == {}  # your own screen: nothing is changed
    monkeypatch.setenv("NIGHTSKILL_OWN_HOME", str(short))
    monkeypatch.setenv("HOME", str(short))
    assert own_tmp() == {"TMPDIR": f"{short}/tmp"} and (short / "tmp").is_dir()
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/x" * 60)
    assert own_tmp() == {}
