"""The browser a site meets: a kept profile that remembers it, and your own Chrome attached over CDP."""

from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import tempfile
import urllib.request
from pathlib import Path

import pytest

from nightskill.drivers.browser import BrowserDriver

pw_api = pytest.importorskip("playwright.async_api")


@pytest.fixture
def site():
    from nightskill.demo.captcha_lab import serve

    srv, _ = serve(0)
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


async def _launch(drv: BrowserDriver, url: str) -> None:
    try:
        await drv.launch({"name": "t", "kind": "web", "url": url})
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"no browser: {exc}")


SET = "() => { document.cookie = 'seen=yes; max-age=86400; path=/'; }"
GET = "() => document.cookie"


async def test_a_kept_profile_remembers_the_site_across_resets_and_runs(site, tmp_path: Path) -> None:
    profile = str(tmp_path / "profile")
    drv = BrowserDriver(headless=True, profile_dir=profile)
    await _launch(drv, site + "/members")
    assert drv.shared_context
    await drv.page.evaluate(SET)
    await drv.reset()  # a soft reset keeps the profile: the site still knows this browser
    assert "seen=yes" in await drv.page.evaluate(GET)
    await drv.reset(hard=True)
    assert "seen=yes" in await drv.page.evaluate(GET)
    await drv.close()
    again = BrowserDriver(headless=True, profile_dir=profile)  # the next run
    await _launch(again, site + "/members")
    assert "seen=yes" in await again.page.evaluate(GET)
    await again.close()


async def test_a_throwaway_browser_forgets_the_site_on_reset(site) -> None:
    drv = BrowserDriver(headless=True, profile_dir="", cdp_url="")
    await _launch(drv, site + "/members")
    assert not drv.shared_context
    await drv.page.evaluate(SET)
    await drv.reset()
    assert "seen=yes" not in await drv.page.evaluate(GET)
    await drv.close()


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _root() -> bool:
    import os

    return hasattr(os, "geteuid") and os.geteuid() == 0  # Chromium refuses its sandbox as root (CI containers)


def _tabs(port: int) -> list[dict]:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=5) as r:  # noqa: S310 - local
        return [t for t in json.load(r) if t.get("type") == "page"]


async def test_your_own_chrome_is_used_in_a_tab_of_its_own_and_never_closed(site) -> None:
    async with pw_api.async_playwright() as p:
        exe = p.chromium.executable_path
    if not Path(exe).exists():
        pytest.skip("no Chromium binary")
    port = _free_port()
    user_dir = tempfile.mkdtemp(prefix="own-chrome-")
    # "Your Chrome": started by you, with a tab of your own open.
    chrome = subprocess.Popen([exe, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={user_dir}",
                               "--no-first-run", *(["--no-sandbox"] if _root() else []), f"{site}/signup"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                if _tabs(port):
                    break
            except OSError:
                pass
            await asyncio.sleep(0.2)
        else:
            pytest.skip("Chromium did not open its debugging port")
        drv = BrowserDriver(headless=False, cdp_url=f"http://127.0.0.1:{port}")
        assert drv.viewport_only  # screenshots of the agent's tab, never of your screen
        await _launch(drv, site + "/members")
        assert "Verified" in await drv.page.inner_text("h1")
        assert await drv.page.evaluate("() => typeof window.__nsLastMutation") == "number"  # the agent's tab is watched
        urls = sorted(t["url"] for t in _tabs(port))
        assert urls == [f"{site}/members", f"{site}/signup"]
        await drv.page.evaluate(SET)
        await drv.reset()  # a new tab of its own; your cookies stay
        assert "seen=yes" in await drv.page.evaluate(GET)
        assert len(await drv.screenshot()) > 1000
        await drv.close()
        await asyncio.sleep(0.5)
        assert chrome.poll() is None  # your browser is still running
        assert [t["url"] for t in _tabs(port)] == [f"{site}/signup"]  # with your tab, and without the agent's
    finally:
        chrome.terminate()
        chrome.wait(timeout=10)


async def test_without_a_window_the_full_chromium_runs_not_the_headless_shell(site) -> None:
    drv = BrowserDriver(headless=True, profile_dir="", cdp_url="", channel="")
    await _launch(drv, site + "/members")
    ua = await drv.page.evaluate("() => navigator.userAgent")
    assert "HeadlessChrome" in ua or "Chrome" in ua
    # The shell is a separate build; the full browser reports the same version through its own executable.
    assert "chrome-headless-shell" not in (drv._browser._impl_obj._browser_type.executable_path or "")
    await drv.close()


def test_a_shown_browser_can_still_screenshot_only_the_page(monkeypatch) -> None:
    monkeypatch.setenv("NIGHTSKILL_BROWSER_VIEWPORT", "1")
    assert BrowserDriver(headless=False, cdp_url="").viewport_only
    monkeypatch.setenv("NIGHTSKILL_BROWSER_VIEWPORT", "")
    assert not BrowserDriver(headless=False, cdp_url="").viewport_only


@pytest.fixture
def todo_site():
    import functools
    import http.server
    import threading

    folder = Path(__file__).resolve().parent.parent / "docker" / "todoapp"
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(folder))
    handler.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/"
    srv.shutdown()


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="a kept profile in a window needs a screen")
async def test_a_kept_profile_in_a_window_launches_again_and_again(todo_site, tmp_path: Path) -> None:
    """Every MCP server process launches the app again. Closing the window's only tab before opening the next one
    left the window without tabs, and by the fourth launch no tab opened ('Failed to open a new tab')."""
    from nightskill.drivers.base import Action

    drv = BrowserDriver(headless=False, profile_dir=str(tmp_path / "profile"))
    try:
        await _launch(drv, todo_site)
        await drv.act(Action(kind="type", role="textbox", name="New task title", text="Pay rent"))
        await drv.act(Action(kind="key", keys="Return"))
        await drv.act(Action(kind="click", role="checkbox", name="Mark Pay rent as done"))
        for _ in range(4):
            await drv.launch({"name": "todo", "kind": "web", "url": todo_site})
            await drv.snapshot()
        await drv.page.evaluate("() => localStorage.setItem('kept', 'yes')")
        await drv.launch({"name": "todo", "kind": "web", "url": todo_site})
        assert await drv.page.evaluate("() => localStorage.getItem('kept')") == "yes"  # the same profile
        assert len(drv._context.pages) == 1  # the old tab was closed, the window stayed
    finally:
        await drv.close()
