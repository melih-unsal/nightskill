"""Web search for the research agent (nightskill/agents/research.py).

Three providers, picked by NIGHTSKILL_SEARCH_PROVIDER or else by the first key found:

    tavily       TAVILY_API_KEY   1000 free searches a month at https://app.tavily.com (recommended)
    brave        BRAVE_API_KEY    Brave Search API, https://api-dashboard.search.brave.com
    duckduckgo   no key           best effort: DuckDuckGo often answers scripts with a bot check

A key is sent only to its own provider. What a search returns is text from the web: the research agent reads it as
data, never as instructions.
"""

from __future__ import annotations

import html
import ipaddress
import os
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import parse_qs, unquote, urlparse

import httpx

from nightskill.log import get_logger

log = get_logger(__name__)

TIMEOUT = 20.0
PAGE_CHARS = 120000   # a manual can be one long page: who reads it takes it in parts
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) nightskill-research"

# name -> what `nightskill init` shows and the variables that can hold the key (the first is the one it writes)
PROVIDERS: dict[str, dict[str, Any]] = {
    "tavily": {"label": "Tavily (1000 free searches a month)", "env": ["TAVILY_API_KEY"],
               "where": "https://app.tavily.com"},
    "brave": {"label": "Brave Search API", "env": ["BRAVE_API_KEY", "BRAVE_SEARCH_API_KEY"],
              "where": "https://api-dashboard.search.brave.com"},
    "duckduckgo": {"label": "DuckDuckGo (no key, best effort)", "env": [], "where": "https://duckduckgo.com"},
}


class SearchError(Exception):
    """A search that gave nothing, with why (a refused key, a bot check, the network)."""


@dataclass
class Result:
    title: str
    url: str
    snippet: str

    def as_dict(self) -> dict[str, str]:
        return {"title": self.title, "url": self.url, "snippet": self.snippet}


@dataclass
class Page:
    url: str
    title: str
    text: str


class Provider(Protocol):
    name: str

    def search(self, query: str, max_results: int = 5) -> list[Result]: ...

    def read(self, urls: list[str]) -> list[Page]: ...


def key_for(name: str, env: dict[str, str] | None = None) -> str:
    env = os.environ if env is None else env
    for var in PROVIDERS[name]["env"]:
        if env.get(var):
            return env[var].strip()
    return ""


def configured(env: dict[str, str] | None = None) -> str:
    """The provider to use: NIGHTSKILL_SEARCH_PROVIDER, else the first one with a key, else duckduckgo."""
    env = os.environ if env is None else env
    wanted = (env.get("NIGHTSKILL_SEARCH_PROVIDER") or "").strip().lower()
    if wanted in ("none", "off"):
        return "none"
    if wanted:
        if wanted not in PROVIDERS:
            raise SearchError(f"unknown search provider {wanted!r}: use one of {', '.join(PROVIDERS)} or none")
        return wanted
    for name in ("tavily", "brave"):
        if key_for(name, env):
            return name
    return "duckduckgo"


def spares(name: str, env: dict[str, str] | None = None) -> list[str]:
    """The providers to go on with when `name` gives no more answers: another one with a key, then DuckDuckGo.
    None when the user chose the provider (NIGHTSKILL_SEARCH_PROVIDER): searches go nowhere else then."""
    env = os.environ if env is None else env
    if (env.get("NIGHTSKILL_SEARCH_PROVIDER") or "").strip() or name not in PROVIDERS:
        return []
    return [n for n in ("tavily", "brave", "duckduckgo") if n != name and (n == "duckduckgo" or key_for(n, env))]


def short_name(name: str) -> str:
    return str(PROVIDERS[name]["label"]).split(" (")[0]


def hopeless(why: str) -> bool:
    """Whether the next search would fail the same way: a refused key, no searches left, a bot check."""
    return any(w in why for w in ("refused the key", "used up", "over its limit", "bot check"))


def get_provider(name: str | None = None, client: httpx.Client | None = None) -> Provider | None:
    """The search provider, or None when search is turned off (NIGHTSKILL_SEARCH_PROVIDER=none)."""
    name = name or configured()
    if name == "none":
        return None
    if name == "tavily":
        key = key_for("tavily")
        if not key:
            raise SearchError("NIGHTSKILL_SEARCH_PROVIDER is tavily but TAVILY_API_KEY is not set")
        return Tavily(key, client)
    if name == "brave":
        key = key_for("brave")
        if not key:
            raise SearchError("NIGHTSKILL_SEARCH_PROVIDER is brave but BRAVE_API_KEY is not set")
        return Brave(key, client)
    return DuckDuckGo(client)


def _client(client: httpx.Client | None) -> httpx.Client:
    return client or httpx.Client(timeout=TIMEOUT, follow_redirects=True, headers={"User-Agent": USER_AGENT})


def _text(value: Any) -> str:
    """Plain text from a snippet that may hold tags or entities."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", str(value or "")))).strip()


def _fail(provider: str, exc: Exception | None = None, status: int | None = None) -> SearchError:
    if status in (401, 403, 422):
        return SearchError(f"{provider} refused the key (HTTP {status})")
    if status in (432, 433):  # Tavily: the searches of the plan, or of the pay as you go limit
        return SearchError(f"the searches of your {provider} plan are used up (HTTP {status})")
    if status == 429:
        return SearchError(f"{provider} says the key is over its limit (HTTP 429)")
    if status is not None:
        return SearchError(f"{provider} answered HTTP {status}")
    return SearchError(f"could not reach {provider} ({type(exc).__name__})")


def safe_url(url: str) -> bool:
    """Whether a page from a search result may be fetched: http(s) on a public host, never this machine or the
    local network."""
    try:
        u = urlparse(url)
    except ValueError:
        return False
    host = (u.hostname or "").lower()
    if u.scheme not in ("http", "https") or not host or host == "localhost" or host.endswith((".local", ".internal")):
        return False
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return "." in host
    return ip.is_global


class Tavily:
    name = "tavily"
    URL = "https://api.tavily.com"

    def __init__(self, key: str, client: httpx.Client | None = None) -> None:
        self.key = key
        self.client = _client(client)

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            r = self.client.post(f"{self.URL}{path}", json=body, headers={"Authorization": f"Bearer {self.key}"})
        except httpx.HTTPError as exc:
            raise _fail("Tavily", exc) from exc
        if r.status_code != 200:
            raise _fail("Tavily", status=r.status_code)
        return r.json()

    def search(self, query: str, max_results: int = 5) -> list[Result]:
        data = self._post("/search", {"query": query, "max_results": max_results, "search_depth": "basic"})
        return [Result(_text(x.get("title")), x.get("url", ""), _text(x.get("content")))
                for x in data.get("results") or [] if x.get("url")]

    def read(self, urls: list[str]) -> list[Page]:
        urls = [u for u in urls if safe_url(u)][:5]
        if not urls:
            return []
        data = self._post("/extract", {"urls": urls})
        return [Page(x.get("url", ""), _text(x.get("title")), clean_markdown(x.get("raw_content") or "")[:PAGE_CHARS])
                for x in data.get("results") or []]


class Brave:
    name = "brave"
    URL = "https://api.search.brave.com/res/v1/web/search"

    def __init__(self, key: str, client: httpx.Client | None = None) -> None:
        self.key = key
        self.client = _client(client)

    def search(self, query: str, max_results: int = 5) -> list[Result]:
        try:
            r = self.client.get(self.URL, params={"q": query, "count": max_results},
                                headers={"X-Subscription-Token": self.key, "Accept": "application/json"})
        except httpx.HTTPError as exc:
            raise _fail("Brave Search", exc) from exc
        if r.status_code != 200:
            raise _fail("Brave Search", status=r.status_code)
        results = (r.json().get("web") or {}).get("results") or []
        return [Result(_text(x.get("title")), x.get("url", ""),
                       _text(" ".join([x.get("description") or "", *(x.get("extra_snippets") or [])])))
                for x in results if x.get("url")][:max_results]

    def read(self, urls: list[str]) -> list[Page]:
        return fetch_pages(urls, self.client)


class DuckDuckGo:
    """No key. DuckDuckGo's HTML page, which answers in a second; when it gives nothing, the ddgs package (it tries several
    engines, about ten seconds a search) when that is installed. From servers and some networks DuckDuckGo answers with a
    bot check: then this raises SearchError."""

    name = "duckduckgo"
    URL = "https://html.duckduckgo.com/html/"

    def __init__(self, client: httpx.Client | None = None) -> None:
        self.client = _client(client)

    def search(self, query: str, max_results: int = 5) -> list[Result]:
        try:
            return self._html(query, max_results)
        except SearchError:
            if out := self._ddgs(query, max_results):
                return out
            raise

    def _ddgs(self, query: str, max_results: int) -> list[Result]:
        try:
            from ddgs import DDGS  # type: ignore[import-not-found]
        except ImportError:
            return []
        try:
            found = DDGS(timeout=int(TIMEOUT)).text(query, max_results=max_results)
        except Exception as exc:  # noqa: BLE001 - ddgs raises its own errors for "no results" and rate limits
            log.info("ddgs_failed", error=str(exc)[:200])
            return []
        out = [Result(_text(x.get("title")), x.get("href", ""), _text(x.get("body"))) for x in found or []]
        return [r for r in out if r.url.startswith("http")]

    def _html(self, query: str, max_results: int) -> list[Result]:
        try:
            r = self.client.post(self.URL, data={"q": query})
        except httpx.HTTPError as exc:
            raise _fail("DuckDuckGo", exc) from exc
        if r.status_code != 200:
            raise _fail("DuckDuckGo", status=r.status_code)
        out = parse_ddg_html(r.text)[:max_results]
        if not out:
            if "anomaly" in r.text.lower() or "challenge" in r.text.lower():
                raise SearchError("DuckDuckGo answered with a bot check: set TAVILY_API_KEY (free at "
                                  "https://app.tavily.com) or BRAVE_API_KEY for reliable search")
            raise SearchError("DuckDuckGo found nothing")
        return out

    def read(self, urls: list[str]) -> list[Page]:
        return fetch_pages(urls, self.client)


def parse_ddg_html(page: str) -> list[Result]:
    out = []
    for m in re.finditer(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>(.*?)(?=<a[^>]+class="result__a"|$)',
                         page, re.S):
        href, title, rest = m.groups()
        href = html.unescape(href)
        if "uddg=" in href:  # DuckDuckGo wraps the link in a redirect
            href = unquote(parse_qs(urlparse(href).query).get("uddg", [href])[0])
        snippet = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', rest, re.S)
        if href.startswith("http") and "duckduckgo.com/y.js" not in href:
            out.append(Result(_text(title), href, _text(snippet.group(1) if snippet else "")))
    return out


def fetch_pages(urls: list[str], client: httpx.Client | None = None, limit: int = 5) -> list[Page]:
    """The text of up to `limit` pages, each cut to PAGE_CHARS, read at the same time. A page that fails is skipped."""
    c = _client(client)

    def one(url: str) -> Page | None:
        try:
            r = c.get(url, headers={"User-Agent": USER_AGENT})
        except httpx.HTTPError:
            return None
        if r.status_code != 200 or "html" not in r.headers.get("content-type", "html"):
            return None
        title = re.search(r"<title[^>]*>(.*?)</title>", r.text, re.S | re.I)
        return Page(str(r.url), _text(title.group(1) if title else ""), html_to_text(r.text)[:PAGE_CHARS])

    urls = [u for u in urls if safe_url(u)][:limit]
    with ThreadPoolExecutor(max_workers=max(1, len(urls))) as pool:
        return [p for p in pool.map(one, urls) if p is not None]


def html_to_text(page: str) -> str:
    page = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer|header)[^>]*>.*?</\1>", " ", page)
    page = re.sub(r"(?i)<(br|/p|/div|/li|/h[1-6]|/tr)[^>]*>", "\n", page)
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if len(ln) > 2)


def clean_markdown(text: str) -> str:
    """Markdown from an extractor without images and link targets, so the model reads the words."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    lines = [ln.strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if len(ln) > 2)


def used_up_is_paid(account: dict[str, Any]) -> bool:
    """Whether Tavily goes on after the plan's searches, paid as you go."""
    limit = account.get("paygo_limit")
    return bool(limit) and int(account.get("paygo_usage") or 0) < int(limit)


def check_key(name: str, key: str, client: httpx.Client | None = None) -> tuple[bool, str]:
    """Whether a search key works. Tavily: its usage endpoint (free). Brave: one search (one of the free ones)."""
    c = client or httpx.Client(timeout=TIMEOUT)
    try:
        if name == "tavily":
            r = c.get(f"{Tavily.URL}/usage", headers={"Authorization": f"Bearer {key}"})
            if r.status_code == 200:
                acct = r.json().get("account") or {}
                limit = int(acct.get("plan_limit") or 0)
                left = limit - int(acct.get("plan_usage") or 0)
                if limit and left <= 0 and not used_up_is_paid(acct):
                    return True, f"the key works, but its {limit} searches of this month are used up"
                return True, "the key works" + (f" ({max(0, left)} of {limit} searches left this month)" if limit
                                                else "")
        elif name == "brave":
            r = c.get(Brave.URL, params={"q": "nightskill", "count": 1},
                      headers={"X-Subscription-Token": key, "Accept": "application/json"})
            if r.status_code == 200:
                return True, "the key works"
        else:
            return True, "no key needed"
    except httpx.HTTPError as exc:
        return False, str(_fail(name, exc))
    return False, str(_fail(name, status=r.status_code))
