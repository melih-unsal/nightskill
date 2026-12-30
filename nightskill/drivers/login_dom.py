"""The browser side of logging in (agents/login.py): find a login form or a 2FA code field, fill it, save the session.

No model looks at a login page: the form is found from what HTML says (a password field, autocomplete, the field
names and labels), and the user name, password and code are typed by this code only. Login forms in the app's
own frames count too (an old frameset app logs in inside a frame), and so do web components (open shadow roots).

Page operations (BrowserDriver.page_op, so they also work through the sandbox daemon):

- `login_state`: where the page is: `{"stage": "login" | "user" | "otp" | "sso" | "none", ...}`. "user" is the first
  step of a two step login (only the user name on the page, the password comes next). "sso": the app signs in through
  another site (Sign in with Google, Microsoft, Okta, ...), or the browser is on that site's sign in page. Nothing
  is typed there: you sign in yourself (agents/login.py).
- `login_open`: clicks the page's own "Log in" link or button (`door` in the state of a page that is open to all) and
  waits for the form behind it, on a page of its own or in a dialog.
- `login_fill(username, password)`: types them into the form and submits it (both steps of a two step login).
- `otp_fill(code)`: types the code (one field, or one field per digit) and submits it.
- `login_session`: the browser's cookies and storage, to keep the login (nightskill/sessions.py).
- `login_reset`: forget the site's cookies and open the page again (a saved session the site no longer takes).
- `login_guard(on)`: the user chose not to log in: the agents may look at the login form but not submit it.
"""

from __future__ import annotations

import random
import time
from typing import Any

FIND_JS = r"""() => {
  const vis = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 2 && r.height > 2 && s.visibility !== 'hidden' && s.display !== 'none'; };
  // Everything below `root` that matches, in the order of the page, inside open shadow roots too.
  const all = (sel, root = document) => { const out = [];
    const walk = (r) => { for (const e of r.querySelectorAll('*')) { if (e.matches(sel)) out.push(e); if (e.shadowRoot) walk(e.shadowRoot); } };
    walk(root); return out; };
  const up = (el) => el.parentElement || (el.getRootNode() instanceof ShadowRoot ? el.getRootNode().host : null);
  const formOf = (el) => { for (let e = el; e; e = up(e)) if (e.tagName === 'FORM') return e; return el.form || document.body; };
  // A component <x-input name="username"> says on its own tag what the bare input inside it is for.
  const host = (el) => { const h = el.getRootNode() instanceof ShadowRoot ? el.getRootNode().host : null;
    return h ? ['label', 'aria-label', 'placeholder', 'name', 'id'].map((a) => h.getAttribute(a) || '').filter(Boolean) : []; };
  const label = (el) => !el ? '' : (((el.labels && el.labels[0] && el.labels[0].innerText) || el.getAttribute('aria-label')
    || el.placeholder || el.name || el.id || host(el)[0] || '') + '').replace(/\s+/g, ' ').trim().slice(0, 60);
  const words = (el) => [label(el), el.name, el.id, el.placeholder, el.getAttribute('aria-label'), ...host(el)].join(' ');
  const errors = () => [...all('[role=alert], .error, .err, .alert-danger, .alert-error, .validation-summary-errors, .text-danger, .field-validation-error, .errornote')]
    .filter(vis).map((e) => e.innerText.replace(/\s+/g, ' ').trim()).filter(Boolean).join(' ').slice(0, 200);
  const textInputs = (root) => all('input', root).filter(vis)
    .filter((i) => ['text', 'email', 'tel', 'number', ''].includes((i.getAttribute('type') || 'text').toLowerCase()));
  const submitOf = (root, rx) => {
    const btns = all('button, input[type=submit], input[type=button], input[type=image], [role=button], a', root).filter(vis);
    const name = (b) => (b.value || b.innerText || b.getAttribute('aria-label') || b.title || '').trim();
    return btns.find((b) => (b.type === 'submit' || b.tagName === 'INPUT' && b.type === 'image') && !/forgot|reset|cancel|back/i.test(name(b)))
      || btns.find((b) => rx.test(name(b)) && !/forgot|reset|cancel|back|create|register|sign ?up/i.test(name(b)));
  };
  all('[data-ns-login]').forEach((e) => e.removeAttribute('data-ns-login'));
  const tag = (el, k) => { if (el) el.setAttribute('data-ns-login', k); };
  const SUBMIT = /log ?in|sign ?in|log ?on|submit|continue|next|enter|go|verify|confirm|ok/i;
  const pw = all('input[type=password]').filter(vis);
  if (pw.length) {
    const pass = pw[0]; const form = formOf(pass);
    const inputs = textInputs(form);
    const USER = /user|login|logon|e-?mail|account|uid|name|id\b/i;
    let user = inputs.find((i) => /username|email/.test(i.autocomplete || '')) || inputs.find((i) => USER.test(words(i)));
    if (!user) {
      const order = all('input', form);
      const before = inputs.filter((i) => order.indexOf(i) < order.indexOf(pass));
      user = before[before.length - 1] || null;
    }
    const submit = submitOf(form, SUBMIT);
    tag(user, 'user'); tag(pass, 'pass'); tag(submit, 'submit');
    return {stage: 'login', user: !!user, user_label: label(user), pass_label: label(pass), submit: !!submit,
            submit_label: submit ? (submit.value || submit.innerText || '').trim().slice(0, 40) : '', error: errors()};
  }
  const inputs = textInputs(document);
  // A code: one field (autocomplete one-time-code, or named like a code), or one field per digit. A field only
  // called "code" (a promo code, a zip code) counts when the page says a code was sent or is for verification.
  const pageText = (document.title + ' ' + (document.body.innerText || '').slice(0, 3000));
  const ABOUT_2FA = /sent|verif|authenticat|two.?(step|factor)|2fa|security|one.?time/i.test(pageText);
  const STRONG = /otp|one.?time|2fa|two.?factor|mfa|verif|security.?code|auth\w*.?code|passcode/i;
  const WEAK = /code|token|\bpin\b/i;
  const singles = inputs.filter((i) => i.maxLength === 1);
  let fields = [];
  if (singles.length >= 4 && singles.length <= 8 && ABOUT_2FA) fields = singles;
  else {
    const f = inputs.find((i) => i.autocomplete === 'one-time-code') || inputs.find((i) => STRONG.test(words(i)))
      || (ABOUT_2FA ? inputs.find((i) => WEAK.test(words(i))) : null);
    if (f && inputs.length <= 3) fields = [f];
  }
  if (fields.length) {
    fields.forEach((f, i) => tag(f, 'otp' + i));
    const form = formOf(fields[0]);
    const submit = submitOf(form, /verify|continue|submit|sign ?in|log ?in|confirm|next|ok/i); tag(submit, 'submit');
    const skip = new Set([label(fields[0]), errors()].filter(Boolean));  // the field's label and an error are not the prompt
    const prompt = (document.body.innerText || '').split('\n').map((t) => t.trim())
      .filter((t) => t.length > 8 && t.length < 220 && !skip.has(t) && /\s/.test(t) && /code|verif|authenticat|sent|phone|e-?mail|app/i.test(t))
      .sort((a, b) => /sent|phone|e-?mail|app/i.test(b) - /sent|phone|e-?mail|app/i.test(a)).slice(0, 1).join(' ');
    return {stage: 'otp', digits: fields.length > 1 ? fields.length : (fields[0].maxLength > 0 && fields[0].maxLength < 12 ? fields[0].maxLength : 0),
            label: label(fields[0]), prompt, submit: !!submit, error: errors()};
  }
  // The first step of a two step login: only the user name, and the page's title, headings or button say it is a
  // sign in (a newsletter box under a "Sign in" link in the header is not).
  const heads = document.title + ' ' + all('h1, h2, legend, button, input[type=submit]')
    .filter(vis).map((e) => e.innerText || e.value || '').join(' ');
  const asked = inputs.filter((i) => !/search|^q$/i.test([i.name, i.placeholder, i.getAttribute('role'), i.getAttribute('aria-label')].join(' ')));
  const user = asked.length === 1 && (/username|email/.test(asked[0].autocomplete || '') || /e-?mail|user/i.test(words(asked[0]))) ? asked[0] : null;
  if (user && /sign ?in|log ?in|log ?on/i.test(heads)) {
    const submit = submitOf(formOf(user), SUBMIT); tag(user, 'user'); tag(submit, 'submit');
    return {stage: 'user', user: true, user_label: label(user), submit: !!submit, error: errors()};
  }
  // A sign in page whose only way in is another site: "Sign in with Google", "Continue with Microsoft", "Log in
  // with SSO". A "Sign in with Google" button on a page that is open anyway is not a login: the page must say
  // it is a sign in (its title or headings).
  const PROVIDERS = [[/google/i, 'Google'], [/microsoft|azure|office ?365|entra/i, 'Microsoft'], [/github/i, 'GitHub'],
    [/gitlab/i, 'GitLab'], [/apple/i, 'Apple'], [/okta/i, 'Okta'], [/auth0/i, 'Auth0'], [/onelogin/i, 'OneLogin'],
    [/keycloak/i, 'Keycloak'], [/slack/i, 'Slack'], [/\bsso\b|single sign.?on|saml/i, 'single sign-on']];
  const VIA = /(sign|log) ?(in|on)|continue|login/i;
  const sso = all('button, a, [role=button], input[type=submit]').filter(vis)
    .map((b) => (b.innerText || b.value || b.getAttribute('aria-label') || b.title || '').replace(/\s+/g, ' ').trim())
    .filter((t) => t && t.length < 60 && VIA.test(t) && PROVIDERS.some(([rx]) => rx.test(t)));
  const titles = document.title + ' ' + all('h1, h2, h3, legend').filter(vis)
    .map((e) => e.innerText || '').join(' ');  // not the buttons: "Sign in with Google" itself says sign in
  if (sso.length && /sign ?in|log ?in|log ?on|welcome back|sign ?on/i.test(titles)) {
    const p = PROVIDERS.find(([rx]) => rx.test(sso[0]));
    return {stage: 'sso', provider: p[1], label: sso[0], options: sso.slice(0, 5), error: errors()};
  }
  // A page that is open to all, with its sign in behind a link or a button. Not when it also offers to log out.
  const said = (b) => (b.innerText || b.value || b.getAttribute('aria-label') || b.title || '').replace(/\s+/g, ' ').trim();
  const doors = all('a, button, [role=button], [role=link], input[type=button], input[type=submit]').filter(vis);
  const IN = /^(log ?in|sign ?in|log ?on|sign ?on|login|giriş( yap)?|oturum aç|anmelden|einloggen|se connecter|connexion|iniciar sesión|acceder|accedi|entrar|inloggen)$/i;
  const OUT = /^(log ?out|sign ?out|log ?off|çıkış( yap)?|oturumu kapat|abmelden|se déconnecter|cerrar sesión|esci|sair|uitloggen)$/i;
  const door = doors.some((b) => OUT.test(said(b))) ? null : doors.find((b) => IN.test(said(b)));
  tag(door, 'door');
  return door ? {stage: 'none', door: said(door)} : {stage: 'none'};
}"""

# Enter in a form that holds a password field submits a login: a run that was told not to log in may not.
GUARD_JS = r"""(el) => { const a = el || document.activeElement; if (!a) return false;
  const form = a.form || (a.closest && a.closest('form'));
  return !!form && !!form.querySelector('input[type=password]'); }"""


def _frames(drv: Any) -> list[Any]:
    """The page and the app's own frames (same origin), where a login form can be."""
    from urllib.parse import urlparse

    page = drv.page
    origin = urlparse(page.url)
    out = [page.main_frame]
    for frame in page.frames:
        if frame is page.main_frame or frame.is_detached():
            continue
        u = urlparse(frame.url)
        if (u.scheme, u.netloc) == (origin.scheme, origin.netloc):
            out.append(frame)
    return out


# Sites other apps sign in through. On their pages the browser is in the middle of a sign in, whatever form they show:
# nothing is typed into them (the user name and password saved for the app are not theirs).
PROVIDER_HOSTS = {
    "accounts.google.com": "Google", "login.microsoftonline.com": "Microsoft", "login.live.com": "Microsoft",
    "login.windows.net": "Microsoft", "github.com": "GitHub", "gitlab.com": "GitLab", "appleid.apple.com": "Apple",
    "okta.com": "Okta", "oktapreview.com": "Okta", "auth0.com": "Auth0", "onelogin.com": "OneLogin",
    "slack.com": "Slack", "id.atlassian.com": "Atlassian", "login.salesforce.com": "Salesforce",
}


def provider_of(page_url: str, app_url: str) -> str | None:
    """The sign in provider whose site the browser is on, when it is not the app's own site."""
    from urllib.parse import urlparse

    page, app = (urlparse(page_url).hostname or "").lower(), (urlparse(app_url).hostname or "").lower()
    if not page or page == app or app.endswith("." + page) or page.endswith("." + app):
        return None
    return next((name for h, name in PROVIDER_HOSTS.items() if page == h or page.endswith("." + h)), None)


async def state(drv: Any) -> tuple[dict[str, Any], Any]:
    """Where the page is in a login, and the frame the form is in."""
    provider = provider_of(getattr(drv.page, "url", "") or "", str((getattr(drv, "app", None) or {}).get("url") or ""))
    if provider:
        return {"stage": "sso", "provider": provider, "on_provider": True}, None
    door: tuple[dict[str, Any], Any] | None = None
    for frame in _frames(drv):
        try:
            found = await frame.evaluate(FIND_JS)
        except Exception:  # noqa: BLE001 - a frame that is navigating
            continue
        if found and found.get("stage") != "none":
            return {**found, "url": frame.url}, frame  # where the form is: a password goes only to the site it was saved for
        if found and found.get("door") and door is None:
            door = (found, frame)
    return door or ({"stage": "none"}, None)


ANSWER_S = 10.0  # how long a site may take to answer a login: many check it without loading another page


async def _until(drv: Any, done: Any, seconds: float = ANSWER_S) -> tuple[dict[str, Any], Any]:
    """The state of the page as soon as done(state) holds, or the last one after `seconds`."""
    end = time.monotonic() + seconds
    while True:
        found, frame = await state(drv)
        if done(found) or time.monotonic() > end:
            return found, frame
        await drv.page.wait_for_timeout(250)


async def open_door(drv: Any) -> dict[str, Any]:
    """Click the page's "Log in" and wait for the form behind it."""
    found, frame = await state(drv)
    if found.get("door"):
        click, door = getattr(drv, "_click_locator", None), frame.locator("[data-ns-login=door]").first
        await (click(door) if click else door.click(timeout=4000))
        await _after(drv)
        found, _ = await _until(drv, lambda s: s["stage"] != "none")
    return {"ok": True, **found, "url": getattr(drv.page, "url", "")}


async def _type_into(drv: Any, loc: Any, text: str) -> None:
    """Click the field (with the person's mouse where that is on) and type, at a person's pace."""
    click = getattr(drv, "_click_locator", None)
    await (click(loc) if click else loc.click(timeout=4000))
    try:
        await loc.fill("", timeout=2000)
    except Exception:  # noqa: BLE001
        pass
    await drv.page.keyboard.type(text, delay=random.randint(35, 85))


async def _submit(drv: Any, frame: Any, field: Any) -> None:
    btn = frame.locator("[data-ns-login=submit]")
    if await btn.count():
        click = getattr(drv, "_click_locator", None)
        await (click(btn.first) if click else btn.first.click(timeout=4000))
    else:
        await field.press("Enter")
    await _after(drv)


async def _after(drv: Any) -> None:
    """Wait for the page that answers the submit (a redirect, a frameset that loads its frames)."""
    try:
        await drv.page.wait_for_load_state("domcontentloaded", timeout=10000)
    except Exception:  # noqa: BLE001
        pass
    settle = getattr(drv, "settle", None)
    if settle:
        await settle()
    await drv.page.wait_for_timeout(300)


async def fill_login(drv: Any, username: str, password: str) -> dict[str, Any]:
    found, frame = await state(drv)
    if found["stage"] == "user":  # two steps: the user name first, then the password on the next page
        field = frame.locator("[data-ns-login=user]").first
        await _type_into(drv, field, username)
        await _submit(drv, frame, field)
        found, frame = await _until(drv, lambda s: s["stage"] != "user" or s.get("error"))
    if found["stage"] != "login":
        return {"ok": False, "error": f"no login form on the page (it shows: {found['stage']})"}
    if found.get("user"):
        await _type_into(drv, frame.locator("[data-ns-login=user]").first, username)
    pass_field = frame.locator("[data-ns-login=pass]").first
    await _type_into(drv, pass_field, password)
    was = found.get("error")
    await _submit(drv, frame, pass_field)
    await _until(drv, lambda s: s["stage"] != "login" or (s.get("error") and s["error"] != was))
    return {"ok": True}


async def fill_code(drv: Any, code: str) -> dict[str, Any]:
    found, frame = await state(drv)
    if found["stage"] != "otp":
        return {"ok": False, "error": "no code field on the page"}
    code = "".join(code.split())
    fields = frame.locator("[data-ns-login^=otp]")
    n = await fields.count()
    if n > 1:  # one field per digit
        for i, ch in enumerate(code[:n]):
            await _type_into(drv, frame.locator(f"[data-ns-login=otp{i}]").first, ch)
        last = frame.locator(f"[data-ns-login=otp{n - 1}]").first
    else:
        last = frame.locator("[data-ns-login=otp0]").first
        await _type_into(drv, last, code)
    await _submit(drv, frame, last)
    return {"ok": True}


async def session_state(drv: Any) -> dict[str, Any]:
    """The browser's whole storage_state. The caller keeps only the site's part (sessions.for_site): this module
    runs in the sandbox image too, which has the drivers and nothing else of nightskill."""
    context = getattr(drv, "_context", None)
    if context is None:
        return {"ok": False, "error": "no browser context"}
    state_ = await context.storage_state()
    # Keep it for this browser too: a reset starts a fresh context, and it should start logged in.
    drv._session, drv._session_added = state_, True
    return {"ok": True, "state": state_}


# A "Sign in with Google" button: after you chose not to sign in, the agents do not start one.
SSO_BUTTON_JS = r"""(el) => { const t = ((el && (el.innerText || el.value || el.getAttribute('aria-label') || el.title)) || '')
  .replace(/\s+/g, ' ').trim(); return t.length < 60 && /((sign|log) ?(in|on)|continue|login) (with|using|via)\b/i.test(t); }"""


async def reset_session(drv: Any) -> dict[str, Any]:
    """A saved session that the site has ended: its cookies only get in the way of a new login (a site that ties
    its login form to the session, as osTicket does, refuses the form with an old cookie). Clear them, open the page
    again, and the next session saved replaces it."""
    context = getattr(drv, "_context", None)
    if context is None:
        return {"ok": False, "error": "no browser context"}
    await context.clear_cookies()
    drv._session, drv._session_added = None, False
    url = drv.page.url if drv.page.url.startswith("http") else (drv.app or {}).get("url", "")
    if url:
        await drv.page.goto(url)
        await _after(drv)
    return {"ok": True}


async def guarded(drv: Any, loc: Any | None = None) -> bool:
    """Would this click or Enter submit a login form, or start a sign in through another site? Only asked when the
    user chose not to log in."""
    if provider_of(getattr(drv.page, "url", "") or "", str((getattr(drv, "app", None) or {}).get("url") or "")):
        return True  # on Google's (Microsoft's, ...) own sign in page: nothing to do there
    try:
        if loc is not None:
            return bool(await loc.evaluate(GUARD_JS)) or bool(await loc.evaluate(SSO_BUTTON_JS))
        for frame in _frames(drv):
            if await frame.evaluate(f"() => ({GUARD_JS})(null)"):
                return True
    except Exception:  # noqa: BLE001
        return False
    return False


async def page_op(drv: Any, op: str, **kw: Any) -> dict[str, Any]:
    if op == "login_state":
        found, _ = await state(drv)
        return {"ok": True, **found}
    if op == "login_open":
        return await open_door(drv)
    if op == "login_fill":
        return await fill_login(drv, str(kw.get("username") or ""), str(kw.get("password") or ""))
    if op == "otp_fill":
        return await fill_code(drv, str(kw.get("code") or ""))
    if op == "login_session":
        return await session_state(drv)
    if op == "login_reset":
        return await reset_session(drv)
    if op == "login_guard":
        drv.app = {**drv.app, "no_login": bool(kw.get("on", True))}
        return {"ok": True}
    return {"ok": False, "error": f"unknown login operation {op!r}"}
