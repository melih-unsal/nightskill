"""learn --account: the app signed in as you, in a separate window on your own computer."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest

from nightskill import accounts
from nightskill.config import _base_settings


@pytest.fixture
def data(tmp_path: Path) -> Iterator[Path]:
    saved = dict(os.environ)
    os.environ["NIGHTSKILL_DATA_DIR"] = str(tmp_path)
    os.environ.pop("NIGHTSKILL_BROWSER_SESSIONS", None)
    _base_settings.cache_clear()
    try:
        yield tmp_path
    finally:
        os.environ.clear()
        os.environ.update(saved)
        _base_settings.cache_clear()


def test_chat_and_social_apps_need_an_account() -> None:
    assert accounts.needs_account("slack")
    assert accounts.needs_account("https://web.whatsapp.com")
    assert accounts.needs_account("teams-for-linux", {"title": "Microsoft Teams"})
    assert accounts.needs_account("myapp", {"url": "https://intranet.example", "login": True})
    assert not accounts.needs_account("gimp-2-10", {"title": "GNU Image Manipulation Program"})
    assert not accounts.needs_account("https://excalidraw.com")


def test_a_signed_in_profile_is_kept_per_site_and_found_for_its_subdomains(data: Path) -> None:
    url = "https://slack.com/signin"
    prof = accounts.profile_dir(url)
    assert prof == data / "accounts" / "slack.com" / "browser" and prof.is_dir()
    assert oct(prof.stat().st_mode & 0o777) == "0o700"
    assert accounts.profile_for("https://app.slack.com/client") is None  # no sign-in yet
    accounts.mark_signed_in(url)
    assert accounts.signed_in(url)
    assert accounts.profile_for("https://app.slack.com/client") == prof
    assert accounts.profile_for("https://excalidraw.com") is None
    assert [a["host"] for a in accounts.saved()] == ["slack.com"]
    os.environ["NIGHTSKILL_BROWSER_SESSIONS"] = "false"  # the same switch as saved sessions
    _base_settings.cache_clear()
    assert accounts.profile_for("https://app.slack.com") is None
    assert accounts.forget("slack.com") and not (data / "accounts" / "slack.com").exists()
    assert not accounts.forget("slack.com")


def test_the_sign_in_hint_says_how_to_link_whatsapp() -> None:
    assert "Linked devices" in accounts.sign_in_hint("https://web.whatsapp.com")


def test_cli_asks_to_use_your_account_for_a_chat_app(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from nightskill import cli, lite
    from nightskill.demo import run as demo_run

    seen: dict[str, Any] = {}
    monkeypatch.setattr(cli, "_resolve_app", lambda name, **k: name)
    monkeypatch.setattr(cli, "_host_ready", lambda *a, **k: None)
    monkeypatch.setattr(cli, "_ok_to_use_screen", lambda *a, **k: False)
    monkeypatch.setattr(cli, "_interactive", lambda: True)
    monkeypatch.setattr(demo_run, "has_screen", lambda: True)

    def fake_run(app_name, opts, console):  # noqa: ANN001, ARG001
        seen.update(app=app_name, account=opts.account)
        return {"status": "done", "app": app_name, "outputs": str(tmp_path)}

    monkeypatch.setattr(lite, "run_lite", fake_run)
    base = ["learn", "https://web.whatsapp.com", "--lite", "--no-research", "--no-browser", "-t", "read a chat"]
    res = CliRunner().invoke(cli.app, base, input="y\n")
    assert res.exit_code == 0, res.output
    assert "signed in as you" in res.output and "refuses" in res.output and seen["account"] is True
    res = CliRunner().invoke(cli.app, base, input="n\n")
    assert res.exit_code == 0 and seen["account"] is False
    # an app that needs no account: no question
    res = CliRunner().invoke(cli.app, ["learn", "https://excalidraw.com", "--lite", "--no-research", "--no-browser",
                                       "-t", "draw a box"])
    assert res.exit_code == 0 and "signed in as you" not in res.output and seen["account"] is False
    # --account decides without a question; --sandbox and --account together are refused
    res = CliRunner().invoke(cli.app, [*base, "--account"])
    assert res.exit_code == 0 and "signed in as you" not in res.output and seen["account"] is True
    res = CliRunner().invoke(cli.app, [*base, "--account", "--sandbox"])
    assert res.exit_code == 2 and "--sandbox" in res.output


def test_lite_account_for_a_web_app_opens_the_sign_in_window_once(data: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from rich.console import Console

    from nightskill import lite
    from nightskill.demo import run as demo_run

    monkeypatch.setattr(demo_run, "has_screen", lambda: True)
    monkeypatch.setattr(lite.sys.stdin, "isatty", lambda: True, raising=False)
    opened: list[str] = []

    async def fake_window(url, profile, say, wait=input):  # noqa: ANN001, ARG001
        opened.append(url)
        accounts.mark_signed_in(url)
        return True

    monkeypatch.setattr(accounts, "sign_in_window", fake_window)
    opts = lite.LiteOptions(account=True)
    console = Console(record=True, width=200)
    lite.prepare_account("https://web.whatsapp.com", False, opts, console)
    assert opened == ["https://web.whatsapp.com"] and opts.show_browser
    assert opts.extra_env["NIGHTSKILL_BROWSER_PROFILE_DIR"] == str(data / "accounts" / "web.whatsapp.com" / "browser")
    opts2 = lite.LiteOptions(account=True)
    lite.prepare_account("https://web.whatsapp.com", False, opts2, console)
    assert opened == ["https://web.whatsapp.com"] and "signed in before" in console.export_text()
    monkeypatch.setattr(demo_run, "has_screen", lambda: False)
    with pytest.raises(lite.LiteError, match="no screen"):
        lite.prepare_account("https://slack.com", False, lite.LiteOptions(account=True), console)


def test_lite_account_for_a_linux_desktop_app_needs_xephyr_and_the_app_closed(data: Path,
                                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    from rich.console import Console

    from nightskill import lite

    monkeypatch.setattr(lite, "host_platform", lambda: "linux")
    monkeypatch.setattr(accounts, "xephyr_problem", lambda: "showing the private desktop as a window needs Xephyr")
    with pytest.raises(lite.LiteError, match="Xephyr"):
        lite.prepare_account("calculator", True, lite.LiteOptions(account=True), Console())
    monkeypatch.setattr(accounts, "xephyr_problem", lambda: None)
    monkeypatch.setattr(accounts, "app_running", lambda spec: True)
    with pytest.raises(lite.LiteError, match="is open"):
        lite.prepare_account("calculator", True, lite.LiteOptions(account=True), Console())
    monkeypatch.setattr(accounts, "app_running", lambda spec: False)
    lite.prepare_account("calculator", True, lite.LiteOptions(account=True), Console())
    monkeypatch.setattr(lite, "host_platform", lambda: "windows")
    with pytest.raises(lite.LiteError, match="Linux and macOS"):
        lite.prepare_account("calculator", True, lite.LiteOptions(account=True), Console())


def test_a_private_desktop_with_your_home_leaves_it_as_it_is(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill import private_desktop as PD

    started: list[list[str]] = []

    class P:
        def poll(self) -> int:
            return 0

    def spawn(self, cmd, log, env):  # noqa: ANN001, ARG001
        started.append(cmd)
        if cmd[0] in ("Xephyr", "Xvfb"):
            Path(f"/tmp/.X11-unix/X{cmd[1][1:]}").touch()
        self._procs.append(P())

    monkeypatch.setattr(PD.PrivateDesktop, "_spawn", spawn)
    monkeypatch.setattr(PD, "free_display", lambda start=70: 4711)
    monkeypatch.setattr(PD.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": "DBUS_SESSION_BUS_ADDRESS='unix:abstract=x'"})())
    monkeypatch.setattr(PD, "bus_launcher", lambda: None)
    monkeypatch.setattr(PD.shutil, "which", lambda prog: None)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    try:
        env = PD.PrivateDesktop(visible=True, own_home=True, title="nightskill: slack").start(home, tmp_path / "logs")
    finally:
        Path("/tmp/.X11-unix/X4711").unlink(missing_ok=True)
    assert started[0][0] == "Xephyr" and "nightskill: slack" in started[0]
    assert env["HOME"] == str(home) and "XDG_CONFIG_HOME" not in env or env.get("XDG_CONFIG_HOME") == os.environ.get("XDG_CONFIG_HOME")
    assert os.listdir(home) == []  # no Documents, no .config/gtk-2.0 written into your HOME
    assert env["XDG_RUNTIME_DIR"].startswith(str(tmp_path / "logs"))


@pytest.mark.skipif(shutil.which("Xvfb") is None, reason="needs Xvfb")
def test_xephyr_problem_names_the_package(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DISPLAY", raising=False)
    assert "no screen" in (accounts.xephyr_problem() or "")
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.setattr(accounts.shutil, "which", lambda prog: None)
    assert "xserver-xephyr" in (accounts.xephyr_problem() or "")


async def test_the_browser_opens_a_site_you_signed_in_to_as_you(data: Path) -> None:
    pw_api = pytest.importorskip("playwright.async_api")
    from nightskill.demo.captcha_lab import serve
    from nightskill.drivers.browser import BrowserDriver

    srv, _ = serve(0)
    site = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        prof = accounts.profile_dir(site)
        try:  # you, signing in in nightskill's window (headless here)
            async with pw_api.async_playwright() as p:
                ctx = await p.chromium.launch_persistent_context(str(prof), headless=True)
                page = ctx.pages[0] if ctx.pages else await ctx.new_page()
                await page.goto(site + "/members")
                await page.evaluate("() => { document.cookie = 'sid=you; max-age=3600; path=/';"
                                    " localStorage.setItem('me', 'you'); }")
                await ctx.close()
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"no browser: {exc}")
        accounts.mark_signed_in(site)
        drv = BrowserDriver(headless=True, profile_dir="", cdp_url="")
        await drv.launch({"name": "t", "kind": "web", "url": site + "/members"})
        try:
            assert drv.profile_dir == str(prof)
            assert "sid=you" in await drv.page.evaluate("() => document.cookie")
            assert await drv.page.evaluate("() => localStorage.getItem('me')") == "you"
        finally:
            await drv.close()
    finally:
        srv.shutdown()


def test_in_your_account_the_driver_refuses_what_would_act_for_real(monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill.drivers.base import ACCOUNT_ENV, Action, Element, account_refusal

    class D:
        pass

    d = D()
    send = Element(id="e1", role="button", name="Send")
    composer = Element(id="e2", role="textbox", name="", attrs={"placeholder": "Type a message"})
    search = Element(id="e3", role="search box", name="Search")
    chat = Element(id="e4", role="button", name="Ada")
    delete = Element(id="e5", role="menu item", name="Delete message")
    monkeypatch.delenv(ACCOUNT_ENV, raising=False)
    assert account_refusal(d, Action(kind="click", element_id="e1"), send) is None  # off without --account
    monkeypatch.setenv(ACCOUNT_ENV, "1")
    assert "Send" in (account_refusal(d, Action(kind="click", element_id="e1"), send) or "")
    assert account_refusal(d, Action(kind="click", element_id="e5"), delete)
    assert "message" in (account_refusal(d, Action(kind="type", element_id="e2", text="hi"), composer) or "")
    assert account_refusal(d, Action(kind="type", element_id="e3", text="lunch\n"), search)  # a line break sends
    assert account_refusal(d, Action(kind="click_xy", x=10, y=10)) is not None
    assert account_refusal(d, Action(kind="key", keys="Return")) is not None  # Enter in a message box sends
    # reading and searching still work
    assert account_refusal(d, Action(kind="click", element_id="e4"), chat) is None
    assert account_refusal(d, Action(kind="type", element_id="e3", text="lunch"), search) is None
    assert account_refusal(d, Action(kind="key", keys="Return")) is None  # Enter right after typing a search
    assert account_refusal(d, Action(kind="click", element_id="e4"), chat) is None
    assert account_refusal(d, Action(kind="key", keys="Return")) is not None  # the chat focused its message box
    assert account_refusal(d, Action(kind="key", keys="Escape")) is None
    assert account_refusal(d, Action(kind="key", keys="Delete")) is not None  # a shortcut in many apps
    assert account_refusal(d, Action(kind="key", keys="shift+3")) is not None  # Gmail's delete
    assert account_refusal(d, Action(kind="key", keys="ctrl+k Down")) is None
    assert account_refusal(d, Action(kind="scroll", delta=3)) is None


async def test_the_browser_does_not_press_send_in_your_account(data: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("playwright.async_api")
    from nightskill.drivers.base import ACCOUNT_ENV, Action
    from nightskill.drivers.browser import BrowserDriver

    page = ("<html><body><input aria-label='Message' placeholder='Type a message'>"
            "<button onclick=\"document.title='sent'\">Send</button>"
            "<button onclick=\"document.title='opened'\">Ada</button></body></html>")
    monkeypatch.setenv(ACCOUNT_ENV, "1")
    drv = BrowserDriver(headless=True, profile_dir="", cdp_url="")
    try:
        await drv.launch({"name": "t", "kind": "web", "url": "data:text/html," + page})
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"no browser: {exc}")
    try:
        r = await drv.act(Action(kind="click", selector={"role": "button", "name": "Send"}))
        assert not r.ok and "your own account" in (r.error or "")
        r = await drv.act(Action(kind="type", selector={"role": "textbox", "name": "Message"}, text="hi"))
        assert not r.ok
        r = await drv.act(Action(kind="click", selector={"role": "button", "name": "Ada"}))
        assert r.ok, r.error
        assert await drv.page.title() == "opened"
    finally:
        await drv.close()


# An app that shows its own error, and the sign-in that left it half saved -------------------------------------


def _first_look_pool(monkeypatch: pytest.MonkeyPatch, access: dict[str, Any]) -> list[str]:
    from contextlib import asynccontextmanager
    from types import SimpleNamespace

    from nightskill.agents import orchestrator as orch

    seen: list[str] = []

    class Pool:
        @asynccontextmanager
        async def acquire(self, **kw: Any):  # noqa: ANN202, ARG002
            yield SimpleNamespace(name="slot1", vnc_url=""), object()

    async def launched(driver: Any, app: Any, slot: str) -> None:  # noqa: ARG001
        seen.append("launch")

    async def checked(driver: Any, app: Any, run_id: Any, agent_id: Any = None, group_id: Any = None) -> dict:  # noqa: ARG001
        seen.append("access")
        return access

    async def no_event(*a: Any, **kw: Any) -> None:  # noqa: ARG001
        pass

    async def login(*a: Any, **kw: Any) -> None:  # noqa: ARG001
        seen.append("login")

    monkeypatch.setattr(orch, "get_pool", lambda: Pool())
    monkeypatch.setattr(orch, "_launch_with_retries", launched)
    monkeypatch.setattr(orch, "ensure_run_access", checked)
    monkeypatch.setattr(orch, "ensure_run_login", login)
    monkeypatch.setattr(orch, "emit", no_event)
    return seen


async def test_a_signed_in_app_that_shows_an_error_stops_the_run_before_planning(data: Path,
                                                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill.agents import orchestrator as orch

    url = "https://web.whatsapp.com/"
    accounts.profile_dir(url)
    accounts.mark_signed_in(url)
    seen = _first_look_pool(monkeypatch, {"ok": False, "kind": "app_error", "note": (
        "the app shows an error: 'Beklenmeyen bir hata olu\u015ftu.', and reloading did not help")})
    with pytest.raises(orch.AppShowsError) as err:
        await orch.look_at_home("r1", {"name": "whatsapp", "kind": "web", "url": url}, "", ["send a message"])
    msg = str(err.value)
    assert "Nothing was planned or explored" in msg
    assert "nightskill session delete web.whatsapp.com" in msg and "--account" in msg
    assert seen == ["launch", "access"]  # no sign-in step, no look at the error card
    assert isinstance(err.value, orch.AppUnreachable)  # research_node lets it fail the run


async def test_an_app_without_your_account_that_shows_an_error_says_to_check_it(data: Path,
                                                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill.agents import orchestrator as orch

    _first_look_pool(monkeypatch, {"ok": False, "kind": "app_error",
                                   "note": "the app shows an error: 'Something went wrong'"})
    with pytest.raises(orch.AppShowsError) as err:
        await orch.look_at_home("r1", {"name": "site", "kind": "web", "url": "https://example.com/"}, "", [])
    assert "session delete" not in str(err.value) and "Open it in your browser" in str(err.value)


async def test_other_access_problems_still_leave_the_first_look_to_fail_softly(data: Path,
                                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill.agents import orchestrator as orch

    seen = _first_look_pool(monkeypatch, {"ok": False, "kind": "blocked", "note": "HTTP 403"})
    assert await orch.look_at_home("r1", {"name": "site", "kind": "web", "url": "https://example.com/"}, "", []) is None
    assert seen == ["launch", "access"]


def test_the_run_browser_keeps_playwrights_disabled_features() -> None:
    from nightskill.drivers.browser import BrowserDriver, window_launch_args

    # A second --disable-features would replace Playwright's own list: the run browser would then differ from
    # the window you signed in from.
    for args in (window_launch_args()["args"], BrowserDriver(headless=True, profile_dir="", cdp_url="")._launch_args()["args"]):
        assert not [a for a in args if a.startswith("--disable-features")]
        assert "--disable-blink-features=AutomationControlled" in args


SYNC_PAGE = """<!doctype html><html><head><title>Chat</title></head><body><div id=app>Loading</div><script>
const show = (t) => { document.getElementById('app').innerHTML = t; };
if (localStorage.getItem('sync') === 'started') {
  show('<div role=dialog>An unexpected error occurred. <button onclick="location.reload()">Reload</button></div>');
} else if (localStorage.getItem('sync') === 'done') {
  show('<h1>Your chats</h1><button>Ada</button><button>Bob</button><input placeholder="Search">');
} else {
  localStorage.setItem('sync', 'started');
  show('Syncing your chats');
  (async () => {
    for (let i = 0; i < 8; i++) {
      const r = await fetch('/chunk?i=' + i);
      localStorage.setItem('chunk' + i, await r.text());
    }
    localStorage.setItem('sync', 'done');
    show('<h1>Your chats</h1>');
  })();
}
</script></body></html>"""


@pytest.fixture
def syncing_site() -> Iterator[str]:
    """A site that, right after you sign in, keeps downloading your data for about three seconds, and shows an
    error card when it finds a sync that started but never finished: WhatsApp Web, after a window closed too soon."""
    import http.server
    import threading
    import time

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if self.path.startswith("/chunk"):
                time.sleep(0.35)
                body = b"x" * 2000
                ctype = "text/plain"
            else:
                body, ctype = SYNC_PAGE.encode(), "text/html"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a: Any) -> None:
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}/"
    finally:
        srv.shutdown()


async def _sign_in_and_open(site: str) -> tuple[str, str]:
    import time

    from nightskill.drivers.browser import BrowserDriver
    from nightskill.drivers.page_access import classify

    def enter(prompt: str) -> str:  # noqa: ARG001 - you scan the QR code and press Enter at once
        time.sleep(0.5)
        return ""

    try:
        assert await accounts.sign_in_window(site, accounts.profile_dir(site), say=lambda m: None, wait=enter,
                                             headless=True)
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"no browser: {exc}")
    drv = BrowserDriver(headless=True, profile_dir="", cdp_url="")
    await drv.launch({"name": "chat", "kind": "web", "url": site})
    try:
        assert drv.account_profile
        await drv.page.wait_for_timeout(300)
        return classify(await drv.page_status())
    finally:
        await drv.close()


async def test_the_sign_in_window_stays_open_until_the_site_saved_your_data(data: Path, syncing_site: str,
                                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("playwright.async_api")
    monkeypatch.setattr(accounts, "SETTLE_QUIET_S", 1.0)
    monkeypatch.setattr(accounts, "SETTLE_MIN_S", 0.5)
    monkeypatch.setattr(accounts, "SETTLE_MAX_S", 30.0)
    kind, why = await _sign_in_and_open(syncing_site)
    assert kind == "ok", why


async def test_a_window_closed_while_the_site_syncs_leaves_the_error_the_run_then_stops_on(
        data: Path, syncing_site: str, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("playwright.async_api")

    async def at_once(page: Any, **kw: Any) -> bool:  # noqa: ARG001 - the window closing right after Enter
        return True

    monkeypatch.setattr(accounts, "settle", at_once)
    kind, why = await _sign_in_and_open(syncing_site)
    assert kind == "app_error", why


async def test_the_browser_answers_permission_queries_as_chrome_does(data: Path, syncing_site: str) -> None:
    pytest.importorskip("playwright.async_api")
    from nightskill.drivers.browser import BrowserDriver

    probe = ("() => navigator.permissions.query({name: 'notifications'}).then((s) => [s instanceof PermissionStatus,"
             " typeof s.addEventListener, String(navigator.permissions.query).includes('[native code]')])")
    drv = BrowserDriver(headless=True, profile_dir="", cdp_url="")
    try:
        await drv.launch({"name": "t", "kind": "web", "url": syncing_site})
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"no browser: {exc}")
    try:
        # WhatsApp Web calls addEventListener on the answer: a plain object in its place broke the app.
        assert await drv.page.evaluate(probe) == [True, "function", False]
    finally:
        await drv.close()
    # Signed in as you, the page runs as in the window you signed in from: nothing of nightskill's is added.
    accounts.profile_dir(syncing_site)
    accounts.mark_signed_in(syncing_site)
    for given in ("", str(accounts.profile_dir(syncing_site))):  # found by the site, or handed over by learn --lite
        drv = BrowserDriver(headless=True, profile_dir=given, cdp_url="")
        await drv.launch({"name": "chat", "kind": "web", "url": syncing_site})
        try:
            assert drv.account_profile
            assert await drv.page.evaluate(probe) == [True, "function", True]
        finally:
            await drv.close()


def test_a_kept_profile_is_told_apart_from_any_other(data: Path, tmp_path: Path) -> None:
    assert accounts.is_account_profile(accounts.profile_dir("https://web.whatsapp.com/"))
    assert not accounts.is_account_profile(tmp_path / "browser")
    assert not accounts.is_account_profile("")


def test_session_delete_says_where_it_looked(data: Path) -> None:
    from typer.testing import CliRunner

    from nightskill import cli

    res = CliRunner().invoke(cli.app, ["session", "delete", "web.whatsapp.com"])
    assert res.exit_code == 1 and str(data / "accounts") in res.output.replace("\n", "")
    accounts.profile_dir("https://web.whatsapp.com/")
    accounts.mark_signed_in("https://web.whatsapp.com/")
    res = CliRunner().invoke(cli.app, ["session", "delete", "web.whatsapp.com"])
    assert res.exit_code == 0 and "signed-in window" in res.output
    assert not accounts.signed_in("https://web.whatsapp.com/")
