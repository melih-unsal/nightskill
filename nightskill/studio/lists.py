"""Which row of one list belongs to which row of another: tracking numbers and orders, new prices and products, hours and people, payments and invoices.

Only rules, no model: nothing leaves the computer. The columns that both lists share are found by their names and by what is in them. `sure` is what a number,
an email, a phone or a whole name says when only one row has it and nothing else speaks against it. All else is shown to a person. What comes out is a table,
and a flow enters it like any other. Payments have rules of their own (match.py): one can be a part of an invoice, or for several."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from nightskill import table_run as T
from nightskill.studio import columns as C
from nightskill.studio import home
from nightskill.studio import match as M

WHO = frozenset("name surname customer company product email phone title address".split())  # what these columns say is who or what a row is
MONEY = frozenset("price amount quantity tax stock size".split())
CODES = frozenset("code invoice order siparis bestellung pedido id nr reference ref barcode barkod ean isbn tracking".split()) | {"no", "number", "numara", "numarasi"}
INVOICE = re.compile(r"\b(?:invoices?|fatura\w*|rechnung\w*|factur\w*)\b|\b(?:open|due|residual|outstanding|kalan|offen)\b.*\b(?:amount|balance|tutar|betrag)|\b(?:amount|balance)\b.*\b(?:due|open)\b")
OLD = re.compile(r"\b(?:old|previous|current|before|eski|mevcut|onceki|alt|alter|altes|bisher\w*|ancien\w*|anterior)\b")
MONTHS = frozenset(T.fold(m) for m in ("january february march april may june july august september october november december jan feb mar apr jun jul aug sep sept oct nov dec "
                                      "ocak subat mart nisan mayis haziran temmuz agustos eylul ekim kasim aralik januar februar marz mai juni juli oktober dezember").split())
STRANGE, CLOSE = 0.2, 1.25  # more than this part of a list. Two factors are the same up to this: packs of twelve whose prices also went up a little
KEYS, TELL, MANY = ("code", "inside", "email", "phone", "link"), 6, 200
JUMP = 40  # per cent more or less, and a person looks at the new price: a comma at the wrong place, or the price of a whole pack


@dataclass
class Pair:
    """Two columns that say the same. `kind`: a key, a name, or something that only helps to choose. `against`: another value there speaks against a row."""
    a: str
    b: str
    kind: str
    against: bool = False


@dataclass
class Row:
    row: int
    key: str
    sure: bool = False
    pays: list[int] = field(default_factory=list)
    others: list[list[int]] = field(default_factory=list)
    why: str = ""
    same: list[str] = field(default_factory=list)
    differs: list[str] = field(default_factory=list)
    times: dict[str, float] = field(default_factory=dict)  # {column: the new value is so many times the one now}, for a big change
    learned: dict[str, str] = field(default_factory=dict)  # the choice of a person that says so: which list and row it was, and when


def _tokens(text: str) -> tuple[str, ...]:
    """The words of a name. Their order does not matter ("Park, Ada"), but with a number among them it does ("2 tables 4 chairs")."""
    all_ = re.findall(r"\d+|[^\W\d_]+", T.fold(text))
    return tuple(all_ if any(w.isdigit() for w in all_) else sorted(all_))


def _core(text: str) -> tuple[str, ...]:
    all_ = _tokens(text)
    return tuple(w for w in all_ if w not in M.FIRM) or all_


def _chunks(text: str) -> tuple[str, ...]:
    """INV/2026/00032 is also inv-2026-32."""
    return tuple(w.lstrip("0") or "0" if w.isdigit() else w for w in re.findall(r"\d+|[^\W\d_]+", T.fold(text)))


def _key(kind: str, text: str) -> Any:
    text = text.strip()
    if not text:
        return None
    if kind == "inside":
        return _chunks(text) or None
    if kind == "code":  # AB-CD-0012 is also ABCD12
        return re.sub(r"(?<=[^\W\d_])/(?=[^\W\d_])", "", "/".join(_chunks(text))) or None
    if kind == "phone":
        digits = re.sub(r"\D", "", text)
        return digits[-9:] if len(digits) >= 7 else None
    if kind == "name":
        return _core(text) or None
    if kind == "link":
        return re.sub(r"^https?://(?:www\.)?|/+$", "", text.casefold())
    return T.fold(text)


def _less(word: str) -> set[str]:
    """The word, and the word without each of its letters: two that share one of these differ in one letter."""
    return {word} | ({word[:i] + word[i + 1:] for i in range(len(word))} if len(word) >= 4 and not word.isdigit() else set())


def _alike(a: tuple[str, ...], b: tuple[str, ...], letter: bool = False) -> float:
    """1 when the shorter name is in the longer one, also with a first letter alone or one wrong letter. Else how much of both is the same.
    `letter`: a first letter and nothing else is enough. It finds nobody, but it does not speak against anybody."""
    left, hits, whole = list(b), 0, 0
    for w in a:
        for v in left:
            if w == v or (len(w) == 1 or len(v) == 1) and not (w + v).isdigit() and w[0] == v[0] or _less(w) & _less(v):
                left.remove(v)
                hits += 1
                whole += min(len(w), len(v)) > 1
                break
    return 0 if not (whole or letter and hits) else 1 if hits == min(len(a), len(b)) else hits / (len(a) + len(b) - hits)


# Which columns -----------------------------------------------------------------------------------------------------------


def _own(column: str) -> bool:
    return C.PLUS in column


def _both(names: list[str], rows: list[dict[str, str]]) -> tuple[list[str], list[dict[str, str]]]:
    """With a name and a surname also as one."""
    more = C.pairs(names)
    return [*names, *more], C.joined(rows, more, names)


def _values(rows: list[dict[str, str]], column: str) -> list[str]:
    return [r[column] for r in rows if r[column].strip()]


def _coded(values: list[str]) -> bool:
    return bool(values) and sum(bool(re.search(r"\d", v)) and " " not in v.strip() for v in values) >= 0.9 * len(values)


def _pair(a: str, b: str, left: list[dict[str, str]], right: list[dict[str, str]], holds: tuple[dict[str, str], dict[str, str]], chosen: bool = False) -> tuple[float, Pair] | None:
    """How well two columns go together, and as what. A person can choose any two: then there is always an answer."""
    x, y, ka, kb = _values(left, a), _values(right, b), holds[0].get(a, ""), holds[1].get(b, "")
    if not x or not y:
        return None
    says = C.about(a) & C.about(b)
    named = 1.0 if C._plain(a) == C._plain(b) or C.about(a) == C.about(b) and says else 0.5 if says else 0.0

    def shared(kind: str, of: list[str] = x) -> float:
        there, mine = {_key(kind, v) for v in y} - {None}, {_key(kind, v) for v in of} - {None}
        return len(mine & there) / len(mine) if mine else 0
    head = C.about(a) | C.about(b)
    for kind in ("email", "link", "phone"):
        if ka == kb == kind or kind == "phone" and "phone" in C.about(a) & C.about(b):
            part = shared(kind)
            return (3 + named + part, Pair(a, b, kind)) if part >= 0.1 or named == 1 or chosen else None
    money = head & MONEY and not head & CODES or any(re.search(rf"[.,]\d{{1,2}}$|{C.MONEY}", v.strip()) for v in x[:C.LOOK] + y[:C.LOOK]) and ka == kb == "number"
    if _coded(x) and _coded(y) and not money and "date" not in (ka, kb):
        part, plain = shared("code"), ka == kb == "number"
        long = sorted(len(re.sub(r"\D", "", v)) for v in y)[len(y) // 2] >= 4 and len(set(y)) >= 0.9 * len(y)
        if chosen or named and (part or not plain) or part >= (0.5 if plain else 0.2) and (long or not plain):
            return 4 + named + part, Pair(a, b, "code")
    if ka == kb == "number" or ka == kb == "date":
        return (named, Pair(a, b, ka)) if named == 1 or chosen else None
    if _coded(y) and not _coded(x) and not money and kb != "date":  # the number of a record inside a longer text
        there = _Inside(y)
        part = sum(bool(there.of(v)) for v in x) / len(x)
        if part >= 0.2 or chosen and part:
            return 2 + part, Pair(a, b, "inside")
    if "number" in (ka, kb) or "date" in (ka, kb):
        return (0, Pair(a, b, "text")) if chosen else None
    part = shared("name")
    if not chosen and part < 0.2 and not (named and {w for v in x for w in _core(v)} & {w for v in y for w in _core(v)}):
        return None
    many = bool(head & WHO) or max(len(set(x)) / len(x), len(set(y)) / len(y)) >= 0.5
    return (1 if many else 0) + named + part, Pair(a, b, "name" if many else "text")


def pairs(left: tuple[list[str], list[dict[str, str]]], right: tuple[list[str], list[dict[str, str]]], chosen: list[list[str]] | None = None) -> list[Pair]:
    holds = C.kinds(*left), C.kinds(*right)
    if chosen is not None:
        found = [_pair(a, b, left[1], right[1], holds, True) for a, b in chosen if a in left[0] and b in right[0]]
        return [p for _, p in filter(None, found)]
    all_ = sorted(filter(None, (_pair(a, b, left[1], right[1], holds) for a in left[0] for b in right[0])), key=lambda p: -p[0])
    out: list[Pair] = []
    for _, p in all_:
        if not any(p.b == o.b or p.a == o.a and "inside" not in (p.kind, o.kind) or _own(p.a + p.b) and {*p.a.split(C.PLUS), *p.b.split(C.PLUS)} & {o.a, o.b} for o in out):
            out.append(p)
    return out


class _Inside:
    """Finds the numbers of a list in a longer text. One without a letter has four digits or more, or it could be anything."""

    def __init__(self, codes: list[str]) -> None:
        self.at = {k: c for c in codes if (k := _chunks(c)) and len("".join(k)) >= 4 and (len(k) > 1 or k[0].isdigit())}
        self.longest = min(8, max(map(len, self.at), default=0))

    def of(self, text: str) -> list[tuple[str, ...]]:
        words, out, n = _chunks(text), [], 0
        while n < len(words):
            size = next((s for s in range(self.longest, 0, -1) if words[n:n + s] in self.at and n + s <= len(words)), 0)
            if size:
                out.append(words[n:n + size])
            n += size or 1
        return list(dict.fromkeys(out))


def changes(names: tuple[list[str], list[str]], left: list[dict[str, str]], right: list[dict[str, str]], found: list[Pair], lines: list[Row]) -> list[tuple[str, str]]:
    """The columns with a number that is new in the first list and that the second list has too: a new price and the price now. With two that fit, such as what
    you pay and what you ask, it is the one whose numbers are nearer."""
    keys, holds = [p for p in found if p.kind in (*KEYS, "name")], (C.kinds(names[0], left), C.kinds(names[1], right))
    mine, theirs = {p.a for p in keys}, {p.b for p in keys}

    def far(a: str, b: str) -> float:
        x, y = M.amounts([r[a] for r in left]), M.amounts([r[b] for r in right])
        all_ = sorted(abs(math.log(n / o)) for r in lines if r.sure and (n := x[r.row - 1]) and (o := y[r.pays[0]]) and n / o > 0)
        return all_[len(all_) // 2] if all_ else math.inf
    out = []
    for a in names[0]:
        if holds[0].get(a) != "number" or a in mine or OLD.search(T.fold(a)):
            continue
        fits = [(2 if C._plain(a) == C._plain(b) or C.about(a) == C.about(b) != frozenset() else 1 if C.about(a) & C.about(b) & MONEY else 0, b)
                for b in names[1] if holds[1].get(b) == "number" and b not in theirs]
        best = [b for s, b in fits if s and s == max(fits)[0]]
        if best:
            out.append((a, min(best, key=lambda b: far(a, b)) if len(best) > 1 else best[0]))
    return out


def _watched(all_: list[tuple[str, str]], used: dict[str, Any]) -> tuple[list[tuple[str, str]], float]:
    """The columns whose change is looked at, and from how many per cent on. Prices and amounts by themselves. A stock or the hours go up and down, so there it is only when a person says so."""
    money = [(a, b) for a, b in all_ if (C.about(a) | C.about(b)) & {"price", "amount"}]
    said = used.get("jump")
    return money or all_, max(0.0, float(said)) if isinstance(said, (int, float)) else JUMP if money else 0


def _jumps(lines: list[Row], w: dict[str, Any]) -> list[Row]:
    """The right row, but the new value is far from the one now: nobody enters it by itself."""
    if not w["limit"]:
        return lines
    for a, b in w["watched"]:
        x, y = M.amounts([r[a] for r in w["left"]]), M.amounts([r[b] for r in w["right"]])
        for r in lines:
            new, old = x[r.row - 1], {y[i] for i in r.pays}
            if (r.sure or r.why == "jump") and new is not None and len(old) == 1 and (was := old.pop()) and abs(new - was) / abs(was) * 100 >= w["limit"] - 1e-9:
                r.sure, r.why, r.others, r.differs = False, "jump", [[r.pays[0]]], [*(r.differs if r.why == "jump" else []), a]
                r.times[a] = new / was
    return lines


# Matching ----------------------------------------------------------------------------------------------------------------


class Names:
    """What a person said that a name means. It counts for the lists it was said for, such as the ones of one supplier: they have the same name but for the
    date in it, and the same column. `row`, `list` and `at`: what taught it, for the day on which it looks wrong."""

    def __init__(self, first: Path) -> None:
        self.file, self.old = home.folder() / "matches" / "chosen.json", home.folder() / "matches" / "names.json"  # `old`: until 0.9.47, for every list
        self.list, self.all, self.every = first.name, home.read_json(self.file, {}), home.read_json(self.old, {})
        self.stem = " ".join(w for w in re.findall(r"[^\W\d_]+", T.fold(first.stem)) if w not in MONTHS)

    def _of(self, column: str) -> str:
        return f"{self.stem}/{C._plain(column)}"

    def here(self, column: str, name: str) -> list[dict[str, str]]:
        mine = [c for c in self.all.get(name, []) if c["of"] == self._of(column)]
        return mine or [{"to": to, "of": "", "name": name} for to in M.several(self.every.get(name))]

    def elsewhere(self, column: str, name: str) -> list[dict[str, str]]:
        return [c for c in self.all.get(name, []) if c["of"] != self._of(column)]

    def learn(self, column: str, name: str, to: str, row: list[str]) -> None:
        if not any(c["of"] == self._of(column) and c["to"] == to for c in self.all.get(name, [])):
            self.all.setdefault(name, []).append({"to": to, "of": self._of(column), "name": name, "list": self.list, "row": ", ".join(row)[:200], "at": datetime.now().isoformat(timespec="minutes")})

    def forget(self, name: str, of: str) -> None:
        if of:
            self.all[name] = [c for c in self.all.get(name, []) if c["of"] != of]
        else:
            self.every.pop(name, None)
            home.write(self.old, json.dumps(self.every, ensure_ascii=False, indent=1))
        self.keep()

    def keep(self) -> None:
        home.write(self.file, json.dumps({n: c for n, c in self.all.items() if c}, ensure_ascii=False, indent=1))


class _Side:
    """One pair of columns: which rows of the second list have the value of a row of the first."""

    def __init__(self, p: Pair, left: list[dict[str, str]], right: list[dict[str, str]], known: Names) -> None:
        self.p, self.left, self.right, self.known = p, [r[p.a].strip() for r in left], [r[p.b].strip() for r in right], known
        self.at: dict[Any, set[int]] = defaultdict(set)
        self.word: dict[str, set[int]] = defaultdict(set)
        if p.kind in ("number", "date"):
            read = (lambda v: [f"{n:.4f}" if n is not None else None for n in M.amounts(v)]) if p.kind == "number" else (lambda v: [d or None for d in M.dates(v)])
            self.a, self.b = read(self.left), read(self.right)
        else:
            self.a, self.b = [_key(p.kind, v) for v in self.left], [_key(p.kind, v) for v in self.right]
        for n, k in enumerate(self.b):
            if k is not None:
                self.at[k].add(n)
                if p.kind == "name":
                    for w in {v for w in k for v in _less(w)}:
                        self.word[w].add(n)
        self.inside = _Inside(self.right) if p.kind == "inside" else None

    def hits(self, n: int) -> set[int]:
        """The rows that say exactly this. With more than one, those that are written the same."""
        if self.a[n] is None:
            return set()
        if self.inside:
            return {i for k in self.inside.of(self.left[n]) for i in self.at[k]}
        found = self.at.get(self.a[n], set())
        if self.p.kind == "name":
            if not found and (to := self.known.here(self.p.a, " ".join(self.a[n]))):
                return self._those(to)
            mine = set(_tokens(self.left[n])) & M.FIRM
            found = {i for i in found if not mine or not (is_ := set(_tokens(self.right[i])) & M.FIRM) or is_ <= mine or mine <= is_}  # Weber AG is not Weber KG
        if len(found) > 1 and self.p.kind in ("name", "code") and (same := {i for i in found if T.fold(self.right[i]) == T.fold(self.left[n])}):
            return same
        return set(found)

    def _those(self, chosen: list[dict[str, str]]) -> set[int]:
        return {i for c in chosen if (k := _key("name", c["to"])) for i in self.at.get(k, set())}

    def elsewhere(self, n: int) -> tuple[list[int], dict[str, str]]:
        """What a person chose for this name in another list. Another supplier can call another thing the same, so it is only told."""
        if self.p.kind != "name" or self.a[n] is None or self.hits(n):
            return [], {}
        chosen = self.known.elsewhere(self.p.a, " ".join(self.a[n]))
        return sorted(self._those(chosen)), chosen[-1] if chosen else {}

    def near(self, n: int) -> list[int]:
        """Those that are almost the same, the nearest first."""
        if self.p.kind != "name" or self.a[n] is None:
            return []
        some = {i for w in self.a[n] for v in _less(w) if len(at := self.word.get(v, set())) <= MANY for i in at}
        scored = [(s, i) for i in some if (s := _alike(self.a[n], self.b[i])) >= 0.5]
        return [i for s, i in sorted(scored, key=lambda x: (-x[0], x[1])) if s == 1 or not any(t == 1 for t, _ in scored)]

    def agrees(self, n: int, i: int) -> bool | None:
        """None: one of the two says nothing."""
        if self.a[n] is None or self.b[i] is None or self.inside and not self.inside.of(self.left[n]):
            return None
        return i in self.hits(n) or self.p.kind == "name" and _alike(self.a[n], self.b[i], True) == 1

    def said_before(self, n: int) -> bool:
        return self.p.kind == "name" and self.a[n] is not None and self.a[n] not in self.at and bool(self.hits(n))


def _against(sides: list[_Side], many: int) -> None:
    """Whether another value in a pair of columns means something is learned from the rows that the other columns are clear about: a price that changed is no
    doubt, and a customer who changed is one."""
    for s in sides:
        votes = []
        for n in range(many):
            found = next((h for o in sorted(sides, key=lambda o: o.p.kind not in KEYS) if o is not s and o.p.kind in (*KEYS, "name") and (h := o.hits(n))), set())
            if len(found) == 1 and (vote := s.agrees(n, next(iter(found)))) is not None:
                votes.append(vote)
        who = s.p.kind in (*KEYS, "name")
        s.p.against = who if len(votes) < 4 else sum(votes) / len(votes) >= (0.5 if who else 0.7)


def match(left: list[dict[str, str]], right: list[dict[str, str]], found: list[Pair], keys: list[str], known: Names) -> list[Row]:
    sides = [_Side(p, left, right, known) for p in found]
    who, helps = [s for s in sides if s.p.kind in (*KEYS, "name")], [s for s in sides if s.p.kind not in (*KEYS, "name")]
    tells = {id(s) for s in helps if len({b for b in s.b if b is not None}) >= 0.5 * sum(b is not None for b in s.b)}  # a day or an amount says more than a colour
    _against(sides, len(left))
    out = []
    for n in range(len(left)):
        r = Row(n + 1, keys[n])
        out.append(r)
        hits = [(s, s.hits(n)) for s in who]
        score = Counter[int]()
        for s, h in hits:
            for i in h:
                score[i] += 2 if s.p.kind in KEYS else 1
        top = {i for i, v in score.items() if v == max(score.values())}
        weak = False
        for s in helps:
            some = {i for i in top if s.agrees(n, i)}
            if some and len(some) < len(top):
                weak |= id(s) not in tells
                top = some
        best = min(top, default=-1)
        whole = len(top) > 1 and any(s.p.kind in ("code", "inside") and h >= top for s, h in hits) and all(len({s.b[i] for i in top}) == 1 for s in who)  # one order with a row for each product
        said = [(s, s.agrees(n, best)) for s in sides] if top else []
        r.differs = [s.p.a for s, yes in said if yes is False and s.p.against or not yes and s.p.kind in KEYS and s.hits(n)]
        r.same = [s.p.a for s, yes in said if yes and (s in who or not r.differs)]
        if (len(top) == 1 or whole) and not r.differs and not weak:
            r.sure, r.pays, r.why = True, sorted(top), "before" if all(s.said_before(n) for s, h in hits if h) else "same"
            if r.why == "before":
                r.learned = next(c[-1] for s, h in hits if h and (c := s.known.here(s.p.a, " ".join(s.a[n]))))
            continue
        near, told = [i for s, h in hits if not h for i in s.near(n)], [(some, by) for s, h in hits if not h for some, by in [s.elsewhere(n)] if some]
        if told and not top:
            r.learned = told[0][1]
        ways = [*sorted(top), *[i for some, _ in told for i in some], *[i for i, _ in score.most_common()], *near]
        r.others = [[i] for i in dict.fromkeys(ways)][:TELL]
        r.why = "nobody" if not ways else "elsewhere" if r.learned else "near" if not top else "differs" if r.differs else "alike"
    # Two rows that name it in different ways went to the same one. The same number twice is meant so: an order can have two parcels.
    goes: dict[int, list[Row]] = defaultdict(list)
    for r in out:
        if r.sure:
            goes[r.pays[0]].append(r)
    for all_ in goes.values():
        if len(all_) > 1 and any(len({s.a[r.row - 1] for r in all_} - {None}) > 1 and not s.inside for s in who):
            for r in all_:
                r.sure, r.why, r.others = False, "twice", [[r.pays[0]]]
    twice = Counter[str]()
    for r in out:
        if twice[one := json.dumps(list(left[r.row - 1].values()))] and r.why not in ("nobody",):
            r.sure, r.why, r.others = False, "again", r.others or [[r.pays[0]]]
        twice[one] += 1
    return out


# For the app -------------------------------------------------------------------------------------------------------------


def _same(lines: list[Row]) -> list[tuple[Row, float]]:
    """The most rows whose value changed by about the same factor, such as 12 when the prices are for a pack of twelve. A few per cent are a normal rise,
    also when a person wants to be asked about them, and a value that is 0 now is sold out or free."""
    best: list[tuple[Row, float]] = []
    for column in dict.fromkeys(c for n in lines for c in n.times):
        by = sorted(((n, t) for n in lines if n.why == "jump" and (t := n.times.get(column, 0)) > 0 and abs(t - 1) * 100 >= JUMP - 1e-9), key=lambda x: x[1])
        start = 0
        for end, (_, t) in enumerate(by):
            while t > by[start][1] * CLOSE:
                start += 1
            if end + 1 - start > len(best):
                best = by[start:end + 1]
    return best if len(best) >= M.SAME else []


def strange(lines: list[Row]) -> list[float] | None:
    """[rows that do not fit, of how many] when they are too many for chance: a column moved, or the prices are for a whole pack. Then the rows that do fit
    can be wrong too. What the second list does not have says nothing, as a supplier can sell more than a shop buys. A few are enough when they changed by
    the same factor. Then it also says [.., how many of them, the factor]."""
    of = [n for n in lines if n.why not in ("nobody", "maybe")]
    odd = sum(not n.sure for n in of)
    if same := _same(of):
        return [odd, len(of), len(same), float(f"{same[len(same) // 2][1]:.3g}")]
    return [odd, len(of)] if odd >= M.ODD and odd > STRANGE * len(of) else None


def _keys(rows: list[dict[str, str]]) -> list[str]:
    seen, out = Counter[str](), []
    for r in rows:
        same = json.dumps(sorted((k, " ".join(v.split())) for k, v in r.items()), ensure_ascii=False)
        seen[same] += 1
        out.append(hashlib.sha256(f"{same}#{seen[same]}".encode()).hexdigest()[:20])
    return out


def _work(first: Path, second: Path, used: dict[str, Any] | None, flow: str, again: bool, plan: dict[str, Any] | None = None) -> dict[str, Any]:
    """`plan`: the entry of a schedule that matches these lists. Then only what is new for it counts."""
    a, b = T.read_table(first, guess=True), T.read_table(second, guess=True)
    keys, (na, ra), (nb, rb) = _keys(a[1]), _both(*a), _both(*b)
    found = pairs((na, ra), (nb, rb), (used or {}).get("pairs"))
    out: dict[str, Any] = {"a": a, "b": b, "names": (na, nb), "pairs": found, "missing": [] if any(p.kind in (*KEYS, "name") for p in found) else ["pairs"]}
    if out["missing"]:
        return out
    went = M.entered(flow, keys)
    done, maybe = ({e["line"] for e in went if e["status"] == is_} for is_ in ("done", "unsure"))
    lines = match(ra, rb, found, keys, Names(first))
    out |= {"left": ra, "right": rb, "changes": changes((na, nb), ra, rb, found, lines)}
    out["watched"], out["limit"] = _watched(out["changes"], used or {})
    _jumps(lines, out)
    before, out["strange"] = [n for n in lines if n.key in done], strange(lines)
    for n in lines:
        if n.key in maybe:
            n.sure, n.why, n.others = False, "maybe", n.others or ([n.pays[:1]] if n.pays else [])
    if plan:
        w = out | {"lines": _jumps(match(ra, rb, found, keys, Names(first)), out)}
        return w | {"lines": _new(w, plan, flow), "before": 0, "strange": M.waiting(flow)["strange"]}
    return out | {"lines": lines if again else [n for n in lines if n.key not in done], "before": len(before)}


def _shows(names: list[str], rows: list[dict[str, str]], first: list[str]) -> list[str]:
    """The columns that tell a person which row it is: those that both lists share, then the others that say something."""
    said = [c for c in names if len({r[c] for r in rows[:C.LOOK]}) > 1 and not _own(c)]
    return list(dict.fromkeys([*[p for c in first for p in c.split(C.PLUS)], *said]))[:4]


def _payments(first: Path, second: Path) -> tuple[bool, bool]:
    """(whether the rules for payments can be used, whether they are meant)"""
    a, b = M._table(first, None, "bank"), M._table(second, None, "invoices")
    can = all(p in a[2] for p in M.NEEDS["bank"]) and all(p in b[2] for p in M.NEEDS["invoices"]) and bool({"payer", "text"} & {*a[2]})
    says = any(INVOICE.search(T.fold(c)) for c in b[0])
    return can and (says or "date" in a[2]), can and says and "customer" in b[2] and not any(INVOICE.search(T.fold(c)) for c in a[0])


def forget(first: Path, name: str, of: str) -> None:
    """A person does not want what they once said about this name. `of`: the lists it was said for."""
    Names(first).forget(name, of)


def look(first: Path, second: Path, used: dict[str, Any] | None = None, kind: str = "", flow: str = "", again: bool = False,
         plan: dict[str, Any] | None = None) -> dict[str, Any]:
    """What the app shows. `kind`: "payments" or "lists", when a person said it. `plan`: a schedule left something to look at."""
    can, meant = _payments(first, second)
    if kind == "payments" or not kind and meant:
        return M.look(first, second, used, M.left(flow) if plan else None) | {"kind": "payments", "can": can}
    w = _work(first, second, used, flow, again, plan)
    out = {"kind": "lists", "can": can, "missing": w["missing"], "pairs": [[p.a, p.b] for p in w["pairs"]],
           **{k: {"path": str(p), "name": p.name, "columns": w["names"][n]} for n, (k, p) in enumerate((("first", first), ("second", second)))}}
    if w["missing"]:
        return out | {"sure": [], "ask": [], "open": [], "before": 0, "changes": [], "jump": 0, "watched": [], "strange": None}
    keyed = sorted(w["pairs"], key=lambda p: p.kind not in KEYS)
    shows = _shows(*w["a"], [p.a for p in sorted(w["pairs"], key=lambda p: p.kind != "name")]), _shows(*w["b"], [p.b for p in keyed])

    def say(row: dict[str, str], columns: list[str]) -> list[str]:
        return [v[:120] for c in columns if (v := row[c].strip())] or [v[:120] for v in row.values() if v.strip()][:3]

    def told(n: Row) -> dict[str, Any]:
        return {"row": n.row, "says": say(w["left"][n.row - 1], shows[0]), "why": n.why, "same": n.same, "differs": n.differs, "pays": [str(i) for i in n.pays[:1]], "others": [[str(i) for i in o] for o in n.others],
                "news": new[n.row - 1] if len(n.pays) < 2 else [], **({"learned": n.learned} if n.learned else {})}
    new, was = (list(zip(*(zip([r[c].strip() for r in rows], M.amounts([r[c] for r in rows])) for c in columns))) or [()] * len(rows)
                for rows, columns in ((w["left"], [a for a, _ in w["changes"]]), (w["right"], [b for _, b in w["changes"]])))
    return out | {"sure": [told(n) for n in w["lines"] if n.sure], "ask": [told(n) for n in w["lines"] if not n.sure], "before": w["before"], "changes": [a for a, _ in w["changes"]], "jump": w["limit"], "watched": [a for a, _ in w["watched"]], "strange": w["strange"],
                  "open": [{"number": str(i), "says": say(r, shows[1]), "was": was[i]} for i, r in enumerate(w["right"])]}


def _safe(text: str) -> str:
    """What a table program would run is made harmless. All else stays as it is, because it is typed as it is: "-5", "@ada", "+90 532"."""
    return f"'{text}" if re.match(r"[=+\-@]\s*[\w.]+\(|[=+\-@].*\|.*!", text) else text


def make(first: Path, second: Path, used: dict[str, Any] | None = None, chosen: dict[str, list[str]] | None = None, without: list[int] | None = None, kind: str = "", flow: str = "",
         again: bool = False, plan: dict[str, Any] | None = None, alone: bool = False) -> dict[str, Any]:
    """Writes the table: each row of the first list with the row of the second that it belongs to. `plan`: the entry of a schedule, and the columns keep the
    names that they had when a person said where they go. `alone`: nobody looked."""
    if kind == "payments" or not kind and _payments(first, second)[1]:
        return M.make(first, second, used, chosen or {}, without, flow, alone, M.left(flow) if plan else None)
    w = _work(first, second, used, flow, again, plan)
    if w["missing"]:
        raise M.MatchError("no column is in both lists", "nopairs")
    (na, _), (nb, _) = w["a"], w["b"]
    front = [p.b for p in sorted(w["pairs"], key=lambda p: p.kind not in KEYS) if p.kind in (*KEYS, "name")]
    nb = list(dict.fromkeys([*[c for p in front for c in p.split(C.PLUS)], *nb]))
    mine = {c for p in w["pairs"] if p.kind in (*KEYS, "name") and p.kind != "inside" for c in p.a.split(C.PLUS)}

    # What says which record it is comes from the second list, and what is new from the first. All else is what is there now, such as the old price: it
    # stands under the name of its file, and no field takes it by itself.
    who = {c for p in front for c in p.split(C.PLUS)}
    who |= {c for c in nb if c not in na and len(set(all_ := _values(w["b"][1], c))) == len(w["b"][1]) and all(C._form(v) for v in all_)}  # a code of its own, such as C-7, can be nothing else
    says = [*[c if c in who else f"{c} ({second.stem})" for c in nb], *[c if c not in mine or not any(T._key(c) == T._key(w) for w in who) else f"{c} ({first.stem})" for c in na]]
    had, comes = {(bool(t), c): h for t, c, h in (plan["lists"].get("heads") or [] if plan else [])}, [*((True, c) for c in nb), *((False, c) for c in na)]
    says = [had.get(of, h) for of, h in zip(comes, says)]
    says = [h if h not in says[:n] else f"{h} ({n + 1})" for n, h in enumerate(says)]
    aside = [h for h, (theirs, c) in zip(says, comes) if (c not in who if theirs else c in mine)]
    rows, keys, to, names = [], [], [], Names(first)
    for line in w["lines"]:
        pick = line.pays if line.sure and line.row not in (without or []) else [int(i) for i in (chosen or {}).get(str(line.row), []) if int(i) < len(w["right"])] if not line.sure else []
        if not pick:
            continue
        a, b = w["left"][line.row - 1], [w["right"][i] for i in pick]
        rows.append([_safe(v) for v in [*[b[0][c] if len({r[c] for r in b}) == 1 else "" for c in nb], *[a[c] for c in na]]])
        keys.append(line.key)
        to.append(hashlib.sha256(json.dumps([b[0][c] for c in front], ensure_ascii=False).encode()).hexdigest()[:20])
        if not line.sure:
            for p in (p for p in w["pairs"] if p.kind == "name" and not _own(p.a + p.b)):  # one name for another is the same the next time
                if (x := _key("name", a[p.a])) and _key("name", b[0][p.b]) not in (None, x):
                    names.learn(p.a, " ".join(x), b[0][p.b], [v for c in na if (v := a[c].strip())][:4])
    if not rows:
        raise M.MatchError("nothing was chosen", "matchnone")
    out, text = M._out(first, alone), io.StringIO()
    csv.writer(text, lineterminator="\r\n").writerows([says, *rows])
    out.write_text(text.getvalue(), encoding="utf-8-sig", newline="")
    origin = {"first": str(first), "second": str(second), "kind": "lists", "used": {"pairs": [[p.a, p.b] for p in w["pairs"]], **({"jump": w["limit"]} if "jump" in (used or {}) else {})}, "heads": [[t, c, h] for (t, c), h in zip(comes, says)]}
    home.write(M._about(out), json.dumps({"kind": "lists", "list": "", "lines": keys, "rows": rows, "to": to, "aside": aside, "after": M.noted(), "again": again, "from": origin}, ensure_ascii=False))
    if not alone:
        names.keep()
        M.looked(flow, [n.key for n in w["lines"]], keys, bool(plan))
    return {"path": str(out), "rows": len(rows)}


def alone(plan: dict[str, Any], flow: str) -> dict[str, Any]:
    """What a schedule enters when nobody looks: the rows that are sure and new. `wait`: those that a person has to look at. When much of what is new looks
    `strange`, nothing of it goes in, and what is sure is `held` until a person looked. Among payments a doubt is nothing strange: there two things always have to agree."""
    made = plan["lists"]
    first, second, used = Path(made["first"]), Path(made["second"]), made["used"]
    w = M._work(first, second, used, M.left(flow)) if made["kind"] == "payments" else _work(first, second, used, flow, False, plan)
    if w["missing"]:
        raise M.MatchError(f"no column for {', '.join(w['missing'])}", "columns")
    (waits, old), here = M.held(flow), {n.key for n in w["lines"]}
    if not M.still(old, here):  # another list came, without the rows that did not fit: all of it counts from the beginning
        waits, old = waits - {*old["sure"]}, {"sure": [], "odd": [], "same": []}
    fresh = [n for n in w["lines"] if n.key not in waits]
    odd = strange(fresh) if made["kind"] == "lists" else None
    held = [n for n in w["lines"] if n.sure and (n.key in old["sure"] or odd and n.key not in waits)]
    stay = {n.key for n in held}
    out = {"wait": [n.key for n in w["lines"] if not n.sure or n.key in stay], "strange": odd,
           "held": {"sure": [*stay], "odd": [*old["odd"], *(n.key for n in fresh if odd and not n.sure)],
                    "same": [*old.get("same", []), *(n.key for n, _ in _same(fresh) if odd)]} if held else None}
    if len(out["wait"]) == len(w["lines"]):
        return {"path": "", "rows": 0, **out}
    return make(first, second, used, {}, [n.row for n in held], made["kind"], flow, False, plan, True) | out


def _new(w: dict[str, Any], plan: dict[str, Any], flow: str) -> list[Row]:
    """The rows that this schedule did not enter and that nobody left out."""
    M.better(flow, {n.key for n in w["lines"]})
    (before, doubt), gone = _typed(w, plan["lists"].get("heads") or [], dict(plan.get("columns") or {}), flow), M.left(flow)
    for n in w["lines"]:
        if n.row in doubt:
            n.sure, n.why, n.others = False, "maybe", n.others or ([n.pays[:1]] if n.pays else [])
    return [n for n in w["lines"] if n.row not in before and n.key not in gone]


def _typed(w: dict[str, Any], heads: list[list[Any]], columns: dict[str, str], flow: str) -> tuple[set[int], set[int]]:
    """(the rows that went in before, those that may have), also when a column that the flow does not type is another one now."""
    def typed(line: Row, i: int) -> str:
        return M.typed({h: _safe((w["right"][i] if theirs else w["left"][line.row - 1]).get(c, "")) for theirs, c, h in heads}, columns)
    said, here = {n.row: typed(n, n.pays[0]) if n.sure else "" for n in w["lines"]}, {n.key for n in w["lines"]}
    ways = {n.row: {typed(n, o[0]) for o in n.others} - {""} for n in w["lines"] if not n.sure}
    went = M.entered(flow, list(here), frozenset(said.values()).union(*ways.values()) - {""})
    done, maybe = ({e["line"] for e in went if e["status"] == is_} for is_ in ("done", "unsure"))
    room, asked = Counter(said.values()), {n.key for n in w["lines"] if not n.sure}
    room.subtract(e["typed"] for e in went if e["status"] == "done" and e.get("typed") and e["line"] not in asked)
    before, doubt = {n.row for n in w["lines"] if n.key in done}, {n.row for n in w["lines"] if n.key in maybe}
    for n in w["lines"]:
        if n.sure and n.row not in before | doubt:
            if room[said[n.row]] <= 0:
                before.add(n.row)
            elif any(e["status"] == "unsure" and e.get("typed") == said[n.row] for e in went):
                doubt.add(n.row)
            room[said[n.row]] -= 1
    # One that a person answered, and that is written in another way now: the same values went into one of those that fit.
    old = {e["typed"] for e in went if e["status"] == "done" and e.get("typed") and e["line"] not in here}
    return before | {row for row, of in ways.items() if of & old and row not in doubt}, doubt
