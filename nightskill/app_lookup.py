"""Find the app a name means, on this computer: an app installed here, or a web app and its link.

    nightskill learn slack --lite      "Did you mean: 1) Slack, installed on this computer  2) Slack on the web?"

Desktop apps are read from this machine's menu entries (Linux: .desktop files, also Snap and Flatpak ones;
macOS: the Applications folders). A web app's link comes from one small model call, or from guesses like
NAME.com without a key, and is used only when it answers. Nothing starts until the user picks one.
"""

from __future__ import annotations

import asyncio
import os
import plistlib
import re
import sys
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel, Field

from nightskill.resolve import is_url, norm, score

EXTRA_DESKTOP_DIRS = ("/var/lib/snapd/desktop/applications", "/var/lib/flatpak/exports/share/applications",
                      "~/.local/share/flatpak/exports/share/applications")
MAC_DIRS = ("/Applications", "/System/Applications", "~/Applications")
CUTOFF = 0.7


class WebGuess(BaseModel):
    url: str
    title: str = ""
    login: bool = False


class WebGuesses(BaseModel):
    candidates: list[WebGuess] = Field(default_factory=list)


# Desktop apps on this computer -----------------------------------------------------------------------------


def _linux_entries() -> list[dict[str, Any]]:
    from nightskill.sandbox import local_apps

    dirs = (*local_apps.DESKTOP_DIRS, *EXTRA_DESKTOP_DIRS)
    found: dict[str, dict[str, Any]] = {}
    for d in dirs:
        base = Path(os.path.expanduser(d))
        if not base.is_dir():
            continue
        for f in sorted(base.rglob("*.desktop")):
            try:
                entry = local_apps.parse_desktop_entry(f.read_text(errors="replace"), f.stem)
            except OSError:
                continue
            if entry is not None:
                found[f.stem] = entry
    return list(found.values())


def _mac_entries() -> list[dict[str, Any]]:
    out = []
    for d in MAC_DIRS:
        base = Path(os.path.expanduser(d))
        for app in sorted(base.glob("*.app")) if base.is_dir() else []:
            info: dict[str, Any] = {}
            try:
                info = plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
            except (OSError, plistlib.InvalidFileException, ValueError):
                pass
            name = info.get("CFBundleDisplayName") or info.get("CFBundleName") or app.stem
            out.append({"desktop_id": app.stem, "name": name, "generic_name": "", "comment": "",
                        "launch": f'open -a "{app}"', "program": info.get("CFBundleExecutable") or app.stem,
                        "categories": [], "keywords": [], "wm_class": "", "bundle_id": info.get("CFBundleIdentifier", "")})
    return out


def installed_here() -> list[dict[str, Any]]:
    """The GUI apps of this computer (Linux and macOS; Windows apps go through `nightskill daemon`)."""
    if sys.platform.startswith("linux"):
        return _linux_entries()
    if sys.platform == "darwin":
        return _mac_entries()
    return []


def desktop_candidates(query: str, entries: list[dict[str, Any]] | None = None, limit: int = 3) -> list[dict[str, Any]]:
    """Apps installed here that `query` may mean, best first."""
    entries = installed_here() if entries is None else entries
    scored = []
    for e in entries:
        about = " ".join([e.get("generic_name", ""), e.get("comment", ""), " ".join(e.get("keywords") or [])])
        sc = score(query, e.get("program") or e["name"], {"title": e["name"], "goal": about})
        if sc >= CUTOFF:
            scored.append((sc, e))
    scored.sort(key=lambda x: -x[0])
    seen, out = set(), []
    for sc, e in scored:
        if norm(e["name"]) in seen:
            continue
        seen.add(norm(e["name"]))
        out.append({"kind": "desktop", "title": e["name"], "score": sc, "entry": e})
    return out[:limit]


def desktop_spec(entry: dict[str, Any]) -> dict[str, Any]:
    """The app entry (data/apps.user.yaml) of an app installed here."""
    from nightskill.agents.app_finder import DEFAULT_GOAL
    from nightskill.sandbox.local_apps import INTERPRETERS

    process = entry.get("program") or entry["launch"].split()[0]
    if process in INTERPRETERS:
        raise ValueError(f"{entry['name']} runs inside {process}, so nightskill cannot tell it apart from its own "
                         "processes; add it to config/apps.yaml with a process name by hand")
    platform = "macos" if sys.platform == "darwin" else "linux"
    spec: dict[str, Any] = {"title": entry["name"], "kind": "desktop", "platform": platform, "launch": entry["launch"],
                            "process": process, "wm_class": entry.get("wm_class") or process, "reset": "",
                            "startup_timeout": 60, "goal": DEFAULT_GOAL.format(title=entry["name"]),
                            "tool_hint": "the most common tasks of the app", "added_by": "nightskill learn"}
    if entry.get("bundle_id"):
        spec["bundle_id"] = entry["bundle_id"]
    return spec


def save_desktop(entry: dict[str, Any]) -> str:
    """Saves the app installed here as an app nightskill can learn; returns its name."""
    from nightskill.agents.app_finder import _unique_name, slug
    from nightskill.config import save_user_app

    spec = desktop_spec(entry)
    name = _unique_name(slug(entry.get("program") or entry["name"])[:24].strip("-") or "app", spec)
    save_user_app(name, spec)
    return name


# Web apps ---------------------------------------------------------------------------------------------------


def url_guesses(query: str) -> list[str]:
    """Links a name may be, without a model: "slack.com" as it is, "slack" as slack.com and app.slack.com."""
    q = query.strip().lower()
    if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+(/\S*)?", q):
        return [f"https://{q}"]
    w = re.sub(r"[^a-z0-9-]", "", q.replace(" ", ""))
    if not w or len(w) > 40:
        return []
    return [f"https://{w}.com", f"https://app.{w}.com", f"https://{w}.io", f"https://{w}.app"]


async def _model_guesses(query: str) -> list[WebGuess]:
    from nightskill.log import configure_logging

    configure_logging("cli", level="WARNING")  # the terminal is for the question, not for the call's log lines
    from langchain_core.messages import HumanMessage

    from nightskill.models.llm import CallContext, invoke
    from nightskill.prompts import render

    _, parsed = await invoke(CallContext(role="app_finder", tags=["web_lookup"], persist=False),
                             [HumanMessage(content=render("web_app_lookup", query=query))], schema=WebGuesses)
    return list(parsed.candidates if parsed else [])[:2]


async def answers(url: str, timeout: float = 8.0) -> bool:
    """Whether the link opens: any answer but a server error or a missing page (a sign in wall still counts)."""
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True,
                                     headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) nightskill"}) as c:
            r = await c.get(url)
        return r.status_code < 500 and r.status_code != 404
    except httpx.HTTPError:
        return False


async def web_candidates(query: str, use_model: bool = True) -> list[dict[str, Any]]:
    """Web apps `query` may mean, with a link that answers."""
    if is_url(query):
        return []
    guesses: list[WebGuess] | None = None
    if use_model:
        try:
            guesses = await _model_guesses(query)  # [] is an answer: not a web app the model knows
        except Exception:  # noqa: BLE001 - no key, no network, no model extra: the guesses below still work
            guesses = None
    if guesses is None:
        guesses = [WebGuess(url=u, title=query.strip()) for u in url_guesses(query)]
    ok = await asyncio.gather(*(answers(g.url) for g in guesses))
    out = [{"kind": "web", "title": g.title or query, "url": g.url, "login": g.login}
           for g, good in zip(guesses, ok) if good and g.url.startswith(("https://", "http://"))]
    return out[:2] if use_model else out[:1]


def describe(c: dict[str, Any]) -> str:
    if c["kind"] == "desktop":
        return f"{c['title']}, the app installed on this computer ({c['entry'].get('program') or c['entry']['launch']})"
    return f"{c['title']} on the web: {c['url']}" + (" (you will be asked to sign in)" if c.get("login") else "")
