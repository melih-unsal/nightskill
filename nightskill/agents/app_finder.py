"""App finder: turns what the user typed on the Runs page into an app nightskill can learn.

    "LibreOffice Calc"      -> found: the sandbox already has it, start right away
    "a spreadsheet"         -> confirm: "Did you mean LibreOffice Calc?" (installed, similar)
    "gnumeric"              -> confirm: not installed, "install gnumeric with apt?"
    "https://example.org"   -> found: a web app, opened in the sandbox browser
    "https://x.org/a.deb"   -> confirm: download and install this package?
    "xyzzy"                 -> not_found: ask the user to describe it differently

Nothing is installed without the user's yes: find() only searches. accept() installs, and the
API calls it only when the user picked a candidate in the UI. Exact names of apps the sandbox
already has are matched without a model call; everything else costs one or two SMALL calls.
"""

from __future__ import annotations

import asyncio
import html
import math
import re
import urllib.parse
from typing import Any, Literal

import httpx
import yaml
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from nightskill.agents.safety import DEFAULT_RULE
from nightskill.config import get_settings, load_apps_config, save_user_app
from nightskill.log import get_logger
from nightskill.models.llm import CallContext, invoke
from nightskill.prompts import render

log = get_logger(__name__)

PACKAGE_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]{1,62}$")
URL_RE = re.compile(r"^(https?://|www\.)\S+$", re.I)
DEFAULT_GOAL = ("Learn {title}: its main window, its menus and the most common tasks. "
                f"{DEFAULT_RULE}.")


class FinderError(RuntimeError):
    pass


class Candidate(BaseModel):
    """One app the user may mean. Sent to the UI and back to accept(); accept() re-checks every field."""

    key: str
    source: Literal["config", "installed", "apt", "web", "deb"]
    title: str
    description: str = ""
    reason: str = ""
    install: bool = False  # must be installed in the sandbox first (apt or .deb)
    confidence: float = 1.0
    app_name: str | None = None  # source config: the name in config/apps.yaml or data/apps.user.yaml
    desktop_id: str | None = None  # source installed: the desktop entry
    package: str | None = None  # source apt
    url: str | None = None  # source web or deb
    goal: str | None = None
    tool_hint: str | None = None


class FindResult(BaseModel):
    status: Literal["found", "confirm", "not_found"]
    query: str
    message: str
    candidates: list[Candidate] = Field(default_factory=list)


class Understanding(BaseModel):
    match_key: str | None = Field(None, description="key of the listed application the user means, or null")
    exact: bool = Field(False, description="the user named this very application")
    search_terms: list[str] = Field(default_factory=list, description="apt search terms when nothing matches")
    package_guesses: list[str] = Field(default_factory=list, description="likely Debian package names")
    goal: str = ""
    tool_hint: str = ""
    note: str = ""


class PickItem(BaseModel):
    package: str
    title: str
    reason: str = ""
    confidence: float = 0.5


class Picks(BaseModel):
    picks: list[PickItem] = Field(default_factory=list)
    message: str = ""


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:40] or "app"


LOGIN_TITLE_RE = re.compile(r"^((agent|staff|admin|administrator|user|member|customer|client|employee|partner|account)s?\s+)?"
                            r"(log ?in|log ?on|sign ?in|sign ?on|login|logon|signin|welcome|home|start page|"
                            r"security (code|check)|verify|two.factor.*|2fa)$", re.I)


def app_title(title: str) -> str:
    """The app's name out of its first page's title: "Event Budget Desk - Log In" -> "Event Budget Desk",
    "osTicket :: Agent Login" -> "osTicket".
    An app behind a login shows its login page first, and that page names the login, not the app."""
    parts = [p.strip() for p in re.split(r"\s+(?:::|[-|:\u00b7\u2013\u2014\u00bb])\s+", title or "") if p.strip()]
    kept = [p for p in parts if not LOGIN_TITLE_RE.match(p)]
    return " - ".join(kept) if kept else (title or "").strip()


NAME_MAX = 24


def cut_name(name: str, limit: int = NAME_MAX) -> str:
    """A slug no longer than `limit`, cut after its last whole word ("acme-customer-relationship-manager" ->
    "acme-customer"), or inside the first word only when that word alone is longer."""
    if len(name) <= limit:
        return name
    head = name[:limit + 1]
    end = head.rfind("-")
    return (name[:end] if end > 0 else name[:limit]).strip("-")


def web_name(host: str, title: str) -> str:
    """A short name for a web app: the site's own name from its host ("regex101.com" -> "regex101").
    The page title is often a whole sentence ("regex101: Online Regex Tester, Builder, ..."), and the
    name prefixes every tool, so a long one cuts tool names off in the middle of a word."""
    labels = [p for p in host.lower().split(".") if p and p not in ("www", "app", "web")]
    if host.replace(".", "").isdigit() or not labels:
        return cut_name(slug(app_title(title))) or "web-app"
    return cut_name(slug(labels[-2] if len(labels) >= 2 else labels[0])) or "web-app"


# Sandbox daemon ------------------------------------------------------------------


async def _linux_slot(free: bool = False) -> Any:
    from nightskill.sandbox.pool import configured_slots, current_holders, slot_info

    slots = configured_slots()
    infos = await asyncio.gather(*(slot_info(s) for s in slots))
    healthy = [s for s, i in zip(slots, infos) if i is not None and s.platform == "linux"]
    if not healthy:
        raise FinderError("no Linux sandbox slot is running: is the desktop service up? (docker compose ps desktop)")
    if not free:
        return healthy[0]
    held = await current_holders()
    for s in healthy:
        if s.name not in held:
            return s
    return None


async def _daemon(method: str, path: str, body: dict[str, Any] | None = None, *, timeout: float = 30,
                  free: bool = False) -> Any:
    slot = await _linux_slot(free)
    if slot is None:
        raise FinderError("every sandbox slot is busy with a run")
    token = get_settings().daemon_token
    async with httpx.AsyncClient(timeout=timeout, headers={"X-Nightskill-Token": token} if token else None) as c:
        r = await c.request(method, slot.api_url + path, json=body)
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail")
        except ValueError:
            detail = r.text
        raise FinderError(str(detail or f"sandbox answered {r.status_code}")[:500])
    return r.json()


# What the sandbox has ------------------------------------------------------------


async def known_apps() -> list[dict[str, Any]]:
    """Apps the sandbox can start now: configured ones, then installed desktop apps that are not configured.

    Each item: key, title, details, names (normalised strings that count as an exact match), candidate.
    """
    from nightskill.sandbox.pool import apps_availability

    config = load_apps_config()
    avail = await apps_availability(config)
    out: list[dict[str, Any]] = []
    configured_words: list[set[str]] = []
    for name, spec in config.items():
        if not avail.get(name, {}).get("available"):
            continue
        title = spec.get("title") or name
        configured_words.append(set((spec.get("launch") or "").replace(";", " ").split()))
        out.append({
            "key": f"app:{name}",
            "title": title,
            "details": spec.get("url") or spec.get("launch") or "",
            "names": {norm(name), norm(title), norm(re.sub(r"\(.*?\)", "", title))},
            "candidate": Candidate(key=f"app:{name}", source="config", title=title, app_name=name,
                                   description=(spec.get("goal") or "").strip()[:200]),
        })
    try:
        installed = await _daemon("GET", "/apps/installed", timeout=15)
    except (FinderError, httpx.HTTPError) as exc:
        log.warning("app_finder_installed_failed", error=str(exc)[:200])
        installed = []
    for e in installed:
        words = set(e["launch"].split())
        if any(words and words <= cw for cw in configured_words):
            continue  # already configured (libreoffice --calc is the libreoffice-calc app)
        details = ", ".join(x for x in (e.get("generic_name"), e.get("comment")) if x)
        out.append({
            "key": f"desktop:{e['desktop_id']}",
            "title": e["name"],
            "details": details[:160],
            "names": {norm(e["name"]), norm(e.get("program", "")), norm(e["desktop_id"].split(".")[-1])} - {""},
            "candidate": Candidate(key=f"desktop:{e['desktop_id']}", source="installed", title=e["name"],
                                   desktop_id=e["desktop_id"], description=details[:200]),
        })
    return out


# find ------------------------------------------------------------------------------


async def find(query: str) -> FindResult:
    query = (query or "").strip()[:300]
    if not query:
        return FindResult(status="not_found", query=query, message="Type the name of an app, describe it, or paste a link.")
    if URL_RE.match(query):
        return await _find_url(query)

    known = await known_apps()
    q = norm(query)
    for k in known:
        if q and q in k["names"]:
            c = k["candidate"]
            return FindResult(status="found", query=query, message=f"{c.title} is ready in the sandbox.", candidates=[c])

    _, und = await invoke(
        CallContext(role="app_finder", tags=["app_finder"]),
        [HumanMessage(content=render("app_finder", query=query, apps=known))],
        schema=Understanding,
    )
    und = und or Understanding()
    by_key = {k["key"]: k for k in known}
    if und.match_key in by_key:
        c = by_key[und.match_key]["candidate"].model_copy(
            update={"goal": und.goal or None, "tool_hint": und.tool_hint or None, "reason": und.note})
        if und.exact:
            return FindResult(status="found", query=query, message=f"{c.title} is ready in the sandbox.", candidates=[c])
        c.confidence = 0.6
        return FindResult(status="confirm", query=query, candidates=[c],
                          message=f"Did you mean {c.title}? It is already in the sandbox.")

    names = [n.strip().lower() for n in und.package_guesses if PACKAGE_RE.match(n.strip().lower())]
    terms = [t for t in und.search_terms if t.strip()] or [query]
    try:
        packages = await _daemon("POST", "/apps/search", {"terms": terms[:4], "names": names[:5]}, timeout=360)
    except (FinderError, httpx.HTTPError) as exc:
        return FindResult(status="not_found", query=query,
                          message=f"Nothing in the sandbox matches, and the package search failed: {exc}")
    if not packages:
        return FindResult(status="not_found", query=query,
                          message="Nothing in the sandbox or in apt matches. Try the app's exact name, or paste a link.")

    _, picks = await invoke(
        CallContext(role="app_finder", tags=["app_finder", "pick"]),
        [HumanMessage(content=render("app_finder_pick", query=query, packages=packages[:40]))],
        schema=Picks,
    )
    offered = {p["package"]: p for p in packages}
    cands = []
    for p in (picks.picks if picks else [])[:3]:
        if p.package not in offered:
            continue
        cands.append(Candidate(
            key=f"apt:{p.package}", source="apt", title=p.title or p.package, package=p.package, install=True,
            description=offered[p.package].get("summary", ""), reason=p.reason,
            confidence=max(0.0, min(1.0, p.confidence)), goal=und.goal or None, tool_hint=und.tool_hint or None,
        ))
    if not cands:
        msg = (picks.message if picks and picks.message else "") or "I could not find a desktop app for that in apt."
        return FindResult(status="not_found", query=query, message=f"{msg} Try the app's exact name, or paste a link.")
    lead = cands[0]
    ask = (f"Did you mean {lead.title}? It is not in the sandbox yet: install it with apt?"
           if lead.confidence < 0.8 or norm(lead.title) != q else
           f"{lead.title} is not in the sandbox yet. Install it with apt?")
    return FindResult(status="confirm", query=query, message=ask, candidates=cands)


async def _find_url(url: str) -> FindResult:
    if url.lower().startswith("www."):
        url = "https://" + url
    try:
        async with httpx.AsyncClient(timeout=12, follow_redirects=True,
                                     # Some sites send their page only to who asks for one, as a browser does.
                                     headers={"User-Agent": "nightskill-app-finder",
                                              "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"}) as c:
            async with c.stream("GET", url) as r:
                ctype = r.headers.get("content-type", "").lower()
                final = str(r.url)
                head = b""
                if "html" in ctype:
                    async for chunk in r.aiter_bytes():
                        head += chunk
                        if len(head) > 200_000:
                            break
    except httpx.HTTPError as exc:
        return FindResult(status="not_found", query=url, message=(
            f"Could not open {url}: {type(exc).__name__}. Links must be reachable from the nightskill containers "
            "(localhost there is not your machine)."))
    path = urllib.parse.urlparse(final).path.lower()
    host = urllib.parse.urlparse(final).hostname or "web app"
    if path.endswith(".deb") or "debian.binary-package" in ctype:
        name = path.rsplit("/", 1)[-1] or host
        c = Candidate(key=f"deb:{final}", source="deb", title=name, url=final, install=True, confidence=0.9,
                      description=f"Debian package from {host}")
        return FindResult(status="confirm", query=url, candidates=[c],
                          message=f"This link is a Debian package ({name}). Download and install it in the sandbox?")
    if "html" in ctype:
        m = re.search(rb"<title[^>]*>(.*?)</title>", head, re.I | re.S)
        title = html.unescape(re.sub(r"\s+", " ", m.group(1).decode("utf-8", "replace"))).strip()[:80] if m else host
        c = Candidate(key=f"web:{final}", source="web", title=title or host, url=final, description=final)
        return FindResult(status="found", query=url, candidates=[c],
                          message=f"A web app: the agents open {final} in the sandbox browser.")
    return FindResult(status="not_found", query=url, message=(
        f"{url} is a {ctype or 'file'} download. nightskill learns web pages (paste the page link) and Linux "
        "apps (type the app's name, or link a .deb package)."))


# accept -----------------------------------------------------------------------------


def _read_user_apps() -> list[str]:
    """The names of the apps added on this machine (data/apps.user.yaml), oldest first as written."""
    path = get_settings().user_apps_file
    try:
        data = yaml.safe_load(path.read_text()) if path.is_file() else None
    except (OSError, yaml.YAMLError):
        return []
    return list(((data or {}).get("apps") or {}).keys())


def _unique_name(base: str, spec: dict[str, Any]) -> str:
    config = load_apps_config()
    keys = ("kind", "launch", "url")
    # An app added before keeps its name, whatever the naming rule is now: its runs, memory and tools use it.
    for name in _read_user_apps():
        if name in config and {k: config[name].get(k) for k in keys} == {k: spec.get(k) for k in keys}:
            return name
    name, n = base, 2
    while name in config:
        same = {k: config[name].get(k) for k in ("kind", "launch", "url")} == {k: spec.get(k) for k in ("kind", "launch", "url")}
        if same:
            return name
        name, n = f"{base}-{n}", n + 1
    return name


async def _desktop_spec(entry: dict[str, Any], c: Candidate) -> dict[str, Any]:
    """App config for an installed desktop entry. Starts the app once (on a free slot) to read its names."""
    probe: dict[str, Any] = {}
    try:
        probe = await _daemon("POST", "/apps/probe", {"launch": entry["launch"], "timeout": 60}, timeout=100, free=True)
    except (FinderError, httpx.HTTPError) as exc:
        log.warning("app_finder_probe_failed", launch=entry["launch"], error=str(exc)[:200])
    from nightskill.sandbox.local_apps import INTERPRETERS

    process = probe.get("process") or entry.get("program") or entry["launch"].split()[0]
    if process in INTERPRETERS:
        # A reset runs `pkill -x <process>`: never name a runtime the slot daemons share.
        raise FinderError(f"{entry['name']} runs inside {process}, so nightskill cannot tell it apart from its own "
                          "processes; add it to config/apps.yaml with a process name by hand")
    title = entry["name"]
    spec: dict[str, Any] = {
        "title": title,
        "kind": "desktop",
        "launch": entry["launch"],
        "process": process,
        "wm_class": probe.get("wm_class") or entry.get("wm_class") or process,
        "reset": "",
        "goal": c.goal or DEFAULT_GOAL.format(title=title),
        "tool_hint": c.tool_hint or "the most common tasks of the app",
        "added_by": "app finder",
    }
    if probe.get("atspi_name") and probe["atspi_name"].lower() != process.lower():
        spec["atspi_name"] = probe["atspi_name"]
    if probe.get("ok"):
        spec["startup_timeout"] = int(max(20, min(90, math.ceil(float(probe.get("startup_s") or 0) * 3))))
    return spec


def _pick_entry(entries: list[dict[str, Any]], title: str) -> dict[str, Any]:
    t = norm(title)
    for e in entries:
        if norm(e["name"]) == t:
            return e
    for e in entries:
        if t and (t in norm(e["name"]) or norm(e["name"]) in t):
            return e
    return entries[0]


async def accept(c: Candidate) -> dict[str, Any]:
    """The user said yes to `c`: install it if needed, register it, return the app {name, ...spec}."""
    config = load_apps_config()
    if c.source == "config":
        if not c.app_name or c.app_name not in config:
            raise FinderError(f"unknown app {c.app_name!r}")
        return {"name": c.app_name, **config[c.app_name]}

    if c.source == "web":
        parts = urllib.parse.urlparse(c.url or "")
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise FinderError("a web app needs an http or https link")
        title = app_title(c.title or "") or parts.netloc
        spec = {"title": title, "kind": "web", "url": c.url, "reset": "",
                "goal": c.goal or DEFAULT_GOAL.format(title=title),
                "tool_hint": c.tool_hint or "the most common tasks of the web app", "added_by": "app finder"}
        name = _unique_name(web_name(parts.hostname or "", c.title or ""), spec)
        save_user_app(name, spec)
        return {"name": name, **spec}

    if c.source == "installed":
        # Never trust a launch command from the browser: look the entry up again in the sandbox.
        installed = await _daemon("GET", "/apps/installed", timeout=15)
        entry = next((e for e in installed if e["desktop_id"] == c.desktop_id), None)
        if entry is None:
            raise FinderError(f"{c.title} is no longer installed in the sandbox")
        spec = await _desktop_spec(entry, c)
    elif c.source in ("apt", "deb"):
        if c.source == "apt":
            if not PACKAGE_RE.match(c.package or ""):
                raise FinderError(f"not a valid package name: {c.package!r}")
            body: dict[str, Any] = {"package": c.package}
        else:
            if urllib.parse.urlparse(c.url or "").scheme not in ("http", "https"):
                raise FinderError("a package link must be http or https")
            body = {"deb_url": c.url}
        log.info("app_finder_install", source=c.source, package=c.package, url=c.url)
        res = await _daemon("POST", "/apps/install", body, timeout=1200)
        entries = res.get("new_apps") or []
        if not entries and res.get("already_installed"):
            installed = await _daemon("GET", "/apps/installed", timeout=15)
            entries = [e for e in installed if norm(e["name"]) == norm(c.title) or e.get("program") == c.package]
        if not entries:
            raise FinderError(f"{res.get('package')} is installed but it added no desktop app (a command line tool?)")
        spec = await _desktop_spec(_pick_entry(entries, c.title), c)
        if c.source == "apt":
            spec["apt_package"] = c.package
            spec["install_hint"] = (f"installed by the app finder from the apt package {c.package}; type its name on "
                                    "the Runs page to install it again")
        else:
            spec["deb_url"] = c.url
            spec["install_hint"] = "installed by the app finder from a .deb link; paste the link on the Runs page again"
    else:  # pragma: no cover - the Literal type rules it out
        raise FinderError(f"unknown source {c.source}")

    name = _unique_name(slug(spec["title"]), spec)
    save_user_app(name, spec)
    log.info("app_finder_registered", app=name, launch=spec.get("launch"))
    return {"name": name, **spec}
