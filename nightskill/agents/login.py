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

   A site whose first page is open to all, with a "Log in" link or button on it, is logged in to as well when a login is
   saved for it: the page's own link is followed to the form. Nobody is asked for a login there.

5. An app that signs in through another site (Sign in with Google, Microsoft, Okta, a company SSO) is signed in by
   you, never by nightskill: you are asked to sign in yourself, in the browser window of the run (--show-browser) or
   with `nightskill login URL --headed` on your machine. The session is saved as in 4, and the run goes on with it.

A text CAPTCHA inside the login form is answered first, by the solver of agents/captcha.py under its own settings.

The same login() serves `learn`, `teach` (Lesson.sign_in) and the generated tools (ns_runtime.sign_in): a saved login is
enough for each of them, and a session that the site ended is renewed with it.

A saved login that the site refuses ("Invalid password") is asked for again. Nothing here calls a model: the form is
found from its HTML (drivers/login_dom.py), and passwords and codes go only into the site's form.

Groups that start at the same time log in one after the other: the first one asks, the others then start with the
session it saved, so you are asked once per run.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable, Callable
from typing import Any

from nightskill import credentials, sessions
from nightskill.events import emit
from nightskill.log import get_logger

log = get_logger(__name__)

Solve = Callable[[], Awaitable[Any]]
Ask = Callable[[str, dict[str, Any]], Awaitable[dict[str, Any] | None]]
MAX_LOGIN_TRIES = 3
MAX_CODE_TRIES = 3
SIGN_IN_STAGES = ("login", "user", "otp", "sso")
CODE_RX = re.compile(r"captcha|(security|verification|picture|image) code|code (you|in|from|on)\b|wrong code", re.I)

_locks: dict[str, asyncio.Lock] = {}
_decisions: dict[str, str] = {}  # run_id -> "logged_in" | "declined"


def _lock(key: str) -> asyncio.Lock:
    return _locks.setdefault(key, asyncio.Lock())


async def _state(driver: Any) -> dict[str, Any]:
    try:
        return await driver.page_op("login_state")
    except Exception as exc:  # noqa: BLE001 - a driver without page operations (a desktop app)
        return {"stage": "none", "error": str(exc)}


def _one_site(a: str, b: str) -> bool:
    """accounts.shop.example and www.shop.example are one site. shop.co.uk and other.co.uk are two."""
    a, b = a.removeprefix("www."), b.removeprefix("www.")
    if {a, b} <= {"localhost", "127.0.0.1", "::1"}:
        return True
    if a == b or a.endswith("." + b) or b.endswith("." + a):
        return True
    x, y = a.split("."), b.split(".")
    n = 3 if len(x) > 2 and len(x[-2]) <= 3 and len(x[-1]) == 2 else 2
    return len(x) >= n and len(y) >= n and x[-n:] == y[-n:] and not a.replace(".", "").isdigit()


def wanted(st: dict[str, Any], url: str) -> bool:
    """Whether the page asks to log in, or is open to all with a "Log in" on it and a login is saved for the site."""
    return st.get("stage") in SIGN_IN_STAGES or bool(st.get("door") and credentials.lookup(url))


async def keep_session(driver: Any, url: str) -> bool:
    """Save the browser's session for the site: the next run and the tools start with it."""
    saved = await driver.page_op("login_session")
    state_ = sessions.for_site(saved.get("state") or {}, url) if saved.get("ok") else {}
    if state_.get("cookies"):
        sessions.save(sessions.host_of(url), state_)
    return bool(state_.get("cookies"))


def _solver(driver: Any, url: str, **context: Any) -> Solve:
    async def solve() -> None:
        from nightskill.agents import captcha
        from nightskill.models.llm import CallContext

        if await captcha.has_captcha(driver):
            await captcha.solve_page(driver, CallContext(role="captcha", **(context or {"persist": False})), url)
    return solve


async def login(driver: Any, url: str, ask: Ask | None, note: Callable[[str, dict[str, Any]], Awaitable[None]] | None = None,
                found: dict[str, Any] | None = None, solve: Solve | None = None) -> dict[str, Any]:
    """Log in on the page the driver shows. `ask(kind, payload)` asks you ("credentials" or "otp") and returns your
    answer, or None to go on without; without `ask`, only a saved login is used and a code page ends with
    status "needs_code". Returns {"ok", "status": "logged_in" | "not_needed" | "declined" | "needs_code" |
    "failed", "note"}."""
    async def say(phase: str, **data: Any) -> None:
        if note is not None:
            await note(phase, data)

    st = found or await _state(driver)
    solve = solve or _solver(driver, url)
    behind = st.get("stage") == "none" and bool(st.get("door")) and credentials.lookup(url) is not None
    if behind:
        await say("open", host=sessions.host_of(url), label=st["door"])
        st = await driver.page_op("login_open")
        there = sessions.host_of(st.get("url") or url)
        if st.get("stage") in ("login", "user") and not _one_site(there, sessions.host_of(url)):
            return {"ok": False, "status": "failed", "note": f"the login is on another site ({there}): the password saved for "
                                                             f"{sessions.host_of(url)} was not typed there"}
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
                return await login(driver, url, ask, note, found=st, solve=solve)
    reason = "The first page of the app asks to log in."
    cred = credentials.lookup(url)
    codes = refused = 0
    while refused < MAX_LOGIN_TRIES:
        form = str(st.get("url") or "")
        if form.startswith("http") and not _one_site(sessions.host_of(form), host):
            # The app sent the browser to another site. A login goes only to the site it was saved for, so this app's stays here.
            reason = f"{host} leads to a login page on another site: {sessions.host_of(form)}."
            host, cred = sessions.host_of(form), credentials.lookup(form)
        if cred is None:
            if ask is None:
                return {"ok": False, "status": "failed", "note": reason.rstrip(".") if refused else
                        f"{host} asks to log in and no login is saved for it"}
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
        await solve()  # a picture with a code in the form: its field is filled, the form is sent with the login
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
            if CODE_RX.search(err) and codes < MAX_CODE_TRIES:  # the picture was read wrong, not the password
                codes += 1
                continue
            reason = f"The saved login for {host} did not work: {err}"
            await say("refused", host=host, error=err)
            cred, refused = None, refused + 1
            continue
        for _ in range(5 if behind else 0):  # the page still says "Log in": it may be drawing itself again
            if not st.get("door"):
                break
            await asyncio.sleep(1)
            st = await _state(driver)
        if behind and st.get("door"):
            return {"ok": False, "status": "failed", "note": f"{host} still offers to log in after the login"}
        await say("done", host=host, session_saved=await keep_session(driver, url))
        return {"ok": True, "status": "logged_in", "note": f"logged in to {host}; the session is saved"}
    return {"ok": False, "status": "failed", "note": "the site refused the login three times"}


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
    door = st.get("stage") == "none" and _decisions.get(run_id) != "open" and wanted(st, url)
    if st.get("stage") not in ("login", "user", "sso") and not door:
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
            if not wanted(st, url):
                return {"ok": True, "status": "logged_in", "note": "started with the session of this run's login"}
        if decided == "declined":
            await driver.page_op("login_guard", on=True)
            return {"ok": False, "status": "declined", "note": "you chose to go on without logging in"}
        res = await login(driver, url, ask, note, found=st,
                          solve=_solver(driver, url, run_id=run_id, agent_id=agent_id, group_id=group_id))
        if res["status"] == "relaunch":  # signed in outside this browser: the saved session opens the app
            await driver.launch(app_spec)
            st = await _state(driver)
            ok = not wanted(st, url)
            res = ({"ok": True, "status": "logged_in", "note": res["note"]} if ok else
                   {"ok": False, "status": "failed", "note": "the saved session did not open the app"})
        if res["status"] == "logged_in":
            _decisions[run_id] = "logged_in"
            if door:
                await driver.launch(app_spec)  # the app's first page, not where the login ended
        elif door and res["status"] == "not_needed":
            _decisions[run_id] = "open"  # that "Log in" leads to no login form: the app is explored as it opens
            await driver.launch(app_spec)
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
        "open": f"opening the login of {host} ({p.get('label') or 'Log in'})",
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
        if wanted(st, url):
            return await login(driver, url, None, found=st)
        await keep_session(driver, url)
        return {"ok": True, "status": "kept", "note": "the session still opens the app"}
    except Exception as exc:  # noqa: BLE001 - the tests then say what is wrong
        return {"ok": False, "status": "failed", "note": str(exc)}
