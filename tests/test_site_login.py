"""Site logins: saved credentials, the login and 2FA asked of you, the session saved after it, and the classic
ASP patterns of the Event Budget Desk demo (frames, hover menus, postbacks, popups, confirm and alert)."""

from __future__ import annotations

import asyncio
import json
import stat
from pathlib import Path
from typing import Any

import pytest

from nightskill import credentials, human, sessions
from nightskill.agents.login import login
from nightskill.demo.event_desk import PASSWORD, USER, serve
from nightskill.drivers.base import Action


@pytest.fixture
def store(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(credentials, "credentials_dir", lambda: tmp_path / "credentials")
    monkeypatch.setattr(sessions, "sessions_dir", lambda: tmp_path / "sessions")
    return tmp_path


# Saved logins -------------------------------------------------------------------------------------------------


def test_a_login_is_kept_for_you_alone_and_never_listed_with_its_password(store: Path) -> None:
    path = credentials.save("https://intranet.example/Login.asp", "svc-nightskill", "hunter2")
    assert path == store / "credentials" / "intranet.example.json"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    rows = credentials.saved()
    assert [r["host"] for r in rows] == ["intranet.example"] and rows[0]["username"] == "svc-nightskill"
    assert "hunter2" not in json.dumps(rows)
    # A subdomain finds the login of its site; another site does not.
    assert credentials.lookup("https://app.intranet.example/x") == {"username": "svc-nightskill", "password": "hunter2"}
    assert credentials.lookup("https://other.example/") is None
    assert credentials.delete("intranet.example") and credentials.lookup("https://intranet.example/") is None
    with pytest.raises(ValueError):
        credentials.save("https://intranet.example", "", "x")


def test_a_question_waits_for_your_answer_and_events_never_hold_it(monkeypatch) -> None:
    from nightskill import events

    sent: list[tuple[str, dict[str, Any]]] = []

    import nightskill.agents.orchestrator  # noqa: F401  (imported later, it would take the patched emit as its own)

    async def fake_emit(run_id: str, type_: str, payload: dict[str, Any], **kw: Any) -> None:
        sent.append((type_, payload))

    monkeypatch.setattr(human, "emit", fake_emit)
    monkeypatch.setattr(events, "emit", fake_emit)

    async def go() -> dict[str, Any] | None:
        task = asyncio.create_task(human.ask("run-q", "otp", {"host": "desk.example", "prompt": "code?"}, timeout_s=10))
        for _ in range(50):
            q = await human.pending("run-q")
            if q:
                break
            await asyncio.sleep(0.05)
        assert q and q["kind"] == "otp"
        assert not await human.answer("run-q", "not-this-one", {"action": "submit", "code": "1"})
        assert await human.answer("run-q", q["request_id"], {"action": "submit", "code": "482913"})
        return await task

    got = asyncio.run(go())
    assert got == {"action": "submit", "code": "482913"}
    assert [t for t, _ in sent] == ["input_needed", "input_answered"]
    assert "482913" not in json.dumps(sent)


# The login against a real site (the Event Budget Desk demo) --------------------------------------------------------


async def _driver(url: str, **app: Any):
    from nightskill.drivers.browser import BrowserDriver

    drv = BrowserDriver(headless=True, profile_dir="", cdp_url="", human_mouse="off")
    await drv.launch({"name": "event-desk", "kind": "web", "url": url, **app})
    return drv


def test_login_asks_for_the_login_and_the_2fa_code_once_then_the_saved_session_skips_both(store: Path, chromium: None) -> None:
    srv, lab = serve(0)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    asked: list[str] = []

    async def ask(kind: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        asked.append(kind)
        if kind == "credentials":
            assert payload["host"] == "127.0.0.1"
            return {"username": USER, "password": PASSWORD, "save": True}
        assert "phone ending in 47" in payload["prompt"] and payload["digits"] == 6
        return {"code": lab.code}  # what you read on your phone

    async def go() -> None:
        drv = await _driver(url)
        try:
            res = await login(drv, url, ask)
            assert res["status"] == "logged_in", res
            assert asked == ["credentials", "otp"]
            assert "Event Budget Desk" in await drv.page.title()
        finally:
            await drv.close()
        assert credentials.lookup(url) == {"username": USER, "password": PASSWORD}
        state = sessions.lookup(url)
        assert state and any(c["name"] == "ASPSESSIONID" for c in state["cookies"])

        # Next time (a new run, a generated MCP tool): the saved session opens the app, no login, no code.
        before = (lab.logins, lab.codes_asked)
        drv = await _driver(url, storage_state=state)
        try:
            res = await login(drv, url, ask)
            assert res["status"] == "not_needed"
            assert (lab.logins, lab.codes_asked) == before and asked == ["credentials", "otp"]
        finally:
            await drv.close()

    try:
        asyncio.run(go())
    finally:
        srv.shutdown()


def test_a_saved_login_is_used_without_asking_and_a_wrong_one_is_asked_again(store: Path, chromium: None) -> None:
    srv, lab = serve(0)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    credentials.save(url, USER, "wrong password")
    asked: list[tuple[str, str]] = []

    async def ask(kind: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        asked.append((kind, payload.get("reason", "")))
        if kind == "credentials":
            return {"username": USER, "password": PASSWORD, "save": True}
        return {"code": lab.code}

    async def go() -> None:
        drv = await _driver(url)
        try:
            res = await login(drv, url, ask)
            assert res["status"] == "logged_in", res
        finally:
            await drv.close()

    try:
        asyncio.run(go())
    finally:
        srv.shutdown()
    assert asked[0][0] == "credentials" and "did not work" in asked[0][1]
    assert credentials.lookup(url)["password"] == PASSWORD  # the new one replaced the wrong one


def test_without_anyone_to_ask_a_code_page_stops_with_a_note(store: Path, chromium: None) -> None:
    srv, _ = serve(0)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    credentials.save(url, USER, PASSWORD)

    async def go() -> dict[str, Any]:
        drv = await _driver(url)
        try:
            return await login(drv, url, None)
        finally:
            await drv.close()

    try:
        res = asyncio.run(go())
    finally:
        srv.shutdown()
    assert res["status"] == "needs_code" and "nightskill login" in res["note"]


def test_going_on_without_a_login_never_sends_the_login_form(store: Path, chromium: None) -> None:
    srv, lab = serve(0)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"

    async def ask(kind: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        return None  # "Continue without logging in"

    async def go() -> None:
        drv = await _driver(url)
        try:
            res = await login(drv, url, ask)
            assert res["status"] == "declined"
            await drv.page_op("login_guard", on=True)
            await drv.act(Action(kind="type", selector={"role": "textbox", "name": "User name"}, text="guess"))
            r = await drv.act(Action(kind="click", selector={"role": "button", "name": "Log In"}))
            assert not r.ok and "log" in (r.error or "").lower()
        finally:
            await drv.close()

    try:
        asyncio.run(go())
    finally:
        srv.shutdown()
    assert lab.logins == 0


def test_login_detection_leaves_ordinary_forms_alone(chromium: None) -> None:
    from nightskill.drivers.login_dom import state

    pages = {
        "search": "<h1>Products</h1><form><input name=q placeholder=Search><button>Go</button></form>",
        "promo": "<h1>Checkout</h1><label>Promo code<input name=promo></label><label>Zip code<input name=zip></label>"
                 "<button>Pay</button>",
        "newsletter": "<h1>Blog</h1><form><input type=email placeholder='Your email'><button>Subscribe</button></form>",
    }

    async def go() -> dict[str, str]:
        from nightskill.drivers.browser import BrowserDriver

        drv = BrowserDriver(headless=True, profile_dir="", cdp_url="", human_mouse="off")
        await drv.launch({"name": "forms", "kind": "web", "url": "about:blank"})
        out = {}
        try:
            for name, html in pages.items():
                await drv.page.set_content(html)
                found, _ = await state(drv)
                out[name] = found["stage"]
            await drv.page.set_content("<h1>Sign in</h1><input type=email placeholder=Email><button>Next</button>")
            out["two-step"] = (await state(drv))[0]["stage"]
        finally:
            await drv.close()
        return out

    assert asyncio.run(go()) == {"search": "none", "promo": "none", "newsletter": "none", "two-step": "user"}


# Classic ASP pages ---------------------------------------------------------------------------------------------


def test_frames_hover_menus_postbacks_dialogs_and_popups_of_a_classic_asp_app(store: Path, chromium: None) -> None:
    srv, lab = serve(0)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"

    async def go() -> None:
        drv = await _driver(url)
        try:
            p = drv.page
            await p.fill("#txtUser", USER)
            await p.fill("#txtPassword", PASSWORD)
            await p.click("#btnLogin")
            await p.fill("#txtCode", lab.code)
            await p.click("#btnVerify")
            await p.wait_for_timeout(500)
            snap = await drv.snapshot()
            # The frameset's menu and main frames are read as one screen.
            names = {(e.role, e.name) for e in snap.elements}
            assert ("menuitem", "Events") in names and ("menuitem", "Invoices") in names

            async def act(kind: str, role: str, name: str, text: str | None = None) -> Any:
                r = await drv.act(Action(kind=kind, selector={"role": role, "name": name}, text=text))
                assert r.ok, (kind, name, r.error)
                return await drv.snapshot()

            from nightskill.drivers.statehash import state_hash

            await act("click", "menuitem", "Events")  # a menu that opens on mouse over
            event_list = state_hash(await act("click", "link", "Event list"))
            snap = await act("click", "link", "Summer Gala Dinner")  # javascript:__doPostBack
            assert any(e.name == "Save line" for e in snap.elements)
            await act("type", "textbox", "Item", "Live band")
            await act("type", "textbox", "Supplier", "Blue Notes")
            await act("type", "textbox", "Cost", "2400")
            snap = await act("click", "button", "Save line")  # confirm('Save this budget line?') is accepted
            assert any("confirm" in m and "(OK)" in m for m in snap.messages)
            assert lab.lines[3][-1] == {"item": "Live band", "supplier": "Blue Notes", "cost": 2400}

            await act("click", "menuitem", "Invoices")
            invoices = await act("click", "link", "Supplier invoices")
            # The frameset keeps its address; the page in its content frame tells the screens apart.
            assert any(u.endswith("/Invoices.asp") for u in invoices.frames) and state_hash(invoices) != event_list
            # Back in a frameset: only the content frame navigates, and that is not a 30 s wait for the page.
            started = asyncio.get_running_loop().time()
            r = await drv.act(Action(kind="key", keys="alt+Left"))
            assert r.ok and asyncio.get_running_loop().time() - started < 6
            back = await drv.snapshot()
            assert any(u.endswith("/Events.asp") for u in back.frames), (back.frames, [f.url for f in drv.page.frames])
            await act("click", "menuitem", "Invoices")
            await act("click", "link", "Supplier invoices")
            snap = await act("click", "link", "Preview")  # window.open: the driver follows the popup
            assert snap.window_title.startswith("Popup window")
            snap = await act("click", "button", "Close")  # window.close(): back to the app
            assert not snap.window_title.startswith("Popup window")
        finally:
            await drv.close()

    try:
        asyncio.run(go())
    finally:
        srv.shutdown()


@pytest.mark.parametrize("asked,expected", [(False, "kept"), (True, "deleted")])
def test_a_dangerous_confirm_is_cancelled_unless_it_was_asked_for(chromium: None, asked: bool, expected: str) -> None:
    page = """<button onclick="r.textContent = confirm('Delete this event permanently?') ? 'deleted' : 'kept'">Delete</button>
<button onclick="alert('Cost must be a number')">Check</button><p id=r></p>"""

    async def go() -> tuple[str, list[str]]:
        from nightskill.drivers.browser import BrowserDriver

        drv = BrowserDriver(headless=True, profile_dir="", cdp_url="", human_mouse="off")
        await drv.launch({"name": "dialogs", "kind": "web", "url": "about:blank"})
        try:
            await drv.page.set_content(page)
            res = await drv.act(Action(kind="click", selector={"role": "button", "name": "Delete"}, confirm=asked))
            assert "Delete this event permanently?" in (res.note or "") and ("(OK)" in res.note) is asked
            await drv.act(Action(kind="click", selector={"role": "button", "name": "Check"}))
            snap = await drv.snapshot()
            return await drv.page.text_content("#r") or "", snap.messages
        finally:
            await drv.close()

    result, messages = asyncio.run(go())
    assert result == expected
    assert any("Cost must be a number" in m for m in messages)


# The API the control room uses ------------------------------------------------------------------------------------


def test_the_api_saves_logins_and_passes_your_answer_to_the_run(store: Path, monkeypatch) -> None:
    import httpx

    from nightskill.api.main import app

    async def no_emit(*a: Any, **kw: Any) -> None:
        return None

    monkeypatch.setattr(human, "emit", no_emit)

    async def go() -> None:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            r = await c.put("/api/credentials", json={"site": "https://desk.example", "username": "svc", "password": "pw1"})
            assert r.status_code == 200 and r.json()["credentials"][0]["username"] == "svc"
            assert "pw1" not in r.text and "pw1" not in (await c.get("/api/credentials")).text
            assert (await c.put("/api/credentials", json={"site": "x.example", "username": "a", "password": ""})).status_code == 400

            task = asyncio.create_task(human.ask("run-api", "credentials", {"host": "desk.example"}, timeout_s=10))
            q = None
            for _ in range(50):
                q = (await c.get("/api/runs/run-api/input")).json()["input"]
                if q:
                    break
                await asyncio.sleep(0.05)
            assert q and q["kind"] == "credentials"
            bad = await c.post("/api/runs/run-api/input", json={"request_id": q["request_id"], "username": "u"})
            assert bad.status_code == 400  # no password
            ok = await c.post("/api/runs/run-api/input", json={"request_id": q["request_id"], "username": "u", "password": "p",
                                                               "save": False})
            assert ok.status_code == 200
            assert await task == {"action": "submit", "save": False, "username": "u", "password": "p"}
            stale = await c.post("/api/runs/run-api/input", json={"request_id": q["request_id"], "action": "skip"})
            assert stale.status_code == 409
            assert (await c.delete("/api/credentials/desk.example")).json()["credentials"] == []

    asyncio.run(go())


def test_generated_tools_open_the_app_with_the_saved_session(tmp_path: Path, monkeypatch) -> None:
    from nightskill.runtime import ns_runtime

    (tmp_path / "sessions").mkdir()
    state = {"cookies": [{"name": "ASPSESSIONID", "value": "t", "domain": "desk.example", "path": "/"}], "origins": []}
    (tmp_path / "sessions" / "desk.example.json").write_text(json.dumps(state))
    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path))
    assert ns_runtime.saved_session("https://app.desk.example/Default.asp") == state
    assert ns_runtime.saved_session("https://other.example/") is None
    monkeypatch.setenv("NIGHTSKILL_BROWSER_SESSIONS", "0")
    assert ns_runtime.saved_session("https://desk.example/") is None

    posted: list[dict[str, Any]] = []

    class FakeClient:
        def __enter__(self):  # noqa: ANN204
            return self

        def __exit__(self, *a: Any) -> None:
            return None

        def post(self, path: str, json: dict[str, Any]):  # noqa: ANN201, A002
            posted.append(json)
            return type("R", (), {"status_code": 200, "text": ""})()

    monkeypatch.delenv("NIGHTSKILL_BROWSER_SESSIONS")
    monkeypatch.setattr(ns_runtime, "_client", FakeClient)
    monkeypatch.setattr(ns_runtime, "health", lambda url=None: {"slot": 1, "platform": "web", "app": None})
    monkeypatch.setattr(ns_runtime.time, "sleep", lambda s: None)
    ns_runtime.launch({"name": "desk", "kind": "web", "url": "https://desk.example/"}, force=True)
    assert posted[0]["app"]["storage_state"] == state


# Sign in through another site (Google, Microsoft, SSO) ----------------------------------------------------------

SSO_PAGE = ("<title>Acme Portal</title><h1>Sign in to Acme</h1><a href='#' id=g>Sign in with Google</a>"
            "<button>Continue with Microsoft</button>")


def test_a_sign_in_page_with_only_google_or_microsoft_is_recognised(chromium: None) -> None:
    from nightskill.drivers.login_dom import state

    pages = {
        "sso": SSO_PAGE,
        "open_page": "<title>Recipes</title><h1>Pasta</h1><a href='#'>Sign in with Google</a><p>Boil water.</p>",
        "password_too": "<h1>Log in</h1><form><input name=user><input type=password name=pw><button>Log in</button></form>"
                        "<a href='#'>Sign in with GitHub</a>",
        "company_sso": "<h1>Welcome back</h1><button>Log in with SSO</button>",
    }

    async def go() -> dict[str, Any]:
        from nightskill.drivers.browser import BrowserDriver

        drv = BrowserDriver(headless=True, profile_dir="", cdp_url="", human_mouse="off")
        await drv.launch({"name": "forms", "kind": "web", "url": "about:blank"})
        out = {}
        try:
            for name, html in pages.items():
                await drv.page.set_content(html)
                found, _ = await state(drv)
                out[name] = (found["stage"], found.get("provider"))
        finally:
            await drv.close()
        return out

    assert asyncio.run(go()) == {"sso": ("sso", "Google"), "open_page": ("none", None),
                                 "password_too": ("login", None), "company_sso": ("sso", "single sign-on")}


def test_the_providers_own_sign_in_page_is_never_typed_into() -> None:
    from nightskill.drivers.login_dom import provider_of

    assert provider_of("https://accounts.google.com/v3/signin/identifier?x=1", "https://portal.acme.example/") == "Google"
    assert provider_of("https://login.microsoftonline.com/common/oauth2", "https://portal.acme.example/") == "Microsoft"
    assert provider_of("https://acme.okta.com/login", "https://portal.acme.example/") == "Okta"
    assert provider_of("https://github.com/login", "https://github.com/") is None  # learning GitHub itself
    assert provider_of("https://portal.acme.example/home", "https://portal.acme.example/") is None


def _sso_site() -> tuple[Any, str]:
    import http.server
    import threading

    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            signed_in = "sid=ok" in (self.headers.get("Cookie") or "")
            body = ("<title>Acme Portal</title><h1>Dashboard</h1><p>3 open orders</p>" if signed_in else SSO_PAGE).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a: Any) -> None:
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


def test_you_sign_in_with_google_yourself_and_the_session_is_kept(store: Path, chromium: None) -> None:
    srv, url = _sso_site()
    asked: list[dict[str, Any]] = []

    async def go() -> None:
        drv = await _driver(url)
        try:
            async def ask(kind: str, payload: dict[str, Any]) -> dict[str, Any] | None:
                asked.append({"kind": kind, **payload})
                # You sign in in the run's browser window: the provider sends you back with a session cookie.
                await drv.page.context.add_cookies([{"name": "sid", "value": "ok", "url": url}])
                await drv.page.goto(url)
                return {"action": "submit"}

            res = await login(drv, url, ask)
            assert res["status"] == "logged_in", res
        finally:
            await drv.close()

    try:
        asyncio.run(go())
    finally:
        srv.shutdown()
    assert [a["kind"] for a in asked] == ["sso"] and asked[0]["provider"] == "Google"
    assert "nightskill login" in asked[0]["how"] and "--headed" in asked[0]["how"]
    assert any(c["name"] == "sid" for c in sessions.lookup(url)["cookies"])
    assert credentials.lookup(url) is None  # nothing to type, nothing saved but the session


def test_signing_in_elsewhere_or_going_on_without(store: Path, chromium: None) -> None:
    srv, url = _sso_site()

    async def go() -> list[str]:
        out = []
        drv = await _driver(url)
        try:
            async def elsewhere(kind: str, payload: dict[str, Any]) -> dict[str, Any] | None:
                # `nightskill login URL --headed` on your machine saved the session meanwhile.
                sessions.save("127.0.0.1", {"cookies": [{"name": "sid", "value": "ok", "domain": "127.0.0.1", "path": "/",
                                                         "expires": -1, "httpOnly": False, "secure": False,
                                                         "sameSite": "Lax"}], "origins": []})
                return {"action": "submit"}

            out.append((await login(drv, url, elsewhere))["status"])
            out.append((await login(drv, url, lambda k, p: _skip()))["status"])
            out.append((await login(drv, url, None))["status"])
        finally:
            await drv.close()
        return out

    try:
        assert asyncio.run(go()) == ["relaunch", "declined", "needs_sign_in"]
    finally:
        srv.shutdown()


async def _skip() -> dict[str, Any]:
    return {"action": "skip"}


def test_going_on_without_signing_in_never_starts_a_sign_in_with_google(chromium: None) -> None:
    from nightskill.drivers.browser import NO_LOGIN

    async def go() -> tuple[bool, bool]:
        drv = await _driver("about:blank")
        try:
            await drv.page.set_content(SSO_PAGE + "<a href='#about'>About Acme</a>")
            drv.app = {**drv.app, "no_login": True}
            google = await drv.act(Action(kind="click", selector={"role": "link", "name": "Sign in with Google"}))
            about = await drv.act(Action(kind="click", selector={"role": "link", "name": "About Acme"}))
        finally:
            await drv.close()
        return google.ok or google.error != NO_LOGIN, about.ok

    assert asyncio.run(go()) == (False, True)


def test_a_session_the_site_ended_is_dropped_before_logging_in_again(store: Path, chromium: None) -> None:
    """osTicket ends a staff session after 30 minutes, and refuses a login form sent with the old cookie."""
    srv, lab = serve(0)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    credentials.save("127.0.0.1", USER, PASSWORD)
    stale = {"cookies": [{"name": "ASPSESSIONID", "value": "ended-long-ago", "domain": "127.0.0.1", "path": "/",
                          "expires": -1, "httpOnly": False, "secure": False, "sameSite": "Lax"}], "origins": []}
    sessions.save("127.0.0.1", stale)

    async def ask(kind: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        return {"code": lab.code} if kind == "otp" else None

    async def go() -> dict[str, Any]:
        drv = await _driver(url, storage_state=stale)
        try:
            return await login(drv, url, ask)
        finally:
            await drv.close()

    try:
        res = asyncio.run(go())
    finally:
        srv.shutdown()
    assert res["status"] == "logged_in", res
    cookies = sessions.lookup(url)["cookies"]
    assert not any(c["value"] == "ended-long-ago" for c in cookies)  # the new session replaced the old one


def test_the_tests_get_a_session_that_still_opens_the_app(store: Path, chromium: None) -> None:
    """Before the generated tests run, the saved session is checked: kept (with the browser's current cookies)
    while it opens the app, logged in again when the site ended it. Nobody is there to give a 2FA code."""
    from nightskill.agents.login import refresh_login

    srv, lab = serve(0)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    credentials.save("127.0.0.1", USER, PASSWORD)

    async def ask(kind: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        return {"code": lab.code} if kind == "otp" else None

    async def go() -> tuple[dict[str, Any], dict[str, Any]]:
        drv = await _driver(url)
        try:
            assert (await login(drv, url, ask))["status"] == "logged_in"
            app = {"name": "event-desk", "kind": "web", "url": url}
            kept = await refresh_login(drv, {**app, "storage_state": sessions.lookup(url)})
            sessions.save("127.0.0.1", {"cookies": [{"name": "ASPSESSIONID", "value": "ended", "domain": "127.0.0.1",
                                                     "path": "/", "expires": -1, "httpOnly": False, "secure": False,
                                                     "sameSite": "Lax"}], "origins": []})
            await drv.page_op("login_reset")
            ended = await refresh_login(drv, {**app, "storage_state": sessions.lookup(url)})
            return kept, ended
        finally:
            await drv.close()

    try:
        kept, ended = asyncio.run(go())
    finally:
        srv.shutdown()
    assert kept["status"] == "kept"
    assert ended["status"] == "needs_code" and not ended["ok"]  # a code page with nobody to ask: stops, says why


# A login behind a link, in web components, and a site that is open to all -------------------------------------------


def _open_site() -> tuple[Any, str, dict[str, Any]]:
    """Open to all, with "Log In" in a component. It opens a dialog whose fields are components too, answers late and
    without loading a page, and /_end ends every session."""
    import http.server
    import threading

    seen: dict[str, Any] = {"logins": [], "sids": set()}
    page = """<!doctype html><title>Pinwheel</title><input type=search name=q placeholder=Search><nav-bar></nav-bar><main></main><log-in></log-in>
<script>const ME=%s;
customElements.define('x-field',class extends HTMLElement{connectedCallback(){this.attachShadow({mode:'open'}).innerHTML='<input type="'+(this.getAttribute('kind')||'text')+'">'}
 get value(){return this.shadowRoot.firstChild.value}});
customElements.define('nav-bar',class extends HTMLElement{connectedCallback(){const r=this.attachShadow({mode:'open'});
 r.innerHTML=ME?'<button>Log Out</button>':'<a href="#in" role=button>Log In</a>';
 if(!ME)r.firstChild.onclick=(e)=>{e.preventDefault();setTimeout(()=>document.querySelector('log-in').open(''),400)}}});
customElements.define('log-in',class extends HTMLElement{open(err){const r=this.shadowRoot||this.attachShadow({mode:'open'});
 r.innerHTML='<h2>Welcome</h2><p role=alert>'+err+'</p><x-field name=username label="Email or username"></x-field><x-field kind=password label=Password></x-field><button>Log In</button><a href="/f">Forgot password?</a>';
 r.querySelector('button').onclick=async()=>{const f=r.querySelectorAll('x-field');await new Promise(z=>setTimeout(z,900));
  const a=await(await fetch('/login',{method:'POST',body:f[0].value+' '+f[1].value})).json();a.ok?location.reload():this.open(a.error)}}});
document.querySelector('main').textContent=ME?'Hello '+ME:'Read what others wrote.';</script>"""

    class H(http.server.BaseHTTPRequestHandler):
        def _out(self, body: str, kind: str = "text/html", sid: str = "") -> None:
            self.send_response(200)
            self.send_header("Content-Type", kind)
            if sid:
                self.send_header("Set-Cookie", f"sid={sid}; Path=/")
            self.end_headers()
            self.wfile.write(body.encode())

        def do_GET(self) -> None:  # noqa: N802
            sid = (self.headers.get("Cookie") or "").partition("sid=")[2].split(";")[0]
            self._out(page % ("'ada'" if sid in seen["sids"] else "''"))

        def do_POST(self) -> None:  # noqa: N802
            said = self.rfile.read(int(self.headers["Content-Length"])).decode()
            seen["logins"].append(said)
            if said != "ada s3cret":
                return self._out('{"ok":false,"error":"Invalid username or password."}', "application/json")
            seen["sids"].add(sid := f"s{len(seen['logins'])}")
            self._out('{"ok":true}', "application/json", sid)

        def log_message(self, *a: Any) -> None:
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/", seen


def test_a_saved_login_is_used_behind_the_log_in_link_of_an_open_page(store: Path, chromium: None) -> None:
    from nightskill.agents.login import wanted

    srv, url, seen = _open_site()

    async def go() -> None:
        drv = await _driver(url)
        try:
            st = await drv.page_op("login_state")
            assert st["stage"] == "none" and st["door"] == "Log In"
            assert not wanted(st, url)  # nothing saved for it: an open site is used as it is
            assert (await login(drv, url, None))["status"] == "not_needed" and not seen["logins"]
            credentials.save(url, "ada", "s3cret")
            assert wanted(st, url)
            res = await login(drv, url, None)
            assert res["status"] == "logged_in", res
            assert seen["logins"] == ["ada s3cret"] and "Hello ada" in await drv.page.inner_text("main")
            assert "door" not in await drv.page_op("login_state")  # it offers to log out now
            seen["sids"].clear()  # the site ends the session: the saved login renews it
            await drv.page.reload()
            assert (await login(drv, url, None))["status"] == "logged_in" and len(seen["logins"]) == 2
        finally:
            await drv.close()

    try:
        asyncio.run(go())
    finally:
        srv.shutdown()


def test_a_refused_login_is_sent_once_when_nobody_can_be_asked(store: Path, chromium: None) -> None:
    srv, url, seen = _open_site()
    credentials.save(url, "ada", "old one")

    async def go() -> None:
        drv = await _driver(url)
        try:
            res = await login(drv, url, None)
            assert not res["ok"] and "Invalid username or password" in res["note"]
            assert len(seen["logins"]) == 1  # a site locks an account after a few wrong ones
        finally:
            await drv.close()

    try:
        asyncio.run(go())
    finally:
        srv.shutdown()


class _Pages:
    """A driver whose login form is answered by a script: the states after each login_fill."""

    def __init__(self, *states: dict[str, Any], opens: dict[str, Any] | None = None) -> None:
        self.states, self.opens, self.fills = list(states), opens, 0

    async def page_op(self, op: str, **kw: Any) -> dict[str, Any]:
        if op == "login_open":
            return {"ok": True, **(self.opens or {})}
        if op == "login_fill":
            self.fills += 1
        if op == "login_state":
            return self.states.pop(0)
        return {"ok": True}


def test_a_picture_that_was_read_wrong_is_read_again_and_the_login_is_kept(store: Path) -> None:
    credentials.save("https://shop.example", "ada", "s3cret")
    page, solved = _Pages({"stage": "login", "error": "Wrong code, type the new one."}, {"stage": "none"}), []

    async def solve() -> None:
        solved.append(1)

    res = asyncio.run(login(page, "https://shop.example/", None, found={"stage": "login"}, solve=solve))
    assert res["status"] == "logged_in" and page.fills == 2 and len(solved) == 2


def test_a_password_is_not_typed_on_another_site_that_the_link_leads_to(store: Path) -> None:
    from nightskill.agents.login import _one_site

    credentials.save("https://shop.example", "ada", "s3cret")
    page = _Pages(opens={"stage": "login", "url": "https://elsewhere.example.net/login"})
    res = asyncio.run(login(page, "https://shop.example/", None, found={"stage": "none", "door": "Log in"}))
    assert not res["ok"] and page.fills == 0 and "elsewhere.example.net" in res["note"]
    assert _one_site("accounts.shop.example", "www.shop.example") and _one_site("shop.co.uk", "login.shop.co.uk")
    assert not _one_site("shop.co.uk", "other.co.uk") and not _one_site("10.0.0.1", "10.1.0.1")


def test_a_password_stays_here_when_the_first_page_sends_you_to_another_site(store: Path) -> None:
    credentials.save("https://shop.example", "ada", "s3cret")
    there = {"stage": "login", "url": "https://shop-login.example.net/in"}
    page = _Pages()
    res = asyncio.run(login(page, "https://shop.example/", None, found=there))
    assert not res["ok"] and page.fills == 0 and "shop-login.example.net asks to log in" in res["note"]

    asked = []

    async def ask(kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        asked.append(payload)
        return {"username": "ada", "password": "other"}

    async def solve() -> None:
        return None

    page = _Pages({"stage": "none"})
    assert asyncio.run(login(page, "https://shop.example/", ask, found=there, solve=solve))["ok"] and page.fills == 1
    assert asked[0]["host"] == "shop-login.example.net" and "another site" in asked[0]["reason"]
    assert credentials.lookup("https://shop.example")["password"] == "s3cret"
    assert credentials.lookup("https://shop-login.example.net")["password"] == "other"


def test_a_generated_tool_logs_in_again_with_the_saved_login(store: Path, monkeypatch) -> None:
    from nightskill.agents import login as L
    from nightskill.runtime import ns_runtime as rt

    app, tried = {"name": "shop", "kind": "web", "url": "https://shop.example/"}, []
    monkeypatch.setattr(rt, "_data_dirs", lambda: [store])
    monkeypatch.setattr(rt, "_no_login", {})
    monkeypatch.setattr(rt, "_PageOps", lambda: _Pages({"stage": "login"}, {"stage": "login"}, {"stage": "login"}))

    async def answer(driver: Any, url: str, ask: Any, **kw: Any) -> dict[str, Any]:
        tried.append(url)
        return {"ok": len(tried) == 1, "status": "logged_in" if len(tried) == 1 else "failed"}

    monkeypatch.setattr(L, "login", answer)
    assert not rt.sign_in(app) and not tried  # no saved login: the page is left as it is
    credentials.save("https://shop.example", "ada", "s3cret")
    assert not rt.sign_in({**app, "kind": "desktop"}) and rt.sign_in(app) and len(tried) == 1
    assert not rt.sign_in(app) and len(tried) == 2  # refused
    assert not rt.sign_in(app) and len(tried) == 2  # and not sent again with each call


def test_credentials_set_asks_for_what_is_missing(store: Path, monkeypatch) -> None:
    from typer.testing import CliRunner

    from nightskill import cli

    monkeypatch.setenv("NIGHTSKILL_SITE_PASSWORD", "s3cret")
    out = CliRunner().invoke(cli.app, ["credentials", "set", "shop.example"])
    assert out.exit_code != 0 and "--user" in out.output
    out = CliRunner().invoke(cli.app, ["credentials", "set", "shop.example", "--user", "ada"])
    assert out.exit_code == 0 and "s3cret" not in out.output
    assert credentials.lookup("https://www.shop.example/") == {"username": "ada", "password": "s3cret"}


def test_in_the_browser_a_password_does_not_follow_the_app_to_another_site(store: Path, chromium: None) -> None:
    """The app's own first page sends the browser on, as an open redirect does. What the other site is sent is written down."""
    import http.server
    import threading

    sent: list[str] = []

    class Site(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            here = self.headers["Host"]
            if here.startswith("shop.localhost"):
                self.send_response(302)
                self.send_header("Location", f"http://other.localhost:{here.rpartition(':')[2]}/login")
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("content-type", "text/html")
            self.end_headers()
            self.wfile.write(b"<title>Sign in</title><form method=post><label>User name <input name=u></label>"
                             b"<label>Password <input type=password name=p></label><button>Log in</button></form>")

        def do_POST(self) -> None:  # noqa: N802
            sent.append(self.rfile.read(int(self.headers["content-length"])).decode())
            self.do_GET()

        def log_message(self, *a: Any) -> None:
            return None

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://shop.localhost:{srv.server_address[1]}/"
    credentials.save(url, "ada", "s3cret")

    async def go() -> dict[str, Any]:
        drv = await _driver(url)
        try:
            return await login(drv, url, None)
        finally:
            await drv.close()

    try:
        res = asyncio.run(go())
    finally:
        srv.shutdown()
    assert sent == [] and not res["ok"] and "other.localhost asks to log in" in res["note"]
