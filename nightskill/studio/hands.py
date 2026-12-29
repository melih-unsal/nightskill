"""The browser of an agent that does a task for the first time. What it does is written down as the steps of a flow while it does it.

The agent sees a page as text with a ref for each control, and uses the refs. It names what changes from one time to the next when it
saves the flow, so no second model is needed. A password never goes through the agent: a saved login is typed for it here."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
import sys
import time
from collections.abc import Callable
from dataclasses import replace
from typing import Any
from urllib.parse import quote, quote_plus, urlparse

from nightskill import step_help as H
from nightskill import clicks, sent
from nightskill import web_job as W
from nightskill.confirm import tie
from nightskill.js_steps import parse
from nightskill.studio import flow as F
from nightskill.studio import reading as R

MAX_LOOK = 14_000  # characters of a page in one answer
SETTLE_MS = 400


class HandsError(ValueError):
    """What was asked for cannot be done; the text tells the agent what to do."""


def can_show() -> bool:
    return not os.environ.get("NIGHTSKILL_STUDIO_HEADLESS") and (sys.platform in ("win32", "darwin") or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")))


class Hands:
    def __init__(self, tell: Callable[[dict[str, Any]], None] = lambda e: None, by: str = "agent") -> None:
        self.tell, self.by = tell, by
        self.browser: W.Browser | None = None
        self.context = self.page = None
        self.steps: list[str] = []
        self.pages: list[str] = []  # the text of the page after each step
        self.near: list[list[str]] = []  # what was said around the control of a click after it
        self.posts: list[tuple[int, str]] = []  # (step, address): what the code of a page sent while the step was done
        self.site, self.began, self._snap = "", 0.0, ""
        self.others = {}
        self.refused: list[str] = []  # the steps of a flow that did not work with another value
        self.turn = asyncio.Lock()

    async def close(self) -> None:
        browser, self.browser, self.context, self.page = self.browser, None, None, None
        if browser is not None:
            with contextlib.suppress(Exception):
                await browser.close()

    def forget(self) -> None:
        self.steps, self.pages, self.near, self.posts, self.site, self.began = [], [], [], [], "", 0.0
        self.others: dict[str, str] = {}  # a value that was used, and another one to try the flow with

    async def _page(self) -> Any:
        if self.page is None or self.page.is_closed():
            raise HandsError("no page is open: call browser_open first")
        return self.page

    async def open(self, url: str, new: bool = False) -> str:
        url = url.strip() if "://" in url else f"https://{url.strip()}"
        if urlparse(url).scheme not in ("http", "https") or not urlparse(url).hostname:
            raise HandsError("give the address of a web page")
        if new:
            await self._leave()
            self.forget()
        if self.browser is None:
            self.browser = W.Browser(headless=not can_show())
        if self.page is None or self.page.is_closed() or not self.browser._browser.is_connected():
            self.context = await self.browser.context(urlparse(url).netloc)
            self.context.on("page", self._opened)
            self.context.on("request", self._sent)
            self.page = await self.context.new_page()
        self.site, self.began = self.site or urlparse(url).netloc, self.began or time.monotonic()
        return await self._did(f"await page.goto({json.dumps(url, ensure_ascii=False)});", self.page.goto(url, wait_until="domcontentloaded", timeout=45_000), "open", urlparse(url).netloc)

    def _opened(self, page: Any) -> None:
        if self.page is not None and page is not self.page:
            self._new = page

    def _sent(self, request: Any) -> None:
        with contextlib.suppress(Exception):  # it may be gone already
            if sent.sends(request, False):
                self.posts.append((len(self.steps), request.url))

    async def _leave(self) -> None:
        context, self.context, self.page = self.context, None, None
        if context is not None:
            with contextlib.suppress(Exception):
                await context.close()

    async def _did(self, line: str, work: Any, op: str, label: str) -> str:
        """Does it, writes it down and gives the page as it is now."""
        self._new = None
        try:
            await work
        except Exception as exc:  # noqa: BLE001 - whatever the browser says, the agent decides what to do
            raise HandsError(f"that did not work: {str(exc).splitlines()[0][:300]}") from None
        with contextlib.suppress(Exception):
            await self.page.wait_for_load_state("domcontentloaded", timeout=15_000)
            await self.page.wait_for_timeout(SETTLE_MS)
        self.steps.append(line)
        if self._new is not None:  # a window of its own: the flow goes to its address instead
            with contextlib.suppress(Exception):
                await self._new.wait_for_load_state("domcontentloaded", timeout=15_000)
            if self._new.url.startswith("http"):
                self.page = self._new
                self.steps[-1] = f"await page.goto({json.dumps(self._new.url, ensure_ascii=False)});"
        snap = await self._look()
        self.pages.append(W.plain(snap))
        self.near.append([])
        self.tell({"op": op, "label": label[:80], "step": len(self.steps), "site": self.site})
        return f"Step {len(self.steps)} done.\n{self._shown(snap)}"

    async def _look(self) -> str:
        page = await self._page()
        for wait in 0, 700, 1500:
            with contextlib.suppress(Exception):
                await page.wait_for_timeout(wait)
                self._snap = await page.aria_snapshot(mode="ai", timeout=8000)
                for secret in await page.locator("input[type=password]").evaluate_all("es => es.map(e => e.value).filter(Boolean)"):
                    self._snap = self._snap.replace(secret, "(hidden)")
                return self._snap
        raise HandsError("the page did not become still: try browser_look again in a moment")

    def _shown(self, snap: str) -> str:
        text = snap if len(snap) <= MAX_LOOK else H._short(snap)[:MAX_LOOK] + "\n(the page is longer: only its controls and headings are here. browser_look with find shows the rest)"
        return f"Page: {self.page.url}\n{text}"

    async def look(self, find: str = "") -> str:
        snap = await self._look()
        if not find:
            return self._shown(snap)
        lines = snap.splitlines()
        hits = [n for n, line in enumerate(lines) if find.lower() in line.lower()]
        if not hits:
            return f"The page does not say {find!r}."
        near = sorted({k for n in hits[:20] for k in range(max(n - 6, 0), min(n + 7, len(lines)))})
        return "\n".join(lines[n] for n in near)[:MAX_LOOK]

    async def _control(self, ref: str) -> tuple[Any, dict[str, Any], tuple[str, str]]:
        page = await self._page()
        named = H._named(self._snap, ref)
        try:
            at, about = await H._at(page, ref)
        except Exception:  # noqa: BLE001 - the page has changed
            raise HandsError(f"there is no control {ref} on the page now: look again with browser_look") from None
        return at, about, named

    async def _line(self, at: Any, about: dict[str, Any], named: tuple[str, str], call: str) -> str:
        """The step that finds this control the next time, too."""
        login = {"login.user": "", "login.password": ""}  # only the control is looked for, nothing is typed
        made = await H.lasting(self.page, at, about, named, login, f"await page.x(){call}")
        if made:
            return made
        handle = await at.element_handle()

        async def same(way: str) -> bool:
            with contextlib.suppress(Exception):
                return bool(await W.control(self.page, W.filled(f"await page.{way}{call}", login)).evaluate("(e, o) => e === o", handle, timeout=500))
            return False
        role, name = named
        ways = [f"getByRole({json.dumps(role)}, {{ name: {json.dumps(name, ensure_ascii=False)}, exact: true }}).nth({n})" for n in range(12)] if name else []
        with contextlib.suppress(Exception):
            tag, attrs = await at.evaluate("e => [e.tagName.toLowerCase(), ['name', 'placeholder'].filter(n => e.getAttribute(n)).map(n => [n, e.getAttribute(n)])]")
            ways = [f"locator({json.dumps(f'{tag}[{k}={json.dumps(v)}]', ensure_ascii=False)})" for k, v in attrs] + ways
        text = " ".join(str(await at.inner_text(timeout=1000) if not about.get("type") else "").split())[:80]
        ways += [f"getByText({json.dumps(text, ensure_ascii=False)}, {{ exact: true }}).nth({n})" for n in range(3)] if text else []
        if role in ("textbox", "combobox", "searchbox", "spinbutton"):
            ways += [f"getByRole({json.dumps(role)}).nth({n})" for n in range(8)]
        for way in ways:
            if await same(way):
                return f"await page.{way}{call}"
        raise HandsError("this control has no name that will find it the next time: use another one that does the same")

    async def click(self, ref: str) -> str:
        at, about, named = await self._control(ref)
        line = await self._line(at, about, named, ".click();")
        said = await self._did(line, at.click(timeout=10_000), "click", named[1] or about["words"].split(" | ")[0])
        with contextlib.suppress(Exception):  # it may be gone with its page
            self.near[-1] = await clicks.around(at, timeout=300)
        return said

    async def fill(self, fields: list[dict[str, Any]]) -> str:
        """Several at once: a form is one call. A text, an option of a list, or true and false for a box."""
        if not fields:
            raise HandsError("say which fields: [{ref, value}]")
        said = ""
        for f in fields:
            at, about, named = await self._control(str(f.get("ref")))
            value = f.get("value")
            tag = await at.evaluate("e => e.tagName")
            label = named[1] or about["words"].split(" | ")[0]
            if about["type"] == "password":
                raise HandsError("a password is never typed by an agent: use browser_sign_in, which types the login that is saved on this computer")
            if isinstance(value, bool) or about["type"] in ("checkbox", "radio") or named[0] in ("checkbox", "radio", "switch"):
                on = value if isinstance(value, bool) else str(value).lower() not in ("false", "no", "off", "0", "")
                does = "check" if on else "uncheck"
                said = await self._did(await self._line(at, about, named, f".{does}();"), getattr(at, does)(timeout=10_000), "tick", label)
            elif tag == "SELECT":
                said = await self._did(await self._line(at, about, named, f".selectOption({json.dumps(str(value), ensure_ascii=False)});"),
                                       at.select_option(str(value), timeout=10_000), "choose", label)
            else:
                said = await self._did(await self._line(at, about, named, f".fill({json.dumps(str(value), ensure_ascii=False)});"),
                                       at.fill(str(value), timeout=10_000), "type", label)
        return said

    async def press(self, key: str, ref: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9+]{1,30}", key):
            raise HandsError("give a key such as Enter or Escape")
        at, about, named = await self._control(ref)
        return await self._did(await self._line(at, about, named, f".press({json.dumps(key)});"), at.press(key, timeout=10_000), "press", key)

    async def sign_in(self, user_ref: str, password_ref: str) -> str:
        """Types the login that is saved for this site. The agent never sees it."""
        from nightskill.credentials import lookup

        page = await self._page()
        login = lookup(page.url)
        if not login:
            raise HandsError(f"no login is saved for {urlparse(page.url).netloc}. Ask the person to add it in nightskill under Logins, or to sign in there with its button, then open the page again")
        if urlparse(page.url).netloc != self.site:
            raise HandsError(f"this flow began at {self.site}: a login is only typed at the site where a flow begins. Begin with browser_open and new=true at the sign-in page")
        for ref, hole, value in (user_ref, "login.user", login["username"]), (password_ref, "login.password", login["password"]):
            at, about, named = await self._control(ref)
            if hole == "login.password" and about["type"] != "password":
                raise HandsError("the second ref is not a password field")
            await self._did(await self._line(at, about, named, f'.fill("<<{hole}>>");'), at.fill(value, timeout=10_000), "login", named[1])
        return "The login is typed. Now click the button that signs in.\n" + self._shown(self._snap)

    # From what was done to a flow

    def job(self, title: str, description: str = "", inputs: list[dict[str, Any]] | None = None, read: list[dict[str, Any]] | None = None, answer: str = "",
            done_text: str = "", leave_out: list[int] | None = None, acts: bool = False) -> tuple[W.WebJob, list[str]]:
        """(the flow, what to know about it). `inputs`: [{name, label, value}] with the value that was used this time."""
        if not self.steps:
            raise HandsError("nothing was done yet: do the task once with the browser tools, then save it")
        drop = {n - 1 for n in leave_out or []}
        steps = [s for n, s in enumerate(self.steps) if n not in drop]
        pages, near = ([x for n, x in enumerate(those) if n not in drop] for those in (self.pages, self.near))
        if not steps or parse(steps[0])[0][0] != "goto":
            raise HandsError("the first step has to open a page: do not leave it out")
        values, about = {}, {}
        self.read_from: list[tuple[str, str, str]] = []
        for i in inputs or []:
            value = str(i.get("value") or "")
            name = F.input_name(str(i.get("name") or i.get("label") or ""), about)
            if not value:
                raise HandsError(f"the input {name} has no value: give the one that you used this time")
            values[name] = value
            if (other := str(i.get("other") or "").strip()) and other != value:
                self.others[value] = other
            label = str(i.get("label") or name.replace("_", " ").capitalize())[:60]
            about[name] = {"label": label, "description": str(i.get("description") or label)[:300], "example": value}
        steps, pages = _without_detours(*clicks.together(steps, pages, near, values))
        steps = [holed(s, values) for s in steps]
        if unused := [n for n in values if not any(f"<<{n}" in s for s in steps)]:
            raise HandsError(f"no step uses the value of {', '.join(unused)}. The steps, with the numbers for leave_out: {_told(self.steps, drop)}")
        if bad := [s for s in steps if not W.understood(s)]:
            raise HandsError(f"this step cannot be kept: {bad[0][:200]}")
        reads: list[dict[str, Any]] = []
        for r in read or []:
            name, value = F.input_name(str(r.get("name") or "value"), {**about, **{x: 1 for y in reads for x in re.findall(r"\?P<(\w+)>", y["pattern"])}}), str(r.get("value") or "")
            at = next((n for n in range(len(pages) - 1, -1, -1) if " ".join(value.split()) in pages[n]), None)
            if at is None:
                raise HandsError(f"no page said {value[:80]!r}: give the value as it is on the page")
            try:
                reads.append({"step": at, "pattern": R.pattern_for(pages[at], value, name, values)})
                self.read_from.append((pages[at], value, name))
            except R.NotFound as exc:
                raise HandsError(f"{exc}. Read something next to a label") from None
            if name != r.get("name"):
                answer = answer.replace(f"<<{r.get('name')}>>", f"<<{name}>>").replace(f"{{{r.get('name')}}}", f"<<{name}>>")
        names = [m for r in reads for m in re.findall(r"\?P<(\w+)>", r["pattern"])]
        called = {n.lower(): n for n in [*names, *values]} | {v["label"].lower(): n for n, v in about.items()}

        def meant(m: re.Match[str]) -> str:
            said = m.group(1).strip().lower()
            near = {said} if said in called else {k for k in called if said and set(re.findall(r"\w+", said)) <= set(re.findall(r"[^\W_]+", k))}
            if len({called[k] for k in near}) != 1:
                raise HandsError(f"the answer has {m.group()}, which is neither an input nor something that is read. There are: {', '.join([*names, *values]) or 'none'}")
            return f"<<{called[near.pop()]}>>"
        answer = re.sub(r"\{([^{}]+)\}", meant, answer)
        if wrong := [m.group(1) for m in W.HOLE.finditer(answer) if m.group(1) not in [*names, *values]]:
            raise HandsError(f"the answer has {', '.join(wrong)}, which is neither an input nor something that is read")
        fixed = " ".join(steps)
        if once := [x for x in re.findall(r"\d[\d.,]*\d", re.sub(r"<<[^<>]*>>", " ", answer)) if x not in fixed]:
            raise HandsError(f"the answer says {', '.join(once)}, which is only true for this page: read it as a value of its own, or leave it out")
        title = " ".join(title.split())[:120]
        if not title:
            raise HandsError("give the flow a short title, as a person would call it")
        job = W.WebJob(name=F.free_name(title), title=F.free_title(title), description=" ".join((description or title).split())[:2000], site=self.site, steps=steps, reads=reads,
                       answer=answer or ", ".join(f"<<{n}>>" for n in names), inputs=about, by=self.by, was={"seconds": round(time.monotonic() - self.began)} if self.began else {})
        from nightskill.share import changes
        from nightskill.watch import _lists

        job.acts, notes = changes(job) or acts, []
        if done_text:
            if done_text.strip() not in " ".join(pages[-1].split()) and done_text.strip() not in pages[-1]:
                raise HandsError(f"the page does not say {done_text[:80]!r}: give the words with which it says that it is done")
            if job.acts or not names:  # an answer that was read says enough: other words of the page may be on this one only
                job.reads.append({"step": len(steps) - 1, "pattern": R.holes(R.loose(" ".join(done_text.split())), values, True)})
        elif job.acts and not names:
            if said := R.proof(pages[-1], values, pages[-2] if len(pages) > 1 else ""):
                job.reads.append({"step": len(steps) - 1, "pattern": said})
            else:
                notes.append("nothing on the last page says that it worked, so a run cannot tell. If there is such a text, save again with done_text")
        tie(job, [next(iter(W.find(pages[r["step"]], r, values)), None) for r in job.reads], values)
        same = [f["value"] for n in range(len(steps)) if (f := F.fact(job, n))["kind"] in ("type", "choose") and not f["input"] and f["value"]]
        if same:
            notes.append(f"the same every time: {', '.join(repr(s) for s in same)[:300]}. Save again with inputs when one of these should change")
        grouped = _lists(job)
        return (grouped if grouped.repeat else job), notes

    async def _again(self, job: W.WebJob, browser: W.Browser) -> tuple[W.WebJob, str]:
        """Tries it with other values, and reads by words that are on both pages. Gives the flow and what it said."""
        given = {n: self.others.get(v["example"], v["example"]) for n, v in job.inputs.items()}
        others = [v for n, v in given.items() if v != job.inputs[n]["example"]]
        if not others:
            return job, ""
        values = {n: v["example"] for n, v in job.inputs.items()}
        while True:
            try:
                said = await sent.trial(job, dict(given), browser)
                return job, f"\nWith {', '.join(others)} it said: {said[:500]}\nIf that is not the right answer, save it again and read something else"
            except W.WebJobError as exc:
                if "did not give this page" in str(exc):
                    return job, f"\nIt could not be tried with {', '.join(others)}: {exc}"[:400]
                stuck = next((n for n, r in enumerate(job.reads) if r["pattern"][:200] in str(exc)), len(self.read_from)) if exc.page else len(self.read_from)
                way, both = None, None
                if stuck < len(self.read_from) and "does not show what this job reads" in str(exc):
                    page, value, name = self.read_from[stuck]
                    with contextlib.suppress(R.NotFound):
                        way = next((w for w in R.patterns(page, value, name, values) if w != job.reads[stuck]["pattern"] and W.find(exc.page, {"pattern": w}, given)), None)
                    if way is None:  # another value of the first page may be on both, under the same heading
                        both = R.on_both(page, exc.page, [name.replace("_", " "), *re.findall(r"[^\W\d_]{4,}", job.title)], value)
                again, self.refused = self.refused == job.steps, job.steps
                if way is None and again:  # the second time, and nothing better was found
                    return job, (f"\nWith {', '.join(others)} the answer was not at that place. It is saved all the same: on such a page the app shows the person the page and asks once "
                                 "where the answer is, and remembers it. Tell them that in one sentence")
                if way is None:
                    instead = (f"The first value under {both[0]!r} is on both pages: {both[1]!r} here and {both[2]!r} there. When that is what the person asked for, save it again and read {both[1]!r}. "
                               if both else "What is read has to stand next to words that are on the page whatever is looked for, such as a label in a table: when there is one, read that. ")
                    instead += "Otherwise call save_flow once more in the same way: then it is saved, and on such a page the app asks the person where the answer is. Do not stop without a flow"
                    raise HandsError(f"not saved: it works with what you used, but not with {', '.join(others)}. {str(exc)[:300]}. {instead}") from None
                job = replace(job, reads=[{**r, "pattern": way} if n == stuck else r for n, r in enumerate(job.reads)])

    async def save(self, **how: Any) -> tuple[W.WebJob, str]:
        """Saves it. A flow that only reads is tried at once without the agent, one that changes something is not done twice."""
        replaces, changed = str(how.pop("replaces", "") or ""), how.pop("changes", None)
        job, notes = self.job(**how, acts=changed is True)
        if changed is None and not job.acts and sent.values_read(job):
            drop = set(how.get("leave_out") or [])
            if to := next((url for n, url in self.posts if n + 1 not in drop), ""):
                raise HandsError(f"not saved yet. While you worked, the page sent something to {urlparse(to).path[:80]}. A flow is tried once more now, and what changes the site must "
                                 "not be done twice. Save it again with changes=true if this ordered, sent, booked, cancelled, saved or deleted anything, or with changes=false if it only looked something up")
        if replaces and (old := W.load(replaces)) and old.by == self.by:
            job = replace(job, name=replaces)
        said = more = ""
        if not job.acts:
            from nightskill.studio.runs import inputs_of

            self.tell({"op": "try", "label": "", "step": len(job.steps), "site": self.site})
            trial = W.Browser()
            try:
                said = await sent.trial(job, inputs_of(job, {n: v["example"] for n, v in job.inputs.items()}), trial)
                if not job.repeat:
                    job, more = await self._again(job, trial)
                job.tried = True
            except sent.Sends:
                name = job.name
                job, notes = self.job(**how, acts=True)
                job = replace(job, name=name)
            except W.WebJobError as exc:
                raise HandsError(f"not saved: tried without you, it did not work. {exc}. The steps: " + " ".join(f"{n}. {W._short(s)}" for n, s in enumerate(job.steps, 1))) from None
            finally:
                await trial.close()
        W.save(job)
        self.tell({"op": "saved", "label": job.title, "flow": job.name, "step": len(job.steps), "site": self.site})
        out = [f"Saved as {job.name}: {len(job.steps)} steps. It runs without a model from now on."]
        out += [f"Tried once more by itself, it said: {said[:500]}{more}"] if not job.acts else ["It was not tried again, since it changes something on the site."]
        return job, "\n".join(out + [f"Note: {n}." for n in notes])


def _told(steps: list[str], drop: set[int]) -> str:
    """The steps that are not left out, by their own numbers. The same click many times is said once."""
    out: list[str] = []
    n = 0
    while n < len(steps):
        end = n
        while end + 1 < len(steps) and steps[end + 1] == steps[n] and (end + 1 in drop) == (n in drop):
            end += 1
        if n not in drop:
            out.append(f"{n + 1}. {W._short(steps[n])}" if end == n else f"{n + 1} to {end + 1}. {W._short(steps[n])}")
        n = end + 1
    return " ".join(out)


def holed(step: str, values: dict[str, str]) -> str:
    """The step with the inputs where their values were."""
    calls = parse(step)
    if calls[-1][0] == "goto":
        for name, value in sorted(values.items(), key=lambda kv: -len(kv[1])):
            if len(value) < 2:
                continue
            for text, way in (quote(value, safe=""), "|url"), (quote_plus(value), "|plus"), (value, ""):
                if text in step.partition("//")[2].partition("/")[2]:
                    head, mark, rest = step.partition("//")
                    host, slash, path = rest.partition("/")
                    step = f"{head}{mark}{host}{slash}{path.replace(text, f'<<{name}{way}>>')}"
                    break
        return step
    for name, value in sorted(values.items(), key=lambda kv: -len(kv[1])):
        text = json.dumps(value, ensure_ascii=False)[1:-1]
        if f'"{text}"' in step:
            step = step.replace(f'"{text}"', f'"<<{name}>>"')
        elif len(value) >= 3:
            step = re.sub(rf"(?<![\w<]){re.escape(text)}(?![\w>])", lambda _, n=name: f"<<{n}>>", step)
    return step


def _without_detours(steps: list[str], pages: list[str]) -> tuple[list[str], list[str]]:
    """Pages that were only looked at before another one was opened are not part of the task."""
    opens = [n for n, s in enumerate(steps) if parse(s)[0][0] == "goto"]
    drop: set[int] = set()
    for here, there in zip(opens, opens[1:]):
        if there == here + 1:
            drop.add(here)
    return [s for n, s in enumerate(steps) if n not in drop], [p for n, p in enumerate(pages) if n not in drop]
