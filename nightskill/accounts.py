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


def is_account_profile(path: str | Path) -> bool:
    """Whether a browser profile folder is one of the sign-in windows kept here (<data_dir>/accounts/<site>/browser)."""
    try:
        p = Path(path).expanduser().resolve()
        return p.name == "browser" and p.parent.parent == accounts_dir().resolve()
    except (OSError, ValueError):
        return False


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


def release(profile: Path) -> None:
    """Close the window of `profile` in a daemon the learned tools left running in the background: a browser profile
    opens once at a time, and a learning run (or deleting it) needs it now. The next tool call opens it again."""
    from nightskill.runtime import ns_runtime as rt

    import httpx

    for port in range(7001, 7011):
        url = f"http://127.0.0.1:{port}"
        h = rt.health(url)
        if h and h.get("profile") and Path(h["profile"]).resolve() == profile.resolve():
            try:
                httpx.post(f"{url}/close", timeout=20, headers=rt._token())
            except httpx.HTTPError:
                pass


def forget(url_or_host: str) -> bool:
    host = host_of(url_or_host)
    d = accounts_dir() / host
    if host and d.is_dir() and d.parent == accounts_dir():
        release(d / "browser")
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


SETTLE_QUIET_S = 6.0  # the site wrote nothing and loaded nothing for this long: what it keeps is on disk
SETTLE_MIN_S = 4.0
SETTLE_MAX_S = 120.0


async def settle(page: Any, quiet: float | None = None, least: float | None = None,
                 most: float | None = None, step: float = 1.0) -> bool:
    """Wait until the page stopped loading and stopped storing data. Right after you sign in, a site such as
    WhatsApp Web keeps downloading and writing your chats for a while; a window closed in the middle of that keeps
    a half written profile, and the site then shows an error when the run opens it. True when it went quiet, False
    when `most` seconds passed first (or the window was closed)."""
    quiet = SETTLE_QUIET_S if quiet is None else quiet
    least = SETTLE_MIN_S if least is None else least
    most = SETTLE_MAX_S if most is None else most
    loop = asyncio.get_running_loop()
    start = last = loop.time()
    pending: set[Any] = set()

    def busy(req: Any) -> None:
        nonlocal last
        pending.add(req)
        last = loop.time()

    def done(req: Any) -> None:
        nonlocal last
        pending.discard(req)
        last = loop.time()

    page.on("request", busy)
    page.on("requestfinished", done)
    page.on("requestfailed", done)
    usage = None
    try:
        while True:
            now = loop.time()
            if now - start >= most:
                return False
            try:
                used = await page.evaluate("navigator.storage && navigator.storage.estimate ? "
                                           "navigator.storage.estimate().then(e => e.usage || 0) : 0")
            except Exception:  # noqa: BLE001 - the window was closed, or the page is navigating
                if page.is_closed():
                    return False
                used, last = usage, now
            if used != usage:
                usage, last = used, now
            if not pending and now - last >= quiet and now - start >= least:
                return True
            await asyncio.sleep(step)
    finally:
        for name, fn in (("request", busy), ("requestfinished", done), ("requestfailed", done)):
            try:
                page.remove_listener(name, fn)
            except Exception:  # noqa: BLE001
                pass


async def sign_in_window(url: str, profile: Path, say: Callable[[str], Any],
                         wait: Callable[[str], str] = input, headless: bool = False) -> bool:
    """Opens the site in a browser window with its kept profile and waits until you signed in there and pressed
    Enter here. True when you did (the profile is kept), False for a skip."""
    from playwright.async_api import async_playwright

    from nightskill.drivers.browser import window_launch_args

    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(str(profile), headless=headless, no_viewport=True,
                                                         **window_launch_args(["--start-maximized"]))
        try:
            page = ctx.pages[0] if ctx.pages else await ctx.new_page()
            await page.goto(url, wait_until="domcontentloaded", timeout=60_000)
            say(f"A browser window opened on {url}. {sign_in_hint(url)} This window is nightskill's own: your "
                "browser and its tabs are not touched.")
            done = (await asyncio.to_thread(wait, "Press Enter here once you are signed in (or type skip): ")).strip()
            if done.lower() not in ("skip", "s", "n", "no") and not page.is_closed():
                say("Saving the sign-in: the site is still loading your data. Leave the window open; it closes by "
                    "itself when the site is done (at most two minutes).")
                if not await settle(page):
                    say("The site was still busy after two minutes; the window closes now. If the run then shows "
                        f"an error, sign in again: nightskill session delete {host_of(url)}")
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
