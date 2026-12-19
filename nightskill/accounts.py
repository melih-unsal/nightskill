"""Learning an app signed in as you, on your own computer, in a separate window.

    nightskill learn slack --lite --account
    nightskill learn https://web.whatsapp.com --lite --account

Chat and social apps (Slack, WhatsApp, Discord, Teams...) show nothing useful before you sign in, and a sandbox
has no account. On your own computer a run can use yours, in a window of its own:

* a web app: a browser window that nightskill keeps for the site (its own profile in
  <data_dir>/accounts/<host>/browser). You sign in there once (WhatsApp: scan the QR code with your phone); later
  runs and the learned tools open the site already signed in. Your own browser, its tabs and its profile are not
  touched.
* a desktop app on Linux: the private desktop is shown as a window on your screen (Xephyr) and the app runs there
  with your own HOME, so it is the copy you are signed in to. Quit the app first: a second copy would only hand
  over to the one that is open.
* a desktop app on a Mac: lite mode already uses the app on this screen, signed in as you.

The run opens, reads and searches, and never acts for you: with NIGHTSKILL_ACCOUNT_MODE the drivers themselves
refuse Send, Post, Reply, Delete and the like, typing into a message box, Enter outside a search field and app
shortcut keys (drivers/base.py account_refusal), for every agent and for the generated tools' tests. What is on
screen still goes to the model provider to decide what to click: a test workspace keeps real chats out of it.
`nightskill session delete HOST` forgets a site's window and its sign-in.
"""

from __future__ import annotations

import asyncio
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Callable

from nightskill.config import get_settings
from nightskill.sessions import host_of

# Apps that show little before a sign-in, by a word of their name, title or host.
ACCOUNT_WORDS = {
    "slack", "whatsapp", "discord", "teams", "telegram", "signal", "messenger", "instagram", "facebook", "linkedin",
    "twitter", "gmail", "outlook", "notion", "linear", "figma", "trello", "asana", "jira", "zoom", "skype", "element",
    "mattermost", "rocketchat", "zulip", "wechat", "viber", "threads", "reddit", "mastodon", "bluesky", "clickup",
    "monday", "airtable", "hubspot", "salesforce", "intercom", "zendesk",
}
MARKER = ".signed-in"
XEPHYR = "sudo apt install xserver-xephyr"


def _words(*texts: str) -> set[str]:
    return {w for t in texts for w in re.findall(r"[a-z0-9]+", (t or "").lower())}


def needs_account(name: str, spec: dict[str, Any] | None = None) -> bool:
    """Whether the app is one that shows little before you sign in: its spec says so (login: true), or a word of
    its name, title or link is a chat, mail or social app."""
    spec = spec or {}
    if spec.get("login") is True or spec.get("account") is True:
        return True
    host = host_of(spec.get("url") or (name if "." in name else ""))
    return bool(_words(name, spec.get("title") or "", host.replace(".", " ")) & ACCOUNT_WORDS)


def accounts_dir() -> Path:
    return Path(get_settings().data_dir) / "accounts"


def profile_dir(url: str) -> Path:
    """The kept browser profile of the site at `url` (made, readable by you only)."""
    host = host_of(url)
    if not host or "/" in host or host.startswith("."):
        raise ValueError(f"not a site: {url!r}")
    d = accounts_dir() / host / "browser"
    d.mkdir(parents=True, exist_ok=True)
    for p in (accounts_dir(), d.parent, d):
        os.chmod(p, 0o700)
    return d


def signed_in(url: str) -> bool:
    host = host_of(url)
    return bool(host) and (accounts_dir() / host / MARKER).is_file()


def profile_for(url: str) -> Path | None:
    """The kept profile of the site of `url` (its host, else a parent domain) once you signed in there, if saved
    sessions are on (NIGHTSKILL_BROWSER_SESSIONS); else None."""
    from nightskill import sessions

    host = host_of(url or "")
    if not host or not sessions.enabled():
        return None
    parts = host.split(".")
    for i in range(max(len(parts) - 1, 1)):
        d = accounts_dir() / ".".join(parts[i:])
        if (d / MARKER).is_file() and (d / "browser").is_dir():
            return d / "browser"
    return None


def mark_signed_in(url: str) -> None:
    d = accounts_dir() / host_of(url)
    d.mkdir(parents=True, exist_ok=True)
    (d / MARKER).write_text(str(int(time.time())))


def saved() -> list[dict[str, Any]]:
    d = accounts_dir()
    out = []
    for m in sorted(d.glob(f"*/{MARKER}")) if d.is_dir() else []:
        out.append({"host": m.parent.name, "saved_at": int(m.stat().st_mtime)})
    return out


def forget(url_or_host: str) -> bool:
    host = host_of(url_or_host)
    d = accounts_dir() / host
    if host and d.is_dir() and d.parent == accounts_dir():
        shutil.rmtree(d, ignore_errors=True)
        return True
    return False


def sign_in_hint(url: str) -> str:
    host = host_of(url)
    if "whatsapp" in host:
        return ("WhatsApp shows a QR code: on your phone open WhatsApp, Settings, Linked devices, Link a device, and "
                "scan it.")
    if "slack" in host:
        return "Sign in to your workspace (a test workspace is safest)."
    return "Sign in as you would in your own browser."


async def sign_in_window(url: str, profile: Path, say: Callable[[str], Any],
                         wait: Callable[[str], str] = input) -> bool:
    """Opens the site in a browser window with its kept profile and waits until you signed in there and pressed
    Enter here. True when you did (the profile is kept), False for a skip."""
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(str(profile), headless=False, no_viewport=True,
                                                         args=["--start-maximized"])
        try:
            page = ctx.pages[0] if ctx.pages else await ctx.new_page()
            await page.goto(url, wait_until="domcontentloaded", timeout=60_000)
            say(f"A browser window opened on {url}. {sign_in_hint(url)} This window is nightskill's own: your "
                "browser and its tabs are not touched.")
            done = (await asyncio.to_thread(wait, "Press Enter here once you are signed in (or type skip): ")).strip()
        finally:
            await ctx.close()  # writes the profile: the sign-in stays
    if done.lower() in ("skip", "s", "n", "no"):
        return False
    mark_signed_in(url)
    return True


# Desktop apps on Linux: your own HOME, in a window ----------------------------------------------------------


def xephyr_problem() -> str | None:
    """Why the private desktop cannot be shown as a window here, or None."""
    if not os.environ.get("DISPLAY"):
        return "there is no screen here (no DISPLAY) to open the window on"
    if shutil.which("Xephyr") is None:
        return f"showing the private desktop as a window needs Xephyr: {XEPHYR}"
    return None


def app_running(spec: dict[str, Any]) -> bool:
    """Whether the desktop app is open already (a second copy of Slack or Discord hands over to it and quits)."""
    prog = spec.get("process") or (spec.get("launch") or "").split(" ")[0]
    prog = os.path.basename(prog or "")
    if not prog or shutil.which("pgrep") is None:
        return False
    return subprocess.run(["pgrep", "-x", prog[:15]], capture_output=True).returncode == 0
