"""Site logins: a user name and password per site, for apps that start with a login page.

You add them on the Settings page (or `nightskill credentials set URL`), or nightskill asks for them the first time
a run meets a site's login page. They are kept in <data_dir>/credentials/<host>.json, readable by you alone (0600),
like saved sessions (nightskill/sessions.py).

A password is read only by the code that types it into the site's login form (agents/login.py). It never goes to
a model, an event, a log, the database or the API's answers: the list shows the site and the user name only.
After a login (and its 2FA code), the browser's session is saved, so the next run does not log in again.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from nightskill.config import get_settings
from nightskill.sessions import host_of


def credentials_dir() -> Path:
    return Path(get_settings().data_dir) / "credentials"


def path_for(url_or_host: str) -> Path:
    host = host_of(url_or_host)
    if not host or "/" in host or host.startswith("."):
        raise ValueError(f"not a site: {url_or_host!r}")
    return credentials_dir() / f"{host}.json"


def save(url_or_host: str, username: str, password: str) -> Path:
    if not username or not password:
        raise ValueError("a login needs a user name and a password")
    path = path_for(url_or_host)
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        json.dump({"username": username, "password": password, "saved_at": int(time.time())}, fh)
    os.chmod(path, 0o600)
    return path


def saved() -> list[dict[str, Any]]:
    """The saved logins: site, user name and when. Never the password."""
    out = []
    d = credentials_dir()
    for p in sorted(d.glob("*.json")) if d.is_dir() else []:
        try:
            data = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        out.append({"host": p.stem, "username": data.get("username", ""), "saved_at": int(data.get("saved_at") or p.stat().st_mtime)})
    return out


def delete(url_or_host: str) -> bool:
    path = path_for(url_or_host)
    if path.exists():
        path.unlink()
        return True
    return False


def lookup(url: str) -> dict[str, str] | None:
    """The login saved for the site of `url`: its host, else a parent domain (app.example for crm.app.example)."""
    host = host_of(url or "")
    if not host:
        return None
    parts = host.split(".")
    for i in range(max(len(parts) - 1, 1)):
        path = credentials_dir() / f"{'.'.join(parts[i:])}.json"
        if path.is_file():
            try:
                data = json.loads(path.read_text())
            except (OSError, ValueError):
                return None
            if data.get("username") and data.get("password"):
                return {"username": data["username"], "password": data["password"]}
    return None
