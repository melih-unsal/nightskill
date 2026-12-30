"""Saved browser sessions: the logins of your own Chrome, used by the sandbox browser.

Your Chrome knows you on a site (cookies, the site's local storage); a fresh sandbox browser does not. Copying the
Chrome profile folder does not carry that over: Chrome encrypts its cookies with a key of the operating system
(Keychain, DPAPI, the keyring). So the session is read from the running Chrome instead, over its debugging port,
and kept as plain Playwright `storage_state` JSON:

    chrome --remote-debugging-port=9222 --user-data-dir=~/.nightskill/chrome    (log in to the site there)
    nightskill session export https://bank.example --cdp http://127.0.0.1:9222

Only that site's cookies and storage are kept, in <data_dir>/sessions/<host>.json, readable by you alone. A run on
the site then starts its sandbox browser with them: the agents work in the sandbox, as you.

NIGHTSKILL_BROWSER_SESSIONS (on by default, and a switch on the Settings page) turns their use on and off. A
session is read only where the browser is launched (RemoteDriver.launch, the local commands) and passed with the
launch: it is never part of a run's state, its events or the database. A session file is a key to the account:
keep it out of repositories, and delete it with `nightskill session delete HOST`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from nightskill.config import get_settings


def sessions_dir() -> Path:
    return Path(get_settings().data_dir) / "sessions"


def host_of(url_or_host: str) -> str:
    text = url_or_host.strip()
    host = urlparse(text if "://" in text else f"https://{text}").hostname or ""
    return host.lower().rstrip(".")


def _matches(domain: str, host: str) -> bool:
    """A cookie or storage domain the site at `host` sees: the host itself or a parent domain of it."""
    d = domain.lower().lstrip(".")
    return bool(d) and (host == d or host.endswith("." + d) or d.endswith("." + host))


# Names under which other people have their sites: foo.co.uk and bar.co.uk are two sites, as are two pages of github.io.
SHARED = {"co", "com", "org", "net", "edu", "gov", "gob", "gouv", "govt", "ac", "or", "ne", "go", "gen", "mil", "nom", "ltd", "plc", "sch",
          "k12", "info", "biz", "web", "bel", "pol", "av", "dr", "name", "asso", "firm", "ind", "nic", "id", "me", "nhs", "police"}
HOSTING = {"github.io", "gitlab.io", "vercel.app", "netlify.app", "web.app", "firebaseapp.com", "pages.dev", "workers.dev",
           "herokuapp.com", "onrender.com", "fly.dev", "azurewebsites.net", "cloudfront.net", "amazonaws.com", "blogspot.com",
           "appspot.com", "run.app", "ngrok.io", "ngrok-free.app", "ngrok.app", "trycloudflare.com", "odoo.com", "zendesk.com",
           "myshopify.com", "sharepoint.com", "atlassian.net"}


def site_of(host: str) -> str:
    """The part of a host that belongs to one owner: bank.example of online.bank.example, shop.co.uk of www.shop.co.uk."""
    parts = host.split(".")
    if len(parts) < 3 or host.replace(".", "").isdigit() or ":" in host:
        return host
    shared = (len(parts[-1]) == 2 and parts[-2] in SHARED) or ".".join(parts[-2:]) in HOSTING
    return ".".join(parts[-3 if shared else -2:])


def for_site(state: dict[str, Any], url_or_host: str) -> dict[str, Any]:
    """Only what belongs to one site (and its parent and child domains) out of a whole browser's state."""
    host = host_of(url_or_host)
    site = site_of(host)
    cookies = [c for c in state.get("cookies", []) if _matches(c.get("domain", ""), host) or _matches(c.get("domain", ""), site)]
    origins = [o for o in state.get("origins", []) if _matches(host_of(o.get("origin", "")), site)]
    return {"cookies": cookies, "origins": origins}


def path_for(url_or_host: str) -> Path:
    host = host_of(url_or_host)
    if not host or "/" in host or host.startswith("."):
        raise ValueError(f"not a site: {url_or_host!r}")
    return sessions_dir() / f"{host}.json"


def save(url_or_host: str, state: dict[str, Any]) -> Path:
    path = path_for(url_or_host)
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        json.dump(state, fh)
    os.chmod(path, 0o600)
    return path


def saved() -> list[dict[str, Any]]:
    """The saved sessions: host, how many cookies, when saved. Never their values."""
    out = []
    d = sessions_dir()
    for p in sorted(d.glob("*.json")) if d.is_dir() else []:
        try:
            data = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        out.append({"host": p.stem, "cookies": len(data.get("cookies", [])), "origins": len(data.get("origins", [])),
                    "saved_at": int(p.stat().st_mtime)})
    return out


def delete(url_or_host: str) -> bool:
    path = path_for(url_or_host)
    if path.exists():
        path.unlink()
        return True
    return False


def enabled() -> bool:
    return bool(get_settings().browser_sessions)


def lookup(url: str) -> dict[str, Any] | None:
    """The saved session for the site of `url` (its host, else a parent domain), when sessions are on."""
    if not enabled() or not url:
        return None
    host = host_of(url)
    parts = host.split(".")
    for i in range(max(len(parts) - 1, 1)):  # localhost has no parent domain, but is a site
        path = sessions_dir() / f"{'.'.join(parts[i:])}.json"
        if path.is_file():
            try:
                return json.loads(path.read_text())
            except (OSError, ValueError):
                return None
    return None


def with_session(app: dict[str, Any]) -> dict[str, Any]:
    """The app spec to launch, with the site's saved session attached (a copy: the spec itself is not changed)."""
    if app.get("kind") != "web":
        return app
    state = lookup(app.get("url", ""))
    return {**app, "storage_state": state} if state else app


async def export_from_chrome(cdp_url: str, url_or_host: str) -> dict[str, Any]:
    """Read one site's session out of a running Chrome (over its debugging port). Nothing in Chrome is changed."""
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        # Leaving this block disconnects; the Chrome is someone's own and stays open.
        browser = await p.chromium.connect_over_cdp(cdp_url)
        if not browser.contexts:
            raise RuntimeError("that Chrome has no open profile")
        state = await browser.contexts[0].storage_state()
    return for_site(state, url_or_host)
