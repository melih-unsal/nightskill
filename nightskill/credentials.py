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


def _dirs() -> list[Path]:
    """That folder, then the one of the jobs that were learned by watching: they run from any folder."""
    from nightskill.jobs import home

    return list(dict.fromkeys([credentials_dir(), home() / "credentials"]))


def path_for(url_or_host: str, folder: Path | None = None) -> Path:
    host = host_of(url_or_host)
    if not host or "/" in host or host.startswith("."):
        raise ValueError(f"not a site: {url_or_host!r}")
    return (folder or credentials_dir()) / f"{host}.json"


def save(url_or_host: str, username: str, password: str, folder: Path | None = None) -> Path:
    if not username or not password:
        raise ValueError("a login needs a user name and a password")
    path = path_for(url_or_host, folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        json.dump({"username": username, "password": password, "saved_at": int(time.time())}, fh)
    os.chmod(path, 0o600)
    return path


def saved() -> list[dict[str, Any]]:
    """The saved logins: site, user name and when. Never the password."""
    out: list[dict[str, Any]] = []
    for p in sorted((f for d in _dirs() for f in d.glob("*.json")), key=lambda f: f.stem):
        if any(o["host"] == p.stem for o in out):
            continue
        try:
            data = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        out.append({"host": p.stem, "username": data.get("username", ""), "saved_at": int(data.get("saved_at") or p.stat().st_mtime)})
    return out


def delete(url_or_host: str) -> bool:
    there = [p for d in _dirs() if (p := path_for(url_or_host, d)).exists()]
    for path in there:
        path.unlink()
    return bool(there)


def lookup(url: str, exact: bool = False) -> dict[str, str] | None:
    """The login saved for the site of `url`: its host, else a parent domain (app.example for crm.app.example). `exact`: only its host."""
    host = host_of(url or "")
    if not host:
        return None
    parts = host.split(".")
    for i in range(1 if exact else max(len(parts) - 1, 1)):
        name = f"{'.'.join(parts[i:])}.json"
        if path := next((d / name for d in _dirs() if (d / name).is_file()), None):
            try:
                data = json.loads(path.read_text())
            except (OSError, ValueError):
                return None
            if data.get("username") and data.get("password"):
                return {"username": data["username"], "password": data["password"]}
    return None
