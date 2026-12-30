"""A job in a website as data, and its run with no model: open a page, fill, click, read the answer off the page.

It is what `watch.py` makes of something an agent did once with its own browser tools. The steps are the agent's own, with inputs
in them (`<<city>>`). What the job reads are patterns over the page's text as the accessibility tree gives it, and the
answer is a sentence with their values. A job file never holds a password: that is `<<login.password>>`, from the saved logins."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
import shlex
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from http import HTTPStatus
from pathlib import Path
from typing import Any
from urllib.parse import quote, quote_plus, urlparse

from nightskill.js_steps import Call, NotUnderstood, Regex, parse, texts
from nightskill.still import QUIET_S, Still, loaded, patience, watch

HOLE = re.compile(r"<<\s*([\w.]+)\s*(?:\|\s*(\w+)\s*)?>>")
WAIT_S = 12.0  # for a control or a text to show
LEADS_S = 3.0  # for a control that may not be needed
SAID_S = 4.0  # for a list to come after all, when the site says that it has nothing
READY_S = 5.0  # for a page's own code, before the first click or key in it
MOMENT_S = 1.2  # a slow job's pause
FILTERS: dict[str, Callable[[str], str]] = {
    "slug": lambda v: re.sub(r"[^a-z0-9]+", "-", v.lower()).strip("-"), "lower": str.lower, "upper": str.upper,
    "url": lambda v: quote(v, safe=""), "plus": quote_plus, "first": lambda v: v.split(" ")[0],
    "rest": lambda v: v.partition(" ")[2], "digits": lambda v: re.sub(r"\D", "", v),
    "each": lambda v: keys(v)[:1]}  # a step with it is done for one letter or digit after the other (clicks.py)
ACTS = re.compile(r"\b(send|submit|post|publish|save|add|create|order|buy|pay|checkout|finish|book|confirm|delete|remove|"
                  r"update|apply|register|sign ?up|place)\b", re.I)

REFUSES = re.compile(r"\b(errors?|already|invalid|required|failed|cannot|could not|not (?:valid|available|found|allowed|possible)|sorry|try again)\b", re.I)
NOTHING = re.compile(r"^(sorry\W+)?(there (are|were|is) )?(no|0|zero) ([\w-]+ ){0,3}(results?|match(es|ing)?|items?|records?|entries|products?|hits|articles?|books?|pages?)\b(?!.*\d)|"
                     r"^nothing (was )?(found|matche)|(did not|didn't) match any|(no|not) (results? |matches )?(were |was |be )?found\b|"
                     r"^(keine (ergebnisse|treffer)|aucun r\u00e9sultat|(no hay|sin) resultados|nessun risultato)|(sonu\u00e7|kay\u0131t|\u00fcr\u00fcn) (bulunamad\u0131|yok)", re.I)


class WebJobError(ValueError):
    """The job cannot be made or run; the text says why. `page`: the text of the page where it stopped, `at`: its step, `log`: what the
    browser did for it, `other`: what the site names in the place of an input, `read`: which of its reads found
    nothing."""

    page = log = other = ""
    at = read = -1
    sent = False  # the site was sent something before it stopped
    unreached = False  # the control was not there or something was in front of it: this step did nothing, and nothing was sent before


def _stopped(why: str, page: str) -> WebJobError:
    exc = WebJobError(why)
    exc.page = page
    return exc


@dataclass
class WebJob:
    name: str
    description: str
    site: str
    steps: list[str]  # lines of Playwright code with inputs in them
    reads: list[dict[str, Any]] = field(default_factory=list)  # {"step", "pattern", "many"?, "limit"?, "else"?: more patterns}
    answer: str = ""  # "1 USD is <<rate>> EUR"; with `many` reads: the line above the list
    line: str = ""  # one line for each record of the read with `many`
    inputs: dict[str, dict[str, Any]] = field(default_factory=dict)  # name -> {"description", "example"}, a list: {"list": True}
    repeat: list[dict[str, Any]] = field(default_factory=list)  # {"input", "first", "last"}: steps done for each entry of a list
    acts: bool = False  # it changes something on the site
    closes: bool = False  # the button of its last step was gone when it was done, as in a window that closes (studio/shown.py)
    slow: bool = False  # the site needs a moment after a page opens and between typing and Enter
    tried: bool = False  # it gave the agent's own answer when it was run
    was: dict[str, Any] = field(default_factory=dict)  # what the agent took: {"seconds", "usd"}
    fixes: list[dict[str, Any]] = field(default_factory=list)  # what helped a step that did not work (step_help.py):
    # {"first": [lines]} closes what was in the way, {"step": line, "instead": line} is a control with another name now
    shared: str = ""  # "a link" or "a file": somebody else made it, so it gets none of your sessions (share.py)
    title: str = ""  # what a person calls it: "Add a customer". The name is for commands
    by: str = ""  # who showed it: "you", or the agent's name
    reopen: dict[str, Any] = field(default_factory=dict)  # where a saved record is found again, and what of it can be compared (reopen.py)

    choices: dict[str, list[str]] = field(default_factory=dict)  # "Pizza Size" -> what the site offers there; it stays on this computer

    def as_dict(self) -> dict[str, Any]:
        return {"kind": "web", **{k: v for k, v in asdict(self).items() if v not in ("", None, {}, [])}}


def from_dict(data: dict[str, Any]) -> WebJob:
    # `as_dict` leaves out what is empty, and a description may be.
    return WebJob(**{"description": "", **{k: v for k, v in data.items() if k in WebJob.__dataclass_fields__}})


def items(value: Any, name: str = "") -> list[str]:
    """The entries of a list input: a list, a JSON list, or a text with lines, ";" or "," between them. "@products.csv" takes them
    from a table, "@products.csv:Item" from that column of it."""
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("@"):
            return _column(text[1:], name)
        if text.startswith("["):
            with contextlib.suppress(ValueError):
                return items(json.loads(text), name)
        value = text.split(next((mark for mark in "\n;," if mark in text), "\n"))
    out = [str(v).strip() for v in value if str(v).strip()]
    if not out:
        raise WebJobError(f"{name or 'the list'} is empty")
    return out


def _column(source: str, name: str) -> list[str]:
    from nightskill.table_run import TableError, _key, read_table

    path, column = Path(source).expanduser(), ""
    if not path.is_file() and ":" in source:
        file, _, column = source.rpartition(":")
        path = Path(file).expanduser()
    try:
        columns, rows = read_table(path)
    except TableError as exc:
        raise WebJobError(str(exc)) from None
    same = [c for c in columns if _key(c).rstrip("s") == _key(column or name).rstrip("s")]
    if len(same) != 1 and (column or len(columns) != 1):
        raise WebJobError(f"{path.name} has no column {column or name}. Say which one with {name}=@{path}:COLUMN. Its columns: {', '.join(columns)}")
    return items([r[(same or columns)[0]] for r in rows], name)


def spread(job: WebJob, given: dict[str, Any]) -> tuple[WebJob, dict[str, str]]:
    """The job and its inputs with the steps of each list written out: `<<products>>` becomes `<<products.1>>`, `<<products.2>>`."""
    if not any(v.get("list") for v in job.inputs.values()):
        return job, given
    given, inputs, steps, last = dict(given), dict(job.inputs), [], {}
    lists = {n: items(given.get(n, v.get("example", "")), n) for n, v in job.inputs.items() if v.get("list")}
    for name, entries in lists.items():
        given[name] = ", ".join(entries)
        for k, entry in enumerate(entries, 1):
            inputs[f"{name}.{k}"], given[f"{name}.{k}"] = {}, entry
    groups, n = {r["first"]: r for r in job.repeat}, 0
    while n < len(job.steps):
        if group := groups.get(n):
            for k in range(1, len(lists[group["input"]]) + 1):
                steps += [re.sub(rf"<<\s*{group['input']}(?=\s*[|>])", f"<<{group['input']}.{k}", s) for s in job.steps[n:group["last"] + 1]]
            n = group["last"]
        else:
            steps.append(job.steps[n])
        last[n] = len(steps) - 1
        n += 1
    return replace(job, steps=steps, repeat=[], inputs=inputs, reads=[{**r, "step": last[r["step"]]} for r in job.reads]), given


def keys(value: str) -> str:
    """The letters and digits of a value: what is typed on keys that a page shows."""
    return "".join(c for c in value if c.isalnum())


def fill(text: str, values: dict[str, str], change: Callable[[str], str] = lambda v: v) -> str:
    """The text with its inputs in it."""
    def one(m: re.Match[str]) -> str:
        if m.group(1) not in values:
            raise WebJobError(f"there is no input {m.group(1)}")
        if m.group(2) and m.group(2) not in FILTERS:
            raise WebJobError(f"there is no filter {m.group(2)}: {', '.join(FILTERS)}")
        v = str(values[m.group(1)])
        return change(FILTERS[m.group(2)](v) if m.group(2) else v)
    return HOLE.sub(one, text)


def filled(line: str, values: dict[str, str]) -> list[Call]:
    """A step's calls with the inputs in them. An input goes into the texts of the step, so it can never become code."""
    calls = parse(line)
    if calls[0][0] == "goto":
        return texts(calls, lambda t: fill(t, values, lambda v: v if "%" in v else quote(v, safe="")))
    if calls[-1][0] == "evaluate":  # a function: the input only inside its quotes
        return texts(calls, lambda t: fill(t, values, lambda v: json.dumps(v)[1:-1].replace("'", "\\'").replace("`", "\\`")))
    return texts(calls, lambda t: fill(t, values))


def plain(snapshot: str) -> str:
    """The text of a page, a control or a text in each line: `cell "Euro"`, `link "0.89"`, `heading "Rates"`."""
    out = []
    for raw in snapshot.splitlines():
        line = re.sub(r"^\s*- ", "", raw)
        if re.match(r"""^'.*'(:.*)?$""", line):
            line = re.sub(r"^'(.*)'(:.*)?$", lambda m: m.group(1).replace("''", "'") + (m.group(2) or ""), line)
        line = re.sub(r" \[(?:ref=\w+|cursor=\w+|active)\]", "", line).rstrip()
        line = re.sub(r"^(?:generic|text|paragraph|strong|emphasis)(?: \[[^\]]*\])?(:\s*|$)", "", line)
        line = re.sub(r":$", "", line)
        if re.match(r'^".*"$', line):
            line = line[1:-1].replace('\\"', '"')
        line = re.sub(r"^/url: ", "url: ", line)
        if line.strip():
            out.append(line.strip())
    return "\n".join(out)


def _part(text: str, read: dict[str, Any], values: dict[str, str]) -> str:
    """The part of a page that a read looks at: after the line that has `after`, up to the one that has `until`."""
    if after := fill(str(read.get("after") or ""), values):
        at = text.find(after)
        text = text[at + len(after):].partition("\n")[2] if at >= 0 else ""
    if until := fill(str(read.get("until") or ""), values):
        text = text[:text.rfind("\n", 0, at) + 1] if (at := text.find(until)) >= 0 else text
    return text


def _pattern(pattern: str, values: dict[str, str]) -> str:
    """The pattern with its inputs in it, whose capitals do not count. A group that is an input takes it the way a site says it again."""
    from nightskill.confirm import OWN, told

    out, at = "", 0
    for m in OWN.finditer(pattern):
        out += fill(pattern[at:m.start()], values, _any_case) + f"(?P<{m.group(1)}>{told(fill(f'<<{m.group(2)}>>', values))})"
        at = m.end()
    return out + fill(pattern[at:], values, _any_case)


def _any_case(value: str) -> str:
    return f"(?i:{re.escape(value)})" if value.upper() != value.lower() else re.escape(value)


def find(text: str, read: dict[str, Any], values: dict[str, str]) -> list[dict[str, str]]:
    """What a read finds in a page's text: the named groups of its pattern, once or for each match."""
    if others := read.get("else"):  # the same answer at another place, on pages that are laid out in another way
        return next((got for p in (read["pattern"], *others) if (got := find(text, {**read, "pattern": p, "else": []}, values))), [])
    text = _part(text, read, values)
    rx = re.compile(_pattern(read["pattern"], values), re.M)
    found = [{k: re.sub(r"\s+", " ", v or "").strip() for k, v in m.groupdict().items()} for m in rx.finditer(text)]
    if not read.get("many"):
        return found[:1]
    limit = fill(str(read.get("limit") or ""), values)
    return found[:int(limit)] if limit.isdigit() else found


def absent(text: str, read: dict[str, Any], values: dict[str, str]) -> str:
    """An input that a read goes by and that the page has nowhere: then the input is to be looked at, not the page."""
    from nightskill.confirm import OWN

    said, out = " ".join(text.split()).casefold(), ""
    for pattern in (read["pattern"], *read.get("else", [])):
        names = [fill(m.group(0), values) for m in HOLE.finditer(OWN.sub("", pattern))]
        out = next((v for v in names if v.strip() and " ".join(v.split()).casefold() not in said), "")
        if not out:
            return ""
    return out


def nothing(text: str) -> str:
    """What a site says when it has nothing for what was typed."""
    for line in text.splitlines():
        said = re.sub(r'^\w+ "(.*)"[^"]*$|^\w+: (?=\S)', r"\1", line).strip()
        if len(said) < 200 and NOTHING.search(said):
            return said
    return ""


def left_out(text: str, read: dict[str, Any], values: dict[str, str]) -> list[str]:
    """The entries of a list that its pattern goes past: they begin like the ones it finds, or there is room for them between
    entries that come at even distances. Each as its first lines."""
    if not read.get("many"):
        return []
    page, text = text, _part(text, read, values)
    limit = fill(str(read.get("limit") or ""), values)
    spans = [m.span() for m in re.compile(fill(read["pattern"], values, re.escape), re.M).finditer(text)]
    spans = spans[:int(limit)] if limit.isdigit() else spans
    if len(spans) < 2:
        return []
    if limit.isdigit() and len(spans) < int(limit) and read.get("until"):  # was the list cut off too early?
        text = _part(page, {k: v for k, v in read.items() if k != "until"}, values)
    lines, starts = text.split("\n"), []
    for a, _ in spans:
        a += len(text[a:]) - len(text[a:].lstrip("\n"))
        starts.append(text.count("\n", 0, a))
    shapes = [re.sub(r"\d+", "0", re.sub(r'"(?:[^"\\]|\\.)*"(?!:)|(?<=url: ).*', '""', line)).strip() for line in lines]
    end, taken = text.count("\n", 0, spans[-1][1]), set(starts)
    for size in (3, 2, 1):  # as many of the first lines as all of them have in common
        if len({tuple(shapes[n:n + size]) for n in starts}) == 1:
            like = shapes[starts[0]:starts[0] + size]
            last = len(lines) if size > 1 and not (limit.isdigit() and len(spans) == int(limit)) else end
            missed = [n for n in range(starts[0], last) if n not in taken and shapes[n:n + size] == like]
            return [" / ".join(lines[n:n + 8])[:300] for n in missed]
    steps = [b - a for a, b in zip(starts, starts[1:], strict=False)]
    usual = max(set(steps), key=steps.count)
    if steps.count(usual) * 2 <= len(steps):
        return []
    return [" / ".join(lines[a + k:a + k + usual])[:300] for a, d in zip(starts, steps, strict=False) if d % usual == 0 for k in range(usual, d, usual)]


def say(job: WebJob, reads: list[list[dict[str, str]]], values: dict[str, str]) -> str:
    """The answer in words."""
    one = dict(values)
    rows: list[dict[str, str]] = []
    for read, found in zip(job.reads, reads, strict=True):
        if read.get("many"):
            rows += found
        elif found:
            one.update(found[0])
    lines = [fill(job.answer, one)] if job.answer else []
    return "\n".join([*lines, *(fill(job.line, {**one, **r, "n": str(n)}) for n, r in enumerate(rows, 1))]).strip()


# The run ---------------------------------------------------------------------------------------------------------


def _args(options: Any) -> dict[str, Any]:
    names = {"hasText": "has_text", "hasNotText": "has_not_text", "includeHidden": "include_hidden", "clickCount": "click_count"}
    keep = {"name", "exact", "hasText", "hasNotText", "level", "checked", "pressed", "selected", "expanded", "disabled", "button",
            "clickCount", "modifiers", "includeHidden"}
    return {names.get(k, k): _plain(v) for k, v in options.items() if k in keep} if isinstance(options, dict) else {}


def _plain(v: Any) -> Any:
    return re.compile(v.pattern, re.I if "i" in v.flags else 0) if isinstance(v, Regex) else v


FINDS = {"locator": "locator", "getByRole": "get_by_role", "getByText": "get_by_text", "getByLabel": "get_by_label",
         "getByPlaceholder": "get_by_placeholder", "getByTestId": "get_by_test_id", "getByTitle": "get_by_title",
         "getByAltText": "get_by_alt_text", "filter": "filter", "frameLocator": "frame_locator", "nth": "nth"}
DOES = {"click": "click", "dblclick": "dblclick", "fill": "fill", "press": "press", "pressSequentially": "press_sequentially",
        "selectOption": "select_option", "check": "check", "uncheck": "uncheck", "setChecked": "set_checked", "hover": "hover",
        "clear": "clear"}


def understood(line: str) -> bool:
    """Whether a step can be run here."""
    try:
        calls = parse(line)
    except NotUnderstood:
        return False
    if len(calls) == 1:
        return calls[0][0] in ("goto", "goBack", "reload", "evaluate")
    return calls[-1][0] in DOES and all(n in FINDS or n in ("first", "last", "contentFrame") for n, _ in calls[:-1])


async def _do(page: Any, calls: list[Call], wait: float = WAIT_S) -> Any:
    name, args = calls[-1]
    if len(calls) == 1:
        if name == "goto":
            await page.goto(args[0], wait_until="commit")
        elif name == "evaluate":
            until = time.monotonic() + wait
            while True:
                try:
                    return await page.evaluate(args[0])
                except Exception:  # noqa: BLE001 - what it asks for is not on the page yet
                    if time.monotonic() > until:
                        raise
                    await page.wait_for_timeout(60)
        elif name == "goBack":
            await page.go_back(wait_until="commit")
        else:
            await page.reload(wait_until="commit")
        return None
    await act_on(page, calls, wait)
    return None


def control(page: Any, calls: list[Call]) -> Any:
    """The control that a step is about."""
    at = page
    for n, a in calls[:-1]:
        if n in ("first", "last"):
            at = getattr(at, n)
        elif n == "contentFrame":
            at = at.content_frame
        else:
            options = _args(a[-1]) if a and isinstance(a[-1], dict) else {}
            at = getattr(at, FINDS[n])(*[_plain(x) for x in a if not isinstance(x, dict)], **options)
    if not any(n in ("first", "last", "nth") for n, _ in calls[:-1]):
        # Several of that name: the one a person sees first.
        at = at.filter(visible=True).first if hasattr(at, "filter") else at
    return at


def ticked(value: Any) -> bool:
    """Whether a box is to be ticked, as a person writes it in a field or a table."""
    said = " ".join(str(value).split()).casefold()
    if said in ("yes", "y", "true", "1", "1.0", "x", "on", "ok", "\u2713", "\u2714", "evet", "e", "var"):
        return True
    if said in ("", "no", "n", "false", "0", "0.0", "off", "-", "hay\u0131r", "hayir", "h", "yok"):
        return False
    raise WebJobError(f"a box is ticked with yes and left empty with no, and here it says {str(value)[:60]!r}")


def meant(job: WebJob, values: dict[str, str]) -> dict[str, str]:
    """A choice as the site writes it, when only the letters or the spaces are other ones: "medium" is "Medium"."""
    def key(text: str) -> str:
        return " ".join(text.split()).casefold()
    out = dict(values)
    for name, v in job.inputs.items():
        like = [o for o in v.get("options", []) if key(o) == key(values.get(name, ""))]
        if len(like) == 1:
            out[name] = like[0]
    return out


async def act(at: Any, call: Call, wait: float = WAIT_S) -> None:
    """Does to a control what a step says."""
    name, args = call
    if name == "setChecked" and args and isinstance(args[0], str):
        args = [ticked(args[0]), *args[1:]]
    options = _args(args[-1]) if args and isinstance(args[-1], dict) else {}
    if name == "click" and args and isinstance(args[-1], dict) and args[-1].get("until"):
        from nightskill.clicks import until

        return await until(at, str(args[-1]["until"]), int(args[-1].get("within") or 1), wait)
    await getattr(at, DOES[name])(*[_plain(x) for x in args if not isinstance(x, dict)], timeout=wait * 1000, **options)


async def act_on(page: Any, calls: list[Call], wait: float = WAIT_S) -> None:
    at = control(page, calls)
    await act(at, calls[-1], await patience(page, at, wait) if wait > QUIET_S else wait)


class Browser:
    """One browser that stays open between runs: a run takes a window of its own in it. With `one_window`, for runs one after
    the other, that window is used again: what the site kept in it is taken out, and its files need no second download."""

    def __init__(self, headless: bool = True, one_window: bool = False) -> None:
        self.headless, self.one_window, self._pw, self._browser, self._kept = headless, one_window, None, None, None

    async def start(self) -> None:
        from playwright.async_api import async_playwright

        from nightskill.browsers import launch

        if self._browser is None or not self._browser.is_connected():
            self._pw = self._pw or await async_playwright().start()
            self._browser = await launch(self._pw, self.headless, ["--blink-settings=imagesEnabled=false"] if self.headless else [])

    async def context(self, site: str = "") -> Any:
        await self.start()
        from nightskill.sessions import lookup

        kept, self._kept = self._kept, None
        if kept is not None:
            try:
                used = list(kept.pages)
                await kept.new_page()  # first, since a browser window goes with its last page
                for page in used:
                    await page.close()
                await kept.set_storage_state(lookup(site) or {"cookies": [], "origins": []})
                return kept
            except Exception:  # noqa: BLE001 - a new one does the same, a little slower
                with contextlib.suppress(Exception):
                    await kept.close()
        return await self._browser.new_context(viewport={"width": 1280, "height": 800}, storage_state=lookup(site))

    async def leave(self, context: Any, well: bool) -> None:
        """A run is through with its window. One in which something went wrong is not used again."""
        if well and self.one_window and hasattr(context, "set_storage_state"):
            self._kept = context
        else:
            await context.close()

    async def close(self) -> None:
        if self._browser is not None:
            await self._browser.close()
        if self._pw is not None:
            await self._pw.stop()
        self._browser = self._pw = None


def values_of(job: WebJob, given: dict[str, str]) -> dict[str, str]:
    """The inputs of a run: what was given, else what the agent used."""
    if unknown := [k for k in given if k not in job.inputs]:
        raise WebJobError(f"{job.name} has no input {', '.join(unknown)}: {', '.join(job.inputs) or 'it takes none'}")
    if missing := [k for k, v in job.inputs.items() if k not in given and "example" not in v]:
        raise WebJobError(f"{job.name} needs " + ", ".join(f"{k}=..." for k in missing))
    values = meant(job, {k: str(given.get(k, v.get("example", ""))) for k, v in job.inputs.items()})
    if any("<<login." in s for s in job.steps):
        from nightskill.credentials import lookup

        login = lookup(job.site, exact=bool(job.shared))
        if not login:
            raise WebJobError(f"the login of {job.site} is not saved: nightskill credentials set {job.site}")
        values |= {"login.user": login["username"], "login.password": login["password"]}
    return values


def branches(job: WebJob) -> list[list[int]]:
    """The steps in groups that do not need each other, so they can run at the same time: other sites, or pages that are only
    opened and read. A job that changes something keeps the order of its steps."""
    groups: list[list[int]] = []
    seen: dict[str, bool] = {}  # host -> only opened and read until now
    host = ""
    for n, line in enumerate(job.steps):
        calls = parse(line)
        if calls[0][0] == "goto":
            to = urlparse(str(calls[0][1][0])).netloc
            if not groups or (not job.acts and seen.get(to, True)):
                groups.append([])
            host = to
        elif not groups:
            groups.append([])
        groups[-1].append(n)
        seen[host] = seen.get(host, True) and calls[0][0] in ("goto", "evaluate")
    return groups


async def run(job: WebJob, given: dict[str, Any], browser: Browser, tell: Callable[[int, str], None] = lambda n, line: None,
              needless: set[int] | None = None, missed: list[str] | None = None, helper: Any = None, guard: Any = None,
              reopened: dict[str, Any] | None = None) -> str:
    """Does the job once and gives its answer. `needless` gets the steps that turned out not to be needed, `missed` the entries
    of a list that were not read. Without it the answer says that there are some. `helper` (step_help.Helper) asks a model about a step
    that does not work. Without it no model is ever asked. `guard` sees each request of the pages before it goes out (sent.py). With
    `reopened` a record that was saved is opened again and compared, and what came of it is put there (reopen.py)."""
    from nightskill import reopen
    from nightskill.by_keys import noticed
    from nightskill.sent import Went

    if unknown := [k for k in given if k not in job.inputs]:
        raise WebJobError(f"{job.name} has no input {', '.join(unknown)}: {', '.join(job.inputs) or 'it takes none'}")
    whole = job
    job, given = spread(job, given)
    values = values_of(job, given)
    if helper is not None:
        helper.found, helper.left = [], type(helper).left
    context = await browser.context("" if job.shared else job.site)
    if guard is not None:
        await context.route("**/*", guard)
    reads: list[list[dict[str, str]]] = [[] for _ in job.reads]
    gone: list[str] = []
    typed: list[dict[str, str]] = []
    at_once, now, well, blank = asyncio.Semaphore(4), [-1], False, list(context.pages)
    sent, at = reopen.Sent(context) if reopened is not None and job.acts else None, [None]

    said_no: dict[Any, int] = {}
    tells = not job.acts and any("(?P<" in r["pattern"] for r in job.reads)  # then the answer is the proof, and no other words of the page are needed

    def came(response: Any) -> None:
        """What a site answers instead of its page when it has too much to do, or does not want this visit."""
        with contextlib.suppress(Exception):
            if response.request.is_navigation_request() and response.frame.parent_frame is None:
                said_no[response.frame.page] = response.status
    context.on("response", came)
    watch(context)
    went = Went(context, job)
    if helper is not None:
        helper.went = went

    async def branch(steps: list[int]) -> None:
        async with at_once:
            page, fresh, opened = blank.pop() if blank else await context.new_page(), True, False
            for n in steps:
                tell(n, job.steps[n])
                if n >= now[0]:
                    now[0], at[0] = n, page
                does = parse(job.steps[n])[-1][0]
                if does == "goto":
                    fresh = opened = True
                elif does != "evaluate":
                    if fresh:  # typed before the page's own code is there, a search box does nothing
                        await _ready(page)
                        if opened:
                            await loaded(page)
                    if job.slow and (fresh or does == "press"):
                        await page.wait_for_timeout(MOMENT_S * 1000)
                    fresh, opened = does == "click", False
                typed.extend(await noticed(page, job, n, values))
                was = await _there(page, [r for r in job.reads if r["step"] == n], values) if does not in ("goto", "goBack", "reload", "evaluate") else None
                went.step(n, does)
                try:
                    got = await _step_or_help(page, job, n, values, needless if needless is not None else set(), helper)
                except WebJobError as exc:
                    raise _turned_away(exc, said_no.get(page, 0)) from None
                for i, read in enumerate(job.reads):
                    if read["step"] == n and not (tells and "(?P<" not in read["pattern"]):
                        try:
                            reads[i], left = await _read(page, job.steps[n], got, read, values, was)
                            gone.extend(left)
                        except WebJobError as exc:
                            exc.read = i
                            if (away := _turned_away(exc, said_no.get(page, 0))) is not exc and not job.acts:
                                raise away from None
                            if see := getattr(helper, "unread", None):
                                await see(page, job, i, values, exc)
                            raise _undone(job, n, exc) from None

    try:
        async with asyncio.TaskGroup() as tasks:
            for steps in branches(job):
                tasks.create_task(branch(steps))
        if job.acts and at[0] is not None:
            await _sure(at[0], job, values, went)
        said = say(job, reads, values)
        if missed is not None:
            missed += gone
        elif gone:
            said += (f"\nNot complete: {len(gone)} more in this list could not be read: "
                     + "; ".join(g.replace(" / ", " ")[:80] for g in gone[:3]))
        if sent and (seen := await reopen.check(at[0], job, values, sent, _first(job, values))):
            reopened.update(seen)
            _found(whole, seen)
            if seen["wrong"]:
                raise _stopped(reopen.told(seen["wrong"]), "")
        well = True
        if _learned(whole, [*(helper.found if helper is not None else []), *typed], reads, values) and helper is not None and helper.found:
            helper.kept = True
        return said
    except* WebJobError as many:
        many.exceptions[0].at, many.exceptions[0].sent = now[0], bool(went)
        raise many.exceptions[0] from None
    finally:
        context.remove_listener("response", came)
        went.end()
        if sent:
            sent.end()
        await browser.leave(context, well)


def _turned_away(exc: WebJobError, status: int) -> WebJobError:
    """The same end of a run, with the reason when it was no page of the site at all."""
    if status != 429 and status != 403 and status < 500:
        return exc
    out = _stopped(f"the site did not give this page: {status} {HTTPStatus(status).phrase if status in list(HTTPStatus) else ''}".strip() + f". {exc}", exc.page)
    out.log, out.unreached = exc.log, exc.unreached
    return out


def _first(job: WebJob, values: dict[str, str]) -> str:
    """The page that a job opens first: often the list that the new record is in."""
    calls = filled(job.steps[0], values)
    return str(calls[0][1][0]) if calls[0][0] == "goto" else ""


def _found(job: WebJob, seen: dict[str, Any]) -> None:
    """The job keeps where its record was found again."""
    from nightskill.reopen import learn

    if learn(job, seen) and (saved := load(job.name)) and saved.steps == job.steps:
        saved.reopen = job.reopen
        save(saved)


def _learned(job: WebJob, fixes: list[dict[str, Any]], reads: list[list[dict[str, str]]], values: dict[str, str]) -> bool:
    """After a run that was right: the job keeps what helped a step, and that the site says the input of a run again at its end."""
    from nightskill.confirm import tie
    from nightskill.step_help import keep

    def change(to: WebJob) -> bool:
        # A value of this run in the site's words, where it was another one when the job was learned: that is no accident.
        fresh = {k: v for k, v in values.items() if k in to.inputs and not to.inputs[k].get("list") and v != str(to.inputs[k].get("example", ""))}
        found = [r[0] if r else None for r in reads]
        tied = not to.shared and len(found) == len(to.reads) and tie(to, found, fresh)
        return keep(to, fixes) or tied
    if change(job) and (saved := load(job.name)) and change(saved):
        save(saved)
        return True
    return False


async def _sure(page: Any, job: WebJob, values: dict[str, str], went: Any) -> None:
    """Stops a run whose last step sent something that did not arrive, or whose window did not close as it did before. No step fails then,
    and a row that is called done would never be looked at again."""
    from nightskill import reopen
    from nightskill.still import Still

    n, last = len(job.steps) - 1, filled(job.steps[-1], values)
    await reopen.quiet(page, went)
    why = went.undone()
    if not why and job.closes and last[-1][0] in ("click", "dblclick"):
        until, still, button = time.monotonic() + WAIT_S, Still(page), control(page, last)
        with contextlib.suppress(Exception):  # the page was left, or it was closed
            while await button.count() and await button.first.is_visible():
                if time.monotonic() > until or await still.enough():
                    why = "it is still open"
                    break
                await page.wait_for_timeout(100)
    if why:
        exc = WebJobError(why)
        with contextlib.suppress(Exception):
            exc.page = plain(await page.aria_snapshot(mode="ai"))
        done = _undone(job, n, exc)
        raise _stopped(f"{done} ({why})" if done is not exc else why, exc.page)


def _undone(job: WebJob, n: int, exc: WebJobError) -> WebJobError:
    """After the last change of a job, what it reads is the site's word that it is done. Without it: what the site says instead."""
    if not job.acts or n < max(sending(job), default=0):
        return exc
    if exc.other:
        return _stopped(f"after step {n + 1} the site says that it was done for {exc.other}: look there before you run it again", exc.page)
    lines = [line for line in exc.page.splitlines() if not line.startswith(("url:", "img"))]
    texts = [re.sub(r'^\w+ "(.*)"[^"]*$|^\w+: (?=\S)', r"\1", line).strip() for line in lines]
    said = [x for x in texts if REFUSES.search(re.sub(r"\[.*?\]", "", x)) and not x.endswith(":")]
    return _stopped(f"the site does not say that it was done, after step {n + 1}"
                    + (f". It says: {' / '.join(dict.fromkeys(said[:3]))[:300]}" if said else ""), exc.page)


async def _ready(page: Any) -> None:
    try:
        await page.wait_for_load_state("load", timeout=READY_S * 1000)
    except Exception:  # noqa: BLE001, S110 - an advertisement that never ends: go on
        pass


async def _step_or_help(page: Any, job: WebJob, n: int, values: dict[str, str], needless: set[int], helper: Any) -> Any:
    """One step. When its control is not there or something is in front of it: what helped before, then a look by a model."""
    from nightskill import step_help as H

    kept = next((H.again(f["instead"], job.steps[n]) for f in job.fixes if f.get("step") == H.general(job.steps[n])), "")
    if kept:
        try:
            return await _step(page, job, n, values, needless, kept, LEADS_S)
        except WebJobError as exc:
            if not H.allowed(job, n, exc):
                raise
    if any(f.get("first") for f in job.fixes) and not await H.free(page, filled(job.steps[n], values)):
        await H.clear(page, job)
    try:
        return await _step(page, job, n, values, needless)
    except WebJobError as exc:
        if not H.allowed(job, n, exc):
            raise
        stopped = exc
    if await H.clear(page, job):  # it came while the step waited
        try:
            return await _step(page, job, n, values, needless)
        except WebJobError as exc:
            if not H.allowed(job, n, exc):
                raise
            stopped = exc
    if out := await H.signed_out(page, job, n, stopped):
        said = _stopped(f"{stopped}{out}", stopped.page)
        said.unreached = True  # the login form is there in the place of the control
        raise said from None
    stopped.unreached = parse(job.steps[n])[-1][0] != "press"
    if helper is None or job.shared and "<<login." in job.steps[n]:
        raise stopped
    return await helper(page, job, n, values, stopped)


async def _own_login(page: Any, job: WebJob, n: int, line: str, calls: list[Call], wait: float) -> None:
    """Somebody else wrote this step: your login is only typed at the site it is saved for, and a password only into a password field."""
    from nightskill.sessions import host_of
    from nightskill.share import private

    try:
        at = await control(page, calls).evaluate(
            "e => ({ host: e.ownerDocument.location.hostname, scheme: e.ownerDocument.location.protocol, type: e.type || '' })", timeout=wait * 1000)
    except Exception as exc:  # noqa: BLE001 - whatever stopped it, the step is named
        raise WebJobError(f"step {n + 1} did not work ({line.strip()[:90]}): {str(exc).splitlines()[0][:160]}") from None
    if at["host"] != host_of(job.site) or at["scheme"] != "https:" and not private(at["host"]):
        raise WebJobError(f"step {n + 1} would type your login of {job.site} at {at['scheme']}//{at['host']}, so it was not typed")
    if "<<login.password>>" in line and at["type"] != "password":
        raise WebJobError(f"step {n + 1} would type your password into a field that shows it, so it was not typed")


async def _step(page: Any, job: WebJob, n: int, values: dict[str, str], needless: set[int], line: str = "", wait: float = 0) -> Any:
    """One step. A click that only leads on is left out when its control does not come and what is read after it is there."""
    line = line or job.steps[n]
    if one := re.search(r"<<\s*([\w.]+)\s*\|\s*each\s*>>", line):
        for key in keys(str(values.get(one.group(1), ""))):
            await _step(page, job, n, values, needless, line.replace(one.group(), key), wait)
        return None
    calls = filled(line, values)
    if job.shared and "<<login." in line:
        await _own_login(page, job, n, line, calls, wait or WAIT_S)
    try:
        after = [r for r in job.reads if r["step"] == n]
        if calls[-1][0] == "click" and after and not acts(line):
            there = False
            try:
                await control(page, calls).wait_for(state="visible", timeout=LEADS_S * 1000)
                there = True
                return await _do(page, calls, wait or WAIT_S)
            except Exception as exc:  # noqa: BLE001 - not there: is it needed?
                log = str(exc)
                text = plain(await page.aria_snapshot(mode="ai"))
                if all(find(text, r, values) for r in after):
                    needless.add(n)
                    return None
                if there:  # it is there, but it could not be clicked: covered, or never still
                    raise
                missed = next(r["pattern"] for r in after if not find(text, r, values))
                why = _stopped(f"step {n + 1} has nothing to click ({line.strip()[:90]}), and the page does not show {missed[:200]}", text)
                why.log = log
                raise why from None
        if calls[-1][0] == "pressSequentially" and parse(job.steps[n])[-1][0] == "fill":
            from nightskill.by_keys import type_in

            return await type_in(page, calls)
        return await _do(page, calls, wait or WAIT_S)
    except WebJobError:
        raise
    except Exception as exc:  # noqa: BLE001 - whatever stopped it, the step is named
        used = ", ".join(f"{k}={values[k]}" for k in dict.fromkeys(m.group(1) for m in HOLE.finditer(line)) if not k.startswith("login."))
        why = WebJobError(f"step {n + 1} did not work ({line.strip()[:90]}{f', with {used}' if used else ''}): {str(exc).splitlines()[0][:160]}")
        why.log = str(exc)
        raise why from exc


def acts(line: str) -> bool:
    """Whether a click's own words say that it changes something."""
    calls = parse(line)
    return calls[-1][0] in ("click", "dblclick") and ACTS.search(re.sub(r"[-_]", " ", json.dumps(calls[:-1], default=str))) is not None


def sending(job: WebJob) -> list[int]:
    """The steps that change something on the site. When no words say which one it is, it is the last click or key."""
    said = [n for n, line in enumerate(job.steps) if acts(line)]
    if said or not job.acts:
        return said
    return [n for n, line in enumerate(job.steps) if parse(line)[-1][0] in ("click", "dblclick", "press")][-1:]


def without(job: WebJob, needless: set[int]) -> WebJob:
    """The job without some of its steps."""
    kept = [n for n in range(len(job.steps)) if n not in needless]
    reads = [{**r, "step": max(k for k, n in enumerate(kept) if n <= r["step"])} for r in job.reads]
    return replace(job, steps=[job.steps[n] for n in kept], reads=reads)


async def _there(page: Any, reads: list[dict[str, Any]], values: dict[str, str]) -> tuple[str, float | None] | None:
    """What the page had before a step: its text, when what is read after the step can be found there already, and which document it was.
    A list that is searched shows the old one until the new one comes."""
    if not reads:
        return None
    text, document = "", None
    with contextlib.suppress(Exception):
        document = await page.evaluate("performance.timeOrigin")
        text = plain(await page.aria_snapshot(mode="ai", timeout=2000))
    return text if any(find(text, r, values) for r in reads) else "", document


async def _read(page: Any, line: str, got: Any, read: dict[str, Any], values: dict[str, str], was: tuple[str, float | None] | None = None) -> tuple[list[dict[str, str]], list[str]]:
    """Looks until what is read is there, and gives what of a list was not read. A list is there once two looks give the same one."""
    from nightskill.confirm import other

    whole = time.monotonic() + READY_S  # so long an entry that is not read may still be loading
    until, before, before_text = time.monotonic() + WAIT_S, None, ""
    does, takes, still = parse(line)[-1][0], 0.25, Still(page)
    again = does == "evaluate"
    if does != "evaluate":  # a look at a page that is just leaving, or half there, takes longer
        with contextlib.suppress(Exception):
            await page.wait_for_load_state("domcontentloaded", timeout=(1 if does == "goto" else READY_S) * 1000)
    while True:
        try:
            text = as_text(got) if again else plain(await page.aria_snapshot(mode="ai", timeout=takes * 1000))
        except Exception:  # noqa: BLE001 - the page is just changing
            text, takes = before_text, min(takes * 2, 4.0)
        settled, before_text = text == before_text, text
        found = find(text, read if settled else {**read, "else": []}, values)  # another place only counts once the page stands still
        # A value is taken when the page stands still. Words such as "Saved" can be gone by then: they count at once, unless they were there before.
        doubt = bool(was and found) and ("(?P<" in read["pattern"] or found == find(was[0], read, values))
        old = doubt and time.monotonic() < whole and not await still.settled(was[1])
        if found and not old and (not read.get("many") or found == before):
            left = left_out(text, read, values)
            if not left or time.monotonic() > whole:
                return found, left
        if time.monotonic() > (until - WAIT_S + SAID_S if settled and nothing(text) else until) or await still.enough() and settled:
            gone, none = absent(text, read, values), nothing(text)
            exc = _stopped((f"the site says {json.dumps(none, ensure_ascii=False)}, so the page " if none else
                            f"the page does not show {json.dumps(gone, ensure_ascii=False)} anywhere, so it " if gone else "the page ")
                           + f"does not show what this job reads: {read['pattern'][:200]}", text)
            exc.other = other(text, read, values)
            raise exc
        before = found
        await page.wait_for_timeout(60)
        if again:
            got = (await _do(page, filled(line, values)))


def as_text(result: Any) -> str:
    return result if isinstance(result, str) else json.dumps(result, indent=2, ensure_ascii=False)


def save(job: WebJob) -> Path:
    import yaml

    from nightskill import jobs

    file = jobs.path(job.name)
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_name(f".{file.name}.{os.getpid()}")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        yaml.safe_dump(job.as_dict(), f, sort_keys=False, allow_unicode=True, width=130)
    os.replace(tmp, file)
    return file


def load(name: str) -> WebJob | None:
    """The job of that name when it is one in a website."""
    import yaml

    from nightskill import jobs

    try:
        data = yaml.safe_load(jobs.path(name).read_text(encoding="utf-8"))
        return from_dict(data) if isinstance(data, dict) and data.get("kind") == "web" else None
    except (OSError, jobs.JobError):
        return None
    except (yaml.YAMLError, TypeError) as exc:
        raise WebJobError(f"{jobs.path(name)} is not a job: {str(exc).splitlines()[0]}") from None


def rows_code(show: bool = False, model: bool = True, compare: bool = True) -> str:
    """What runs a row of a table after the other, in a process that Ctrl-C does not reach (table_run.Worker)."""
    return f"from nightskill.web_job import rows; rows(headless={not show}, model={model}, compare={compare})"


def as_tool(job: WebJob) -> Any:
    """The job as `run --from` takes a tool."""
    from nightskill.assistant import Tool

    params = [{"name": n, "type": "list" if v.get("list") else "string", "description": v.get("description", "")} for n, v in job.inputs.items()]
    return Tool({"name": job.name, "kind": "web", "url": job.site},
                {"name": job.name, "description": job.description, "params": params, "steps": [{"op": "read"}]}, Path())


def row_failed(job: WebJob, exc: WebJobError) -> str:
    """"failed" when nothing can have changed on the site yet, else "unsure". What was sent counts, whatever the buttons say."""
    if exc.sent:
        return "unsure"
    if exc.unreached and not any(n < exc.at for n in sending(job)):
        return "failed"
    first = min(sending(job), default=0)
    return "unsure" if job.acts and exc.at >= first else "failed"


def rows(headless: bool = True, model: bool = False, compare: bool = False) -> None:
    import sys

    from nightskill.reopen import line as compared
    from nightskill.step_help import TABLE_USD, Helper

    out, sys.stdout = sys.stdout, sys.stderr  # only the answers go there, not a line of some library
    helper = Helper(TABLE_USD) if model else None

    async def go() -> None:
        job, browser = load(json.loads(sys.stdin.readline())["spec"]["name"]), Browser(headless, one_window=True)
        try:
            while line := await asyncio.to_thread(sys.stdin.readline):
                try:
                    seen: dict[str, Any] | None = {} if compare else None
                    said = {"status": "done", "result": await run(job, json.loads(line), browser, helper=helper, reopened=seen), "detail": compared(seen)}
                except WebJobError as exc:
                    said = {"status": row_failed(job, exc), "detail": str(exc)}
                if helper:
                    said |= {"help": {"said": helper.said, "asked": helper.asked, "usd": helper.usd, "kept": helper.kept}}
                print(json.dumps(said), file=out, flush=True)
        finally:
            await browser.close()
    asyncio.run(go())


def names() -> list[str]:
    from nightskill import jobs

    out = []
    for n in jobs.names():
        with contextlib.suppress(WebJobError):  # one damaged file does not stop the others; `load` says what is wrong with it
            out += [n] if load(n) else []
    return out


def command(job: WebJob, given: dict[str, Any] | None = None) -> str:
    """The command that runs it, with the values of the first time, or those that are given."""
    out = ["nightskill", "run", job.name]
    for n, v in job.inputs.items():
        value = (given or {}).get(n, v.get("example", ""))
        entries = [value] if not v.get("list") or isinstance(value, str) and value.lstrip().startswith("@") else items(value, n)
        out += [f"{n}={shlex.quote(str(e))}" for e in entries]
    return " ".join(out)


def told(job: WebJob) -> list[str]:
    """The job for a person: its steps as Playwright code, and what it reads."""
    out = [f"{n}. {_short(s)}" for n, s in enumerate(job.steps, 1)]
    for r in job.repeat:
        for n in range(r["first"], r["last"] + 1):
            out[n] += f"   (for each of {r['input']})"
    out += [f"   reads after step {r['step'] + 1}: {r['pattern']}" for r in job.reads]
    for f in job.fixes:
        out += [f"   when something is in the way: {_short(s)}" for s in f.get("first", [])]
        out += [f"   {_short(f['step'])} is now {_short(f['instead'])}"] if f.get("instead") else []
    return out


def _short(line: str) -> str:
    return re.sub(r"^await page[.]", "", line).rstrip(";")
