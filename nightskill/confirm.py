"""A job that saves something ends with the site's own words that it is done. They have to be about what this run typed, not about
another record: where a read found the value of an input, its pattern asks for the input of each run from then on. No model."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from nightskill.web_job import WebJob

OWN = re.compile(r"\(\?P<(\w+)><<\s*(\w+)\s*>>\)")
LONG = 30  # a site may cut a longer text off, with dots at its end


def told(value: str) -> str:
    """A pattern for a value as a site says it again: capitals and spaces do not count."""
    words = value.split()
    if not words:
        return r'[^"\n]*'
    made = r"\s+".join(re.escape(w).replace('"', r'\\?"') for w in words)
    if len(value) > LONG:
        made += "|" + re.escape(" ".join(words)[:LONG - 10].rstrip()) + r'[^"\n]*?(?:\u2026|\.\.\.)'
    return f"(?i:{made})"


def _group(pattern: str, name: str) -> tuple[int, int] | None:
    """Where the inside of a named group begins and ends."""
    head = f"(?P<{name}>"
    if (at := pattern.find(head)) < 0:
        return None
    n = begin = at + len(head)
    depth, several = 1, False
    while n < len(pattern):
        c = pattern[n]
        if c == "\\":
            n += 1
        elif several:
            several = c != "]" or pattern[n - 1] == "[" or pattern[n - 2:n] == "[^"
        elif c == "[":
            several = True
        elif c in "()":
            depth += 1 if c == "(" else -1
            if not depth:
                return begin, n
        n += 1
    return None


def _plain(text: str) -> str:
    return " ".join(text.split()).casefold()


def _names_one(value: str) -> bool:
    """Whether a text can only be there because it was typed: not a "1" or a "Yes"."""
    letters = sum(c.isalpha() for c in value)
    return sum(c.isalnum() for c in value) >= (4 if letters else 5)


def tied(pattern: str, found: dict[str, str], values: dict[str, str]) -> str:
    """The pattern with an input in each group that found exactly the value of one."""
    for group, value in found.items():
        same = [k for k, v in values.items() if "." not in k and _plain(str(v)) == _plain(value)]
        if len(same) == 1 and _names_one(value) and (at := _group(pattern, group)) and "<<" not in pattern[at[0]:at[1]]:
            pattern = f"{pattern[:at[0]]}<<{same[0]}>>{pattern[at[1]:]}"
    return pattern


def _last(job: WebJob) -> int:
    """The step from which on the site can say that it is done."""
    from nightskill.web_job import acts

    return max((n for n, line in enumerate(job.steps) if acts(line)), default=max((r["step"] for r in job.reads), default=0))


def tie(job: WebJob, found: list[dict[str, str] | None], values: dict[str, str]) -> bool:
    """Puts the inputs into what a job reads at its end. `found`: what each of its reads found. Whether something is new."""
    new, last = False, _last(job)
    for read, record in zip(job.reads, found, strict=True):
        if job.acts and record and not read.get("many") and read["step"] >= last:
            pattern = tied(read["pattern"], record, values)
            new, read["pattern"] = new or pattern != read["pattern"], pattern
    return new


def other(text: str, read: dict[str, Any], values: dict[str, str]) -> str:
    """What the page says in the place of the input, when it is something else."""
    from nightskill.web_job import find

    names = dict(OWN.findall(read["pattern"]))
    if not names or read.get("many"):
        return ""
    found = find(text, {**read, "pattern": OWN.sub(r'(?P<\1>[^"\\n]+)', read["pattern"])}, values)
    wrong = [(v, values.get(names[k], "")) for k, v in (found[0] if found else {}).items()
             if k in names and not re.fullmatch(told(values.get(names[k], "")), v)]
    return " and ".join(f"{v[:80]!r}, not {mine[:80]!r}" for v, mine in wrong)
