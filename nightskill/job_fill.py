"""How a saved job fills an argument from what an earlier step read, without a model.

An agent read a report in one app and typed a table into another one. The table is text that the model wrote: the same
rows, `-10 078,22 EUR` as `10078.22`, a header line above them. `link()` finds out how each argument follows from the results
before it, and `fill()` makes it again from new results. A link is kept only when it gives the recorded argument again,
character for character; everything else stays the text it was, and `link()` says so when that text holds data.

A filled argument is {"text": "Category\\tSpent\\n{rows}", "fill": {"rows": {...}}}. What a slot can be:

    {"input": "month"}                                  a value of the job, given at each run
    {"from": 1, "row": "{category}\\t{expense}", ...}    a line for each record that step 1 read
    {"from": 1, "sum": "expense", ...}                  the sum of a column of them
    {"from": 1, "field": "expense", "at": 0}            one value: of the first record (-1: the last), or of the record
                                                        where a field has a value ({"category": "Total"}). With
                                                        "alone": of the only record there is
    {"end_of": "2.table_text", "add": -1}               the sheet row in which the table that step 2 wrote ends

The first two "from" kinds can choose records with `without`, `only`, `sort` and `first`. `numbers` and `number` say how
a number is read and written.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from itertools import product
from typing import Any

MOST = 500  # records that are looked at
Record = dict[str, str]


class FillError(ValueError):
    """What an earlier step read does not have what this argument is made of."""


# what a step read ------------------------------------------------------------------------------------------------


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return re.sub(r"\s*[\t\r\n]\s*", " ", str(value)).strip()


def records(result: str) -> tuple[list[Record], bool]:
    """(records, whether it is a list) of a tool's result: the rows of a table, the entries of a list, or the one thing
    it says."""
    text = result.strip()
    try:
        data, _ = json.JSONDecoder().raw_decode(text)  # the note about a written file may follow
    except ValueError:
        return [{"value": _text(text)}], False
    if isinstance(data, dict):
        lists = [v for v in data.values() if isinstance(v, list)]
        if len(data) == 1 and lists:
            data = lists[0]
        else:
            return [{str(k): _text(v) for k, v in data.items() if not isinstance(v, (dict, list))}], False
    if not isinstance(data, list):
        return [{"value": _text(data)}], False
    return [{str(k): _text(v) for k, v in r.items() if not isinstance(v, (dict, list))} if isinstance(r, dict)
            else {"value": _text(r)} for r in data], True


# numbers ---------------------------------------------------------------------------------------------------------

SPACES = " \u00a0\u202f"
# A number in a text: not a part of a word, a date, a time or a path.
NUMBER = re.compile(rf"(?<![\w.,])(?<!\d[/:-])[-\u2212]?(?:\d{{1,3}}(?:[{SPACES}.,']\d{{3}})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)(?![\w/:]|[.,-]\d)")
# A whole value that is one: with a currency or a unit around it.
UNIT = r"(?:[^\W\d_]{0,4}(?:[^\w\s()\-\u2212]|\s))?"  # "$", "R$", "EUR ", but not the INV of INV20
VALUE = re.compile(rf"(\()?\s*{UNIT}\s*([-\u2212])?\s*{UNIT}\s*(\d[\d{SPACES}.,']*?)\s*[^\d\s()]{{0,4}}\s*\)?")


def read_number(value: str, mark: str) -> Decimal | None:
    """The number `value` shows when `mark` is its decimal mark, None when it does not show one that way."""
    m = VALUE.fullmatch(value.strip())
    if not m:
        return None
    whole, dot, rest = m[3].partition(mark)
    if dot and not rest.isdigit() or not re.fullmatch(r"\d+|\d{1,3}(?:\D\d{3})+", whole):
        return None
    n = Decimal(re.sub(r"\D", "", whole) + (f".{rest}" if dot else ""))
    return -n if m[1] or m[2] else n


def write_number(n: Decimal, how: dict[str, Any]) -> str:
    n = {"flip": -n, "abs": abs(n)}.get(how.get("sign", "keep"), n)
    places = how.get("decimals")
    if places is not None:
        n = n.quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP)
    else:
        n = n.normalize()
    whole, _, rest = f"{abs(n):f}".partition(".")
    if group := how.get("group", ""):
        whole = re.sub(r"(?<=\d)(?=(\d{3})+$)", lambda _: group, whole)
    return ("-" if n < 0 else "") + whole + (how.get("mark", ".") + rest if rest else "")


def shown_number(value: str, how: dict[str, Any]) -> str:
    if not value:
        return ""  # an empty cell stays one
    n = read_number(value, how["read"])
    if n is None:
        raise FillError(f"{value!r} is not a number")
    return write_number(n, how)


def _marks(recs: list[Record]) -> list[str]:
    """The decimal marks the values may have, the likeliest first."""
    ends = [m[1] for r in recs for v in r.values() if (m := re.search(r"([.,])\d{1,2}(?!\d)\D*$", v)) and VALUE.fullmatch(v)]
    return [",", "."] if ends.count(",") > ends.count(".") else [".", ","]


def _ways(token: str, value: str, marks: list[str]) -> Iterator[dict[str, Any]]:
    """The ways to read `value` and write it as `token`, the likeliest first."""
    for read in marks:
        n = read_number(value, read)
        if n is None:
            continue
        exact = -(n.normalize().as_tuple().exponent) if n % 1 else 0
        shown = m[1] if (m := re.search(r"[.,](\d+)$", token)) else ""
        # 405 of 405,00: all the decimals there are. 405.00: always two.
        for places in ([None] if not shown else []) + [len(shown)] + ([None] if shown and len(shown) == exact else []) + [0]:
            for sign in ("keep", "flip", "abs"):
                for group, mark in product(("", ",", ".", " ", "\u00a0", "'"), (".", ",")):
                    if group == mark:
                        continue
                    how = {"read": read, "sign": sign, "decimals": places, "group": group, "mark": mark}
                    if write_number(n, how) == token:
                        yield how


def _formats(name: str, recs: list[Record], text: str, marks: list[str]) -> list[dict[str, Any]]:
    """How the numbers of a column were written into `text`: the ways that explain the most of them."""
    tokens = list(dict.fromkeys(NUMBER.findall(text)))
    found: dict[tuple[str, ...], tuple[int, dict[str, Any]]] = {}
    ways: dict[str, dict[str, Any]] = {}
    for r in recs[:50]:
        value = r.get(name, "")
        for t in tokens[:200] if value else []:
            if abs((read_number(t, ".") or read_number(t, ",") or Decimal(0))) or t.strip("0.,") == "":
                for how in _ways(t, value, marks):
                    ways.setdefault(json.dumps(how, sort_keys=True), how)
    has = set(tokens)
    for how in ways.values():
        try:
            out = tuple(shown_number(r.get(name, ""), how) for r in recs)
        except FillError:
            continue
        hits = len(has.intersection(out))
        if hits and out not in found:
            found[out] = (hits, how)
    best = sorted(found.values(), key=lambda x: -x[0])  # stable: the likeliest way first
    return [how for hits, how in best if hits == best[0][0]][:3]


# the records that are meant ----------------------------------------------------------------------------------------


def _name_field(recs: list[Record]) -> str:
    """The field that names a record: the first one with text in it that is not a number."""
    for name in recs[0] if recs else {}:
        values = [r.get(name, "") for r in recs]
        if all(values) and any(read_number(v, ".") is None and read_number(v, ",") is None for v in values):
            return name
    return ""


def _total_rows(recs: list[Record], marks: list[str]) -> list[int]:
    """The records that are the sum of the others."""
    if len(recs) < 3:
        return []
    for name in recs[0]:
        for mark in marks:
            values = [read_number(r.get(name, "") or "0", mark) for r in recs]
            if None in values or not any(values):
                continue
            for i in (len(recs) - 1, 0):
                if values[i] and values[i] * 2 == sum(values) and sum(1 for v in values if v) > 2:
                    return [i]
    return []


def choose(recs: list[Record], how: dict[str, Any]) -> list[Record]:
    """The records that a slot means, in its order."""
    out = [r for r in recs if not any(r.get(f) in values for f, values in (how.get("without") or {}).items())
           and all(r.get(f) == v for f, v in (how.get("only") or {}).items())]
    if sort := how.get("sort"):
        numbers = [read_number(r.get(sort["by"], ""), sort["read"]) if sort.get("read") else None for r in out]
        if sort.get("read"):
            keyed = [(n is not None, n or Decimal(0)) for n in numbers]
        else:
            keyed = [(True, r.get(sort["by"], "").casefold()) for r in out]
        order = sorted(range(len(out)), key=lambda i: keyed[i], reverse=bool(sort.get("desc")))
        out = [out[i] for i in order]
    return out[: how["first"]] if how.get("first") else out


def _choices(recs: list[Record], marks: list[str]) -> Iterator[dict[str, Any]]:
    """The ways to choose records, the simplest first."""
    name, totals = _name_field(recs), _total_rows(recs, marks)
    filters: list[dict[str, Any]] = [{}]
    if name and totals:
        filters.append({"without": {name: [recs[i][name] for i in totals]}})
    for f in recs[0]:
        values = list(dict.fromkeys(r.get(f, "") for r in recs))
        if 1 < len(values) <= 20 and len(values) < len(recs):
            filters += [{"only": {f: v}} for v in values if v]
    sorts: list[dict[str, Any]] = [{}]
    for f in recs[0]:
        for mark in marks:
            if sum(read_number(r.get(f, ""), mark) is not None for r in recs) > len(recs) / 2:
                sorts += [{"sort": {"by": f, "read": mark, "desc": desc}} for desc in (True, False)]
                break
        else:
            sorts += [{"sort": {"by": f, "desc": desc}} for desc in (False, True)]
    for s, f in product(sorts, filters):
        yield {**f, **s}


def _chosen(recs: list[Record], used: list[int], marks: list[str]) -> dict[str, Any] | None:
    """How `used` (positions, in the order of the text) were chosen, None when no rule gives just them."""
    want = [id(recs[i]) for i in used]
    ways = list(_choices(recs, marks))
    for how in ways:
        if [id(r) for r in choose(recs, how)] == want:
            return how
    for how in sorted(ways, key=lambda w: "without" not in w):  # the first three of a report are never its total
        if len(want) < len(recs) and [id(r) for r in choose(recs, how)][: len(want)] == want:
            return {**how, "first": len(want)}
    return None


# rows --------------------------------------------------------------------------------------------------------------


SLOT = re.compile(r"\{([^{}]+)\}")


def _row(template: str, numbers: dict[str, Any], rec: Record) -> str:
    def value(m: re.Match[str]) -> str:
        name = m[1]
        if name not in rec:
            raise FillError(f"it no longer has {name!r}")
        return shown_number(rec[name], numbers[name]) if name in numbers else rec[name]

    return SLOT.sub(value, template)


def _spans(line: str, rec: Record, formats: dict[str, list[dict[str, Any]]]) -> list[tuple[int, int, list[tuple[str, Any]]]]:
    """Where the values of a record stand in a line: (start, end, [(field, its number format or None)])."""
    at: dict[tuple[int, int], list[tuple[str, Any]]] = {}
    for name, value in rec.items():
        if SLOT.search(f"{{{name}}}") is None:
            continue
        ways: list[Any] = [None, *formats.get(name, [])]
        for how in ways:
            try:
                shown = value if how is None else shown_number(value, how)
            except FillError:
                continue
            if not shown:
                continue
            for m in re.finditer(rf"(?<!\w){re.escape(shown)}(?!\w)", line):
                at.setdefault(m.span(), []).append((name, how))
                break
    out: list[tuple[int, int, list[tuple[str, Any]]]] = []
    for (a, b), names in sorted(at.items(), key=lambda x: x[0][0] - x[0][1]):  # the longest first
        if all(b <= c or a >= d for c, d, _ in out):
            out.append((a, b, names))
    return sorted(out, key=lambda x: x[0])


def _templates(line: str, rec: Record, formats: dict[str, list[dict[str, Any]]]) -> Iterator[tuple[str, dict[str, Any]]]:
    spans = _spans(line, rec, formats)
    if not any(b - a >= 2 for a, b, _ in spans) or "{" in line:
        return
    for i, picked in enumerate(product(*(names for _, _, names in spans))):
        if i >= 48:
            return
        out, end, numbers = "", 0, {}
        for (a, b, _), (name, how) in zip(spans, picked):
            if how is not None:
                if numbers.setdefault(name, how) != how:
                    break
            out, end = out + line[end:a] + f"{{{name}}}", b
        else:
            yield out + line[end:], numbers


def _run_of(lines: list[str], outs: list[str | None]) -> tuple[int, int, list[int]]:
    """The longest run of lines that are records: (start, end, the record of each)."""
    places: dict[str, list[int]] = {}
    for i, out in enumerate(outs):
        if out:
            places.setdefault(out, []).append(i)
    best: tuple[int, int, list[int]] = (0, 0, [])
    a = 0
    while a < len(lines):
        left = {k: list(v) for k, v in places.items()}
        used: list[int] = []
        while a + len(used) < len(lines) and left.get(lines[a + len(used)]):
            here = left[lines[a + len(used)]]
            used.append(here.pop(0))
        if len(used) > len(best[2]):
            best = (a, a + len(used), used)
        a += len(used) or 1
    return best


@dataclass
class Rows:
    slot: dict[str, Any]
    head: str
    foot: str
    head_lines: int
    foot_lines: int
    totals: bool  # whether its last line is a sum of the lines before


def find_rows(text: str, recs: list[Record], step: int) -> Rows | None:
    """The part of `text` that has a line for each record of a list, or None."""
    recs = recs[:MOST]
    if len(recs) < 2:
        return None
    marks = _marks(recs)
    names = list(dict.fromkeys(n for r in recs for n in r))
    formats = {n: _formats(n, recs, text, marks) for n in names}
    joins = ["\n"] if "\n" in text.strip("\n") else [j for j in ("\t", " | ", "; ", ", ", ";", ",") if j in text]
    for join in joins:
        lines = text.split(join)
        best: tuple[int, int, list[int]] = (0, 0, [])
        kept: tuple[str, dict[str, Any]] | None = None
        tried: set[str] = set()
        for line, rec in product(lines[:6], recs):
            for template, numbers in _templates(line, rec, formats):
                key = json.dumps([template, numbers], sort_keys=True)
                if key in tried:
                    continue
                tried.add(key)
                outs: list[str | None] = []
                for r in recs:
                    try:
                        outs.append(_row(template, numbers, r))
                    except FillError:
                        outs.append(None)
                found = _run_of(lines, outs)
                if len(found[2]) > len(best[2]):
                    best, kept = found, (template, numbers)
            if len(best[2]) >= len(lines) - 1:
                break
        a, b, used = best
        if kept is None or len(used) < 2:
            continue
        how = _chosen(recs, used, marks)
        if how is None:
            continue
        slot = {"from": step, "row": kept[0], **({"join": join} if join != "\n" else {}),
                **({"numbers": kept[1]} if kept[1] else {}), **how}
        return Rows(slot, "".join(x + join for x in lines[:a]), "".join(join + x for x in lines[b:]), a, len(lines) - b,
                    used[-1] in _total_rows(recs, marks))
    return None


# finding the links -------------------------------------------------------------------------------------------------

CELL = re.compile(r"\$?([A-Z]{1,3})\$?(\d{1,7})")
RANGE = re.compile(rf"(?<![\w$]){CELL.pattern}:{CELL.pattern}(?!\w)")


def _column(letters: str) -> int:
    n = 0
    for c in letters:
        n = 26 * n + ord(c) - 64
    return n


@dataclass
class Table:
    """A table whose length follows what a step read, and where it stands in the sheet."""

    where: str  # "2.table_text"
    top: int
    left: int
    lines: int
    columns: int
    head: int
    foot: int  # lines below the records, and a line of totals


@dataclass
class Links:
    """What the steps before gave, while the steps of a job are linked one after the other."""

    inputs: dict[str, str] = field(default_factory=dict)
    seen: list[tuple[int, list[Record], bool]] = field(default_factory=list)
    typed: list[set[str]] = field(default_factory=list)  # what the arguments of each step had in them
    tables: list[Table] = field(default_factory=list)


def _tokens(text: str) -> set[str]:
    return {t.lstrip("-\u2212") for t in NUMBER.findall(text)}


def _telling(token: str) -> bool:
    """Whether a number says enough to be sure where it comes from: not a 3, not a year."""
    digits = re.sub(r"\D", "", token)
    return len(digits) >= 3 and not (re.fullmatch(r"(19|20)\d\d", token) is not None)


def _name(base: str, taken: dict[str, Any], text: str) -> str:
    name, i = base, 2
    while name in taken or f"{{{name}}}" in text:
        name, i = f"{base}{i}", i + 1
    return name


class _Marked:
    """A text with slots in it, each a private character until the end, so that what is found later cannot touch it."""

    def __init__(self, text: str) -> None:
        self.text, self.slots, self.whole = text, [], text

    def put(self, a: int, b: int, base: str, slot: dict[str, Any]) -> None:
        self.text = self.text[:a] + chr(0xE000 + len(self.slots)) + self.text[b:]
        self.slots.append((base, slot))

    def done(self) -> Any:
        if not self.slots:
            return self.whole
        fill_: dict[str, Any] = {}
        text = self.text
        for i, (base, slot) in enumerate(self.slots):
            same = next((n for n, s in fill_.items() if s == slot), None)
            name = same or _name(base, fill_, self.whole)
            fill_[name] = slot
            text = text.replace(chr(0xE000 + i), f"{{{name}}}")
        return {"text": text, "fill": fill_}


def _one_value(token: str, links: Links, text: str) -> tuple[str, dict[str, Any]] | None:
    """The slot for a number that stands alone in a text."""
    for step, recs, many in links.seen:
        if not recs or len(recs) > MOST or any(token.lstrip("-") in typed for typed in links.typed[:step]):
            continue  # an argument had it before: the result only shows it again
        marks, name = _marks(recs), _name_field(recs)
        for i, r in enumerate(recs):
            for f, value in r.items():
                how = None if value == token else next(_ways(token, value, marks), None) if value else None
                if how is None and value != token:
                    continue
                number = {"number": how} if how else {}
                if not many:
                    return f, {"from": step, "field": f, **number}
                if len(recs) == 1:
                    return f, {"from": step, "field": f, "at": 0, "alone": True, **number}
                if not name or [x.get(name) for x in recs].count(r.get(name)) > 1:
                    continue
                totals = _total_rows(recs, marks)
                first = i == 0 and r[name] in text and 0 not in totals and _falling(recs, f, marks) and \
                    not any(x[name] in text for j, x in enumerate(recs) if j and j not in totals)
                return f, {"from": step, "field": f, "at": 0 if first else {name: r[name]}, **number}
        for f in recs[0] if many else {}:
            how = next(iter(_formats_of_sum(token, f, recs, marks)), None)
            if how:
                return "total", {"from": step, "sum": f, "number": how}
    return None


def _falling(recs: list[Record], name: str, marks: list[str]) -> bool:
    """Whether the records come with the biggest first: then the first one was meant for being the biggest."""
    rows = [r for i, r in enumerate(recs) if i not in _total_rows(recs, marks)]
    for mark in marks:
        n = [read_number(r.get(name, ""), mark) for r in rows]
        if None not in n and len(n) > 1:
            return [abs(x) for x in n] == sorted((abs(x) for x in n), reverse=True)
    return False


def _formats_of_sum(token: str, name: str, recs: list[Record], marks: list[str]) -> Iterator[dict[str, Any]]:
    for mark in marks:
        n = [read_number(r.get(name, "") or "0", mark) for r in recs]
        if len(n) > 1 and None not in n and any(n):
            ways = _ways(token, f"{sum(n):f}", ["."])
            if len({x.as_tuple().exponent for x in n}) > 1:  # 12.5 and 8: the sum has the decimals it needs, too
                ways = iter(sorted(ways, key=lambda w: w["decimals"] is not None))
            for how in ways:
                yield {**how, "read": mark}


def _link_numbers(m: _Marked, links: Links) -> None:
    done = 0
    while found := next((x for x in NUMBER.finditer(m.text, done) if _telling(x[0])), None):
        slot = _one_value(found[0], links, m.text)
        if slot is None:
            done = found.end()
            continue
        m.put(found.start(), found.end(), *slot)
        if slot[1].get("at") == 0:  # "Bills 10078.22": the name of the biggest goes with its number
            recs = next(r for s, r, _ in links.seen if s == slot[1]["from"])
            name = _name_field(recs)
            if (at := m.text.find(recs[0][name])) >= 0:
                m.put(at, at + len(recs[0][name]), name, {"from": slot[1]["from"], "field": name, "at": 0})
        done = 0


def _link_cells(m: _Marked, links: Links) -> None:
    """A range that ended with a table ends with it again, however long the table is then."""
    if not links.tables:
        return
    done = 0
    while found := RANGE.search(m.text, done):
        done = found.end()
        for t in reversed(links.tables):
            first, last, bottom = int(found[2]), int(found[4]), t.top + t.lines - 1
            if t.left <= _column(found[1]) <= _column(found[3]) < t.left + t.columns and t.top <= first <= t.top + t.head \
                    and 0 <= bottom - last <= t.foot:
                m.put(found.start(4), found.end(4), "end", {"end_of": t.where, **({"add": last - bottom} if last != bottom else {})})
                done = 0
                break
    if one := CELL.fullmatch(m.text):
        for t in reversed(links.tables):
            row, bottom = int(one[2]), t.top + t.lines - 1
            if t.left <= _column(one[1]) < t.left + t.columns and bottom - t.foot < row <= bottom + 2 and row > t.top + t.head:
                m.put(one.start(2), one.end(2), "end", {"end_of": t.where, **({"add": row - bottom} if row != bottom else {})})
                break


def _link_texts(m: _Marked, links: Links) -> None:
    """The texts of the one thing that a step read, inside a longer text: "Product: Punch cards" on the slide of an order.
    A short one ("New", "10") counts where its field's name stands before it, or where nothing else stands beside it."""
    for step, recs, many in links.seen:
        if len(recs) != 1:
            continue
        for f, value in sorted(recs[0].items(), key=lambda x: -len(x[1])):
            if not value or any(value in t for typed in links.typed[:step] for t in typed):
                continue  # an argument had it before: the result only shows it again
            slot = {"from": step, "field": f, **({"at": 0, "alone": True} if many else {})}
            named = rf"(?i:(?<!\w){re.escape(f.replace('_', ' '))})\s?[:=|\t-]?\s*(?P<v>{re.escape(value)})(?!\w|[.,]\d)"
            while found := re.search(named, m.text):
                m.put(*found.span("v"), f, slot)
            if VALUE.fullmatch(value):  # a number in a cell of its own: 25 for 25.00
                for cell in reversed(list(re.finditer(r"[^\t\n|]+", m.text))):
                    shown = cell[0].strip()
                    if len(re.sub(r"\D", "", shown)) >= 2 and NUMBER.fullmatch(shown) and \
                            (how := next(_ways(shown, value, _marks(recs)), None)):
                        at = cell.start() + cell[0].index(shown)
                        m.put(at, at + len(shown), f, {**slot, "number": how})
                continue
            free = re.escape(value) + (r"(?!\w)" if len(value) >= 5 else r"(?=\s*(?:$|[\n\t|;,)]))")
            before = r"(?<!\w)" if len(value) >= 5 else r"(?:^|[\n\t|:;,(])\s?"
            while len(value) > 1 and (found := re.search(f"{before}(?P<v>{free})", m.text)):
                m.put(*found.span("v"), f, slot)


def _link_inputs(m: _Marked, links: Links) -> None:
    for name, value in links.inputs.items():
        while value and (found := re.search(rf"(?<!\w){re.escape(value)}(?!\w)", m.text)):
            m.put(found.start(), found.end(), name, {"input": name})


def link(step: int, spec: dict[str, Any], args: dict[str, Any], links: Links) -> tuple[dict[str, Any], list[str]]:
    """({argument: its text, or how it is filled}, what a person should know) for the call of a step."""
    options = {p["name"] for p in spec.get("params") or [] if p.get("options")}
    out: dict[str, Any] = {}
    notes: list[str] = []
    corner = next((c for v in args.values() if (c := CELL.fullmatch(str(v)))), None)
    for name, value in args.items():
        text = _text(value) if isinstance(value, bool) else str(value)
        m = _Marked(text)
        table = None
        if not isinstance(value, bool) and name not in options and not re.search("[\ue000-\uf8ff]", text):
            for source, recs, many in links.seen:
                rows = find_rows(text, recs, source) if many and not _typed_before(recs, links, source) else None
                if rows is None:
                    continue
                m.put(len(rows.head), len(text) - len(rows.foot), "rows", rows.slot)
                if "join" not in rows.slot:
                    line = text[len(rows.head):].split("\n", 1)[0]
                    table = Table(f"{step}.{name}", int(corner[2]) if corner else 1, _column(corner[1]) if corner else 1,
                                  text.count("\n") + 1, line.count("\t") + 1, rows.head_lines, rows.foot_lines + rows.totals)
                break
            _link_inputs(m, links)
            _link_texts(m, links)
            _link_numbers(m, links)
            _link_cells(m, links)
            if not m.slots:
                _link_whole(m, links, notes, f"step {step}, {name}")
        elif name in options:
            _link_inputs(m, links)
        named = {json.dumps(s["at"]) for _, s in m.slots if isinstance(s.get("at"), dict)}
        if len(named) >= 3 and not any("row" in s for _, s in m.slots):
            notes.append(f"step {step}, {name}: how its rows were chosen is not clear. Every run writes these {len(named)} with their new "
                         "numbers, and none that is new")
        made = m.done()
        if isinstance(made, dict):
            try:
                again = fill(made, {s: r for s, r, _ in links.seen}, {t.where: t.top + t.lines - 1 for t in links.tables}, links.inputs)
            except FillError:
                again = None
            if again != text:
                made, table = text, None
        out[name] = value if made == text else made
        left = made["text"] if isinstance(made, dict) else text
        if stale := [t for t in NUMBER.findall(left) if _telling(t) and _read_before(t, links)]:
            notes.append(f"step {step}, {name}: {', '.join(stale[:3])} came from an earlier step, but how is not clear. It stays "
                         "as it is now in every run")
        elif picked := _picked(left, made, links) if left != text or len(text) > 60 or "\n" in text else None:
            notes.append(f"step {step}, {name}: {picked[1]!r} was picked from what step {picked[0]} read. It stays {picked[1]!r} in every run")
        if table is not None:
            links.tables.append(table)
    links.typed.append({t for v in args.values() for t in _tokens(str(v))} | {str(v) for v in args.values()})
    return out, notes


def _picked(left: str, made: Any, links: Links) -> tuple[int, str] | None:
    """The name of one record of a list that stands in a text and is not made again: (step, name)."""
    follows = {s.get("from") for s in made["fill"].values()} if isinstance(made, dict) else set()
    for step, recs, many in links.seen:
        name = _name_field(recs) if many and 1 < len(recs) <= MOST and step not in follows else ""
        for r in recs if name else []:
            value = r[name]
            if len(value) >= 5 and re.search(rf"(?<!\w){re.escape(value)}(?!\w)", left) and \
                    not any(value in t for typed in links.typed[:step] for t in typed):
                return step, value
    return None


def _typed_before(recs: list[Record], links: Links, step: int) -> bool:
    """Whether the step only showed again what it was given: a table that was typed in."""
    typed = {t for one in links.typed[:step] for t in one}
    values = {v for r in recs for v in r.values() if _telling(v)}
    return bool(values) and values <= typed


def _read_before(token: str, links: Links) -> bool:
    for step, recs, _ in links.seen:
        if any(token.lstrip("-") in typed for typed in links.typed[:step]):
            return False
        marks = _marks(recs)
        if any(v and next(_ways(token, v, marks), None) for r in recs[:MOST] for v in r.values()):
            return True
    return False


def _link_whole(m: _Marked, links: Links, notes: list[str], where: str) -> None:
    """An argument that is a text an earlier step read: a name, a number, an address."""
    if len(m.text) < 2 or NUMBER.fullmatch(m.text):
        return
    for step, recs, many in links.seen:
        if any(m.text in typed for typed in links.typed[:step]):
            return
        for i, r in enumerate(recs):
            for f, value in r.items():
                if value != m.text:
                    continue
                if many and len(recs) > 1:  # why this one of them, only the model knew
                    notes.append(f"{where}: {value!r} was picked from what step {step} read (its row {i + 1}). It stays {value!r} in "
                                 "every run")
                else:
                    m.put(0, len(m.text), f, {"from": step, "field": f, **({"at": 0, "alone": True} if many else {})})
                return


# filling -----------------------------------------------------------------------------------------------------------


def _slot(slot: dict[str, Any], seen: dict[int, list[Record]], ends: dict[str, int], inputs: dict[str, str]) -> str:
    if "input" in slot:
        return inputs[slot["input"]]
    if "end_of" in slot:
        return str(ends[slot["end_of"]] + slot.get("add", 0))
    recs = seen[slot["from"]]
    try:
        if "row" in slot:
            rows = choose(recs, slot)
            if not rows:
                raise FillError("it found no rows")
            return slot.get("join", "\n").join(_row(slot["row"], slot.get("numbers") or {}, r) for r in rows)
        if "sum" in slot:
            how, total = slot["number"], Decimal(0)
            for r in choose(recs, slot):
                if slot["sum"] not in r:
                    raise FillError(f"it no longer has {slot['sum']!r}")
                n = read_number(r[slot["sum"]] or "0", how["read"])
                if n is None:
                    raise FillError(f"{r[slot['sum']]!r} is not a number")
                total += n
            return write_number(total, how)
        at = slot.get("at", 0)
        if slot.get("alone") and len(recs) != 1:
            raise FillError(f"it has {len(recs) or 'no'} rows now, and not one")
        found = [r for r in recs if all(r.get(f) == v for f, v in at.items())] if isinstance(at, dict) else recs[at:][:1]
        if not found:
            raise FillError("it has no " + (", ".join(f"{f} {v!r}" for f, v in at.items()) if isinstance(at, dict) else "rows"))
        if slot["field"] not in found[0]:
            raise FillError(f"it no longer has {slot['field']!r}")
        value = found[0][slot["field"]]
        return shown_number(value, slot["number"]) if slot.get("number") else value
    except FillError as exc:
        raise FillError(f"what step {slot['from']} read cannot be used here: {exc}") from None


def fill(value: Any, seen: dict[int, list[Record]], ends: dict[str, int], inputs: dict[str, str]) -> Any:
    """The argument as it is in this run."""
    if not isinstance(value, dict):
        return value
    slots = value["fill"]
    return SLOT.sub(lambda m: _slot(slots[m[1]], seen, ends, inputs) if m[1] in slots else m[0], value["text"])


def table_end(args: dict[str, Any], name: str) -> int:
    """The sheet row in which the table in argument `name` ends."""
    corner = next((c for v in args.values() if (c := CELL.fullmatch(str(v)))), None)
    return (int(corner[2]) if corner else 1) + str(args[name]).count("\n")


# in words ----------------------------------------------------------------------------------------------------------


def told(value: dict[str, Any]) -> list[str]:
    """What a filled argument is made of, for a person."""
    out = []
    for name, slot in value["fill"].items():
        if "input" in slot:
            continue
        if "end_of" in slot:
            step, arg = slot["end_of"].split(".", 1)
            add = slot.get("add", 0)
            out.append(f"{{{name}}}: the row where {arg} of step {step} ends" + (f" {'+' if add > 0 else '-'} {abs(add)}" if add else ""))
            continue
        some = [f"{f} is {v}" for f, v in (slot.get("only") or {}).items()] + \
               [f"without {', '.join(v)}" for v in (slot.get("without") or {}).values()]
        if sort := slot.get("sort"):
            some.append(f"by {sort['by']}, {'biggest' if sort.get('desc') else 'smallest'} first" if sort.get("read")
                        else f"by {sort['by']}{', backwards' if sort.get('desc') else ''}")
        if slot.get("first"):
            some.append(f"the first {slot['first']}")
        which = f" ({'; '.join(some)})" if some else ""
        if "row" in slot:
            row = SLOT.sub(lambda m: m[1], slot["row"]).replace("\t", " | ")
            out.append(f"{{{name}}}: every row that step {slot['from']} reads{which}: {row}")
        elif "sum" in slot:
            out.append(f"{{{name}}}: the sum of {slot['sum']} in step {slot['from']}{which}")
        else:
            at = slot.get("at")
            whose = "" if at is None or slot.get("alone") else " of the first row" if at == 0 else " of the last row" if at == -1 else \
                " of " + ", ".join(map(str, at.values()))
            out.append(f"{{{name}}}: {slot['field']}{whose}, as step {slot['from']} reads it")
    return out
