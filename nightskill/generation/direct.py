"""Finds the site's own data address behind a list that a tool reads.

A page that lists data asks its server for it, as JSON. While a verified read tool runs once more, the page's data requests
are kept (drivers/browser.py `record`). When one of them brought exactly the rows the tool returned, the tool gets that
address (`ToolSpec.direct`), and from then on reads it instead of the screen (runtime `read_direct`).

No model is asked. The address is taken only when all of this holds, and the tool stays as it is otherwise:

- the tool only reads, by a route of its own: "what is on the screen now" has no address;
- the entries of the answer are the rows of the page, in its order, and what a row says is in its entry;
- every argument is a part of the address, seen with two values of it;
- asked again without the page, it gives the same entries.

Only GET requests count. Cookies and headers are never saved: an address that needs the sign-in is read by the browser that
has it. One with a key or a token in it is not taken at all.

It runs in its own process (`python -m nightskill.generation.direct`), as the tests do, against the same daemon.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import time
from typing import Any, Iterator
from urllib.parse import parse_qsl, quote, unquote, urlsplit

from nightskill.drivers.words import fold
from nightskill.generation.specs import NO_MATCH
from nightskill.log import get_logger

log = get_logger(__name__)
SECONDS = 90.0
CUT, CUT_MIN = 80, 10  # characters of a row's text in a snapshot; the fewest of a value that a cut row must show
DATES = ("", "dates")  # no field: `covered` says with it that a row shows a date
DEEP = 3  # how many levels of an entry's own objects are looked at
SECRET_RX = re.compile(r"(^|[_\-.])(api_?-?key|key|token|secret|sig|signature|auth|session|sid|password|pwd|jwt|csrf|credential)s?($|[_\-.])", re.I)
VOLATILE = {"_", "t", "ts", "timestamp", "cb", "cachebuster", "nonce", "rand", "random"}
DATE_WORD = re.compile(r"[\d:./,\-]+(st|nd|rd|th)?|am|pm|ago|an?|on|at|in|just|now|today|yesterday|last|about|over|"
                       r"(second|minute|min|hour|day|week|month|year|hr|sec)s?|[smhdwy]|"
                       r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*|(mon|tue|wed|thu|fri|sat|sun)[a-z]*", re.I)
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}.*)?$")


def leaves(entry: dict[str, Any], path: tuple[str, ...] = ()) -> Iterator[tuple[tuple[str, ...], Any]]:
    """The single values of an entry, each with where it is. Lists inside it are not looked at."""
    for k, v in entry.items():
        if isinstance(v, dict):
            if len(path) + 1 < DEEP:
                yield from leaves(v, (*path, k))
        elif not isinstance(v, (list, bool)) and v not in (None, ""):
            yield (*path, k), v


def lists_in(body: Any, path: tuple[str, ...] = ()) -> Iterator[tuple[tuple[str, ...], list[dict[str, Any]]]]:
    if isinstance(body, list):
        if body and all(isinstance(x, dict) for x in body):
            yield path, body
    elif isinstance(body, dict) and len(path) < 4:
        for k, v in body.items():
            yield from lists_in(v, (*path, k))


def rows_of(output: str) -> list[str] | None:
    """The rows a read tool returned, each as one text. None when it returned more than rows (fields, a message)."""
    try:
        data = json.loads(output)
    except ValueError:
        return None
    if isinstance(data, dict):  # a page: its title, and its rows or entries
        if set(data) - {"title", "rows", "items"}:
            return None
        data = data.get("rows") or data.get("items")
    if not isinstance(data, list):
        return None
    return [" ".join(str(v) for v in x.values()) if isinstance(x, dict) else str(x) for x in data]


def _words(text: str) -> list[str]:
    return [w for w in (x.strip(".,;:!?()[]\"'|•·×") for x in fold(text).split()) if w]


def _ways(value: Any) -> list[str]:
    """How a page may write a value."""
    if isinstance(value, (int, float)):
        out = [str(value), f"{value:,}", f"{value:.2f}", f"{value:,.2f}"]
        return out + ([str(int(value)), f"{int(value):,}"] if float(value).is_integer() else [])
    return [fold(str(value))]


def _lines(row: str) -> str:
    return "\n".join(fold(line) for line in row.split("\n"))


def says(row: str, value: Any) -> str | None:
    """The part of a row that is this value, or None when the row does not show it. A long row is cut (`CUT`), and what
    it says last with it."""
    row = _lines(row)
    for way in _ways(value):
        if way and re.search(rf"(?<!\w)v?{re.escape(way)}(?!\w)", row):
            return way
        for line in row.split("\n") if len(way) > CUT_MIN else ():
            if CUT - 3 <= len(line) <= CUT and (n := next((n for n in range(min(len(way), len(line)), CUT_MIN, -1)
                                                          if line.endswith(way[:n].rstrip())), 0)):
                return way[:n].rstrip()
    return None


def _named(entry: dict[tuple[str, ...], Any], word: str) -> tuple[str, ...] | None:
    """The field a word names, when the entry has it: a link "Homepage" stands for the entry's homepage."""
    return next((f for f in entry if f[-1].lower() == word), None)


def covered(rows: list[str], entries: list[dict[tuple[str, ...], Any]], fields: list[tuple[str, ...]],
            others: list[str]) -> set[tuple[str, ...]] | None:
    """Whether the entries hold what the rows say: the fields that their links name, with DATES when a date is left, which a
    page writes in its own way. None when a row says more. Words that every row has ("Delete", "Open") are its buttons; for
    a single row the rows of the `others`, another call of the tool, tell."""
    alike = [*rows, *(others if len(rows) == 1 else [])]
    common = set.intersection(*(set(_words(r)) for r in alike)) if len(alike) > 1 else set()
    # A link that every entry has under the name of a field: the address is worth more than the word.
    more = {f for w in common if (f := _named(entries[0], w)) and all(str(e.get(f) or "").startswith("http") for e in entries)}
    for row, entry in zip(rows, entries):
        left = _lines(row)
        cut = [CUT - 3 <= len(line) <= CUT for line in left.split("\n")]  # its last word may be half a word
        for part in sorted({p for f in fields if f in entry and (p := says(row, entry[f]))}, key=len, reverse=True):
            left = left.replace(part, " ")
        for line, half in zip(left.split("\n"), cut):
            for w in _words(line)[:-1] if half else _words(line):
                if w in common or w == "v" or not re.search(r"\w", w):
                    continue
                if DATE_WORD.fullmatch(w):
                    more.add(DATES)
                elif named := _named(entry, w):
                    more.add(named)
                else:
                    return None
    return more


def _places(rows: list[str], names: list[str]) -> list[int]:
    """The row of each entry, in the order of both, as far as they go. The name is what a row starts with, else in it."""
    best: list[int] = []
    for first in (True, False):
        at, out = -1, []
        for name in names:
            at = next((i for i in range(at + 1, len(rows)) if says(rows[i], name)
                       and (not first or fold(rows[i]).startswith(fold(name)))), None)
            if at is None:
                break
            out.append(at)
        if len(out) > len(best):
            best = out
    return best


def match(rows: list[str], entries: list[dict[str, Any]], text: str, others: list[str] | None = None) -> dict[str, Any] | None:
    """How a list of an answer is the list on the page: {"key": the field that names an entry, "fields": what the page
    shows of it, "extra": the rows that are no entry}, or None. An entry may have several rows. The screen shows the first
    rows of a long list; the page's whole `text` must hold the others, or the page filters what its server sent."""
    columns = [dict(leaves(e)) for e in entries]
    page, best = fold(text), None
    for key in columns[0]:
        names = [c.get(key) for c in columns]
        if not all(isinstance(n, str) and len(fold(n)) > 1 and re.search(r"[^\W\d]", n) for n in names):
            continue
        places = _places(rows, names)
        if places and all(fold(n) in page for n in names[len(places):]) and (best is None or len(places) > len(best[1])):
            best = (key, places)
    if best is None:
        return None
    key, places = best
    ends = len(places) > 2 and (len(places) < len(entries) or
                                len(rows) - places[-1] < min(j - i for i, j in zip(places, places[1:])))
    if ends:  # the last one on the screen may be there in part: the one before it ends where it starts
        rows, places = rows[:places[-1]], places[:-1]
    held = columns[:len(places)]
    # What follows an entry's row is about that entry, up to the next one.
    last = len(rows)
    if not ends:  # rows may follow the list
        last = min(last, places[-1] + max((j - i for i, j in zip(places, places[1:])), default=1))
    shown = ["\n".join(rows[i:j]) for i, j in zip(places, [*places[1:], last])]
    fields, seen = [], []
    for f in dict.fromkeys(f for c in held for f in c):
        has = [(r, c[f]) for r, c in zip(shown, held) if f in c]
        values = [c.get(f) for c in held]
        if values not in seen and all(says(r, v) for r, v in has):
            fields.append(f)
            seen.append(values)
    if key not in fields:
        fields = [key, *(f for f in fields if [c.get(f) for c in held] != [c.get(key) for c in held])]
    while (more := covered(shown, held, fields, others or [])) is None and not ends and last - 1 > places[-1]:  # rows after the list: its footer
        last -= 1
        shown[-1] = "\n".join(rows[places[-1]:last])
    if more is None:
        return None
    if DATES in more:  # the page writes a date in words: the entry's own date goes with it
        dates = [f for f in columns[0] if f not in fields and all(ISO_DATE.match(str(c.get(f) or "")) for c in held)]
        if not dates:
            return None
        fields += dates
    fields += sorted(more - {DATES} - set(fields))
    fields += [f for f in columns[0] if len(f) == 1 and f[0] in ("id", "slug", "url", "html_url") and f not in fields
               and [c.get(f) for c in held] not in seen]
    return {"key": key, "fields": fields, "extra": rows[:places[0]] + rows[last:],
            "names": [fold(c[key]) for c in held]}


def template(urls: list[str], calls: list[dict[str, Any]]) -> str | None:
    """One address for both calls, with {argument} where they differ. None when a difference is no argument, when an
    argument is nowhere in it, or when it holds a key."""
    a, b = (urlsplit(u) for u in urls)
    if (a.scheme, a.netloc) != (b.scheme, b.netloc) or a.username or a.scheme not in ("http", "https"):
        return None
    placed: set[str] = set()

    def part(x: str, y: str) -> str | None:
        for name in calls[0]:
            one, two = (str(c.get(name, "")) for c in calls)
            if one != two and (x, y) == (one, two):
                placed.add(name)
                return f"{{{name}}}"
            if one != two and (x, y) == (one.lower(), two.lower()):
                placed.add(name)
                return f"{{{name}|lower}}"
        return quote(x, safe="") if x == y and "{" not in x else None

    pa, pb = a.path.split("/"), b.path.split("/")
    qa, qb = ([(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True) if k.lower() not in VOLATILE] for u in (a, b))
    if len(pa) != len(pb) or [k for k, _ in qa] != [k for k, _ in qb]:
        return None
    path = [part(unquote(x), unquote(y)) for x, y in zip(pa, pb)]
    query = [(k, part(x, y)) for (k, x), (_, y) in zip(qa, qb)]
    if None in path or any(v is None for _, v in query) or placed != set(calls[0]):
        return None
    fixed = [v for _, v in query if v and "{" not in v] + [p for p in path if p and "{" not in p]
    if any(SECRET_RX.search(k) for k, _ in query) or any(
            re.fullmatch(r"[\w\-]{24,}", v) and re.search(r"\d", v) and re.search(r"[A-Za-z]", v) for v in fixed):
        return None
    return f"{a.scheme}://{a.netloc}{'/'.join(path)}" + ("?" + "&".join(f"{quote(k, safe='[]')}={v}" for k, v in query) if query else "")


def calls_of(spec: dict[str, Any]) -> list[dict[str, Any]] | None:
    """Two calls to learn from: with two values of each argument, or twice the same for a tool without arguments. None for a
    tool that cannot have an address."""
    steps = spec.get("steps") or []
    if not spec.get("read_only") or spec.get("untested") or spec.get("form") or not steps or steps[-1].get("op") != "read" \
            or steps[-1].get("source") not in ("items", "rows", "page") or all(s.get("op") in ("read", "wait") for s in steps):
        return None
    params = [p["name"] for p in spec.get("params") or []]
    if not params:
        return [{}, {}]
    known = [{a["name"]: a["value"] for a in args} for case in spec.get("tests") or []
             for args in (case.get("args"), case.get("contrast")) if args]
    for a in known:
        for b in known:
            if set(a) == set(b) == set(params) and all(a[p] != b[p] for p in params):
                return [a, b]
    return None


def learn(spec: dict[str, Any], runs: list[dict[str, Any]], calls: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The address from two runs of the tool ({"output", "requests", "text"}), or None. The last request that fits is the
    one: a search box asks for each letter."""
    rows = [rows_of(r["output"]) for r in runs]
    if not all(rows):
        return None
    found: list[list[tuple[str, tuple[str, ...], dict[str, Any]]]] = []
    for run, shown, others in zip(runs, rows, reversed(rows)):
        fits = []
        for request in reversed(run["requests"]):
            try:
                body = json.loads(request["body"])
            except ValueError:
                continue
            fits += [(request["url"], path, m) for path, entries in lists_in(body) if (m := match(shown, entries, run["text"], others))]
        found.append(fits)
    for url, path, one in found[0]:
        for other, where, two in found[1]:
            # Rows that are no entry are the page's own only when another call shows them too.
            if where != path or two["key"] != one["key"] or one["extra"] != two["extra"] or (one["extra"] and not calls[0]) \
                    or len({*one["names"], *two["names"]}) < 2:
                continue
            if address := template([url, other], calls):
                fields = one["fields"] + [f for f in two["fields"] if f not in one["fields"]]
                return {"url": address, "path": list(path), "key": list(one["key"]), "fields": [list(f) for f in fields]}
    return None


def other_words(value: str, rows: list[str]) -> list[str]:
    """Words of the rows to search for next to `value`, from rows that do not show it first, one a row: the second value of
    a search whose own second test looks for what is not there."""
    known, out = set(_words(value)), []
    common = set.intersection(*(set(_words(r)) for r in rows)) if len(rows) > 1 else set()
    for row in sorted(rows, key=lambda r: bool(known & set(_words(r)))):
        words = [w for w in _words(row) if w.isalpha() and len(w) > 3 and w not in known | common | set(out)
                 and not any(w in k or k in w for k in known)]
        out += words[:1]
    return out[:3]


def look(app: dict[str, Any], specs: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    from nightskill.runtime import ns_runtime as rt

    end, out = time.monotonic() + SECONDS, {}
    for spec in specs:
        calls = calls_of(spec)
        if calls is None or time.monotonic() > end:
            continue
        try:
            start: list[str] = []

            def run(call: dict[str, Any]) -> dict[str, Any]:
                os.environ["NIGHTSKILL_DIRECT"] = "0"
                rt.reset_app(app)
                rt.launch(app)
                if NO_MATCH in calls[1].values() and not start:
                    start.extend(rt._items(rt.snapshot()))
                with rt._client() as c:
                    c.post("/traffic", json={"on": True}).raise_for_status()
                    began = time.monotonic()
                    output = rt.run_tool(app, spec, call, keep=False)  # noqa: B023 - called in this round only
                    took = time.monotonic() - began
                    seen = c.get("/traffic").raise_for_status().json()
                    c.post("/traffic", json={"on": False})
                return {"output": output, "took": took, **seen}

            runs = [run(calls[0])]
            searched = [k for k, v in calls[1].items() if v == NO_MATCH]
            if searched:
                first = rows_of(runs[0]["output"]) or []
                for word in other_words(calls[0][searched[0]], [*start, *first]):
                    calls[1] = {**calls[1], **dict.fromkeys(searched, word)}
                    runs[1:] = [run(calls[1])]
                    if rows_of(runs[1]["output"]):
                        break
            if len(runs) < 2:
                runs.append(run(calls[1]))
            direct = learn(spec, runs, calls)
            if direct is None:
                continue
            os.environ["NIGHTSKILL_DIRECT"] = "1"
            # Without the browser when that gives the same. Not in your own account: what everybody sees may be the same
            # today and leave out your own entries tomorrow.
            for signed_in in (True,) if app.get("account") else (False, True):
                trial = {**spec, "direct": {**direct, "signed_in": signed_in}}
                rt._not_direct.clear()
                began = time.monotonic()
                answers = [rt.read_direct(app, trial, call) for call in calls]
                took = (time.monotonic() - began) / 2
                if all(a and same(a, r, o) for a, r, o in zip(answers, runs, reversed(runs))) and expected(spec, calls, answers):
                    out[spec["name"]] = {**trial["direct"], "ms": round(took * 1000), "screen_ms": round(runs[0]["took"] * 1000)}
                    break
        except Exception as exc:  # noqa: BLE001 - this tool goes on reading its screen
            print(f"{spec['name']}: {type(exc).__name__}: {str(exc)[:200]}", file=sys.stderr)
    return out


def same(answer: str, run: dict[str, Any], other: dict[str, Any]) -> bool:
    """Whether what the address gave is what the page showed: its rows, in its order."""
    return bool(match(rows_of(run["output"]) or [], json.loads(answer), run["text"], rows_of(other["output"])))


def expected(spec: dict[str, Any], calls: list[dict[str, Any]], answers: list[str]) -> bool:
    """Whether the answers pass the tool's own tests, those that set nothing up first."""
    for case in spec.get("tests") or []:
        args = {a["name"]: a["value"] for a in case.get("args") or []}
        want = case.get("expect_contains")
        if case.get("setup") or not want or args not in calls:
            continue
        if fold(want) not in fold(answers[calls.index(args)]):
            return False
    return True


async def find_direct(app: dict[str, Any], tools: list[Any], sandbox_url: str) -> dict[str, dict[str, Any]]:
    """{tool: its address} for the tools that have one. Never raises: they all work without."""
    specs = [t.model_dump() for t in tools]
    specs = [s for s in specs if calls_of(s)]
    if not specs:
        return {}
    env = {**os.environ, "NIGHTSKILL_SANDBOX_URL": sandbox_url, "NIGHTSKILL_POLICY": "off", "NIGHTSKILL_NO_FAILURE_LOG": "1"}
    try:
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "nightskill.generation.direct", env=env,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        try:
            out, err = await asyncio.wait_for(proc.communicate(json.dumps({"app": app, "specs": specs}).encode()), SECONDS + 45)
        except TimeoutError:
            proc.kill()
            raise
        lines = out.decode(errors="ignore").strip().splitlines()
        if not lines:
            raise RuntimeError(err.decode(errors="ignore")[-300:])
        found = json.loads(lines[-1])
    except Exception as exc:  # noqa: BLE001
        log.warning("direct_failed", error=str(exc)[:300])
        return {}
    log.info("direct_done", tools=sorted(found), looked=len(specs))
    return found


if __name__ == "__main__":
    asked = json.loads(sys.stdin.read())
    print(json.dumps(look(asked["app"], asked["specs"])))
