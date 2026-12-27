"""Values that a page takes with clicks: an arrow or a plus that is clicked until the right year is there, and keys on the page that spell a
number.

An agent or a person clicks such a control again and again. The clicks alone would do the same thing next time, whatever the value is. Here
they become one step that knows what it is for: `.click({ until: "<<year>>", within: 1 })` and `getByRole("button", { name: "<<phone|each>>" })`."""

from __future__ import annotations

import json
import re
import time
from typing import Any

from nightskill.js_steps import parse

MOST = 2000  # clicks of one step
STILL_S = 1.5  # so long a click may take to change what is said
LEVELS = 4  # how far around a control its value is looked for
# What is said around a control, without its own words: the texts and the fields of the boxes that it is in, the nearest one first.
AROUND = """(e, levels) => { const out = []; let box = e.parentElement;
  for (let n = 0; n < levels && box && box !== document.body; n++, box = box.parentElement) {
    const said = [], walk = at => { for (const c of at.childNodes) {
      if (c === e) continue;
      if (c.nodeType === 3) said.push(c.data);
      else if (c.nodeType === 1 && !['SCRIPT', 'STYLE', 'OPTION'].includes(c.tagName) && (!c.checkVisibility || c.checkVisibility())) {
        if (/^(INPUT|TEXTAREA)$/.test(c.tagName)) { if (!['password', 'hidden', 'checkbox', 'radio'].includes(c.type)) said.push(c.value); }
        else if (c.tagName === 'SELECT') said.push(c.selectedOptions[0]?.text || '');
        else { walk(c); said.push(' '); } } } };
    walk(box); out.push(said.join(' ').replace(/\\s+/g, ' ').trim().slice(0, 2000)); }
  return out; }"""


async def around(at: Any, levels: int = LEVELS, timeout: float = 3000) -> list[str]:
    return await at.evaluate(AROUND, levels, timeout=timeout)


def says(text: str, value: str) -> bool:
    """Whether a text has the value as a word of its own: 19 is not in 1991."""
    return bool(value) and re.search(rf"(?<!\w){re.escape(' '.join(value.split()))}(?!\w)", " ".join(text.split()), re.I) is not None


async def until(at: Any, value: str, within: int, wait: float) -> None:
    """Clicks until the text around the control says the value. Not once when it says so already."""
    def there(texts: list[str]) -> bool:
        return any(says(t, value) for t in texts)

    now = await around(at, within, wait * 1000)
    still = 0
    for n in range(MOST + 1):
        if there(now):
            return
        if n == MOST or still == 3:
            last = now[-1][:60] if now else ""
            raise RuntimeError(f"clicked {n} times, and it says {last!r}, never {value!r}\n- performing click action")
        await at.click(timeout=wait * 1000)
        end, new = time.monotonic() + STILL_S, now
        while new == now and time.monotonic() < end:
            new = await around(at, within, wait * 1000)
            if new == now:
                await at.page.wait_for_timeout(20)
        still = still + 1 if new == now else 0
        now = new


_KEY = re.compile(r'"([^\W_])"')


def _click(line: str) -> bool:
    name, args = parse(line)[-1]
    return name == "click" and not args


def together(steps: list[str], pages: list[str], near: list[list[str]], values: dict[str, str]) -> tuple[list[str], list[str]]:
    """The steps, with clicks that belong together as one, where the last of them was. `near`: what was said around the control after each
    step. `values`: the inputs by their names. Clicks that none of them explains stay as they are."""
    lines, gone, n = list(steps), set(), 0
    while n < len(steps):
        end = n
        while end < len(steps) and _click(steps[end]):
            end += 1
        for line, group in _groups(steps, near, range(n, end), values):
            lines[group[-1]] = line
            gone |= set(group[:-1])
        n = max(end, n + 1)
    return [s for k, s in enumerate(lines) if k not in gone], [p for k, p in enumerate(pages) if k not in gone]


Group = tuple[str, list[int]]


def _groups(steps: list[str], near: list[list[str]], block: range, values: dict[str, str]) -> list[Group]:
    """The clicks of one block that make one step each. Two of them may be mixed, such as a digit, some years, a digit: they are taken
    apart when nothing else was clicked in between."""
    found = _spelled(steps, block, values)
    spelled = {k for _, group in found for k in group}
    same: dict[str, list[int]] = {}
    for k in block:
        if k not in spelled:
            same.setdefault(steps[k], []).append(k)
    found += [g for group in same.values() if (g := _counted(steps, near, group, values))]
    while mixed := next((g for g in found if set(range(g[1][0], g[1][-1])) - {k for _, group in found for k in group}), None):
        found.remove(mixed)
    held = {k for _, group in found for k in group}
    run: list[int] = []
    for k in [*block, -1]:  # what is left: the same click again and again, with nothing in between
        if run and (k < 0 or k in held or k != run[-1] + 1 or steps[k] != steps[run[0]]):
            if g := _counted(steps, near, run, values):
                found.append(g)
            run = []
        if k >= 0 and k not in held:
            run.append(k)
    return found


def _key(line: str) -> tuple[str, str]:
    """The letter or digit that a step clicks on, and the step without it."""
    found = _KEY.findall(line)
    return (found[0], _KEY.sub('""', line)) if len(found) == 1 else ("", "")


def _spelled(steps: list[str], block: range, values: dict[str, str]) -> list[Group]:
    """Clicks on keys of the page, one for each letter or digit of an input."""
    from nightskill.web_job import keys

    pads: dict[str, list[int]] = {}
    for k in block:
        if _key(steps[k])[0]:
            pads.setdefault(_key(steps[k])[1], []).append(k)
    found: list[Group] = []
    for pad in pads.values():
        said = "".join(_key(steps[k])[0] for k in pad)
        for name, value in sorted(values.items(), key=lambda kv: -len(keys(kv[1]))):
            at = said.find(keys(value)) if len(keys(value)) >= 2 else -1
            if at >= 0:
                found.append((_KEY.sub(lambda _, name=name: f'"<<{name}|each>>"', steps[pad[at]]), pad[at:at + len(keys(value))]))
                said = said[:at] + " " * len(keys(value)) + said[at + len(keys(value)):]
    return found


def _counted(steps: list[str], near: list[list[str]], group: list[int], values: dict[str, str]) -> Group | None:
    """The same click again and again, until an input was what the text around it said."""
    if len(group) < 2:
        return None
    for level in range(LEVELS):
        now, before = ([*near[k], *[""] * LEVELS][level] for k in (group[-1], group[-2]))
        for value in sorted(values.values(), key=len, reverse=True):
            if says(now, value) and not says(before, value):
                at = steps[group[0]].rindex(".click(")
                return f"{steps[group[0]][:at]}.click({{ until: {json.dumps(value, ensure_ascii=False)}, within: {level + 1} }});", group
    return None
