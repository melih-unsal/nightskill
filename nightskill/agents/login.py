"""Logging in to a web app whose first page is a login, with you in the loop for what only you know.

When a run opens an app and its first page asks to log in (agents/access.py has already got past certificate
errors, bot checks and cookie walls):

1. With a login saved for the site (Settings page, nightskill/credentials.py), it is typed in.
2. Without one, you are asked for it (a dialog in the control room, a prompt in lite mode). You can give it, and it
   is saved for the site, or choose to go on without logging in. Then the agents explore what is open without a
   login and never submit the login form (the driver refuses), and the run ends when there is nothing more to see.
3. A 2FA code page after the password: you are asked for the code.
4. When the app is reached, the browser's session is saved (nightskill/sessions.py). The next group, the next run
   and the generated tools start logged in, without the password or a code, until the site ends the session.

5. An app that signs in through another site (Sign in with Google, Microsoft, Okta, a company SSO) is signed in by
   you, never by nightskill: you are asked to sign in yourself, in the browser window of the run (--show-browser) or
   with `nightskill login URL --headed` on your machine. The session is saved as in 4, and the run goes on with it.

A saved login that the site refuses ("Invalid password") is asked for again. Nothing here calls a model: the form is
found from its HTML (drivers/login_dom.py), and passwords and codes go only into the site's form.

Groups that start at the same time log in one after the other: the first one asks, the others then start with the
session it saved, so you are asked once per run.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from nightskill import credentials, sessions
from nightskill.events import emit
from nightskill.log import get_logger

log = get_logger(__name__)

Ask = Callable[[str, dict[str, Any]], Awaitable[dict[str, Any] | None]]
MAX_LOGIN_TRIES = 3
MAX_CODE_TRIES = 3

_locks: dict[str, asyncio.Lock] = {}
_decisions: dict[str, str] = {}  # run_id -> "logged_in" | "declined"


def _lock(key: str) -> asyncio.Lock:
    return _locks.setdefault(key, asyncio.Lock())


async def _state(driver: Any) -> dict[str, Any]:
    try:
        return await driver.page_op("login_state")
    except Exception as exc:  # noqa: BLE001 - a driver without page operations (a desktop app)
        return {"stage": "none", "error": str(exc)}


async def login(driver: Any, url: str, ask: Ask | None, note: Callable[[str, dict[str, Any]], Awaitable[None]] | None = None,
                found: dict[str, Any] | None = None) -> dict[str, Any]:
    """Log in on the page the driver shows. `ask(kind, payload)` asks you ("credentials" or "otp") and returns your
    answer, or None to go on without; without `ask`, only a saved login is used and a code page ends with
    status "needs_code". Returns {"ok", "status": "logged_in" | "not_needed" | "declined" | "needs_code" |
    "failed", "note"}."""
    async def say(phase: str, **data: Any) -> None:
        if note is not None:
            await note(phase, data)

    st = found or await _state(driver)
    if st.get("stage") == "sso":
        return await _sign_in_yourself(driver, url, ask, say, st)
    if st.get("stage") not in ("login", "user"):
        return {"ok": True, "status": "not_needed", "note": "no login form on the first page"}
    host = sessions.host_of(url)
    if sessions.lookup(url) is not None:
        # The saved session no longer opens the app (the site ended it): log in afresh, without its old cookies.
        sessions.delete(host)
        if (await driver.page_op("login_reset")).get("ok"):
            st = await _state(driver)
            if st.get("stage") not in ("login", "user"):
                return await login(driver, url, ask, note, found=st)
    cred = credentials.lookup(url)
    reason = "The first page of the app asks to log in."
    for _ in range(MAX_LOGIN_TRIES):
        if cred is None:
            if ask is None:
                return {"ok": False, "status": "failed", "note": f"{host} asks to log in and no login is saved for it"}
            got = await ask("credentials", {"host": host, "url": url, "reason": reason,
                                            "user_label": st.get("user_label") or "User name",
                                            "pass_label": st.get("pass_label") or "Password"})
            if not got or not got.get("username") or not got.get("password"):
                await say("declined", host=host)
                return {"ok": False, "status": "declined", "note": "you chose to go on without logging in"}
            cred = {"username": str(got["username"]), "password": str(got["password"])}
            if got.get("save", True):
                credentials.save(host, cred["username"], cred["password"])
        await say("fill", host=host, user=cred["username"])
        res = await driver.page_op("login_fill", username=cred["username"], password=cred["password"])
        if not res.get("ok"):
            return {"ok": False, "status": "failed", "note": res.get("error", "could not fill the login form")}
        st = await _state(driver)
        tries = 0
        while st.get("stage") == "otp" and tries < MAX_CODE_TRIES:
            tries += 1
            if ask is None:
                return {"ok": False, "status": "needs_code",
                        "note": f"{host} asks for a 2FA code: run `nightskill login {url}` once to give it"}
            await say("code", host=host)
            got = await ask("otp", {"host": host, "url": url, "prompt": st.get("prompt") or "The site asks for a security code.",
                                    "digits": st.get("digits") or 0, "error": st.get("error") if tries > 1 else ""})
            if not got or not str(got.get("code") or "").strip():
                await say("declined", host=host)
                return {"ok": False, "status": "declined", "note": "you chose to go on without the code"}
            await driver.page_op("otp_fill", code=str(got["code"]))
            st = await _state(driver)
        if st.get("stage") == "otp":
            return {"ok": False, "status": "failed", "note": "the site did not take the code"}
        if st.get("stage") in ("login", "user"):
            # Refused: a wrong or changed password. Ask again, saying what the site said.
            err = st.get("error") or "the site showed its login form again"
            reason = f"The saved login for {host} did not work: {err}"
            await say("refused", host=host, error=err)
            cred = None
            continue
        saved = await driver.page_op("login_session")
        state_ = sessions.for_site(saved.get("state") or {}, url) if saved.get("ok") else {}
        if state_.get("cookies"):
            sessions.save(host, state_)
        await say("done", host=host, session_saved=bool(saved.get("ok")))
        return {"ok": True, "status": "logged_in", "note": f"logged in to {host}; the session is saved"}
    return {"ok": False, "status": "failed", "note": "the site refused the login three times"}


SIGN_IN_STAGES = ("login", "user", "otp", "sso")


async def _sign_in_yourself(driver: Any, url: str, ask: Ask | None, say: Callable[..., Awaitable[None]],
                            st: dict[str, Any]) -> dict[str, Any]:
    """Sign in through another site (Google, Microsoft, a company SSO): only you can, so you are asked to.

    Either in the run's own browser window (the page goes on from where you leave it), or with `nightskill login URL
    --headed` on your machine (which saves the session: the run then starts again with it)."""
    host = sessions.host_of(url)
    provider = st.get("provider") or "single sign-on"
    how = (f"{host} signs in with {provider}. Sign in yourself: in the browser window of this run if you can see it "
           f"(learn --show-browser), or run `nightskill login {url} --headed` on this machine. Then say you are done.")
    if ask is None:
        return {"ok": False, "status": "needs_sign_in",
                "note": f"{host} signs in with {provider}: run `nightskill login {url} --headed` once and sign in there"}
    before = sessions.lookup(url)
    for tries in range(MAX_LOGIN_TRIES):
        await say("sso", host=host, provider=provider)
        got = await ask("sso", {"host": host, "url": url, "provider": provider, "how": how,
                                "error": "the app still shows its sign in page" if tries else ""})
        if not got or got.get("action") == "skip":
            await say("declined", host=host)
            return {"ok": False, "status": "declined", "note": "you chose to go on without signing in"}
        now = await _state(driver)
        if now.get("stage") not in SIGN_IN_STAGES:  # signed in in this browser: keep its session
            saved = await driver.page_op("login_session")
            state_ = sessions.for_site(saved.get("state") or {}, url) if saved.get("ok") else {}
            if state_.get("cookies"):
                sessions.save(host, state_)
            await say("done", host=host, session_saved=bool(state_.get("cookies")))
            return {"ok": True, "status": "logged_in", "note": f"signed in to {host} with {provider}"}
        if sessions.lookup(url) and sessions.lookup(url) != before:  # signed in elsewhere: start again with it
            return {"ok": True, "status": "relaunch", "note": f"signed in to {host} with {provider} (saved session)"}
    return {"ok": False, "status": "failed", "note": f"{host} still asks to sign in with {provider}"}


async def ensure_run_login(driver: Any, app_spec: dict[str, Any], run_id: str, agent_id: str | None = None,
                           group_id: str | None = None) -> dict[str, Any]:
    """Called when a group has the app on its screen: log in if its first page asks, once per run."""
    from nightskill import human
    from nightskill.config import get_settings

    if app_spec.get("kind") != "web" or not get_settings().site_login:
        return {"ok": True, "status": "not_needed"}
    url = app_spec.get("url", "")

    async def note(phase: str, data: dict[str, Any]) -> None:
        await emit(run_id, "login", {"phase": phase, **data}, agent_id=agent_id, group_id=group_id)

    async def ask(kind: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        return await human.ask(run_id, kind, payload, agent_id=agent_id)

    st = await _state(driver)
    if st.get("stage") not in ("login", "user", "sso"):
        if run_id not in _decisions and sessions.lookup(url):
            _decisions[run_id] = "logged_in"
            await note("session", {"host": sessions.host_of(url)})  # started logged in: no login, no 2FA
        return {"ok": True, "status": "not_needed"}
    async with _lock(run_id):
        decided = _decisions.get(run_id)
        if decided == "logged_in" and sessions.lookup(url):
            # Another group of this run logged in while this one waited: start again with its session.
            await driver.launch(app_spec)
            st = await _state(driver)
            if st.get("stage") not in SIGN_IN_STAGES:
                return {"ok": True, "status": "logged_in", "note": "started with the session of this run's login"}
        if decided == "declined":
            await driver.page_op("login_guard", on=True)
            return {"ok": False, "status": "declined", "note": "you chose to go on without logging in"}
        res = await login(driver, url, ask, note, found=st)
        if res["status"] == "relaunch":  # signed in outside this browser: the saved session opens the app
            await driver.launch(app_spec)
            st = await _state(driver)
            ok = st.get("stage") not in SIGN_IN_STAGES
            res = ({"ok": True, "status": "logged_in", "note": res["note"]} if ok else
                   {"ok": False, "status": "failed", "note": "the saved session did not open the app"})
        if res["status"] == "logged_in":
            _decisions[run_id] = "logged_in"
        elif res["status"] in ("declined", "failed"):
            _decisions[run_id] = "declined"
            # Back to the first page (not a half done login, such as the code page), and the form stays unsent.
            await driver.launch(app_spec)
            await driver.page_op("login_guard", on=True)
        log.info("run_login", run_id=run_id, status=res["status"])
        return res


def describe(p: dict[str, Any]) -> str:
    """One line for a `login` event (the terminal of lite mode). Never holds a password or a code."""
    host = p.get("host", "")
    return {
        "fill": f"typing the saved login for {host}",
        "code": f"{host} asks for a 2FA code",
        "refused": f"{host} refused the login: {p.get('error') or ''}",
        "done": f"logged in to {host}" + (", session saved (no 2FA next time)" if p.get("session_saved") else ""),
        "session": f"{host} opened with the saved session, no login needed",
        "declined": f"going on without logging in to {host}, as far as it can",
        "sso": f"{host} signs in with {p.get('provider') or 'single sign-on'}: waiting for you to sign in",
    }.get(p.get("phase", ""), f"{p.get('phase')} {host}")


async def refresh_login(driver: Any, app_spec: dict[str, Any]) -> dict[str, Any]:
    """Before the generated tests run: they open the app with the saved session, which the site may have ended or
    replaced since the run logged in (osTicket hands out a new session cookie and drops the old one). Open the app
    as a test does; if it asks to log in, log in again with the saved login, else keep the browser's current
    cookies. Nobody is asked: a login that needs you (a 2FA code, single sign-on) leaves the session as it is."""
    from nightskill.config import get_settings

    url = app_spec.get("url", "")
    if app_spec.get("kind") != "web" or not get_settings().site_login or sessions.lookup(url) is None:
        return {"ok": True, "status": "not_needed"}
    try:
        await driver.launch(app_spec)
        st = await _state(driver)
        if st.get("stage") in SIGN_IN_STAGES:
            return await login(driver, url, None, found=st)
        saved = await driver.page_op("login_session")
        state_ = sessions.for_site(saved.get("state") or {}, url) if saved.get("ok") else {}
        if state_.get("cookies"):
            sessions.save(sessions.host_of(url), state_)
        return {"ok": True, "status": "kept", "note": "the session still opens the app"}
    except Exception as exc:  # noqa: BLE001 - the tests then say what is wrong
        return {"ok": False, "status": "failed", "note": str(exc)}
