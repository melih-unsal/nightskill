"""What your agent did in its own browser becomes a command, without a lesson.

Claude Code writes each session to a file on this computer. When the agent used a browser through Playwright MCP, that file holds the
code of every step and the text of the pages. A small model reads it once: which steps mattered, what is different the next
time, where on the page the answer was. Everything it says is checked here: the steps with the agent's own inputs must be the
recorded ones, and the patterns must find the agent's answer in the recorded pages. A job that only looks something up is then
run once, and must give the same answer again. From then on no model is needed (web_job.py).
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote_plus, urlparse

from pydantic import BaseModel, Field

from nightskill import copilot_agents, sent
from nightskill import project_job as P
from nightskill import web_job as W
from nightskill.confirm import tie
from nightskill.js_steps import NotUnderstood, parse, statements

PASSWORD = re.compile(r"passw|passwort|parola|sifre|contrase|mot de passe|\bpwd\b", re.I)
SKIPS = re.compile(r"\)[*+]|\)\{\d*,|\[\\s\\S\][*+]")
PAGE_CHARS = 24000
TRIES = 7
SESSION = 64_000_000  # bytes of the end of a session file that are read
QUIET_S = 2.0  # a session file that was not written to for so long: the answer is there
LOCK_S = 300.0  # so old, a lock is of a process that is gone
IDLE_S = 600.0  # then the browser of the jobs is closed


class Offline(W.WebJobError):
    """The site could not be reached now, which says nothing about the job."""


class NotDone(W.WebJobError):
    """The agent did not get done what it was asked for. A program that repeats it would not either."""


@dataclass
class Step:
    line: str  # Playwright code
    url: str = ""  # of the page after it
    text: str = ""  # what the agent saw of the page after it


@dataclass
class Seen:
    """Something the agent was asked, and did in a browser."""

    session: str
    asked: str
    steps: list[Step] = field(default_factory=list)
    answer: str = ""
    began: float = 0.0
    ended: float = 0.0
    login: tuple[str, str] | None = None
    unknown: list[str] = field(default_factory=list)  # what it did that cannot be repeated from here
    reply: str = ""  # what you wrote next

    done: bool = False  # the agent gave its answer after the last step

    @property
    def seconds(self) -> float:
        return round(self.ended - self.began, 1)


# Reading a session -------------------------------------------------------------------------------------------------


def _stamp(text: str) -> float:
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def _said(content: Any) -> str:
    return content if isinstance(content, str) else "\n".join(c.get("text", "") for c in content or [] if isinstance(c, dict))


def _part(result: str, title: str) -> str:
    m = re.search(rf"^### {title}[^\n]*\n(.*?)(?=^### |\Z)", result, re.S | re.M)
    return m.group(1).strip() if m else ""


def _page_text(result: str, cwd: str) -> str:
    """The page in a tool's answer: written out, or in the file it names."""
    if m := re.search(r"```yaml\n(.*?)\n```", _part(result, "Snapshot"), re.S):
        return W.plain(m.group(1))
    if m := re.search(r"\[Snapshot\]\(([^)]+\.ya?ml)\)", result):
        file = Path(cwd) / m.group(1)
        if file.is_file():
            return W.plain(file.read_text(encoding="utf-8", errors="replace"))
    return ""


def entries(file: Path, kinds: tuple[str, ...] = ("user", "assistant")) -> Iterator[dict[str, Any]]:
    """The lines of a session, one after the other. A session of many days can have a gigabyte: only its end is read, where the new things are."""
    with file.open("rb") as f:
        if (size := file.stat().st_size) > SESSION:
            f.seek(size - SESSION)
            f.readline()
        for raw in f:
            try:
                entry = json.loads(raw)
            except ValueError:
                continue
            if isinstance(entry, dict) and entry.get("type") in kinds:
                yield entry


def sessions(file: Path) -> list[Seen]:
    """The browser jobs in a Claude Code session file: one for each thing you asked."""
    jobs: list[Seen] = []
    waits: dict[str, str] = {}
    for entry in entries(file):
        message = entry.get("message") or {}
        content, at = message.get("content"), _stamp(entry.get("timestamp") or "")
        if entry.get("type") == "user" and isinstance(content, str) and not entry.get("isMeta"):
            before = next((j for j in reversed(jobs) if j.steps), None)
            if before and before.done and not before.reply and not content.lstrip().startswith("<"):
                before.reply = content
            jobs.append(Seen(file.stem, content, began=at, ended=at))
        if not jobs or not isinstance(content, list):
            continue
        now = jobs[-1]
        for part in content:
            kind = part.get("type") if isinstance(part, dict) else ""
            if entry["type"] == "user" and kind == "text" and not entry.get("isMeta") and not now.steps:
                now.asked = f"{now.asked}\n{part['text']}".strip()
            elif entry["type"] == "assistant" and kind == "text":
                now.answer, now.ended, now.done = part["text"], at, message.get("stop_reason") != "tool_use"
            elif kind == "tool_use":
                now.done = False
                if "playwright" not in part["name"]:
                    continue
                waits[part["id"]] = part["name"].rpartition("browser_")[2]
            elif kind == "tool_result" and part.get("tool_use_id") in waits:
                _step(now, waits.pop(part["tool_use_id"]), _said(part.get("content")), entry.get("cwd") or "")
    return [j for j in jobs if j.steps]


def _step(now: Seen, tool: str, result: str, cwd: str) -> None:
    if _part(result, "Error"):
        return
    code = re.search(r"```js\n(.*?)\n```", _part(result, "Ran Playwright code"), re.S)
    url = re.search(r"Page URL: (\S+)", result)
    done = 0
    for line in statements(re.sub(r"(?m)^\s*//.*\n?", "", code.group(1))) if code else []:
        line = re.sub(r"^(\s*await page)\.keyboard\.press\(", r"\1.locator('*:focus').press(", line)
        line = re.sub(r"\s*\n\s*", " ", line.strip()) if "evaluate(" not in line else line.strip()
        if W.understood(line):
            now.steps.append(Step(line, now.steps[-1].url if now.steps else ""))
            done += 1
        elif tool not in ("take_screenshot", "wait_for", "close", "resize", "snapshot", "console_messages", "network_requests"):
            now.unknown.append(line[:120])
    if not now.steps:
        return
    last = now.steps[-1]
    last.url = url.group(1) if url else last.url
    if done and "evaluate(" in last.line:
        got = _part(result, "Result")
        last.text = got if got[:1] in "[{\"" and not got.startswith('"') else _unquoted(got)
    elif text := _page_text(result, cwd):
        last.text = text
    elif tool == "find" and not last.text:
        last.text = W.plain(_part(result, "Result"))


def _unquoted(text: str) -> str:
    try:
        return W.as_text(json.loads(text))
    except ValueError:
        return text


def hide_login(seen: Seen) -> None:
    """Takes the password out of what was seen before a model reads it, and the user name typed with it."""
    if seen.login:
        return
    for n, s in enumerate(seen.steps):
        calls = parse(s.line)
        if calls[-1][0] not in ("fill", "pressSequentially") or not PASSWORD.search(s.line.split(".fill(")[0]):
            continue
        secret, user = str(calls[-1][1][0]), ""
        if n and parse(seen.steps[n - 1].line)[-1][0] in ("fill", "pressSequentially"):
            user = str(parse(seen.steps[n - 1].line)[-1][1][0])
            seen.steps[n - 1].line = _with(seen.steps[n - 1].line, user, "<<login.user>>")
        s.line = _with(s.line, secret, "<<login.password>>")
        seen.login = (user, secret)
        for step in seen.steps:
            step.text = step.text.replace(secret, "***")
        seen.asked, seen.answer = seen.asked.replace(secret, "***"), seen.answer.replace(secret, "***")


def _with(line: str, old: str, new: str) -> str:
    head, sep, tail = line.rpartition("(")
    return head + sep + tail.replace(old, new) if old else line


# What a model reads out of it, once ---------------------------------------------------------------------------------


class In(BaseModel):
    name: str = Field(description="snake_case")
    value: str = Field(description="its value this time, in the form the steps need")
    description: str = Field(description="what to pass and in which form, with an example")
    other: str = Field(description="another value that works on this site too, in the same form: another city, another day")


class NewLine(BaseModel):
    step: int
    line: str = Field(description="the whole line again, with <<input>> in place of its value")


class Read(BaseModel):
    step: int = Field(description="the step after which it is on the page")
    pattern: str = Field(description="a Python regular expression with named groups")
    many: bool = Field(False, description="every match is a record")
    limit: str = Field("", description="with many: how many records at most, a number or <<input>>")
    after: str = Field("", description="with many: words of the line above the list, such as its heading, that are there for any input")
    until: str = Field("", description="with many: words of the line below the list, such as the next heading")


class Reading(BaseModel):
    done: bool = Field(description="the agent got done what it was asked for, all of it")
    why: str = Field("", description="when not done: what it did not get done, in a few words")
    name: str = Field(description="a short command name with dashes: exchange-rate")
    description: str = Field(description="one sentence: what the job does for any input, and what it gives back")
    inputs: list[In]
    skip: list[int] = Field(description="steps that were a detour: the job works without them")
    lines: list[NewLine] = Field(description="only the steps that hold an input")
    reads: list[Read]
    answer: str = Field(description="the answer in one sentence, with <<group>> and <<input>>. Over a list: the line above it")
    line: str = Field("", description="with a read of many: one record as a line of text, with <<group>>; <<n>> is its number")
    changes: bool = Field(description="true when a step sends, saves, orders, deletes or changes something on the site")


def _facts(text: str) -> set[str]:
    return {t.strip(".,") for t in re.findall(r"[\w@.,:/+-]*\d[\w@.,:/%-]*", text) if len(t.strip(".,")) > 1}


def shown_to_model(seen: Seen) -> str:
    """The steps and the pages that matter: the last one, and those that hold something of the answer."""
    facts = _facts(seen.answer) - _facts(seen.asked)
    score = {n: sum(f in s.text for f in facts) for n, s in enumerate(seen.steps) if s.text}
    keep = {max(score)} | {n for n, _ in sorted(score.items(), key=lambda x: -x[1])[:3] if score[n]} if score else set()
    out = [f"THE REQUEST\n{seen.asked}\n\nTHE ANSWER THE AGENT GAVE\n{seen.answer[:4000]}\n\nTHE STEPS"]
    out += [f"{n}: {s.line}" + (f"   -> {s.url}" if s.url else "") for n, s in enumerate(seen.steps)]
    for n in sorted(keep):
        out.append(f"\nTHE PAGE AFTER STEP {n}\n{seen.steps[n].text[:PAGE_CHARS]}")
    return "\n".join(out)


def _same(a: str, b: str) -> bool:
    return " ".join(unquote_plus(a).split()) == " ".join(unquote_plus(b).split())


def _norm(text: str) -> str:
    return re.sub(r"[^\w.]+", " ", text.replace("\u2212", "-")).lower()


def assemble(seen: Seen, r: Reading, whole: bool = True) -> tuple[W.WebJob, list[str]]:
    """The job, and what is wrong with it. The recorded steps and pages say so, no model. `whole`: it must say most of what
    the agent said."""
    wrong: list[str] = []
    values = {i.name: i.value for i in r.inputs} | {"login.user": "<<login.user>>", "login.password": "<<login.password>>"}
    lines = {n: s.line for n, s in enumerate(seen.steps)}
    for new in r.lines:
        if new.step not in lines:
            wrong.append(f"there is no step {new.step}")
            continue
        if ".first()" not in lines[new.step]:
            new.line = new.line.replace(".first()", "")
        try:
            again = W.filled(new.line, values)
            if _only_input(new.line) != new.line or "getByText(" in new.line and W.HOLE.search(new.line):
                short = str(again[-2][1][0]) if len(again) > 1 and again[-2][0] == "getByText" else ""
                if short and short in lines[new.step].replace("\\'", "'"):
                    lines[new.step] = new.line
                    continue
            if not _same(json.dumps(again, default=str), json.dumps(W.filled(lines[new.step], values), default=str)):
                wrong.append(f"step {new.step} with the inputs of this time is {W.fill(new.line, values)!r}, but it was "
                             f"{seen.steps[new.step].line!r}. Change only the values, or use a filter. When the value is not in it as it is, leave "
                             "the step out of `lines`: a number of results can be the `limit` of a read")
                continue
        except (W.WebJobError, NotUnderstood) as exc:
            wrong.append(f"step {new.step}: {exc}")
            continue
        lines[new.step] = new.line
    lines = {n: _only_input(line) for n, line in lines.items()}
    used = set(re.findall(r"<<\s*([\w.]+)", " ".join([*lines.values(), *(x.pattern + x.limit + x.after + x.until for x in r.reads)])))
    if not whole:
        shown = set(re.findall(r"<<\s*([\w.]+)", r.answer + r.line))
        r.inputs = [i for i in r.inputs if i.name in used or i.name in shown]
    for i in r.inputs:
        if i.name not in used:
            wrong.append(f"the input {i.name} is in no step and no pattern: leave it out or use it")
    kept = _kept(seen, set(r.skip))
    place = {n: k for k, n in enumerate(kept)}
    reads, found = [], []
    for x in r.reads:
        text = seen.steps[x.step].text if 0 <= x.step < len(seen.steps) else ""
        if x.step not in place or not text:
            wrong.append(f"a read is after step {x.step}, which has no page or was skipped")
            continue
        if len(SKIPS.findall(x.pattern)) > 2:  # each one more makes it a thousand times slower on a long page
            wrong.append(f"the pattern {x.pattern!r} skips lines in more than two places: make several reads of it")
            continue
        read = {"step": place[x.step], "pattern": x.pattern, **({"many": True} if x.many else {}), **{k: v for k in ("limit", "after", "until") if (v := getattr(x, k))}}
        for k in [k for k in ("after", "until") if k in read]:
            holes = set(re.findall(r"<<\s*([\w.]+)", read[k])) - set(values)
            line = "" if holes else W.fill(read[k], values)
            on = sum(line in one for one in text.splitlines())
            if on > 1 and not holes:
                wrong.append(f"`{k}` is {read[k]!r}, which is on {on} lines of the page after step {x.step}. Take words that are only on that one")
            if holes or not on:
                wrong.append(f"`{k}` is {read[k]!r}" + (f", and {', '.join(sorted(holes))} is no input" if holes else
                             f", which is not on the page after step {x.step}. It is a part of one line, not a pattern"))
                read.pop(k)
        try:
            got = W.find(text, read, values)
        except (re.error, W.WebJobError) as exc:
            wrong.append(f"the pattern {x.pattern!r}: {exc}")
            continue
        if not got:
            wrong.append(f"the pattern {x.pattern!r} finds nothing on the page after step {x.step}" + _there(x.step, seen))
        elif left := W.left_out(text, read, values):
            wrong.append(f"after step {x.step} {_past(left)}")
        elif x.many and (why := _loose(x.pattern, got)):
            wrong.append(f"the pattern {x.pattern!r} {why}")
        reads.append(read)
        found.append(got)
    job = W.WebJob(re.sub(r"[^a-z0-9]+", "-", r.name.lower()).strip("-")[:60] or "job", r.description.strip(),
                   urlparse(seen.steps[0].url or "").netloc, [lines[n] for n in kept], reads, r.answer.replace("\\n", "\n"), r.line.replace("\\n", "\n"),
                   {i.name: {"description": i.description, "example": i.value} for i in r.inputs},
                   acts=r.changes or any(W.acts(lines[n]) for n in kept), was={"seconds": seen.seconds})
    on = {urlparse(seen.steps[x.step].url).netloc for x in r.reads if 0 <= x.step < len(seen.steps)}
    gone = _looked_at(seen) - on
    if job.acts:  # it was there for the way, unless the answer has something that only this site says
        rest = _facts(seen.answer) - _facts(seen.asked)
        rest = {f for f in rest if not any(f in s.text for s in seen.steps if urlparse(s.url).netloc in on)}
        gone = {g for g in gone if any(f in s.text for s in seen.steps if urlparse(s.url).netloc == g for f in rest)}
    if gone:
        wrong.append(f"nothing is read from {', '.join(sorted(gone))}, where the agent looked, too: the job must do all of the request")
    if not r.reads:
        wrong.append("nothing is read: say where the answer, or the site's own words that it is done, is on a page")
    if job.acts or any(W.acts(s.line) for s in seen.steps):
        wrong += _needed(seen, kept)
    if not wrong and job.acts:
        wrong += _proof(seen, r.reads, kept, lines, values)
    lists = [len(rows) for read, rows in zip(reads, found, strict=True) if read.get("many")]
    if not wrong and lists and sum(lists) < _entries(seen.answer):
        n = next(k for k, read in zip((x.step for x in r.reads), reads, strict=True) if read.get("many"))
        wrong.append(f"the agent's list has {_entries(seen.answer)} entries, and the patterns find {sum(lists)}" + _rest(seen, n, str(found)))
    if not wrong:
        wrong += _against(seen, [f for rows in found for f in rows], job, found, values, whole)
    if not wrong:
        one = _lists(job).inputs  # an input that becomes a part of a list is not the one that the site says again
        tie(job, [rows[0] for rows in found], {k: v for k, v in values.items() if k in one})
    return job, wrong


def _kept(seen: Seen, skip: set[int]) -> list[int]:
    """The steps without the detours. A page that a later step was done on is no detour."""
    kept: list[int] = []
    for n, s in enumerate(seen.steps):
        on = seen.steps[n - 1].url if n else ""  # the page this step was done on
        if n in skip:
            continue
        if parse(s.line)[-1][0] != "goto" and on and (not kept or seen.steps[kept[-1]].url != on):
            opened = next((k for k in range(n - 1, -1, -1) if parse(seen.steps[k].line)[-1][0] == "goto"), None)
            if opened is not None and opened not in kept and seen.steps[opened].url == on:
                kept.append(opened)
        kept.append(n)
    return kept


TYPES = ("fill", "type", "pressSequentially", "selectOption", "check", "uncheck", "setInputFiles")


def _needed(seen: Seen, kept: list[int]) -> list[str]:
    """The steps that were left out of a job that changes something, although nothing shows that they left no trace. Such a job
    is not tried, so the recorded pages have to say it: what was typed was typed again, or the page became again what it was."""
    steps, there = seen.steps, set(kept)

    def page(n: int) -> tuple[str, list[str]]:
        text = next((s.text for s in steps[n::-1] if s.text and s.url == steps[n].url), "") if n >= 0 else ""
        return (steps[n].url if n >= 0 else "", [re.sub(r"\s*\[[^\]]*\]", "", x) for x in text.splitlines()])

    def needed(n: int) -> bool:
        line = steps[n].line
        what, does = line.rpartition(".")[0], parse(line)[-1][0]
        later = [k for k in kept if k > n]
        if does in ("goto", "goBack", "goForward", "reload", "evaluate", "hover") or not later:
            return bool(not later and W.acts(line))
        if any(steps[k].line == line or does in TYPES and steps[k].line.startswith(what + ".") for k in later):
            return False  # it was done again
        if "<<login." in line:
            return any(urlparse(steps[k].url).netloc == urlparse(steps[n].url).netloc for k in later)
        if does in TYPES:  # it counts when the page it was typed on was sent, or used, after that
            for k in range(n + 1, len(steps)):
                if parse(steps[k].line)[-1][0] in ("goto", "goBack", "reload"):
                    return False
                if parse(steps[k].line)[-1][0] not in TYPES:
                    if k in there:
                        return True
                    if steps[k].url != steps[n].url:
                        return False
            return False
        before, after = page(n - 1), page(n)
        if n - 1 in there and parse(steps[n - 1].line)[-1][0] in TYPES:
            return True  # what was typed is sent with it
        if before == after or before[0] != after[0] and not W.acts(line) and ("link" in line or urlparse(after[0]).query):
            return False
        first, last = n, n  # the steps around it that were left out with it: together they may have changed nothing
        while first - 1 not in there and first > 0:
            first -= 1
        while last + 1 not in there and last + 1 < len(steps):
            last += 1
        return not any(page(i - 1) == page(m) for i in range(max(first, 1), n + 1) for m in range(n, last + 1))

    left = [n for n in range(len(steps)) if n not in there and needed(n)]
    wrong = [f"`skip` leaves out step {n} ({steps[n].line[:120]}), and nothing shows that it was undone later: the job needs it" for n in left]
    for a, b in zip([None, *kept], kept, strict=False):
        on = steps[b - 1].url if b else ""
        if not left and parse(steps[b].line)[-1][0] != "goto" and on and (a is None or steps[a].url != on):
            wrong.append(f"step {b} was done on {on}, and without the steps that `skip` leaves out the job is not there")
    return wrong


def _there(step: int, seen: Seen) -> str:
    """Where the page says what the agent answered, line by line, as the pattern has to match it. A page that was still loading
    does not have it, and the next look of the agent does."""
    site = urlparse(seen.steps[step].url).netloc
    facts = sorted(_facts(seen.answer) - _facts(seen.asked), key=len, reverse=True)
    for n in [step, *(n for n, s in enumerate(seen.steps) if n != step and urlparse(s.url).netloc == site)]:
        lines = seen.steps[n].text.splitlines()
        if at := next(([n for n, line in enumerate(lines) if f in line] for f in facts if f in seen.steps[n].text), None):
            where = "There it says" if n == step else f"That page has nothing of the answer, the one after step {n} has. It says"
            return f". {where}, line by line: " + json.dumps(lines[max(at[0] - 6, 0):at[0] + 5], ensure_ascii=False)
    return ""


def _rest(seen: Seen, step: int, found: str) -> str:
    """Where the page has what of the answer was not found."""
    lines = seen.steps[step].text.splitlines()
    missing = {f for f in _facts(seen.answer) - _facts(seen.asked) if f not in found}
    at = [n for n, line in enumerate(lines) if any(re.search(rf"(?<![\w.]){re.escape(f)}(?![\w])", line) for f in missing)]
    if not at:
        return ". The page may have all of them in another place"
    most = max(at, key=lambda n: sum(n <= m < n + 12 for m in at))  # where most of it is together
    head = next((line for line in reversed(lines[:most]) if line.startswith("heading")), "")
    return (". What is missing is on the page here: " + json.dumps(lines[max(most - 2, 0):most + 7], ensure_ascii=False)
            + (f", under the line {head!r}. Read the list there, with `after` and `until`" if head else ""))


def _looked_at(seen: Seen) -> set[str]:
    """The sites where the agent arrived and read something. A site that only led on to another is not one."""
    ends: list[Step] = []
    for n, s in enumerate(seen.steps):
        if n and parse(s.line)[-1][0] != "goto" and ends:
            ends.pop()
        ends.append(s)
    return {urlparse(s.url).netloc for s in ends if s.url and s.text}


def _only_input(line: str) -> str:
    """A suggestion or a row is chosen by the input in it. What stands beside it ("Rome, Italy (City of") is of this time."""
    m = re.search(r"getByText\((['\"`])((?:\\.|(?!\1).)*)\1(?:, \{[^}]*\})?\)", line)
    holes = list(W.HOLE.finditer(m.group(2))) if m else []
    return line if len(holes) != 1 else line[:m.start()] + f"getByText({m.group(1)}{holes[0].group()}{m.group(1)})" + line[m.end():]


def _proof(seen: Seen, reads: list[Read], kept: list[int], lines: dict[int, str], values: dict[str, str]) -> list[str]:
    """A job that changes something has to see that it is done: something after its last change that was not there before it."""
    clicks = [n for n in kept if parse(lines[n])[-1][0] in ("click", "dblclick", "press", "selectOption", "check", "uncheck", "setInputFiles")]
    last = max([n for n in kept if W.acts(lines[n])] or clicks, default=None)
    if last is None:
        return []
    before = next((s.text for s in seen.steps[last - 1::-1] if s.text), "") if last else ""
    for x in reads:
        if x.step >= last and W.find(seen.steps[x.step].text, {"pattern": x.pattern}, values) != W.find(before, {"pattern": x.pattern}, values):
            return []
    old = set(before.splitlines())
    new = [line for line in seen.steps[last].text.splitlines() if line not in old and len(line) > 8][:12]
    return [f"nothing that is read says that it was done: after step {last} read the site's own words for it, which were not there "
            f"before. New on that page: {json.dumps(new, ensure_ascii=False)}"]


def _against(seen: Seen, records: list[dict[str, str]], job: W.WebJob, found: list[Any], values: dict[str, str],
             whole: bool) -> list[str]:
    """What the job read must be what the agent answered."""
    told = _norm(seen.answer)
    got = [v for r in records for v in r.values() if v and _norm(v).strip()]
    words = set(told.split())

    def retold(value: str) -> bool:
        """Whether a longer text was given in the agent's own words: half of its numbers and a third of its words are there."""
        own = {w.strip(".") for w in _norm(value).split()}
        numbers, rest = {w for w in own if w.isdigit()}, {w for w in own if len(w) > 3 and not w.isdigit()}
        return len(own) > 5 and len(numbers & words) * 2 >= len(numbers) and len(rest & words) * 3 >= len(rest)
    there = [v for v in got if _norm(v).strip() in told or retold(v)]
    if len(there) * 2 < len(got):
        return [f"the patterns find {got[:8]}, which is not what the agent answered"]
    try:
        said = W.say(job, found, values)
    except W.WebJobError as exc:
        listed = {k for read, rows in zip(job.reads, found, strict=True) if read.get("many") for row in rows for k in row}
        only = sorted(listed & set(re.findall(r"<<\s*([\w.]+)", job.answer)))
        return [f"`answer` is the sentence above the list: {', '.join(only)} of the list can only be in `line`" if only else f"the answer: {exc}"]
    pages = "\n".join(s.text for s in seen.steps)
    facts = {f for f in _facts(seen.answer) - _facts(seen.asked) if f in pages}
    missing = facts - {f for f in facts if f in said}
    if len(missing) > len(facts) * (0.5 if whole else 0.9) and (whole or not job.acts):
        return [f"the answer is now {said[:300]!r}. The agent also gave {', '.join(sorted(missing)[:12])}. Read what of it was "
                "asked for, too, and leave out what it only said on the side"]
    return []


COUNTS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")


def _lists(job: W.WebJob) -> W.WebJob:
    """Steps that were done for one thing after the other become steps for each entry of a list: an order of three products
    is then an order of any number of them. The recorded steps say so, no model."""
    def holes(text: str) -> list[str]:
        return [m.group(1) for m in W.HOLE.finditer(text) if not m.group(1).startswith("login.")]

    def one(first: int, size: int) -> tuple[list[str], list[str]]:
        block = job.steps[first:first + size]
        return [W.HOLE.sub(lambda m: f"<<{m.group(2) or ''}>>" if not m.group(1).startswith("login.") else m.group(), s) for s in block], holes("\n".join(block))

    best: tuple[int, int, list[str]] | None = None
    for size in range(1, len(job.steps) // 2 + 1):
        for first in range(len(job.steps) - 2 * size + 1):
            shape, names = one(first, size)
            if len(set(names)) != 1:
                continue
            found = [names[0]]
            while (at := first + size * len(found)) + size <= len(job.steps):
                like, other = one(at, size)
                if like != shape or len(set(other)) != 1 or other[0] in found:
                    break
                found.append(other[0])
            if len(found) > 1 and (best is None or size * len(found) > best[1] * len(best[2])):
                best = first, size, found
    if best is None:
        return job
    first, size, found = best
    end = first + size * len(found)  # the step after them
    rest = "\n".join([*job.steps[:first], *job.steps[end:], *(str(r.get(k) or "") for r in job.reads for k in ("pattern", "limit", "after", "until"))])
    if set(found) & set(holes(rest)) or any(first <= r["step"] < end - 1 for r in job.reads):
        return job
    words = [n.split("_") for n in found]
    same = [w for w in words[0] if all(w in other for other in words) and w not in COUNTS] or ["item"]
    name = "_".join(same) + ("" if same[-1].endswith("s") else "s")
    if name in job.inputs:
        return job
    together = r".{1,12}?".join(rf"<<\s*{n}\s*>>" for n in found)
    answer, line = (re.sub(together, f"<<{name}>>", t) for t in (job.answer, job.line))
    if set(found) & set(holes(answer + line)):
        return job
    entry = {"description": f"one or more, each: {job.inputs[found[0]]['description']}", "example": [job.inputs[n]["example"] for n in found], "list": True}
    inputs: dict[str, Any] = {}
    for n, v in job.inputs.items():
        inputs.update({name: entry} if n == found[0] else {} if n in found else {n: v})
    many = COUNTS[len(found) - 1] if len(found) <= len(COUNTS) else str(len(found))
    return replace(job, inputs=inputs, answer=answer, line=line, repeat=[{"input": name, "first": first, "last": first + size - 1}],
                   description=re.sub(rf"\b(?:the )?(?:{many}|{len(found)})(?= (?:\w+ )?{same[-1]})", "any number of", job.description, flags=re.I),
                   steps=[re.sub(rf"<<\s*{found[0]}(?=\s*[|>])", f"<<{name}", s) if first <= n < end else s
                          for n, s in enumerate(job.steps) if not first + size <= n < end],
                   reads=[{**r, "step": r["step"] - (size * (len(found) - 1) if r["step"] >= end - 1 else 0)} for r in job.reads])


def known(seen: Seen) -> str:
    """The jobs of the same sites that exist already, so the same thing done twice stays one job."""
    hosts, out = {urlparse(s.url).netloc for s in seen.steps}, []
    for name in W.names():
        if (job := W.load(name)) and job.site in hosts and not job.shared:
            names = [f"{n.removesuffix('s')}_1, {n.removesuffix('s')}_2 and so on" if v.get("list") else n for n, v in job.inputs.items()]
            out.append(f"{name}: {job.description} Inputs: {', '.join(names)}")
    return "\n\nJOBS THAT EXIST ALREADY. When this is one of them, use its name and its input names.\n" + "\n".join(out) if out else ""


async def learn(seen: Seen, ask: Callable[[str, str], Any], tell: Callable[[str], None] = lambda _: None,
                browser: W.Browser | None = None) -> W.WebJob:
    """The job of something the agent did. `ask` gives a Reading for a system text and a user text."""
    from nightskill.prompts import render

    hide_login(seen)
    if seen.unknown:
        raise W.WebJobError(f"the agent did something that cannot be repeated from here: {seen.unknown[0]}")
    if parse(seen.steps[0].line)[-1][0] != "goto":
        raise W.WebJobError("it went on from a page that was open already")
    system, text, wrong = render("watch"), shown_to_model(seen) + known(seen), []
    last = now = ""  # the last try, and the page where it stopped
    changes = False  # what a try showed, whatever the model says
    nearly = None  # a job that is right, and says itself which entry of a list it could not read
    for n in range(TRIES):
        reading = await ask(system, text + (f"\n\nYOUR LAST TRY\n{last}\n\nWHAT IS WRONG WITH IT. Keep the rest as it is.\n" + "\n".join(f"- {w}" for w in wrong) if wrong else "")
                            + (f"\n\nTHE PAGE WHERE IT STOPPED\n{now[:PAGE_CHARS]}" if now else ""))
        if reading is None:
            wrong = ["it was not in the asked form"]
            continue
        if not reading.done:
            raise NotDone(f"your agent did not get it done: {reading.why.strip() or 'it says so itself'}")
        last, now = reading.model_dump_json(exclude_defaults=True), ""
        reading.changes |= changes
        job, wrong = assemble(seen, reading, whole=n == 0)
        if not wrong and not job.acts and browser is not None:
            try:
                tell("trying it once, without a model")
                job, said = await _try(_tidy(job), browser)
                if len(_facts(said) & _facts(seen.answer)) * 2 < len(_facts(said)):
                    wrong = [f"run again it said {said[:300]!r}, which is not what the agent answered"]
                if not wrong and (others := {i.name: i.other for i in reading.inputs if i.other and i.other != i.value}):
                    tell("trying it with other inputs")
                    given = ", ".join(f"{k}={v}" for k, v in others.items())
                    left: list[str] = []
                    try:
                        if await sent.trial(job, others, browser, missed=left) == said:
                            wrong = [f"with {given} it gives the same answer: the inputs change nothing"]
                        elif left:
                            wrong = [f"with {given} {_past(left)}"]
                            nearly = job if len(left) * 4 <= said.count("\n") + 1 else nearly
                    except W.WebJobError as exc:
                        now = exc.page
                        wrong = [f"it works for this time only. With {given}: {exc}. Leave out of the patterns what is only of "
                                 f"this time: names of days, numbers, words that describe the result"]
                job.tried = not wrong
            except sent.Sends:
                tell("it sends something to the site: not done again")
                changes = reading.changes = True
                job, wrong = assemble(seen, reading, whole=n == 0)
            except W.WebJobError as exc:
                if "net::ERR_" in str(exc):
                    raise Offline(str(exc)) from None
                left = ", ".join(f"{k} ({seen.steps[k].line[:80]})" for k in reading.skip if 0 <= k < len(seen.steps))
                wrong = [f"run again without a model: {exc}" + (f". `skip` left out {left}: is one of them needed?" if left else "")]
                now = exc.page
        if not wrong:
            _keep_login(seen, job)
            return _lists(job)
        tell(f"not right yet: {wrong[0][:200]}")
    if nearly:
        nearly.tried = True
        _keep_login(seen, nearly)
        return _lists(nearly)
    raise W.WebJobError(f"no job could be made of it: {wrong[0]}")


async def _try(job: W.WebJob, browser: W.Browser) -> tuple[W.WebJob, str]:
    """Runs a job that changes nothing, and once more with pauses when the site is not as fast as we are."""
    needless: set[int] = set()
    try:
        said = await sent.trial(job, {}, browser, needless=needless, missed=[])
    except W.WebJobError:
        if len(job.steps) == 1:
            raise
        job, needless = replace(job, slow=True), set()
        said = await sent.trial(job, {}, browser, needless=needless, missed=[])
    if needless:  # it came there sooner than the agent did
        job = W.without(job, needless)
        said = await sent.trial(job, {}, browser, missed=[])
    return job, said


def _past(left: list[str]) -> str:
    return (f"the pattern goes past {len(left)} entries of the list, which look a little different. It has to match every one. Their "
            f"first lines: {json.dumps(left[:3], ensure_ascii=False)}")


def _loose(pattern: str, rows: list[dict[str, str]]) -> str:
    """Why the pattern of a list would miss entries for other inputs, or give them twice."""
    for name, inner in re.findall(r"\(\?P<(\w+)>((?:\\.|\[(?:\\.|[^\]])*\]|\((?:\\.|\[(?:\\.|[^\]])*\]|[^()\\])*\)|[^()\\])*)\)", pattern):
        plain = re.sub(r"\(\?!(?:\\.|[^()\\])*\)|\\.|\[(?:\\.|[^\]])*\]", " ", inner)
        if "://" not in inner and (words := re.findall(r"[A-Za-z]{3,}", plain)):
            return (f"takes only a {name} that says {' or '.join(dict.fromkeys(words))}: another entry may say it in other words. Match any text "
                    "there, and say with `after` and `until` where the list begins and ends")
    first = [next(iter(row.values()), "") for row in rows]
    if len(set(first)) * 3 <= len(first) * 2:
        twice = next(v for v in first if first.count(v) > 1)
        return f"finds the same entries twice, such as {twice[:60]!r}: the list is on the page in two places. Take one, with `after` and `until`"
    return ""


def _entries(answer: str) -> int:
    """How many entries the list in an answer has: the rows of its table, or its numbered lines, or its points."""
    rows = [line for line in answer.splitlines() if line.startswith("|") and not re.fullmatch(r"[|\s:-]+", line)]
    return max(len(rows) - 1, 0) or len(re.findall(r"(?m)^\d+[.)] ", answer)) or len(re.findall(r"(?m)^[-*] ", answer))


def _tidy(job: W.WebJob) -> W.WebJob:
    """Without the looks that nothing is read from, and the pages that were only opened for them."""
    needless: set[int] = set()
    read, calls = {r["step"] for r in job.reads}, [parse(s) for s in job.steps]
    for n in range(len(calls) - 1, -1, -1):
        after = next((k for k in range(n + 1, len(calls)) if k not in needless), None)
        if n not in read and (calls[n][-1][0] == "evaluate" or calls[n][0][0] == "goto" and (after is None or calls[after][0][0] == "goto")):
            needless.add(n)
    return W.without(job, needless) if needless else job


def _keep_login(seen: Seen, job: W.WebJob) -> None:
    """The login the agent typed goes where nightskill keeps logins (0600), and the job only names it."""
    if seen.login is None:
        return
    from nightskill import credentials
    from nightskill.jobs import home

    n = next(n for n, s in enumerate(seen.steps) if "<<login.password>>" in s.line)
    job.site = next((urlparse(s.url).netloc for s in reversed(seen.steps[:n]) if s.url), job.site)
    credentials.save(job.site, *seen.login, home() / "credentials")


# Which sessions, and who reads them --------------------------------------------------------------------------------


def claude_dir() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def claude_command() -> str:
    """Claude Code on this computer. An app that was started from the desktop does not have the search path of a terminal."""
    from nightskill.studio.connect import _command_of

    return _command_of({"command": "claude"})


def files(since: float) -> list[Path]:
    """The session files of Claude Code that were written to since then, the oldest first."""
    found = [(f.stat().st_mtime, f) for f in (claude_dir() / "projects").glob("*/*.jsonl")]
    return [f for at, f in sorted(found) if at >= since]


def _notes() -> Path:
    from nightskill.jobs import folder

    return folder() / ".watched"


def connected_at() -> float:
    """When you connected nightskill. What was done before is not looked at by itself."""
    try:
        return float((_notes() / "since").read_text())
    except (OSError, ValueError):
        return time.time()


def connect_now() -> None:
    _notes().mkdir(parents=True, exist_ok=True)
    if not (_notes() / "since").exists():
        (_notes() / "since").write_text(str(time.time()))


def _looked(note: Path) -> bool:
    """Whether somebody looked at it, or does so now. A note that stays empty is of a process that was stopped."""
    try:
        at = note.stat()
    except OSError:
        return False
    if at.st_size or time.time() - at.st_mtime < LOCK_S:
        return True
    note.unlink(missing_ok=True)
    return False


def _note(file: Path, seen: Seen, n: int) -> Path:
    """Its number in the session names a request. In a long one, of which only the end is read, its time does."""
    return _notes() / f"{seen.session}-{n if file.stat().st_size <= SESSION else f't{seen.began:.0f}'}.json"


def waiting(since: float) -> list[tuple[Seen, Path]]:
    """What the agent finished in a browser since then and nobody has looked at, the newest first, with the note to write
    about it."""
    out = []
    for file in files(since):
        for n, seen in enumerate(sessions(file)):
            note = _note(file, seen, n)
            if seen.done and seen.began >= since and not _looked(note):
                out.append((seen, note))
    return out[::-1]


def waiting_projects(since: float) -> list[tuple[P.Work, Path]]:
    """What the agent committed in a project since then and nobody has looked at, the oldest first, with the note to write about it."""
    out = []
    for file in files(since):
        for work in P.works(file):
            note = _notes() / f"{work.session}-p{work.began:.0f}.json"
            if work.done and work.began >= since and not _looked(note):
                out.append((work, note))
    return sorted(out, key=lambda x: x[0].began)


def spent_today() -> float:
    total = 0.0
    for f in _notes().glob("*.json"):
        if time.time() - f.stat().st_mtime < 86400:
            try:
                total += float(json.loads(f.read_text() or "{}").get("usd", 0))
            except ValueError:
                continue
    return total


class Verdict(BaseModel):
    wrong: bool = Field(description="the person says that what was done is wrong, did not work, or is not what was meant")


class Reader:
    """The model that reads a session once: the one `nightskill init` set up, or Claude Code itself when there is none, or Codex or Gemini CLI."""

    def __init__(self, budget: float = 0.05, role: str = "watcher") -> None:
        from nightskill.models.router import get_router
        from nightskill.teach import Spent

        self.role, self.spent, self.own = role, Spent(budget), bool(get_router().enabled_providers())
        self.claude = "" if self.own else claude_command()
        self.other = {} if self.own or self.claude else copilot_agents.small()
        if not self.own and not self.claude and not self.other:
            raise W.WebJobError("no model is set up (nightskill init), and there is no claude, codex or gemini command")

    async def __call__(self, system: str, text: str, form: type[BaseModel] = Reading) -> Any:
        if self.own:
            return await self.spent.ask(self.role, system, text, form)
        if self.other:
            agent, command = next(iter(self.other.items()))
            said, usd = await asyncio.to_thread(copilot_agents.ask, agent, command, f"{system}\n\nAnswer with nothing but one JSON object of this form: {json.dumps(form.model_json_schema())}", text)
            self.spent.usd += usd
            try:
                return form.model_validate(said)
            except ValueError:
                return None
        cmd = [self.claude, "-p", "--model", "haiku", "--tools", "", "--strict-mcp-config", "--no-session-persistence", "--setting-sources", "",
               "--system-prompt", system, "--json-schema", json.dumps(form.model_json_schema()), "--output-format", "json"]
        run = await asyncio.create_subprocess_exec(*cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                                   cwd=tempfile.gettempdir())
        out, err = await run.communicate(text.encode())
        try:
            said = json.loads(out)
            if isinstance(said, list):  # "verbose" is on in Claude Code: every message, the result last
                said = said[-1]
            self.spent.usd += float(said.get("total_cost_usd") or 0)
            return form.model_validate(said["structured_output"])
        except (ValueError, KeyError, TypeError, IndexError):
            if run.returncode:
                raise W.WebJobError(f"claude -p did not work: {(err or out).decode(errors='replace').strip()[:200]}") from None
            return None


async def refused(seen: Seen | P.Work, reader: Reader) -> bool:
    """Whether you said next that it was wrong."""
    from nightskill.prompts import render

    if not seen.reply:
        return False
    said = await reader(render("watch_reply"), f"THE REQUEST\n{seen.asked[:1500]}\n\nWHAT THE AGENT SAID AT THE END\n{seen.answer[:1500]}\n\n"
                                               f"WHAT THE PERSON WROTE NEXT\n{seen.reply[:1500]}", Verdict)
    return bool(said and said.wrong)


def replies(since: float) -> list[tuple[Seen, Path, dict[str, Any]]]:
    """The jobs that were learned before you wrote the next thing, which may be that it was wrong."""
    out = []
    for file in files(since):
        for n, seen in enumerate(sessions(file)):
            if seen.reply and seen.began >= since:
                try:
                    note = json.loads((path := _note(file, seen, n)).read_text() or "{}")
                except (OSError, ValueError):
                    continue
                if note.get("job") and "reply" not in note:
                    out.append((seen, path, note))
    return out


async def _hear(since: float, budget: float, tell: Callable[[str], None]) -> None:
    """Takes back a job when you said that what it was learned from was wrong."""
    from nightskill import jobs

    for seen, path, note in replies(since):
        if spent_today() >= budget:
            return
        reader = Reader()
        wrong = await refused(seen, reader)
        note |= {"reply": "wrong" if wrong else "fine", "usd": round(note.get("usd", 0) + reader.spent.usd, 5)}
        path.write_text(json.dumps(note))
        job = W.load(note["job"]) if wrong else None
        if job and W.replace(job, fixes=[]).as_dict() == note.get("made"):  # not when it was learned anew since
            if note.get("before"):
                W.save(W.from_dict(note["before"]))
                tell(f"you said it was wrong: {job.name} is again what it was before")
            else:
                jobs.path(job.name).unlink(missing_ok=True)
                tell(f"you said it was wrong: forgot {job.name}")


async def look(since: float, budget: float, tell: Callable[[str], None] = lambda _: None) -> list[Any]:
    """Makes jobs of what was finished since then. A session is looked at once, by one process."""
    made: list[Any] = []
    browser, lock, told = W.Browser(), _notes() / "lock", False
    lock.parent.mkdir(parents=True, exist_ok=True)
    while True:  # one at a time: the next one then knows the jobs of the one before
        try:
            os.close(os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL))
            break
        except FileExistsError:
            if not told:
                tell("another nightskill watch is learning: waiting for it")
            told = True
            with contextlib.suppress(OSError):
                if time.time() - lock.stat().st_mtime > LOCK_S:
                    lock.unlink()
            await asyncio.sleep(1)
    try:
        await _hear(since, budget, tell)
        for work, note in waiting_projects(since):
            if await _look_at_project(work, note, budget, tell, made):
                break
        for seen, note in waiting(since):
            if spent_today() >= budget:
                tell(f"${budget:.2f} was spent on this today (--budget)")
                break
            lock.touch()
            try:
                os.close(os.open(note, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
            except FileExistsError:
                continue
            hide_login(seen)
            reader, began = Reader(), time.monotonic()
            result: dict[str, Any] = {"asked": seen.asked[:80]}
            tell(f"your agent did this in {seen.seconds:.0f} s: {seen.asked[:100]}")
            try:
                if await refused(seen, reader):
                    raise NotDone("you said that it was wrong")
                job = await learn(seen, reader, tell, browser)
                job.name = _free_name(job)
                before = W.load(job.name)
                W.save(job)
                made.append(job)
                result |= {"job": job.name, "made": job.as_dict(), **({"before": before.as_dict()} if before else {}),
                           **({"reply": "fine"} if seen.reply else {})}
            except Offline as exc:
                tell(f"later again: {exc}")
                result = {}
            except (W.WebJobError, ValueError) as exc:
                result["why"] = str(exc)[:300]
                tell(f"no job: {str(exc)[:300]}")
            finally:
                if result:
                    result |= {"usd": round(reader.spent.usd, 5), "seconds": round(time.monotonic() - began, 1)}
                    note.write_text(json.dumps(result))
                else:
                    note.unlink()
    finally:
        lock.unlink(missing_ok=True)
        await browser.close()
    return made


async def _look_at_project(work: P.Work, note: Path, budget: float, tell: Callable[[str], None], made: list[Any]) -> bool:
    """Makes a job of a request that ended in a commit, when there was one like it before. Whether the budget of the day is used up. Nothing is
    spent on a first of its kind: git alone says that it is one."""
    from nightskill.jobs import names

    try:
        os.close(os.open(note, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
    except FileExistsError:
        return False
    result: dict[str, Any] = {"asked": work.asked[:80], "project": work.cwd}
    reader, began = None, time.monotonic()
    try:
        await asyncio.to_thread(P.change, work)
        if spent_today() >= budget:
            tell(f"${budget:.2f} was spent on this today (--budget)")
            result = {}
            return True
        reader = Reader()
        if await refused(work, reader):
            raise NotDone("you said that it was wrong")
        job = await P.learn(work, reader, tell)
        taken, name, n = set(names()), job.name, 2
        while job.name in taken and not ((old := P.load(job.name)) and P.common(old.root) == P.common(job.root)):
            job.name, n = f"{name}-{n}", n + 1
        P.save(job)
        made.append(job)
        result |= {"job": job.name, "commit": job.commit}
    except (P.ProjectJobError, W.WebJobError, ValueError, OSError) as exc:
        result["why"] = str(exc)[:300]
        if reader:
            tell(f"no job: {str(exc)[:300]}")
    finally:
        if result:
            note.write_text(json.dumps(result | {"usd": round(reader.spent.usd, 5) if reader else 0, "seconds": round(time.monotonic() - began, 1)}))
        else:
            note.unlink(missing_ok=True)
    return False


def _free_name(job: W.WebJob) -> str:
    """Its name, or the next one when another job has it."""
    from nightskill.jobs import names

    name, n = job.name, 2
    while name in names() and not ((old := W.load(name)) and old.site == job.site and not old.shared):
        name, n = f"{job.name}-{n}", n + 1
    return name


# In your agent -----------------------------------------------------------------------------------------------------

SERVER = """Jobs that were already done on this computer, in a website or in this project. Each is one call and takes a few seconds. Look \
here first when something is asked that was done before. A job in a website needs no browser from you; when it fails, do it with your browser tools: \
it is then learned anew. A job in this project finds all the places, runs the checks and commits, so do not look for them first."""


def tool_text(job: W.WebJob) -> str:
    return job.description + (" It really does it on the site, at once." if job.acts else "") + f" Site: {job.site}."


def server() -> Any:
    """The MCP server: it offers the jobs, and has what the agent does in its browser learned meanwhile."""
    from contextlib import asynccontextmanager

    from fastmcp import FastMCP
    from fastmcp.exceptions import ToolError
    from fastmcp.server.middleware import Middleware
    from fastmcp.tools import Tool
    from fastmcp.tools import ToolResult

    from nightskill.reopen import line

    browser, clients, shown, used = W.Browser(), set(), {}, [time.monotonic()]

    class JobTool(Tool):
        async def run(self, arguments: dict[str, Any]) -> ToolResult:
            job, began = W.load(self.name), time.monotonic()
            if job is None or job.shared:
                raise ToolError(f"there is no job {self.name} any more")
            used[0], seen = began, {}
            try:
                said = await W.run(job, {k: v if isinstance(v, list) else str(v) for k, v in arguments.items()}, browser, reopened=seen)
            except W.WebJobError as exc:
                raise ToolError(f"{exc}. " + ("Some of its steps were done: look at the site before you do it again."
                                              if job.acts else "Do it with your browser tools.")) from None
            return ToolResult(content=f"{said}{chr(10) * 2 + about if (about := line(seen)) else ''}\n\n({time.monotonic() - began:.1f} s, no model)")

    class ProjectTool(Tool):
        async def run(self, arguments: dict[str, Any]) -> ToolResult:
            job, began = P.load(self.name), time.monotonic()
            if job is None:
                raise ToolError(f"there is no job {self.name} any more")
            try:
                said = await asyncio.to_thread(P.run, job, arguments, Path.cwd())
            except P.ProjectJobError as exc:
                raise ToolError(f"{exc}. Do it yourself this time.") from None
            return ToolResult(content=f"{said}\n\n({time.monotonic() - began:.1f} s, no model)")

    class Clients(Middleware):
        async def on_list_tools(self, context: Any, call_next: Any) -> Any:
            if context.fastmcp_context:
                clients.add(context.fastmcp_context.session)
            return await call_next(context)

    def offer() -> bool:
        """Offers the jobs as they are saved now, but none from a link: its words are a stranger's. Whether something changed."""
        now = {n: job for n in W.names() if (job := W.load(n)) and not job.shared} | P.of_project(Path.cwd())
        if now == shown:
            return False
        for name in [n for n in shown if n not in now or now[n] != shown[n]]:
            getattr(mcp, "local_provider", mcp).remove_tool(name)
            del shown[name]
        for name, job in now.items():
            if isinstance(job, P.ProjectJob) and name not in shown:
                mcp.add_tool(ProjectTool(name=name, description=P.tool_text(job), parameters={
                    "type": "object", "required": list(job.inputs), "properties": {
                        k: {"type": "string", "description": v.get("description", "")} for k, v in job.inputs.items()}}))
                shown[name] = job
            elif name not in shown:
                mcp.add_tool(JobTool(name=name, description=tool_text(job), parameters={
                    "type": "object", "required": list(job.inputs), "properties": {
                        k: {"type": "array", "items": {"type": "string"}, "description": v.get("description", "")} if v.get("list") else
                        {"type": "string", "description": v.get("description", "")} for k, v in job.inputs.items()}}))
                shown[name] = job
        return True

    async def watching() -> None:
        while True:
            await asyncio.sleep(1)
            try:
                if offer():
                    if hasattr(mcp, "notify_tools_changed"):
                        await mcp.notify_tools_changed()
                    for client in list(clients):
                        await client.send_tool_list_changed()
                if time.monotonic() - used[0] > IDLE_S:
                    await browser.close()
            except Exception as exc:  # noqa: BLE001 - the jobs stay usable, whatever goes wrong here
                print(f"nightskill watch: {exc}", file=sys.stderr)

    @asynccontextmanager
    async def life(_: Any) -> Any:
        connect_now()
        offer()
        learner, task = learn_apart(), asyncio.create_task(watching())
        try:
            yield {}
        finally:
            task.cancel()
            learner.stdin.close()
            await browser.close()

    mcp = FastMCP("nightskill-watch", instructions=SERVER, lifespan=life, middleware=[Clients()])
    return mcp


def learn_apart() -> subprocess.Popen:
    """Learns in a process of its own. It ends by itself, after a last look, when the pipe to it closes: also when the agent
    was closed right after its answer and took this server with it."""
    from nightskill.jobs import home

    log = home().resolve() / "logs" / "watch.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as out:
        return subprocess.Popen([sys.executable, "-P", "-m", "nightskill", "watch", "--connected"], stdin=subprocess.PIPE, stdout=out,
                                stderr=out, start_new_session=True)


async def follow(budget: float, tell: Callable[[str], None], learned: Callable[[Any], None]) -> None:
    """Looks each time the agent has finished something, until the pipe on stdin closes, and then once more."""
    gone = threading.Event()
    threading.Thread(target=lambda: (sys.stdin.read(), gone.set()), daemon=True).start()
    last = 0.0
    while True:
        end = gone.is_set()
        if end:
            await asyncio.sleep(QUIET_S)
        newest = max((f.stat().st_mtime for f in files(connected_at())), default=0.0)
        if newest > last and (end or time.time() - newest > QUIET_S):
            last = newest
            if waiting(connected_at()) or waiting_projects(connected_at()) or replies(connected_at()):
                for job in await look(connected_at(), budget, tell):
                    learned(job)
        if end:
            return
        await asyncio.sleep(1)
