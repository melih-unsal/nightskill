"""Which payment of a bank list belongs to which open invoice, when the reference is wrong, missing, or the payment is only a part.

Only rules, no model: nothing leaves the computer. `sure` needs two things that agree, such as the number and the amount, and nothing that
speaks against it. All else is shown to a person with a guess. What comes out is a table, and a flow enters it like any other."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import combinations, count
from pathlib import Path
from typing import Any

from nightskill import table_run as T
from nightskill.studio import columns as C
from nightskill.studio import home

BANK, OPEN = ("amount", "payer", "text", "date"), ("number", "customer", "amount")  # what is looked for in each of the two lists
ODD, SAME = 5, 3  # so many rows that do not fit, or that changed by the same factor, make a list strange
LATE = timedelta(hours=44)  # two days, also when a run begins a little earlier in the day than the one before
NEEDS = {"bank": ("amount",), "invoices": ("number", "amount")}
FIRM = frozenset("gmbh ag kg ohg ug mbh ltd limited llc inc corp corporation co company plc sa sas sarl srl spa bv nv ab as aps oy sti san tic ve and und et the mr mrs ms".split())
HEADS = {  # words of a column's name, the best first
    "payer": "payer sender debtor counterparty counterpart gonderen gonderici odeyen auftraggeber zahlungspflichtiger beneficiary partner customer name from",
    "text": "reference memo purpose verwendungszweck remittance details description text aciklama referans note message narrative",
    "date": "date booking tarih datum buchungstag fecha value valuta",
    "number": "number invoice no fatura rechnung rechnungsnummer factura document belge ref reference",
    "customer": "customer client partner musteri cari kunde cliente company name",
    "paid": "credit alacak haben received amount tutar betrag importe montant",
    "due": "due open residual remaining outstanding balance kalan offen restbetrag amount total tutar toplam betrag",
}
CENT, TELL = 0.005, 6


class MatchError(T.TableError):
    """The lists do not fit, or what was chosen does not add up."""


@dataclass
class Invoice:
    number: str
    customer: str
    due: float
    words: frozenset[str] = frozenset()


@dataclass
class Line:
    row: int
    amount: float
    payer: str = ""
    text: str = ""
    date: str = ""
    key: str = ""
    sure: bool = False
    pays: list[Invoice] = field(default_factory=list)  # the answer, or the guess
    others: list[list[Invoice]] = field(default_factory=list)  # what else it could be, the likely ones first
    why: str = ""


# Reading ---------------------------------------------------------------------------------------------------------------


def _money(text: str) -> tuple[str, bool]:
    """The digits and marks of an amount, and whether it is less than nothing: -5, 5-, (5)."""
    raw = re.sub(r"[^\d.,()+-]", "", text)
    return raw.strip("()+-"), bool(re.search(r"^\(.*\)$|-", raw))


def amounts(texts: list[str]) -> list[float | None]:
    """The amounts of one column. One value that can only be read in one way says how all of them are written."""
    raw, ways = [_money(t) for t in texts], {}
    for thousand, point in ((",", "."), (".", ",")):
        shape = re.compile(rf"(\d+|\d{{1,3}}(\{thousand}\d{{2,3}})+)(\{point}\d+)?")
        ways[point] = [float(r.replace(thousand, "").replace(point, ".")) * (-1 if less else 1) if shape.fullmatch(r) else None for r, less in raw]
    good = {p: sum(v is not None for v in w) for p, w in ways.items()}
    if good["."] == good[","]:  # 1,200 alone could be both: no currency has three digits after its point
        cents = {p: sum(bool(re.search(rf"\{p}\d{{1,2}}$", r)) for r, _ in raw) for p in ways}
        return ways["," if cents[","] > cents["."] or cents["."] == 0 and any(re.search(r"\.\d{3}$", r) for r, _ in raw) else "."]
    return ways[max(good, key=lambda p: good[p])]


def dates(texts: list[str]) -> list[str]:
    """As 2026-12-21, when the column says what is the day and what is the month. Else as they are."""
    found = [re.fullmatch(r"(\d{1,2})([./-])(\d{1,2})\2(\d{4}|\d{2})", t.strip()) for t in texts]
    first, second = any(m and int(m[1]) > 12 for m in found), any(m and int(m[3]) > 12 for m in found)
    dotted = any(m and m[2] == "." for m in found)
    if first == second and (first or not dotted):
        return texts
    out = []
    for text, m in zip(texts, found):
        day, month = (m[3], m[1]) if m and second else (m[1], m[3]) if m else ("", "")
        out.append(f"{int(m[4]) + 2000 * (len(m[4]) == 2)}-{int(month):02}-{int(day):02}" if m and int(month) <= 12 and int(day) <= 31 else text)
    return out


def words(name: str) -> frozenset[str]:
    """The words of a name that say who it is: not its legal form, and not a letter alone."""
    return frozenset(w for w in re.findall(r"[^\W_]+", T.fold(name)) if w not in FIRM and len(w) > 1)


def guess(names: list[str], rows: list[dict[str, str]], what: str) -> dict[str, str]:
    """{part: column} by the names of the columns and by what is in them. A person sees it and can change it."""
    holds, out = C.kinds(names, rows), {}
    heads = {c: set(re.findall(r"[^\W_]+", T.fold(c))) for c in names}

    def take(part: str, said: str, kinds: tuple[str, ...]) -> None:
        left = [c for c in names if c not in out.values() and holds.get(c) in kinds]
        best = next((c for w in HEADS[said].split() for c in left if w in heads[c]), "")
        if best:
            out[part] = best
    if what == "bank":
        take("date", "date", ("date",))
        take("amount", "paid", ("number",))
        take("payer", "payer", ("text",))
        take("text", "text", ("text", "number"))
    else:
        coded = [c for c in names if (seen := [r[c] for r in rows if r[c]]) and len(set(seen)) == len(seen) and all(re.search(r"\d", v) for v in seen)]
        take("number", "number", ("text", "phone", "date"))
        if out.get("number") not in coded:
            out.pop("number", None)
            if plain := [c for c in coded if heads[c] & set(HEADS["number"].split()) or holds.get(c) == "text"]:
                out["number"] = plain[0]
        take("amount", "due", ("number",))
        take("customer", "customer", ("text",))
    money = [c for c in names if holds.get(c) == "number" and c not in out.values()]
    if "amount" not in out and len(money) == 1:
        out["amount"] = money[0]
    return out


def _table(path: Path, used: dict[str, str] | None, what: str) -> tuple[list[str], list[dict[str, str]], dict[str, str]]:
    names, rows = T.read_table(path, guess=True)
    parts = BANK if what == "bank" else OPEN
    use = {p: c for p, c in used.items() if p in parts and c in names} if used is not None else guess(names, rows, what)
    return names, rows, use


def _invoices(rows: list[dict[str, str]], use: dict[str, str]) -> list[Invoice]:
    out: dict[str, Invoice] = {}
    for r, due in zip(rows, amounts([r[use["amount"]] for r in rows])):
        number = r[use["number"]].strip()
        if not number or due is None or due <= CENT:  # a line that belongs to the one above it, one that is paid, a credit note
            continue
        customer = r.get(use.get("customer", ""), "").strip()
        if number in out:
            raise MatchError(f"{number} is in the list of invoices more than once", "invoicetwice")
        out[number] = Invoice(number, customer, round(due, 2), words(customer))
    if not out:
        raise MatchError("there is no open invoice in this list", "noinvoices")
    return list(out.values())


def _lines(rows: list[dict[str, str]], use: dict[str, str]) -> tuple[list[Line], int]:
    """(the payments that came in, how many lines are none)"""
    def of(part: str) -> list[str]:
        return [r.get(use.get(part, ""), "").strip() for r in rows]
    out, seen = [], Counter[str]()
    for n, (amount, payer, text, day) in enumerate(zip(amounts(of("amount")), of("payer"), of("text"), dates(of("date"))), 1):
        if amount is None or amount <= CENT:
            continue
        same = json.dumps([f"{amount:.2f}", " ".join(payer.split()), " ".join(text.split()), day], ensure_ascii=False)
        seen[same] += 1  # two alike are two payments, also in the bank list of the next week
        out.append(Line(n, round(amount, 2), payer, text, day, hashlib.sha256(f"{same}#{seen[same]}".encode()).hexdigest()[:20]))
    return out, len(rows) - len(out)


# Matching --------------------------------------------------------------------------------------------------------------


def _pattern(number: str) -> re.Pattern[str]:
    """INV/2026/00032 is also INV-2026-32 and INV 2026 00032."""
    chunks = re.findall(r"\d+|[^\W\d_]+", T.fold(number))
    return re.compile(r"(?<![^\W_])" + r"[\W_]*".join(f"0*{c.lstrip('0') or '0'}" if c.isdigit() else re.escape(c) for c in chunks) + r"(?!\d)")


def _tail(number: str) -> str:
    return (re.findall(r"\d+", number) or [""])[-1].lstrip("0")


def _whose(line: Line, open_: list[Invoice], known: dict[str, Any]) -> set[str]:
    """The customers that the payer can be. More than one: nobody can say which."""
    payer, all_ = words(line.payer), words(f"{line.payer} {line.text}")
    if chosen := known.get(_payer(line)) or known.get(" ".join(sorted(payer))):  # the second is how 0.9.45 wrote it
        return set(several(chosen)) & {i.customer for i in open_}
    names = {i.customer: i.words for i in open_ if i.words}
    if exact := {c for c, w in names.items() if w == payer}:
        return exact
    found = {c for c, w in names.items() if len(w) > 1 and w <= all_ or len(payer) > 1 and payer < w}
    return {c for c in found if not any(names[c] < names[d] for d in found)}


def _payer(line: Line) -> str:
    """With its legal form: what was chosen for Weber AG says nothing about Weber KG."""
    return "= " + " ".join(sorted(re.findall(r"[^\W_]+", T.fold(line.payer)))) if words(line.payer) else ""


def several(chosen: Any) -> list[str]:
    return [chosen] if isinstance(chosen, str) else list(chosen or [])


def _one(line: Line, open_: list[Invoice], seen: dict[str, re.Pattern[str]], tails: Counter[str], known: dict[str, Any]) -> None:
    said, whose = T.fold(line.text), _whose(line, open_, known)
    named = [i for i in open_ if seen[i.number].search(said)]
    rest = said
    for i in named:
        rest = seen[i.number].sub(" ", rest)
    for w in re.findall(r"\d+(?:[.,/-]\d+)*", rest):  # a date and the amount itself are no reference
        if C.kind(w) == "date" or line.amount in amounts([w]):
            rest = rest.replace(w, " ")
    numbers = [d.lstrip("0") for d in re.findall(r"\d+", rest)]
    short = [i for i in open_ if tails[_tail(i.number)] == 1 and _tail(i.number) in numbers and i.customer in whose] if len(numbers) == 1 and not named else []
    a, theirs, one = line.amount, [i for i in open_ if i.customer in whose], len(whose) == 1

    def exact(all_: list[Invoice]) -> bool:
        return bool(all_) and abs(sum(i.due for i in all_) - a) < CENT

    def mine(all_: list[Invoice]) -> bool:
        return whose == {i.customer for i in all_}

    same = [i for i in theirs if exact([i])]
    if exact(named) and (mine(named) or not whose and len({i.customer for i in named}) == 1):
        return _sure(line, named, "number")
    if len(named) == 1 and a < named[0].due - CENT and one and mine(named) and len(theirs) == 1:
        return _sure(line, named, "part")
    if len(short) == 1 and exact(short) and one:
        return _sure(line, short, "number")
    if one and not named and not numbers:
        if len(same) == 1:
            return _sure(line, same, "amount")
        if len(theirs) > 1 and exact(theirs) and not same:
            return _sure(line, theirs, "all")
    # Here a person looks. The likely ones first, and a guess only when one of them stands out.
    sums = [list(c) for n in (2, 3) for c in combinations(theirs, n) if exact(list(c))] if len(theirs) <= 12 else []
    larger = [i for i in theirs if i.due > a + CENT]
    any_ = [i for i in open_ if exact([i])] if not theirs else []
    fits = named if len(named) == 1 and named[0].due >= a - CENT and (not theirs or named[0] in theirs) else []  # one of somebody else is a wrong number
    ways = [*([named] if exact(named) else []), *[[i] for i in same], *([fits] if fits else []), *sums, *[[i] for i in larger], *[[i] for i in any_], *[[i] for i in named if i.due >= a - CENT]]
    for w in ways:
        if w not in line.others:
            line.others.append(w)
    first = [named, *[[i] for i in same if [i] != named]] if exact(named) else [[i] for i in same] or ([fits] if fits else []) or sums or [[i] for i in larger] or [[i] for i in any_]
    line.pays = first[0] if len(first) == 1 else []
    line.why = ("alike" if len(same) > 1 else "other" if same and (named or numbers) else "which" if fits and a < fits[0].due and len(theirs) > 1 else
                "part" if larger and not same and not sums else "sum" if sums else "nobody" if not whose else "none")
    line.others = line.others[:TELL]


def _sure(line: Line, pays: list[Invoice], why: str) -> None:
    line.sure, line.pays, line.others, line.why = True, pays, [pays], why


def match(lines: list[Line], open_: list[Invoice], known: dict[str, Any] | None = None) -> list[Line]:
    """Says for each payment what it is for. An invoice that would get more than is open on it is left to the person, with all that go to it."""
    seen, tails = {i.number: _pattern(i.number) for i in open_}, Counter(_tail(i.number) for i in open_)
    for line in lines:
        _one(line, open_, seen, tails, known or {})
    gets = Counter[str]()
    for line in lines:
        if line.sure:
            for i in line.pays:
                gets[i.number] += round(100 * min(line.amount, i.due))
    for line in lines:
        if line.sure and any(gets[i.number] > round(100 * i.due) for i in line.pays):
            line.sure, line.why = False, "twice"
    return lines


# For the app -----------------------------------------------------------------------------------------------------------


def _folder() -> Path:
    return home.folder() / "matches"


def _about(out: Path) -> Path:
    return _folder() / f"{hashlib.sha256(str(out.resolve()).encode()).hexdigest()[:16]}.json"


def _out(bank: Path, alone: bool = False) -> Path:
    """Next to the first list. What a schedule makes each day does not fill up that folder."""
    import os

    folder = bank.parent if os.access(bank.parent, os.W_OK) and not alone else home.folder() / "results"
    folder.mkdir(parents=True, exist_ok=True)
    begun = {e["table"] for e in home.lines(_folder() / "entered.jsonl")}
    for n in count(1):  # one that ran stays as it is: what is noted about its rows is not true for others
        out = folder / f"{bank.stem} - matched{f' {n}' if n > 1 else ''}.csv"
        if str(out.resolve()) not in begun and not (alone and out.exists()):
            return out
    raise AssertionError


def _list(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:20]


def _work(bank: Path, invoices: Path, used: dict[str, dict[str, str]] | None, gone: set[str] | None = None) -> dict[str, Any]:
    """`gone`: payments that a person left out."""
    used = used or {}
    b, i = _table(bank, used.get("bank"), "bank"), _table(invoices, used.get("invoices"), "invoices")
    out: dict[str, Any] = {"bank": b, "invoices": i, "missing": [f"{w}.{p}" for w, t in (("bank", b), ("invoices", i)) for p in NEEDS[w] if p not in t[2]]}
    if out["missing"]:
        return out
    open_, (lines, none) = _invoices(i[1], i[2]), _lines(b[1], b[2])
    entered, maybe, paid = _entered(_list(invoices))
    for v in open_:  # the list was made before these went in
        v.due = round(v.due - paid.get(v.number, 0), 2)
    open_ = [v for v in open_ if v.due > CENT]
    new = [n for n in lines if n.key not in entered and n.key not in (gone or ())]
    match(new, open_, home.read_json(_folder() / "payers.json", {}))
    for n in new:
        if n.key in maybe:  # it may be there already: a person looks before it is entered once more
            n.sure, n.why = False, "maybe"
    return out | {"open": open_, "lines": new, "none": none, "before": len(lines) - len(new), "taken": len(paid)}


def look(bank: Path, invoices: Path, used: dict[str, dict[str, str]] | None = None, gone: set[str] | None = None) -> dict[str, Any]:
    """What the app shows. `taken`: from so many invoices a payment is taken off that went in since this list was made."""
    w = _work(bank, invoices, used, gone)
    out = {k: {"path": str(p), "name": p.name, "columns": w[k][0], "used": w[k][2]} for k, p in (("bank", bank), ("invoices", invoices))} | {"missing": w["missing"]}
    if w["missing"]:
        return out | {"sure": [], "ask": [], "open": [], "none": 0, "before": 0, "taken": 0}

    def told(n: Line) -> dict[str, Any]:
        return {"row": n.row, "amount": n.amount, "payer": n.payer, "text": n.text, "date": n.date, "why": n.why, "pays": [i.number for i in n.pays], "others": [[i.number for i in o] for o in n.others]}
    return out | {"sure": [told(n) for n in w["lines"] if n.sure], "ask": [told(n) for n in w["lines"] if not n.sure], "none": w["none"], "before": w["before"], "taken": w["taken"],
                  "open": [{"number": i.number, "customer": i.customer, "due": i.due} for i in w["open"]]}


def _safe(text: str) -> str:
    """A stranger wrote it: a table program must not take it for a formula."""
    return f"'{text}" if text[:1] in tuple("=+-@\t\r") else text


def make(bank: Path, invoices: Path, used: dict[str, dict[str, str]] | None, chosen: dict[str, list[str]], without: list[int] | None = None, flow: str = "", alone: bool = False, gone: set[str] | None = None) -> dict[str, Any]:
    """Writes the table: one row for each invoice that a payment pays. `chosen`: {row of the bank list: invoices} for those that a person looked at,
    `without`: sure ones that they do not want. `alone`: a schedule makes it, and nobody looked."""
    w = _work(bank, invoices, used, gone)
    if w["missing"]:
        raise MatchError(f"no column for {', '.join(w['missing'])}", "columns")
    open_, gets, rows, keys, payers = {i.number: i for i in w["open"]}, Counter[str](), [], [], home.read_json(_folder() / "payers.json", {})
    b, i = w["bank"][2], w["invoices"][2]
    heads = ["Invoice" if "number" not in i else i["number"], "Amount", b.get("date", "Date"), i.get("customer", "Customer"), "Payer", "Text"]
    heads = [h if h not in heads[:n] else f"{h} ({n + 1})" for n, h in enumerate(heads)]
    for line in w["lines"]:
        pays = line.pays if line.sure and line.row not in (without or []) else [open_[n] for n in chosen.get(str(line.row), []) if n in open_] if not line.sure else []
        if not pays:
            continue
        if len(pays) > 1 and abs(sum(p.due for p in pays) - line.amount) >= CENT:
            raise MatchError(f"row {line.row}: {', '.join(p.number for p in pays)} are not {line.amount:.2f} together", "matchsum")
        for p in pays:
            amount = p.due if len(pays) > 1 else line.amount
            gets[p.number] += round(100 * amount)
            if gets[p.number] > round(100 * p.due):
                raise MatchError(f"{p.number} would get {gets[p.number] / 100:.2f}, but only {p.due:.2f} is open on it", "matchmore")
            rows.append([p.number, f"{amount:.2f}", line.date, _safe(p.customer), _safe(line.payer), _safe(line.text)])
            keys.append(line.key)
        if not line.sure and words(line.payer) and len({p.customer for p in pays}) == 1 and (to := pays[0].customer) and (by_name := _whose(line, w["open"], {})) != {to}:
            # Who pays for whom is the same the next time. One who paid for another before can mean both of them, and then a person is asked.
            before = several(payers.get(_payer(line)) or payers.get(" ".join(sorted(words(line.payer))))) or (list(by_name) if len(by_name) == 1 else [])
            payers[_payer(line)] = [*(c for c in before if c != to), to]
    if not rows:
        raise MatchError("nothing was chosen", "matchnone")
    out, text = _out(bank, alone), io.StringIO()
    csv.writer(text, lineterminator="\r\n").writerows([heads, *rows])
    out.write_text(text.getvalue(), encoding="utf-8-sig", newline="")
    origin = {"first": str(bank), "second": str(invoices), "kind": "payments", "used": {"bank": b, "invoices": i}}
    home.write(_about(out), json.dumps({"list": _list(invoices), "lines": keys, "rows": rows, "after": noted(), "from": origin}, ensure_ascii=False))
    if not alone:
        home.write(_folder() / "payers.json", json.dumps(payers, ensure_ascii=False, indent=1))
        looked(flow, [n.key for n in w["lines"]], keys, gone is not None)
    return {"path": str(out), "rows": len(rows)}


def typed(row: dict[str, str], columns: dict[str, str]) -> str:
    """What a row types into the site. A list can come again with another status in a column that nobody uses."""
    return hashlib.sha256(json.dumps(sorted((n, " ".join(" ".join(row.get(p, "") for p in c.split(C.PLUS)).split())) for n, c in columns.items() if c), ensure_ascii=False).encode()).hexdigest()[:20] if columns else ""


def watch(path: Path, rows: list[dict[str, str]], journal: T.Journal, flow: str = "", columns: dict[str, str] | None = None) -> None:
    """Notes each row of a table that `make` wrote in the moment it goes in, so that the next list does not bring it again, also when the
    computer goes off in between. A payment is entered once; a row of other lists once by each flow. One that was begun and has no end may be in: a person is asked about it."""
    if not (about := home.read_json(_about(path), None)):
        return
    note = journal.note

    def both(row: T.Row, status: str, detail: str = "", result: str = "") -> None:
        note(row, status, detail, result)
        n, lists = row.line - 1, about.get("kind") == "lists"
        if n < len(about["lines"]) and list(rows[n].values())[:2] == about["rows"][n][:2]:
            key = about["lines"][n]
            home.add_line(_folder() / "entered.jsonl", {"line": key, "part": about["rows"][n][0], "of": about["lines"].count(key), "list": about["list"], "table": str(path.resolve()),
                                                        **({"flow": flow, "to": about.get("to", [""] * (n + 1))[n], "typed": typed(rows[n], columns or {})} if lists else {"amount": float(about["rows"][n][1])}), "status": "unsure" if status == "started" else status})
    journal.note = both  # type: ignore[method-assign]


def aside(path: Path) -> frozenset[str]:
    """The columns of a table that `make` wrote which hold what was there before, such as the old price. Nobody but a person chooses one of these."""
    return frozenset(home.read_json(_about(path), {}).get("aside", []))


def origin(path: Path) -> dict[str, Any]:
    """The two lists that a table was made of, and how. Nothing for any other table."""
    return dict(home.read_json(_about(path), {}).get("from") or {})


def noted() -> int:
    return len(home.lines(_folder() / "entered.jsonl"))


def elsewhere(path: Path, flow: str) -> list[bool]:
    """Which rows of a table that `make` wrote went in with another table since it was made."""
    about = home.read_json(_about(path), {})
    lines, lists = about.get("lines", []), about.get("kind") == "lists"
    if about.get("again"):
        return [False] * len(lines)
    last = {(e["line"], e["part"]): e["status"] for e in home.lines(_folder() / "entered.jsonl")[about.get("after", 0):] if e.get("flow") == (flow if lists else None) and e["table"] != str(path.resolve())}
    return [last.get((k, r[0])) == "done" for k, r in zip(lines, about.get("rows", []))]


# What waits for a person after a schedule matched two lists by itself ----------------------------------------------------


def _waits() -> Path:
    return _folder() / "waiting.json"


def left(flow: str) -> set[str]:
    """The rows that a person looked at and left out. A schedule does not enter them, and does not ask about them again."""
    return set(home.read_json(_waits(), {}).get(flow, {}).get("left", []))


def _keep(flow: str, now: dict[str, Any], keys: list[str], left_: list[str], told: str = "") -> None:
    """`since`: when each row began to wait. `told`: when the app last said that some wait for long. `held`: of a list that looks
    strange, the rows that are `sure`, the `odd` ones, and of these the ones that changed by the `same` factor. `strange`: what `lists.strange` said."""
    held = now.get("held") if {*(now.get("held") or {}).get("sure", [])} & {*keys} else None
    at, since = datetime.now().isoformat(timespec="seconds"), now.get("since", {})
    home.write(_waits(), json.dumps({**home.read_json(_waits(), {}), flow: {"wait": keys, "left": left_, "since": {k: since.get(k, at) for k in keys}, "told": told or now.get("told", "") if keys else "",
                                                                                         "held": held, "strange": now.get("strange") if held else None, "aside": now.get("aside")}}))


def looked(flow: str, all_: list[str], took: list[str], none: bool = False) -> None:
    """A person saw all of these rows and took some of them. `none`: it was all that waited, also when the list is another one by now."""
    now = home.read_json(_waits(), {}).get(flow, {})
    _keep(flow, now, [k for k in now.get("wait", []) if k not in all_ and not none], [*(k for k in now.get("left", []) if k not in all_), *(k for k in dict.fromkeys(all_) if k not in took)])


def held(flow: str) -> tuple[set[str], dict[str, list[str]]]:
    """(the rows that wait, the list that looks strange and was not entered)"""
    now = home.read_json(_waits(), {}).get(flow, {})
    return set(now.get("wait", [])), now.get("held") or {"sure": [], "odd": [], "same": []}


def wait(flow: str, keys: list[str], held: dict[str, list[str]] | None = None, strange: list[float] | None = None) -> int:
    """Keeps which rows wait, and says how many of them are new."""
    now = home.read_json(_waits(), {}).get(flow, {})
    _keep(flow, {**now, "held": held, "strange": strange or now.get("strange")}, keys, now.get("left", []))
    return len(set(keys) - set(now.get("wait", [])))


def late(flow: str) -> int:
    """How many rows wait for two days or more. 0 when the app said so less than two days ago: a list that nobody opens is said again, but not each day."""
    now, then = home.read_json(_waits(), {}).get(flow, {}), (datetime.now() - LATE).isoformat(timespec="seconds")
    n = sum(at <= then for at in now.get("since", {}).values())
    if not n or now.get("told", "") > then:
        return 0
    _keep(flow, now, now["wait"], now.get("left", []), datetime.now().isoformat(timespec="seconds"))
    return n


def leave(flow: str) -> None:
    """All that waits stays out. In a list that looked strange nobody said so of the rows that did fit: they are `aside` until a better list comes."""
    now = home.read_json(_waits(), {}).get(flow, {})
    if now.get("held"):
        home.write(_waits(), json.dumps({**home.read_json(_waits(), {}), flow: {**now, "aside": now["held"]}}))
    looked(flow, now.get("wait", []), [])


def still(held: dict[str, list[str]], here: set[str]) -> bool:
    """Whether a list is the strange one from before: enough of the rows that made it strange are in it."""
    return len(here & {*held["odd"]}) >= ODD or len(here & {*held.get("same", [])}) >= SAME


def better(flow: str, here: set[str]) -> None:
    """Whether this list is the strange one that a person left out. When the rows that did not fit are gone, the others count again."""
    now = home.read_json(_waits(), {}).get(flow, {})
    if (aside := now.get("aside")) and not still(aside, here):
        _keep(flow, {**now, "aside": None}, now.get("wait", []), [k for k in now.get("left", []) if k not in aside["sure"]])


def waiting(flow: str) -> dict[str, Any]:
    """{"waiting": how many rows, "since": when the first of them came, "strange": [rows, of how many, ...] when nothing of a list went in because of them}"""
    now = home.read_json(_waits(), {}).get(flow, {})
    return {"waiting": len(now.get("wait", [])), "since": min(now.get("since", {}).values(), default=""), "strange": now.get("strange")}


def same(path: Path, result: Path) -> None:
    """The result file can be given again as a table, with what was missing filled in."""
    if about := home.read_json(_about(path), None):
        home.write(_about(result), json.dumps(about, ensure_ascii=False))


def entered(flow: str, keys: list[str], types: frozenset[str] = frozenset()) -> list[dict[str, Any]]:
    """What a flow entered of rows of lists, the last note of each. `keys` and `types`: what is in the list now. When a price went from 10 to 12 and is 10
    again, the first 10 does not count any more: something else went to the same record later, and the list does not have that now."""
    last: dict[str, dict[str, Any]] = {}
    for e in home.lines(_folder() / "entered.jsonl"):
        if e.get("flow") == flow:
            last.pop(e["line"], None)
            last[e["line"]] = e
    out, over, here = [], set(), set(keys)
    for e in reversed(last.values()):
        if e["status"] in ("done", "unsure"):
            if e.get("to") not in over:
                out.append(e)
            if e.get("to") and e["line"] not in here and e.get("typed") not in types:
                over.add(e["to"])
    return out


def _entered(list_: str) -> tuple[set[str], set[str], dict[str, float]]:
    """(payments that are in, those that may be in, {invoice: what went in for it since this list of invoices was made})"""
    parts: dict[str, dict[str, dict[str, Any]]] = {}
    for e in home.lines(_folder() / "entered.jsonl"):
        if "flow" in e:
            continue
        parts.setdefault(e["line"], {})[e["part"]] = e
    done = {k for k, p in parts.items() if sum(e["status"] == "done" for e in p.values()) >= next(iter(p.values()))["of"]}
    paid: dict[str, float] = {}
    for e in (e for p in parts.values() for e in p.values() if e["status"] == "done" and e["list"] == list_):
        paid[e["part"]] = paid.get(e["part"], 0) + e["amount"]
    return done, {k for k, p in parts.items() if k not in done and any(e["status"] in ("done", "unsure") for e in p.values())}, paid
