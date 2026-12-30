"""A person does the task once in a browser window, and it becomes a flow. No model is asked, so no key is needed.

What was typed becomes something the flow asks for. A password is never part of a flow: it goes where nightskill keeps logins, and when
a site signs in with a code or with another site's account, the signed-in session is kept in its place."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from nightskill import web_job as W
from nightskill.drivers.words import fold
from nightskill.sent import sends
from nightskill.studio import flow as F
from nightskill.studio import reading as R

WORDS = {"en": {"recording": "nightskill is watching", "read": "Read a value", "done": "Done", "pick": "Click what to read", "taken": "Will read:",
                "signin": "Sign in, then press Done", "opening": "The site is opening"},
         "tr": {"recording": "nightskill izliyor", "read": "Bir de\u011fer oku", "done": "Bitti", "pick": "Okunacak yere t\u0131kla", "taken": "Okuyaca\u011f\u0131m:",
                "signin": "Giri\u015f yap, sonra Bitti'ye bas", "opening": "Site a\u00e7\u0131l\u0131yor"}}
# A field that asks for the code of a sign-in. "Code" alone can be that, but "Postal Code" and "Product code" are the work itself.
CODE_FOR = {"otp", "2fa", "mfa", "totp", "verification", "authenticator", "authentication", "dogrulama", "onetime", "passcode"}
CODE = {"code", "kod", "kodu", "pin", "token"}
CODE_WITH = CODE | set("enter the your a six digit digits 6 4 security guvenlik giris access sms login sign in input field tek kullanimlik".split())
CANCEL = re.compile(r"\W*(cancel|discard|go back|back|\u0130?i?ptal( et)?|vazge\u00e7|geri( d\u00f6n)?)\W*", re.I)  # what was typed before it was for nothing
SCRIPT = Path(__file__).with_name("recorder.js")
SETTLE_S = 1.5  # a page that opens so soon after a click was opened by it, where the browser does not say it


class ShownError(ValueError):
    """Nothing usable was shown; the text says why."""


OPENS_S = 60  # a person waits longer for a slow site than a run does
PLAIN_ONLY = re.compile(r"net::ERR_(CONNECTION_(REFUSED|RESET|CLOSED)|SSL_PROTOCOL_ERROR|EMPTY_RESPONSE)")


class Shower:
    """The window in which the task is done. `page` is the first one."""

    def __init__(self, url: str, language: str = "en", headless: bool = False, tell: Callable[[dict[str, Any]], None] = lambda e: None,
                 signin: bool = False) -> None:
        self.url, self.language, self.headless, self.tell, self.signin = url, language, headless, tell, signin
        self.events: list[dict[str, Any]] = []
        self.done, self.closed = asyncio.Event(), False
        self.last_text, self.state, self._acted, self.sent = "", None, 0.0, False
        self._pw = self._browser = self.context = self.page = None
        self._fresh: Any = None
        self._work: set[asyncio.Task[Any]] = set()

    async def start(self) -> None:
        from playwright.async_api import async_playwright

        from nightskill.browsers import launch
        from nightskill.sessions import lookup

        self._pw = await async_playwright().start()
        self._browser = await launch(self._pw, self.headless)
        self.context = await self._browser.new_context(viewport={"width": 1280, "height": 800} if self.headless else None, storage_state=lookup(self.url))
        await self.context.expose_binding("__nsEvent", self._event)
        words = dict(WORDS.get(self.language, WORDS["en"]))
        if self.signin:
            words |= {"recording": words["signin"], "read": ""}
        await self.context.add_init_script(SCRIPT.read_text(encoding="utf-8").replace("__WORDS__", json.dumps(words, ensure_ascii=False), 1))
        self.context.on("page", self._opened)
        self._browser.on("disconnected", lambda *_: self._end())
        self.page = await self.context.new_page()
        self._acted = time.monotonic()
        await self._first()

    async def _first(self) -> None:
        """Opens the page. An address without https:// can be that of an old program in the office that only has http://."""
        whole = "://" in self.url
        self.url = self.url if whole else f"https://{self.url}"
        self.events.append({"op": "open", "url": self.url})
        try:
            await self.page.goto(self.url, wait_until="commit", timeout=OPENS_S * 1000)
        except Exception as exc:
            if whole or not PLAIN_ONLY.search(str(exc)):
                raise
            await self.page.wait_for_timeout(300)  # the browser shows its own page about the error first
            self.url = self.events[0]["url"] = self.url.replace("https://", "http://", 1)
            await self.page.goto(self.url, wait_until="commit", timeout=OPENS_S * 1000)

    def _end(self) -> None:
        self.closed = True
        self.done.set()

    def _opened(self, page: Any) -> None:
        first, self.page = self.page is None, page
        page.on("close", lambda *_: self._shut(page))
        page.on("request", lambda request: self._goes(page, request))
        if not first:  # its address is a step of its own: a run has one page
            if page.url.startswith("http"):
                self._add({"op": "open", "url": page.url})
            else:
                self._fresh = page

    def _shut(self, page: Any) -> None:
        left = [p for p in self.context.pages if p is not page]
        if not left:
            self._end()
        elif page is self.page:
            self.page = left[-1]

    def _goes(self, page: Any, request: Any) -> None:
        with contextlib.suppress(Exception):
            signs_in = any(e.get("secret") for e in self.events[-3:])
            did = any(e["op"] not in ("open", "read") for e in self.events)  # what a page sends before that is its own
            self.sent |= did and not signs_in and sends(request, any(e["op"] == "read" for e in self.events))
        with contextlib.suppress(Exception):  # the first request of a new window has no frame yet
            if request.is_navigation_request() and request.frame == page.main_frame and request.url.startswith("http") and not request.redirected_from:
                self._start(self._went(page, request, time.monotonic() - self._acted))

    async def _went(self, page: Any, request: Any, after: float) -> None:
        """An address that the person typed, or a new window, is a step. Where a click leads to is not."""
        if page is self._fresh:
            self._fresh = None
        else:
            with contextlib.suppress(Exception):
                by = (await request.all_headers()).get("sec-fetch-site")  # the browser's own word, but not to plain http
                if by not in (None, "none") or by is None and after < SETTLE_S:
                    return
        if request.url != self.events[-1].get("url") or self.events[-1]["op"] != "open":
            self._add({"op": "open", "url": request.url})

    def _start(self, work: Any) -> None:
        task = asyncio.ensure_future(work)
        self._work.add(task)
        task.add_done_callback(self._work.discard)

    def _event(self, source: Any, event: dict[str, Any]) -> None:
        page, frame = source["page"], source["frame"]
        op = event.get("op")
        if op == "done":
            self._start(self._finish())
            return
        self._acted = time.monotonic()
        event = {**event, "url": page.url, "frame": ""}
        if frame != page.main_frame:
            event["frame"] = frame_css(frame)
        self._add(event)
        if op == "read":
            self._start(self._look(event, page))

    def _add(self, event: dict[str, Any]) -> None:
        self.events.append(event)
        self.tell({"op": event["op"], "label": str(event.get("name") or event.get("url") or "")[:80] if not event.get("secret") else "", "count": len(self.events)})

    async def _look(self, event: dict[str, Any], page: Any) -> None:
        with contextlib.suppress(Exception):
            event["text"] = W.plain(await page.aria_snapshot(mode="ai"))

    async def _finish(self) -> None:
        await self.settle()
        self.done.set()

    async def settle(self) -> None:
        """What the last page says, and the signed-in state, while the window is still there."""
        with contextlib.suppress(Exception):
            await self.page.evaluate("() => window.__nsTyped && window.__nsTyped()")
        with contextlib.suppress(Exception):
            await self.page.wait_for_load_state("load", timeout=4000)
            await self.page.wait_for_timeout(300)
            self.last_text = W.plain(await self.page.aria_snapshot(mode="ai"))
        with contextlib.suppress(Exception):
            self.state = await self.context.storage_state()

    async def stop(self) -> None:
        if not self.closed and not self.last_text:
            await self.settle()
        for part, end in ((self._browser, "close"), (self._pw, "stop")):
            with contextlib.suppress(Exception):
                if part is not None:
                    await getattr(part, end)()


# From what was shown to a job -------------------------------------------------------------------------------------------


def _same_field(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return all(a.get(k) == b.get(k) for k in ("role", "name", "css", "nth", "frame"))


def _is_cancel(e: dict[str, Any]) -> bool:
    return e["op"] in ("click", "by_enter") and bool(CANCEL.fullmatch(str(e.get("name") or "")))


def _sent_again(e: dict[str, Any], later: list[dict[str, Any]]) -> bool:
    """Whether a form that was not taken, as something in it was missing or wrong, was sent once more from the same page."""
    for x in later:
        if x["op"] == "open":
            return False
        if x["op"] in ("click", "enter") and not x.get("refused") and (_same_field(x, e) or x["op"] != e["op"] and x.get("submit", True)):
            return True
    return False


def tidy(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Only the last text of a field that was typed into again, no click that only put the cursor somewhere, and nothing that was typed and then cancelled."""
    out: list[dict[str, Any]] = []
    for n, e in enumerate(events):
        if e.get("refused") and _sent_again(e, events[n + 1:]):
            continue
        cancels = _is_cancel(e)
        if e["op"] == "by_enter":  # the button that Enter clicked: only of interest when it is that of going back
            if not cancels:
                continue
            e = {**e, "op": "click"}
            if out and out[-1]["op"] == "enter":
                out.pop()
        while cancels and out and out[-1]["op"] in ("type", "choose", "check", "uncheck") and not out[-1].get("secret"):
            out.pop()
        if e["op"] == "type":
            earlier = next((k for k in range(len(out) - 1, -1, -1) if out[k]["op"] in ("type", "click", "enter", "open") and not (
                out[k]["op"] == "type" and not _same_field(out[k], e))), None)
            if earlier is not None and out[earlier]["op"] == "type":
                out.pop(earlier)
            if not e.get("value"):
                continue
        if e["op"] in ("click", "check", "uncheck") and not (e.get("name") or e.get("css")):
            continue
        if e["op"] == "open" and out and out[-1]["op"] == "open":
            out.pop()
        if e["op"] == "click" and len(out) > 1 and _is_cancel(out[-1]) and out[-2]["op"] == "click" and _same_field(out[-2], e):
            del out[-2:]  # in, out and in again is the same as in
        out.append(e)
    return picked(out)


def picked(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A field that suggests something: "Pri" was typed and "Priya Nair" was picked. What was meant is the name that was picked, and
    the site writing it into the field is not typing."""
    out: list[dict[str, Any]] = []
    fields: list[tuple[dict[str, Any], str]] = []
    for e in events:
        before = out[-1] if out else {}
        name = str(e.get("name") or "")
        if e["op"] == "click" and e.get("role") == "option" and before.get("op") == "type" and not before.get("secret") and name \
                and str(before["value"]).strip().lower() in name.lower():
            out[-1] = {**before, "value": name}
            fields.append((before, name))
        elif e["op"] == "type" and any(_same_field(e, f) and str(e["value"]).strip() == name for f, name in fields):
            continue
        out.append(e)
    return out


def _asks_code(e: dict[str, Any]) -> bool:
    said = " ".join(F.spoken(str(e.get(k) or "")) for k in ("name", "label", "css"))
    words = set(re.findall(r"[a-z0-9]+", fold(re.sub(r"one[- ]?time", "onetime", said, flags=re.I))))
    if words & CODE_FOR:
        return True
    named = set(re.findall(r"[a-z0-9]+", fold(str(e.get("name") or e.get("label") or said))))
    return bool(named & CODE) and named <= CODE_WITH and bool(re.fullmatch(r"(?=.*\d)[\dA-Za-z -]{4,10}", str(e.get("value") or "").strip()))


def split_login(events: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """(the events without a sign-in that cannot be typed again, what to know about the login).

    A name and a password on the site itself can be typed again. A code, or the account of another site, cannot: then the flow begins where
    the person was signed in, and the session is kept."""
    secret = next((n for n, e in enumerate(events) if e["op"] == "type" and e.get("secret")), None)
    if secret is None:
        return events, {}
    home = urlparse(events[0]["url"]).netloc
    end = next((n for n in range(secret + 1, len(events)) if events[n]["op"] in ("click", "enter")), secret)
    # A code is what is typed first after the password. What comes later is the work.
    code = next((n for n in range(end + 1, min(end + 4, len(events))) if events[n]["op"] == "type"), None)
    code = code if code is not None and _asks_code(events[code]) else None
    user = next((n for n in range(secret - 1, -1, -1) if events[n]["op"] == "type"), None)
    if code is not None or user is None or urlparse(events[secret]["url"]).netloc != home:
        last = code if code is not None else end
        end = next((n for n in range(last + 1, len(events)) if events[n]["op"] in ("click", "enter")), last) if code is not None else end
        rest = events[end + 1:]
        began = next((e for e in rest if e.get("url") and urlparse(e["url"]).netloc == home), None)
        start = {"op": "open", "url": began["url"] if began else events[0]["url"]}
        return [start, *(rest if not rest or rest[0]["op"] != "open" else rest[1:])], {"how": "session", "site": home}
    return events, {"how": "password", "site": home, "user": user, "secret": secret, "username": events[user]["value"], "password": events[secret]["value"]}


def frame_css(frame: Any) -> str:
    return f"iframe[name={json.dumps(frame.name)}]" if frame.name else f'iframe[src*={json.dumps(urlparse(frame.url).path or frame.url)}]'


def quoted(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def locator(e: dict[str, Any], values: dict[str, str]) -> str:
    """The control as a piece of a step. A control that is named after what was typed follows the input."""
    name = R.holes(e.get("name") or "", {k: v for k, v in values.items() if len(v) >= 3}) if e["op"] != "type" else e.get("name") or ""
    nth = f".nth({e['nth']})" if e.get("nth") and name == (e.get("name") or "") else ""
    frame = f"frameLocator({quoted(e['frame'])})." if e.get("frame") else ""
    if e.get("texts"):  # a card or a line of a table: by what was typed before, when it says that, else by the text that was clicked on
        said = next((R.holes(t, {k: v}) for k, v in values.items() for t in e["texts"] if len(v) >= 3 and t == v), name)
        return f"{frame}{f'locator({quoted(e["box"])}).' if e.get('box') else ''}getByText({quoted(said)}, {{ exact: true }})"
    if e.get("group") and e.get("box") and e.get("options", []).count(e.get("name")) == 1:
        return f"{frame}getByRole({quoted(e['box'])}, {{ name: {quoted(e['group'])}, exact: true }}).getByRole({quoted(e['role'])}, {{ name: {quoted(e['name'])}, exact: true }})"
    if e.get("alike", 1) > 1 and e.get("css") and e["op"] in ("click", "check", "uncheck") and name == (e.get("name") or ""):
        return f"{frame}locator({quoted(e['css'])})"  # one of several that are called the same: its own mark says which, its place can change
    if e.get("role") and name:
        return f"{frame}getByRole({quoted(e['role'])}, {{ name: {quoted(name)}, exact: true }}){nth}"
    if e.get("css"):
        return f"{frame}locator({quoted(e['css'])})"
    return f"{frame}getByText({quoted(name)}, {{ exact: true }}){nth}"


def job_from(events: list[dict[str, Any]], title: str, last_text: str = "", sent: bool = False) -> tuple[W.WebJob, dict[str, Any]]:
    """(the job, what to know about its login). `sent`: the page sent something while it was shown."""
    events, login = split_login(tidy(events))
    steps: list[str] = []
    inputs: dict[str, dict[str, Any]] = {}
    values: dict[str, str] = {}
    reads: list[dict[str, Any]] = []
    choices: dict[str, list[str]] = {}
    notes, answers = [], []
    for n, e in enumerate(events):
        op = e["op"]
        if len(e.get("options") or []) > 1:
            choices[(str(e.get("group") or "") or (F.spoken(str(e.get("about") or "")) if op == "check" else F.control(W.parse(f"page.{locator(e, {})}.click();"))["label"])).strip(" :*")] = e["options"]
        if op == "open":
            steps.append(f"await page.goto({quoted(e['url'])});")
        elif op in ("type", "choose"):
            does = "fill" if op == "type" else "selectOption"
            if login.get("how") == "password" and n in (login["user"], login["secret"]):
                value = "<<login.user>>" if n == login["user"] else "<<login.password>>"
            elif e.get("secret"):
                raise ShownError("a second password was typed: a flow can only sign in at one site")
            elif op == "choose":
                value = e["value"]  # the same choice every time, until the person says otherwise
            else:
                again = next((k for k, v in values.items() if v == e["value"]), "")
                name = again or F.input_name(e.get("label") or e.get("name") or F.control([("locator", [e.get("css") or ""]), ("fill", [])])["label"], inputs)
                values[name] = e["value"]
                label = (e.get("label") or e.get("name") or name.replace("_", " ").capitalize()).rstrip(":* .\u2026")[:60]
                inputs.setdefault(name, {"label": label, "description": label, "example": e["value"]})
                value = f"<<{name}>>"
            steps.append(f"await page.{locator(e, {})}.{does}({quoted(value)});")
        elif op == "enter":
            steps.append(f'await page.{locator(e, {})}.press("Enter");')
        elif op == "click" and e.get("href", "").startswith("http"):
            continue  # it opened a window of its own, whose address is the next step
        elif op in ("click", "check", "uncheck"):
            steps.append(f"await page.{locator(e, values)}.{op}();")
        elif op == "file":
            notes.append("upload")
        elif op == "read" and e.get("text") and steps:
            called = re.match(r"([^\W\d][^\W\d ]*(?: [^\W\d]+){0,3}):\s+\S", str(e["value"]))  # "Total: $10.79" says itself what it is
            name = F.input_name(called.group(1) if called else f"value {len(answers) + 1}" if answers else "value", {**inputs, **{a[2:-2]: {} for a in answers}})
            try:
                reads.append({"step": len(steps) - 1, "pattern": R.pattern_for(e["text"], e["value"], name, values)})
                answers.append(f"<<{name}>>")
            except R.NotFound:
                notes.append("read")
    if len(steps) < 2 and not reads:
        raise ShownError("nothing was shown: no click, no typed text and nothing to read")
    if not all(W.understood(s) for s in steps):  # pragma: no cover - they are made here
        raise ShownError("a step could not be written down")
    title = " ".join(title.split())[:120] or urlparse(events[0]["url"]).netloc
    job = W.WebJob(name=F.free_name(title), title=title, description=title, site=login.get("site") or urlparse(events[0]["url"]).netloc, steps=steps,
                   reads=reads, answer=", ".join(answers), inputs=inputs, by="you", choices={k: v for k, v in choices.items() if k})
    from nightskill.share import changes

    job.acts = changes(job) or sent
    if job.acts and last_text and (said := R.proof(last_text, values)):
        job.reads.append({"step": len(steps) - 1, "pattern": said})
    elif job.acts and last_text and (end := W.parse(steps[-1]))[-1][0] == "click":  # no word of the site says that it is done, but its window closed
        about = F.control(end)
        job.closes = bool(about.get("role") and about.get("label")) and f'{about["role"]} "{W.fill(about["label"], values)}"' not in last_text
    return job, {**login, "notes": sorted(set(notes))}


def keep(job: W.WebJob, login: dict[str, Any], state: dict[str, Any] | None) -> None:
    """Saves the flow, and with it the login or the signed-in session of its site, on this computer."""
    from nightskill import credentials, sessions

    if login.get("how") == "password":
        credentials.save(job.site, login["username"], login["password"])
        sessions.delete(job.site)  # signed in already, there would be no form to type the login into
    else:
        keep_session(f"//{job.site}", state)
    W.save(job)


def keep_session(url: str, state: dict[str, Any] | None) -> str:
    """Keeps what makes one signed in at a site. Gives the site, empty when there was nothing to keep."""
    from nightskill import sessions

    site = urlparse(url).netloc
    mine = sessions.for_site(state, site) if state else {}
    if not mine or not (mine["cookies"] or mine["origins"]):
        return ""
    sessions.save(site, mine)
    return site
