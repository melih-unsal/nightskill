"""Saved browser sessions: a site's login from your own Chrome, used by the sandbox browser (nightskill/sessions.py)."""

from __future__ import annotations

import asyncio
import json
import stat
import subprocess
import tempfile
from pathlib import Path

import pytest

from nightskill import sessions
from nightskill.config import EDITABLE_SETTINGS, _base_settings, get_settings, save_overrides

STATE = {
    "cookies": [
        {"name": "sid", "value": "s1", "domain": "online.bank.example", "path": "/"},
        {"name": "pref", "value": "p", "domain": ".bank.example", "path": "/"},
        {"name": "ad", "value": "x", "domain": ".tracker.example", "path": "/"},
        {"name": "other", "value": "y", "domain": "notbank.example", "path": "/"},
    ],
    "origins": [
        {"origin": "https://online.bank.example", "localStorage": [{"name": "k", "value": "v"}]},
        {"origin": "https://mail.example", "localStorage": [{"name": "k", "value": "v"}]},
    ],
}


@pytest.fixture
def store(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(sessions, "sessions_dir", lambda: tmp_path / "sessions")
    return tmp_path / "sessions"


def test_only_the_sites_own_cookies_and_storage_are_kept() -> None:
    state = sessions.for_site(STATE, "https://online.bank.example/login")
    assert sorted(c["name"] for c in state["cookies"]) == ["pref", "sid"]
    assert [o["origin"] for o in state["origins"]] == ["https://online.bank.example"]


@pytest.mark.parametrize("host,site", [
    ("online.bank.example", "bank.example"), ("www.shop.co.uk", "shop.co.uk"), ("shop.com.tr", "shop.com.tr"),
    ("a.b.github.io", "b.github.io"), ("app.hey.io", "hey.io"), ("192.168.1.5", "192.168.1.5"), ("localhost", "localhost")])
def test_the_part_of_a_name_that_one_owner_has(host: str, site: str) -> None:
    assert sessions.site_of(host) == site


def test_a_shop_in_the_uk_does_not_take_every_cookie_of_the_uk() -> None:
    state = {"cookies": [{"name": n, "domain": d} for n, d in (("mine", ".shop.co.uk"), ("login", "id.shop.co.uk"), ("bank", ".bank.co.uk"))],
             "origins": [{"origin": "https://bank.co.uk"}, {"origin": "https://id.shop.co.uk"}]}
    kept = sessions.for_site(state, "https://www.shop.co.uk")
    assert [c["name"] for c in kept["cookies"]] == ["mine", "login"] and kept["origins"] == [{"origin": "https://id.shop.co.uk"}]


def test_a_session_file_is_readable_by_you_alone(store: Path) -> None:
    path = sessions.save("https://online.bank.example/x", {"cookies": [], "origins": []})
    assert path == store / "online.bank.example.json"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(store.stat().st_mode) == 0o700
    with pytest.raises(ValueError):
        sessions.path_for("")


def test_the_list_shows_counts_never_values(store: Path) -> None:
    sessions.save("bank.example", sessions.for_site(STATE, "bank.example"))
    rows = sessions.saved()
    assert [(r["host"], r["cookies"], r["origins"]) for r in rows] == [("bank.example", 2, 1)]
    assert "s1" not in json.dumps(rows)
    assert sessions.delete("bank.example") and not sessions.saved()
    assert not sessions.delete("bank.example")


def test_a_run_gets_the_session_of_its_site_or_a_parent_domain(store: Path, monkeypatch) -> None:
    sessions.save("bank.example", {"cookies": [{"name": "sid"}], "origins": []})
    app = {"name": "b", "kind": "web", "url": "https://online.bank.example/home"}
    launched = sessions.with_session(app)
    assert launched["storage_state"]["cookies"] == [{"name": "sid"}]
    assert "storage_state" not in app  # the spec itself is unchanged
    assert sessions.with_session({"name": "o", "kind": "web", "url": "https://other.example"}) == {
        "name": "o", "kind": "web", "url": "https://other.example"}
    assert "storage_state" not in sessions.with_session({"name": "d", "kind": "desktop", "launch": "x"})
    monkeypatch.setattr(sessions, "enabled", lambda: False)  # switched off: never used
    assert "storage_state" not in sessions.with_session(app)


def test_the_switch_is_on_by_default_and_the_settings_page_can_turn_it_off() -> None:
    assert _base_settings().browser_sessions is True
    assert EDITABLE_SETTINGS["browser_sessions"]("false") is False
    assert EDITABLE_SETTINGS["browser_sessions"](False) is False
    assert EDITABLE_SETTINGS["browser_sessions"]("on") is True
    path = _base_settings().overrides_file
    before = path.read_text() if path.exists() else None
    try:
        save_overrides({"browser_sessions": False})
        assert get_settings().browser_sessions is False
        assert not sessions.enabled()
        save_overrides({"browser_sessions": True})
        assert sessions.enabled()
    finally:
        if before is None:
            path.unlink(missing_ok=True)
        else:
            path.write_text(before)


pw_api = pytest.importorskip("playwright.async_api")


@pytest.fixture
def site():
    from nightskill.demo.captcha_lab import serve

    srv, _ = serve(0)
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


SEEN = "() => document.cookie"


async def test_the_sandbox_browser_starts_logged_in_and_keeps_it_out_of_the_app(site) -> None:
    from nightskill.drivers.browser import BrowserDriver

    host = site.split("//")[1].split(":")[0]
    state = {"cookies": [{"name": "sid", "value": "you", "domain": host, "path": "/", "expires": -1,
                          "httpOnly": False, "secure": False, "sameSite": "Lax"}], "origins": []}
    drv = BrowserDriver(headless=True, profile_dir="", cdp_url="")
    try:
        await drv.launch({"name": "t", "kind": "web", "url": site + "/members", "storage_state": state})
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"no browser: {exc}")
    assert "storage_state" not in drv.app
    assert "sid=you" in await drv.page.evaluate(SEEN)
    await drv.reset()  # every fresh context starts logged in again
    assert "sid=you" in await drv.page.evaluate(SEEN)
    await drv.close()


async def test_export_reads_one_site_out_of_your_running_chrome(site) -> None:
    from tests.test_browser_trust import _free_port, _root, _tabs

    async with pw_api.async_playwright() as p:
        exe = p.chromium.executable_path
    if not Path(exe).exists():
        pytest.skip("no Chromium binary")
    port = _free_port()
    chrome = subprocess.Popen([exe, "--headless=new", f"--remote-debugging-port={port}",
                               f"--user-data-dir={tempfile.mkdtemp(prefix='own-chrome-')}", "--no-first-run",
                               *(["--no-sandbox"] if _root() else []), "about:blank"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
        cdp = f"http://127.0.0.1:{port}"
        async with pw_api.async_playwright() as p:  # "you log in": the site sets a cookie in your Chrome
            b = await p.chromium.connect_over_cdp(cdp)
            await b.contexts[0].add_cookies([
                {"name": "sid", "value": "you", "url": site},
                {"name": "ad", "value": "x", "domain": ".tracker.example", "path": "/"},
            ])
        state = await sessions.export_from_chrome(cdp, site)
        assert [c["name"] for c in state["cookies"]] == ["sid"]
        assert chrome.poll() is None  # your Chrome is still running
    finally:
        chrome.terminate()
        chrome.wait(timeout=10)
