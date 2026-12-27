"""Some editors do not notice a text that is put into them at once: the field is empty again, or the button stays grey. Then the text
is typed key by key, like a person does it, and the job remembers that. No model."""

from __future__ import annotations

import asyncio
import time
from typing import Any

from nightskill import web_job as W
from nightskill.js_steps import parse

GREY_S = 2.0  # so long a button may stay grey: some sites look at the fields first
TYPES = ("fill", "type", "pressSequentially", "selectOption", "check", "uncheck", "setInputFiles")
STATE = """e => {
  if (!e.isContentEditable && e.tagName !== 'TEXTAREA' && !(e.tagName === 'INPUT' && /^(text|search|email|tel|url|password)$/.test(e.type))) return '';
  return (e.isContentEditable ? e.innerText : e.value).trim() ? 'full' : 'empty';
}"""


async def type_in(page: Any, calls: list[Any]) -> None:
    """Empties the field and types the text. Enter sends a message on many sites, so a new line is Shift and Enter."""
    at, wait = W.control(page, calls), W.WAIT_S * 1000
    await at.press("ControlOrMeta+a", timeout=wait)
    await at.press("Delete", timeout=wait)
    for n, line in enumerate(str(calls[-1][1][0]).split("\n")):
        if n:
            await at.press("Shift+Enter", timeout=wait)
        if line:
            await at.press_sequentially(line, timeout=wait + 100 * len(line))


async def _state(page: Any, calls: list[Any]) -> str:
    try:
        return await W.control(page, calls).evaluate(STATE, timeout=300)
    except Exception:  # noqa: BLE001 - it is gone, so it took the text
        return ""


async def _grey(at: Any, seconds: float) -> bool:
    """Whether a button is there and cannot be clicked, for as long as that."""
    until = time.monotonic() + seconds
    try:
        while await at.count() and await at.is_disabled(timeout=300):
            if time.monotonic() > until:
                return True
            await asyncio.sleep(0.05)
    except Exception:  # noqa: BLE001, S110 - the page is just changing: the step itself waits for it
        pass
    return False


async def noticed(page: Any, job: W.WebJob, n: int, values: dict[str, str]) -> list[dict[str, str]]:
    """Before a click or a key: whether the fields that were filled in just before it took their text. Gives what to remember."""
    from nightskill.step_help import general

    does = parse(job.steps[n])[-1][0]
    if does not in ("click", "press"):
        return []
    fields, k = [], n - 1
    kept = {f["step"]: f["instead"] for f in job.fixes if "instead" in f}
    while k >= 0 and (typed := parse(job.steps[k])[-1][0]) in TYPES:
        line = job.steps[k]
        # Typed already, a control with another name now, or a login in a job that somebody else made: not here.
        if typed == "fill" and general(line) not in kept and not (job.shared and "<<login." in line):
            fields.insert(0, (line, W.filled(line, values)))
        k -= 1
    states = [(line, calls, await _state(page, calls)) for line, calls in fields if str(calls[-1][1][0]).strip()]
    fields, done = [(line, calls) for line, calls, state in states if state], []
    for line, calls in [(line, calls) for line, calls, state in states if state == "empty"]:
        await type_in(page, calls)
        if await _state(page, calls) == "full":
            done.append(line)
    if does == "click" and fields:
        at = W.control(page, W.filled(job.steps[n], values))
        if await _grey(at, GREY_S):
            tried = []
            for line, calls in fields:
                await type_in(page, calls)
                tried.append(line)
                if not await _grey(at, 0.3):
                    done += tried
                    break
    return [{"step": general(line), "instead": general(_keys(line))} for line in dict.fromkeys(done)]


def _keys(line: str) -> str:
    head, _, tail = line.rpartition(".fill(")
    return f"{head}.pressSequentially({tail}"
