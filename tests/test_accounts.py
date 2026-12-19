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
    monkeypatch.setattr(PD, "free_display", lambda: 4711)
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
