"""When a step of a web job does not work: a pop-up is in front of it, or its button has another name now.

A small model looks at the page once and points at controls on it: what to click first, or which control the step means now. It writes
no text and no code, what is typed always comes from the job and its inputs. What helped is kept in the job, so the next run needs no
model for it. Nothing is tried once something was sent, saved, ordered or paid.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, Field

from nightskill import web_job as W
from nightskill.js_steps import parse

BUDGET_USD = 0.02  # for one run
TABLE_USD = 0.05  # for all rows of a table
TYPES = ("fill", "pressSequentially", "selectOption", "check", "uncheck", "setChecked", "clear")
MAX_ASKS = 2  # in one run
PAGE_CHARS = 30000
SENDS = re.compile(r"\b(send|submit|post|publish|save|create|order|buy|pay|purchase|finish|book|confirm|delete|remove|update|apply|register|sign ?up|"
                   r"place|transfer|"
                   r"kaufen|bestell\w*|senden|speichern|bezahlen|buchen|l(?:oe|\u00f6)schen|acheter|commander|envoyer|enregistrer|payer|supprimer|"
                   r"comprar|enviar|guardar|pagar|eliminar|salvar|acquista|invia|salva|paga|elimina|"
                   r"sat(?:i|\u0131)n al|g(?:o|\u00f6)nder|kaydet|sipari(?:s|\u015f)\w*|(?:o|\u00f6)de|sil|onayla)\b", re.I)
# What a control says and is, for the checks here. `form`: a click on it sends a form.
ABOUT = """e => { const c = e.closest('button, a, input, [role]') || e;
  const a = n => c.getAttribute(n) || '';
  return { words: [c.innerText, c.value && c.type !== 'password' ? c.value : '', a('aria-label'), a('title'), a('alt'), a('name'), a('id'), a('data-test'),
    a('data-testid')].filter(x => typeof x === 'string').join(' | ').slice(0, 600),
    type: c.type || '', form: !!c.form && ['submit', 'image'].includes(c.type), attrs: ['data-test', 'data-testid', 'id', 'aria-label'].filter(a).map(n => [n, a(n)]) } }"""


class Look(BaseModel):
    """What the model says about the page."""

    first: list[str] = Field(default_factory=list, description="refs of what to click first, in this order, to close what is in the way or to open what "
                             "hides the control. Empty when nothing is")
    instead: str = Field("", description="ref of the control that the step means, when it has another name or place now. Empty when the step is right as it is")
    why: str = Field("", description="what was wrong, in at most eight words, such as: a What's new window was in front")


@dataclass
class Helper:
    """Asks a model about a step that did not work. One for a command, also when it runs a whole table."""

    budget: float = BUDGET_USD
    reader: Any = None
    asked: int = 0
    usd: float = 0.0
    said: list[str] = field(default_factory=list)  # what helped, for the person
    found: list[dict[str, Any]] = field(default_factory=list)  # what to keep when the run ends well
    lost: set[str] = field(default_factory=set)  # steps it could not help with: not asked again
    left: int = MAX_ASKS
    went: Any = None  # what the run has sent (sent.Went)
    kept: bool = False  # what helped is in the job now
    turn: asyncio.Lock = field(default_factory=asyncio.Lock)

    async def look(self, text: str) -> Look | None:
        from nightskill.prompts import render

        if self.left <= 0 or self.usd >= self.budget:
            return None
        try:
            if self.reader is None:
                from nightskill.watch import Reader

                self.reader = Reader(self.budget, "assistant")
            before = self.reader.spent.usd
            self.left, self.asked = self.left - 1, self.asked + 1
            try:
                return await self.reader(render("step_help"), text, Look)
            finally:
                self.usd += self.reader.spent.usd - before
        except Exception:  # noqa: BLE001 - no model, no network: the step did not work, and that is what the person hears
            return None

    async def __call__(self, page: Any, job: W.WebJob, n: int, values: dict[str, str], exc: W.WebJobError) -> Any:
        """Gets a step done that did not work, or raises why not."""
        line = job.steps[n]
        if general(line) in self.lost:
            raise exc
        snap = await page.aria_snapshot(mode="ai")
        text = await _told(page, job, n, values, exc, snap)
        async with self.turn:  # steps on other pages may run at the same time
            look = await self.look(text)
            if look and any(f"[ref={_ref(r)}]" not in snap for r in [*look.first, look.instead] if r):
                look = await self.look(f"{text}\n\nYou said {look.model_dump_json()}. A ref of it is not on the page. Copy the refs exactly.")
        way: dict[str, Any] = {"first": [], "instead": ""}
        try:
            if look is None or not (look.first or look.instead):
                raise exc
            host = urlparse(page.url).netloc
            for ref in look.first[:3]:
                try:
                    at, about = await _at(page, ref)
                    if W.ACTS.search(_spaced(about["words"])) or SENDS.search(_spaced(about["words"])) or about["form"]:
                        raise exc
                    line_ = await lasting(page, at, about, _named(snap, ref), {})
                    await at.click(timeout=W.LEADS_S * 1000)
                    way["first"].append(line_)
                except Exception:  # noqa: BLE001 - the first one may have closed it already
                    if not way["first"]:
                        raise
                    break
            if urlparse(page.url).netloc != host:
                raise exc
            if look.instead and not sends(job, n):
                at, about = await _at(page, look.instead)
                if not means(line, about["words"], values) or SENDS.search(_spaced(about["words"])) or (job.acts and about["form"]):
                    raise exc
                if ("<<login.password" in line) != (about["type"] == "password") or await _taken(page, at, job, n, values):
                    raise exc
                way["instead"] = await lasting(page, at, about, _named(snap, look.instead), values, line)
                await W.act(at, W.filled(line, values)[-1], W.WAIT_S)
            else:
                await W.act_on(page, W.filled(line, values), W.WAIT_S)
        except Exception:  # noqa: BLE001 - it did not help: what is told is what stopped the step in the first place
            self.lost.add(general(line))
            raise exc from None
        self.said.append(f"step {n + 1}: {look.why.strip().rstrip('.') or 'the page was different'}")
        if way["first"] and all(way["first"]):
            self.found.append({"first": way["first"]})
        if way["instead"]:
            self.found.append({"step": general(line), "instead": way["instead"]})


def _says(job: W.WebJob, n: int) -> bool:
    """Whether the words of a step say that it sends, saves, orders or pays. `Add` does when something was typed before it, but what is
    put into a cart is not sent yet."""
    calls = parse(job.steps[n])
    if calls[-1][0] not in ("click", "dblclick", "press"):
        return False
    words = _spaced(json.dumps(calls[:-1], default=str))
    typed = n > 0 and parse(job.steps[n - 1])[-1][0] in TYPES
    return bool(SENDS.search(words)) or (typed and bool(re.search(r"\badd\b", words, re.I)) and not re.search(r"\b(cart|basket|bag)\b", words, re.I))


def sends(job: W.WebJob, n: int) -> bool:
    """Whether a step sends. In a job that changes something and whose words do not say where, it is the last click or key."""
    if _says(job, n):
        return True
    return n in W.sending(job) and not W.acts(job.steps[n]) and not any(_says(job, k) for k in range(len(job.steps)))


def allowed(job: W.WebJob, n: int, exc: W.WebJobError) -> bool:
    """Whether step `n` can be helped with: a control that was not reached, before anything was sent."""
    does = parse(job.steps[n])[-1][0]
    if does not in W.DOES or "performing" in exc.log:  # it was clicked: once is enough
        return False
    last = max((k for k, line in enumerate(job.steps) if W.acts(line) or sends(job, k)), default=-1)
    return not any(sends(job, k) for k in range(n)) and (not job.acts or n <= last)


def general(line: str) -> str:
    """A step as it is in the job: `<<products.2>>` is `<<products>>`."""
    return re.sub(r"<<\s*(\w+)\.\d+(?=\s*[|>])", r"<<\1", line)


def again(kept: str, line: str) -> str:
    """The other way round: what was kept for a step, for the entry of the list that `line` is about."""
    for name, number in re.findall(r"<<\s*(\w+)\.(\d+)(?=\s*[|>])", line):
        kept = re.sub(rf"<<\s*{name}(?=\s*[|>])", f"<<{name}.{number}", kept)
    return kept


def means(line: str, words: str, values: dict[str, str]) -> bool:
    """A step that is about one thing, such as the product to order, may only go to a control that names the same thing."""
    target = json.dumps(parse(line)[:-1], default=str)
    slug = W.FILTERS["slug"]
    return all(slug(W.FILTERS[f](values[n]) if f else values[n]) in slug(words) for n, f in W.HOLE.findall(target))


async def signed_out(page: Any, job: W.WebJob, n: int, exc: W.WebJobError) -> str:
    """Said when the page is a login form and the job is not at its login."""
    if "intercepts pointer events" in exc.log or any("<<login." in s for s in job.steps[n:]):
        return ""
    if not await page.locator("input[type=password]").filter(visible=True).count():
        return ""
    if any("<<login." in s for s in job.steps):
        return f". The page shows a login form: the login may have changed (nightskill credentials set {job.site})"
    return f". The page shows a login form: the saved session may be over (nightskill session export {job.site})"


async def free(page: Any, calls: list[Any]) -> bool:
    """Whether a control can be used within a second. It is not used yet."""
    if calls[-1][0] not in W.DOES:
        return True
    try:
        at = W.control(page, calls)
        await (at.click(trial=True, timeout=1000) if calls[-1][0] in ("click", "dblclick", "check", "uncheck", "setChecked", "hover")
               else at.wait_for(timeout=1000))
        return True
    except Exception:  # noqa: BLE001 - whatever is wrong with it
        return False


async def clear(page: Any, job: W.WebJob) -> bool:
    """Clicks away what was in the way before, when it is there now. No model."""
    done = False
    for line in [line for fix in job.fixes for line in fix.get("first") or []]:
        with contextlib.suppress(Exception):  # it is gone by itself
            calls = parse(line)
            at = W.control(page, calls)
            if await at.count() and await at.is_visible():
                await W.act(at, calls[-1], W.LEADS_S)
                done = True
    return done


async def _taken(page: Any, at: Any, job: W.WebJob, n: int, values: dict[str, str]) -> bool:
    """Whether another step types into this field: then it is not the one that this step means."""
    if parse(job.steps[n])[-1][0] not in TYPES:
        return False
    handle = await at.element_handle()
    for k, line in enumerate(job.steps):
        calls = W.filled(line, values)
        if k == n or calls[-1][0] not in TYPES or line.rpartition(").")[0] == job.steps[n].rpartition(").")[0]:
            continue
        other = W.control(page, calls)
        if await other.count() and await other.evaluate("(e, o) => e === o", handle):
            return True
    return False


def keep(job: W.WebJob, found: list[dict[str, Any]]) -> bool:
    """Puts what helped into the job. Whether something is new."""
    new = [f for f in found if f not in job.fixes]
    for fix in new:
        job.fixes = [f for f in job.fixes if "instead" not in fix or f.get("step") != fix["step"]] + [fix]
    return bool(new)


async def _told(page: Any, job: W.WebJob, n: int, values: dict[str, str], exc: W.WebJobError, snap: str) -> str:
    """The step and the page, as the model gets them. No password: neither the job's nor one that is typed into the page."""
    secrets = [values.get("login.password", ""), values.get("login.user", "")]
    secrets += await page.locator("input[type=password]").evaluate_all("all => all.map(e => e.value)")
    shown = {k: v if not k.startswith("login.") else f"<<{k}>>" for k, v in values.items()}

    def step(k: int) -> str:
        return f"{k + 1}. {W.fill(job.steps[k], shown)}"
    text = "\n\n".join([
        f"THE JOB\n{job.description}", "DONE\n" + ("\n".join(map(step, range(max(0, n - 6), n))) or "(nothing yet)"),
        f"THE STEP THAT DOES NOT WORK\n{step(n)}\n{_why(exc)}", "AFTER IT\n" + ("\n".join(map(step, range(n + 1, min(n + 4, len(job.steps))))) or "(nothing)"),
        f"THE PAGE, {urlparse(page.url).netloc}\n{_short(snap)}"])
    for s in sorted({s for s in secrets if s}, key=len, reverse=True):
        text = text.replace(s, "(hidden)")
    return text


def _why(exc: W.WebJobError) -> str:
    front = re.findall(r"- (<.*) intercepts pointer events", exc.log)
    return f"In front of it: {front[-1][:300]}" if front else "There is no such control on the page, or it cannot be used."


def _short(snap: str) -> str:
    """A long page without its plain texts, and the end of it, where dialogs are."""
    if len(snap) > PAGE_CHARS:
        snap = "\n".join(line for line in snap.splitlines() if re.search(r"- '?(button|link|textbox|combobox|checkbox|radio|menuitem|tab|option|dialog|"
                                                                          r"alertdialog|heading|searchbox|switch)\b|cursor=pointer", line))
    return snap if len(snap) <= PAGE_CHARS else snap[:PAGE_CHARS // 2] + "\n(...)\n" + snap[-PAGE_CHARS // 2:]


def _ref(said: str) -> str:
    return said.strip().strip("[]").removeprefix("ref=")


async def _at(page: Any, ref: str) -> tuple[Any, dict[str, Any]]:
    if not re.fullmatch(r"\w+", ref := _ref(ref)):
        raise ValueError("no ref")
    at = page.locator(f"aria-ref={ref}")
    return at, await at.evaluate(ABOUT, timeout=W.LEADS_S * 1000)


def _named(snap: str, ref: str) -> tuple[str, str]:
    """The role and the name of a control in the page's text."""
    line = next((x for x in snap.splitlines() if f"[ref={_ref(ref)}]" in x), "")
    m = re.match(r"""^\s*- '?(\w+) "((?:[^"\\]|\\.)*)\"""", line)
    return (m.group(1), m.group(2).replace('\\"', '"').replace("\\\\", "\\")) if m else ("", "")


def _spaced(words: str) -> str:
    return re.sub(r"[-_]", " ", words)


async def lasting(page: Any, at: Any, about: dict[str, Any], named: tuple[str, str], values: dict[str, str], line: str = "") -> str:
    """The same control as a line that finds it in the next run, too. Empty when there is none."""
    def quoted(text: str) -> str:
        return json.dumps(text, ensure_ascii=False)
    does = re.search(r"\.(\w+)\((?:(?!\.\w+\().)*\)\s*;?\s*$", line, re.S)
    end = line[does.start():] if does else ".click();"
    holes = [n for n, _ in W.HOLE.findall(json.dumps(parse(line)[:-1], default=str))] if line else []

    def template(text: str) -> str:
        for n in holes:
            text = text.replace(values[n], f"<<{n}>>") if values[n] else text
        return text
    ways = [f"getByRole({quoted(named[0])}, {{ name: {quoted(template(named[1]))}, exact: true }})"] if named[1] else []
    ways += [f"locator({quoted(f'[{k}={quoted(template(v))}]')})" for k, v in about["attrs"]]
    handle = await at.element_handle()
    for way in ways:
        made = f"await page.{way}{end}"
        try:
            if any(f"<<{n}" not in way for n in holes):
                continue
            if await W.control(page, W.filled(made, values)).evaluate("(e, o) => e === o", handle, timeout=500):
                return general(made)
        except Exception:  # noqa: BLE001, S112 - this way does not find it
            continue
    return ""
