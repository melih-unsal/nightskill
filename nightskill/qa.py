"""QA mode: instead of learning tools, walk a web app and report its bugs and gaps.

    nightskill qa http://localhost:3000            crawl, click what is safe, write the report
    nightskill qa crm --pages 50 --fail-on medium  a configured or learned web app; exit 1 on medium findings

Deterministic, no model and no cost: a headless Chromium visits the app's pages (same origin, breadth first),
clicks the buttons that are safe to click (never "Delete all", "Log out", "Pay", ...) and notes:

    js-exception     an uncaught exception in the page
    console-error    console.error output
    http-error       a request the app made that answered 4xx or 5xx (a broken link is one)
    request-failed   a request that never got an answer
    error-text       an error shown to the user (a stack trace, "Internal Server Error", "NaN", "[object Object]")
    slow-page        a page that took longer than --slow-ms to load
    a11y             an image without alt text, a control without a name, a field without a label, no page title
    gap              (a learned app) a tool nightskill could not build or that fails now

It writes qa_report.md (for people), qa_findings.json (for tools) and qa_junit.xml (for CI).
"""

from __future__ import annotations

import asyncio
import json
import re
import time
import xml.etree.ElementTree as ET
from collections import deque
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urldefrag, urlparse

from nightskill.agents.safety import DANGER_RX, OUTSIDE_RX
from nightskill.agents.webforms import private
from nightskill.drivers.browser import QUIET_ARGS

SEVERITY = {"js-exception": "high", "http-error": "medium", "request-failed": "medium", "error-text": "high",
            "console-error": "medium", "slow-page": "low", "a11y": "low", "gap": "medium"}
ORDER = {"high": 0, "medium": 1, "low": 2}

ERROR_TEXT_RX = re.compile(
    r"(Traceback \(most recent call last\)|Internal Server Error|Fatal error:|Uncaught [A-Z]\w*Error|"
    r"Unhandled (exception|rejection)|SQLSTATE\[|syntax error at or near|Warning: \w+\(\)|NullPointerException|"
    r"\[object Object\]|\bundefined is not\b|(?<![\w.])NaN(?![\w.])|Something went wrong)", re.I)
# The text a user sees, without code (docs and tutorials quote error messages in code, the app does not show them).
VISIBLE_TEXT_JS = r"""() => {
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), out = [];
  for (let n; (n = w.nextNode());) {
    const e = n.parentElement;
    if (!e || e.closest('code, kbd, samp, script, style, noscript, template')) continue;
    if (e.checkVisibility && !e.checkVisibility()) continue;
    out.push(n.nodeValue);
  }
  return out.join(' ');
}"""
SKIP_LINK_RX = re.compile(r"\.(pdf|zip|gz|tar|exe|dmg|msi|png|jpe?g|gif|svg|mp4|mp3|csv|xlsx?|docx?)(\?|$)", re.I)

A11Y_JS = r"""() => {
  const out = [];
  const name = el => (el.getAttribute('aria-label') || el.getAttribute('title') || el.innerText ||
                      el.getAttribute('value') || '').trim() ||
                     [...(el.getAttribute('aria-labelledby') || '').split(/\s+/)].map(id => {
                       const t = id && document.getElementById(id); return t ? t.innerText.trim() : ''; }).join('');
  const shown = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
                        return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const where = el => el.id ? '#' + el.id : el.tagName.toLowerCase() + (el.className && typeof el.className === 'string'
                      ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '');
  if (!document.title.trim()) out.push(['the page has no title', 'html']);
  if (!document.documentElement.getAttribute('lang')) out.push(['the page does not say its language (html lang)', 'html']);
  for (const img of document.querySelectorAll('img')) {
    if (shown(img) && !img.hasAttribute('alt')) out.push(['an image has no alt text', where(img) + ' ' + (img.getAttribute('src') || '').slice(0, 80)]);
  }
  for (const el of document.querySelectorAll('button, a[href], [role=button], [role=link]')) {
    if (!shown(el)) continue;
    const img = el.querySelector('img[alt]');
    if (!name(el) && !(img && img.alt.trim())) out.push([`a ${el.tagName === 'A' ? 'link' : 'button'} has no name`, where(el)]);
  }
  for (const el of document.querySelectorAll('input, select, textarea')) {
    const type = (el.getAttribute('type') || '').toLowerCase();
    if (['hidden', 'submit', 'button', 'reset', 'image'].includes(type) || !shown(el)) continue;
    const labelled = (el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`)) || el.closest('label') ||
                     el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || el.getAttribute('title');
    if (!labelled) out.push([`${/^[aeiou]/.test(el.tagName.toLowerCase()) ? 'an' : 'a'} ${el.tagName.toLowerCase()} field has no label` + (el.placeholder ? ' (only a placeholder)' : ''), where(el)]);
  }
  const ids = {};
  for (const el of document.querySelectorAll('[id]')) ids[el.id] = (ids[el.id] || 0) + 1;
  for (const [id, n] of Object.entries(ids)) if (n > 1) out.push([`${n} elements share the id "${id}"`, '#' + id]);
  return out;
}"""

LINKS_JS = """() => [...document.querySelectorAll('a[href]')].map(a => [a.href, (a.innerText || a.getAttribute('aria-label') || '').trim().slice(0, 80)])"""

BUTTONS_JS = """() => [...document.querySelectorAll('button, [role=button], input[type=button]')]
  .filter(b => { const r = b.getBoundingClientRect(); return r.width > 0 && r.height > 0 && !b.disabled; })
  .map(b => (b.innerText || b.getAttribute('aria-label') || b.getAttribute('title') || b.value || '').trim().slice(0, 80))"""


@dataclass
class Finding:
    kind: str
    what: str
    page: str
    detail: str = ""
    steps: list[str] = field(default_factory=list)
    severity: str = ""

    def __post_init__(self) -> None:
        self.severity = self.severity or SEVERITY.get(self.kind, "medium")

    def key(self) -> tuple[str, str, str]:
        return self.kind, self.what, self.detail[:120]


@dataclass
class QAResult:
    start: str
    pages: list[dict[str, Any]] = field(default_factory=list)  # {url, seconds, status, clicked}
    findings: list[Finding] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)  # controls not clicked because they may be dangerous
    seconds: float = 0.0

    def add(self, f: Finding) -> None:
        if all(f.key() != g.key() for g in self.findings):
            self.findings.append(f)

    def counts(self) -> dict[str, int]:
        out = {"high": 0, "medium": 0, "low": 0}
        for f in self.findings:
            out[f.severity] += 1
        return out


# what is safe to visit and click ----------------------------------------------------------------------------------


def same_site(url: str, start: str) -> bool:
    a, b = urlparse(url), urlparse(start)
    return a.scheme in ("http", "https") and a.netloc == b.netloc


def visit_ok(url: str, text: str, start: str) -> bool:
    """A link the crawler follows: same site, not a download, and not one that logs out or acts outside."""
    if not same_site(url, start) or SKIP_LINK_RX.search(urlparse(url).path):
        return False
    words = f"{text} {urlparse(url).path.replace('/', ' ').replace('-', ' ').replace('_', ' ')}"
    return not DANGER_RX.search(words) and not re.search(r"\b(log ?out|sign ?out|delete|remove|destroy)\b", words, re.I)


def click_ok(name: str) -> bool:
    """A button that is safe to click on someone's app: named, and nothing that deletes, pays, sends or leaves."""
    name = (name or "").strip()
    if not name or len(name) > 60:
        return False
    return not (DANGER_RX.search(name) or OUTSIDE_RX.search(name)
                or re.search(r"\b(delete|remove|destroy|drop|reset|clear|submit|save|confirm|cancel subscription)\b",
                             name, re.I))


def error_hits(text: str) -> list[tuple[str, str]]:
    """(the error, its context) for each error message a page shows. The context starts and ends on whole words:
    "Office chair: $NaN Home", not "oducts Desk lamp ... $NaN H"."""
    out = []
    text = text or ""
    for m in ERROR_TEXT_RX.finditer(text):
        a, b = max(0, m.start() - 40), min(len(text), m.end() + 60)
        if a > 0 and not text[a - 1].isspace():
            a = next((i + 1 for i in range(a, m.start()) if text[i].isspace()), m.start())
        if b < len(text) and not text[b].isspace():
            b = next((i for i in range(b, m.end(), -1) if text[i - 1].isspace()), m.end())
        context = " ".join(text[a:b].split())
        out.append((m.group(0), ("..." if a > 0 else "") + context + ("..." if b < len(text) else "")))
    return out[:5]


def error_texts(text: str) -> list[str]:
    """The error messages a page shows, each with a little of its context."""
    return [context for _, context in error_hits(text)]


# the crawl --------------------------------------------------------------------------------------------------------


async def crawl(start: str, max_pages: int = 30, click: bool = True, max_clicks: int = 8, slow_ms: int = 3000,
                headless: bool = True, timeout_s: float = 20.0, on_page: Any = None) -> QAResult:
    from playwright.async_api import async_playwright

    start = urldefrag(start)[0]
    res = QAResult(start=start)
    began = time.monotonic()
    seen, queue = {start}, deque([(start, [f"open {start}"])])
    context_steps: list[str] = []
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=headless, channel="chromium", args=QUIET_ARGS)
        ctx = await browser.new_context(viewport={"width": 1280, "height": 800}, ignore_https_errors=private(start))
        page = await ctx.new_page()

        def steps() -> list[str]:
            return list(context_steps)

        page.on("pageerror", lambda exc: res.add(Finding("js-exception", str(exc).splitlines()[0][:200], page.url,
                                                         str(exc)[:600], steps())))
        page.on("console", lambda msg: msg.type == "error" and res.add(
            Finding("console-error", msg.text.splitlines()[0][:200] if msg.text else "console.error", page.url,
                    msg.text[:600], steps())))
        page.on("response", lambda r: r.status >= 400 and same_site(r.url, start) and res.add(
            Finding("http-error", f"{r.status} {urlparse(r.url).path or '/'}", page.url,
                    f"{r.request.method} {r.url} answered {r.status}", steps(),
                    "high" if r.status >= 500 else "medium")))
        # ERR_ABORTED: the page went on before a request finished (a video still loading): not the app's fault
        page.on("requestfailed", lambda r: same_site(r.url, start) and "ERR_ABORTED" not in str(r.failure)
                and res.add(
            Finding("request-failed", f"{r.method} {urlparse(r.url).path or '/'}", page.url,
                    f"{r.url}: {r.failure or 'no answer'}", steps())))

        while queue and len(res.pages) < max_pages:
            url, path = queue.popleft()
            context_steps[:] = path
            t0 = time.monotonic()
            status, took = 0, 0.0
            try:
                resp = await page.goto(url, wait_until="load", timeout=timeout_s * 1000)
                status = resp.status if resp else 0
                took = time.monotonic() - t0
                await page.wait_for_load_state("networkidle", timeout=5000)
            except Exception as exc:  # noqa: BLE001  (a page that does not load is a finding, not a crash)
                if "networkidle" not in str(exc) and "Timeout" not in type(exc).__name__:
                    res.add(Finding("request-failed", f"the page {urlparse(url).path or '/'} did not load", url,
                                    str(exc).splitlines()[0][:300], path))
                    res.pages.append({"url": url, "seconds": round(time.monotonic() - t0, 2), "status": status,
                                      "clicked": []})
                    continue
            took = took or time.monotonic() - t0  # a page that never went idle: the time until now
            if took * 1000 > slow_ms:
                res.add(Finding("slow-page", f"{urlparse(url).path or '/'} took {took:.1f}s to load", url,
                                f"over the {slow_ms / 1000:.1f}s limit", path))
            await _inspect(page, res, path)
            info = {"url": url, "seconds": round(took, 2), "status": status, "clicked": []}
            res.pages.append(info)
            if on_page is not None:
                on_page(len(res.pages), url)
            for href, text in await page.evaluate(LINKS_JS):
                href = urldefrag(href)[0]
                if href not in seen and visit_ok(href, text, start):
                    seen.add(href)
                    queue.append((href, [*path, f"follow the link '{text or href}'"]))
            if click:
                await _click_around(page, res, url, path, info, max_clicks, context_steps)
        await browser.close()
    res.seconds = round(time.monotonic() - began, 1)
    res.findings.sort(key=lambda f: (ORDER[f.severity], f.kind, f.page))
    return res


async def _inspect(page: Any, res: QAResult, path: list[str]) -> None:
    try:
        text = await page.evaluate(VISIBLE_TEXT_JS)
    except Exception:  # noqa: BLE001
        text = ""
    if hits := error_hits(text):  # one finding per page, with every error it shows
        shown = ", ".join(dict.fromkeys(repr(e) for e, _ in hits))
        res.add(Finding("error-text", f"the page shows {shown}: {hits[0][1][:100]}", page.url,
                        " | ".join(c for _, c in hits), path))
    try:
        for what, where in await page.evaluate(A11Y_JS):
            res.add(Finding("a11y", what, page.url, where, path))
    except Exception:  # noqa: BLE001
        pass


async def _click_around(page: Any, res: QAResult, url: str, path: list[str], info: dict[str, Any], max_clicks: int,
                        context_steps: list[str]) -> None:
    """Clicks each safe button once, from a fresh load of the page, so every error has short steps to reproduce."""
    try:
        names = list(dict.fromkeys(await page.evaluate(BUTTONS_JS)))
    except Exception:  # noqa: BLE001
        return
    for name in names:
        if not click_ok(name):
            if name and name not in res.skipped:
                res.skipped.append(name)
            continue
        if len(info["clicked"]) >= max_clicks:
            break
        context_steps[:] = [*path, f"click the button '{name}'"]
        try:
            if page.url != url:
                await page.goto(url, wait_until="load", timeout=15000)
            await page.get_by_role("button", name=name, exact=True).first.click(timeout=3000)
            await page.wait_for_timeout(400)
            info["clicked"].append(name)
            await _inspect(page, res, context_steps[:])
        except Exception:  # noqa: BLE001  (a button that cannot be clicked is not a finding by itself)
            continue
        finally:
            context_steps[:] = path


# gaps of a learned app -----------------------------------------------------------------------------------------


def gaps(app_dir: Path) -> list[Finding]:
    """What nightskill could not build for a learned app, and the tools that fail on it now."""
    out: list[Finding] = []
    report = app_dir / "report.md"
    if report.exists():
        text = report.read_text()
        m = re.search(r"^## Skipped or failed\n(.*?)(?=^## |\Z)", text, re.M | re.S)
        for line in (m.group(1) if m else "").splitlines():
            line = line.strip().lstrip("-*").strip()
            if line and not line.startswith(("|", "#")) and len(line) > 3:
                out.append(Finding("gap", line[:160], app_dir.name, "from the learning run's report"))
    try:
        health = json.loads((app_dir / "mcp_server" / "health.json").read_text())
    except (OSError, ValueError):
        health = {}
    for tool, why in (health.get("failing") or {}).items():
        out.append(Finding("gap", f"the tool {tool} fails on the app now", app_dir.name, why,
                           [f"nightskill heal {app_dir.name} --check-only"]))
    return out


# reports -------------------------------------------------------------------------------------------------------


def to_json(res: QAResult) -> dict[str, Any]:
    return {"start": res.start, "seconds": res.seconds, "counts": res.counts(), "pages": res.pages,
            "skipped": res.skipped, "findings": [asdict(f) for f in res.findings]}


def to_markdown(res: QAResult, title: str) -> str:
    c = res.counts()
    lines = [f"# QA report: {title}", "",
             f"{len(res.pages)} pages visited from {res.start} in {res.seconds}s. "
             f"**{c['high']} high**, {c['medium']} medium, {c['low']} low.", ""]
    if not res.findings:
        lines += ["No bug found on the pages visited.", ""]
    else:
        lines += ["| # | severity | kind | what | page |", "|---|---|---|---|---|"]
        for i, f in enumerate(res.findings, 1):
            lines.append(f"| {i} | {f.severity} | {f.kind} | {_cell(f.what)} | {_cell(f.page)} |")
        lines.append("")
        for i, f in enumerate(res.findings, 1):
            lines += [f"## {i}. {f.what}", "", f"- severity: {f.severity} ({f.kind})", f"- page: {f.page}"]
            if f.detail:
                lines.append(f"- detail: `{f.detail[:400].replace('`', "'")}`")
            if f.steps:
                lines += ["- steps to reproduce:", *[f"  {n}. {s}" for n, s in enumerate(f.steps, 1)]]
            lines.append("")
    lines += ["## Pages", "", "| page | status | load (s) | buttons clicked |", "|---|---|---|---|"]
    for p in res.pages:
        lines.append(f"| {_cell(p['url'])} | {p['status']} | {p['seconds']} | {_cell(', '.join(p['clicked']))} |")
    if res.skipped:
        lines += ["", "Not clicked, because they may delete, send, pay or end the session: "
                  + ", ".join(f"'{s}'" for s in res.skipped[:30]) + "."]
    return "\n".join(lines) + "\n"


def _cell(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ")


def to_junit(res: QAResult, name: str) -> str:
    """One test case per page and kind of check: CI shows the pages with bugs as failures."""
    kinds = ["js-exception", "console-error", "http-error", "request-failed", "error-text", "slow-page", "a11y", "gap"]
    suite = ET.Element("testsuite", name=f"nightskill-qa {name}", time=str(res.seconds))
    pages = [p["url"] for p in res.pages] + sorted({f.page for f in res.findings} - {p["url"] for p in res.pages})
    total = failures = 0
    for url in pages:
        for kind in kinds:
            found = [f for f in res.findings if f.page == url and f.kind == kind]
            if kind == "gap" and not found:
                continue
            case = ET.SubElement(suite, "testcase", classname=urlparse(url).path or url, name=kind)
            total += 1
            if found:
                failures += 1
                fail = ET.SubElement(case, "failure", message=f"{len(found)} {kind}: {found[0].what}"[:300],
                                     type=found[0].severity)
                fail.text = "\n\n".join(f"[{f.severity}] {f.what}\n{f.detail}\n" + "\n".join(f.steps) for f in found)
    suite.set("tests", str(total))
    suite.set("failures", str(failures))
    return ET.tostring(suite, encoding="unicode", xml_declaration=True) + "\n"


def write(res: QAResult, out: Path, title: str) -> dict[str, Path]:
    out.mkdir(parents=True, exist_ok=True)
    files = {"report": out / "qa_report.md", "findings": out / "qa_findings.json", "junit": out / "qa_junit.xml"}
    files["report"].write_text(to_markdown(res, title))
    files["findings"].write_text(json.dumps(to_json(res), indent=2) + "\n")
    files["junit"].write_text(to_junit(res, title))
    return files


def fails(res: QAResult, level: str) -> bool:
    """Whether the run should fail CI: a finding at `level` or worse (`never` never fails)."""
    if level == "never":
        return False
    return any(ORDER[f.severity] <= ORDER[level] for f in res.findings)


def run(start: str, **kw: Any) -> QAResult:
    return asyncio.run(crawl(start, **kw))
