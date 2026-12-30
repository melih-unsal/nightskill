"""A site can say "Saved" and keep something else. After a job has saved a record, this opens the record again from the site, in a page of
its own, and compares what is there with what was typed. No model is asked, and nothing is clicked or sent: pages are only opened.

What can be compared is learned from the runs. A field that is empty now is told at once. A field that shows another text may only be written
in the site's own way, so that is told once a run has shown that this field gives back what was typed."""

from __future__ import annotations

import asyncio
import contextlib
import re
import time
from typing import TYPE_CHECKING, Any
from urllib.parse import unquote_plus, urljoin, urlparse

from nightskill.confirm import _names_one
from nightskill.drivers.words import fold

if TYPE_CHECKING:
    from nightskill.web_job import WebJob

SENT_S = 8.0  # for the site to take what was sent
LOOK_S = 8.0  # for a page to show what it has shown before
STILL_S = 0.4  # a page that loads nothing any more: no more comes after so long
BUSY_S = 3.0  # and so long on one that never stops loading
AGAIN_S = 1.5  # some sites show a change a moment later
TRIES = 2  # runs without finding the record, after which a job no longer looks for it
SURE = 2  # runs in which a text was on the page, after which it is wrong when it is not: once can be an accident
WORDS = r"[^\W\d]"
MONTHS = {m: n for n, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
DATE = re.compile(rf"\b\d{{4}}[-./]\d{{1,2}}[-./]\d{{1,2}}\b|\b\d{{1,2}}[-./]\d{{1,2}}[-./](?:\d{{4}}|\d{{2}})\b|\b\d{{1,2}}\.? {WORDS}{{3,}}\.? \d{{4}}\b|\b{WORDS}{{3,}}\.? \d{{1,2}},? \d{{4}}\b")
NUMBER = re.compile(r"(?<![\w.,])[-+]?\d[\d.,\u00a0\u202f' ]*\d|(?<![\w.,])\d")
PHONE = re.compile(r"(?:\+|\(|\b)\d[\d\s()./-]{6,}\d")
RISKY = re.compile(r"(?<![a-z])(delete|remove|destroy|log-?out|sign-?out|cancel|unsubscribe|submit|save|confirm|pay|checkout|approve|send)(?![a-z])", re.I)
FINDS = re.compile(r"\b(search|filter|find|look ?up|ara|bul|suche?n?|filtre|buscar|rechercher?)\b", re.I)

# The rows of lists and tables that have a text in them, the smallest ones, with the link that the row leads to.
ROWS = """text => {
  const plain = t => (t || '').normalize('NFKC').toLowerCase().replace(/\\s+/g, ' ').trim(), want = plain(text), out = [];
  const all = [...document.querySelectorAll('tr, [role=row], li, [role=listitem], article, [role=article]')].filter(e => e.getClientRects().length && plain(e.innerText).includes(want));
  for (const e of all.filter(e => !all.some(o => o !== e && e.contains(o))).slice(0, 40)) {
    const links = [...e.querySelectorAll('a[href]')], link = links.find(a => plain(a.innerText).includes(want)) || links[0] || e.closest('a[href]');
    const table = e.tagName === 'TR' && e.closest('table'), first = table && table.rows[0];
    let heads = table ? [...table.querySelectorAll('thead tr:last-child > *')] : [];
    if (!heads.length && first && first !== e && [...first.children].every(c => c.tagName === 'TH')) heads = [...first.children];
    const cells = heads.length === e.children.length ? heads.map((h, i) => [h.innerText, e.children[i].innerText]) : [];
    out.push({ cells, text: e.innerText + ' ' + [...e.querySelectorAll('input:not([type=hidden]):not([type=password]), textarea')].map(i => i.value).join(' '), href: link ? link.href : '' });
  }
  if (!out.length) { const a = [...document.querySelectorAll('a[href]')].filter(a => a.getClientRects().length && plain(a.innerText).includes(want)); if (a.length === 1) out.push({ text: a[0].innerText, href: a[0].href }); }
  return out;
}"""
VALUE = """e => {
  if (e.tagName === 'SELECT') return { choice: [...e.selectedOptions].flatMap(o => [o.label.trim(), o.value]) };
  if (['checkbox', 'radio'].includes(e.type)) return { on: e.checked };
  return { text: 'value' in e ? String(e.value) : e.innerText || '' };
}"""


# Is it the same? -------------------------------------------------------------------------------------------------------


def _days(text: str) -> set[tuple[int, int, int]]:
    """The days that a date can mean: 01/05/2027 is one in January or one in May."""
    if m := re.fullmatch(rf"(\d{{1,2}})\.? ({WORDS}{{3,}})\.? (\d{{4}})|({WORDS}{{3,}})\.? (\d{{1,2}}),? (\d{{4}})", text.strip()):
        day, month, year = (m.group(1), m.group(2), m.group(3)) if m.group(1) else (m.group(5), m.group(4), m.group(6))
        n = MONTHS.get(month[:3].casefold())
        return {(int(year), n, int(day))} if n else set()
    parts = [int(p) for p in re.findall(r"\d+", text)]
    if len(parts) != 3:
        return set()
    a, b, c = parts
    found = [(a, b, c)] if a > 999 else [(c if c > 99 else 2000 + c, a, b), (c if c > 99 else 2000 + c, b, a)]
    return {d for d in found if 1 <= d[1] <= 12 and 1 <= d[2] <= 31}


def _number(text: str) -> set[float]:
    """1,200.50 and 1.200,50 are one number, and 1,200 can be two."""
    raw = re.sub(r"[\s\u00a0\u202f'$\u20ac\u00a3\u20ba\u00a5%]|[A-Z]{3}", "", text)
    out = set()
    for thousand, point in ((",", "."), (".", ",")):
        if re.fullmatch(rf"[-+]?(\d+|\d{{1,3}}(\{thousand}\d{{2,3}})*)(\{point}\d+)?", raw):
            out.add(float(raw.replace(thousand, "").replace(point, ".")))
    return out


def _digits(text: str) -> str:
    return re.sub(r"\D", "", text)


def _plain(text: str) -> str:
    return " ".join(fold(text).split())


def kind(text: str) -> str:
    text = text.strip()
    if DATE.fullmatch(text) and _days(text):
        return "date"
    if PHONE.fullmatch(text) and re.match(r"[+(0]", text) and len(_digits(text)) >= 9 and not re.search(r"[.]", text):
        return "phone"
    if _number(text):
        return "number"
    return "text"


def within(want: str, text: str) -> bool:
    """Whether a page says a value, in its own way of writing: other capitals, another form of a date or a number, a long text cut off."""
    what, plain, mine = kind(want), _plain(text), _plain(want)
    if not mine:
        return True
    if re.search(rf"(?<!\w){re.escape(mine)}(?!\w)" if mine[0].isalnum() and mine[-1].isalnum() else re.escape(mine), plain):
        return True
    if what == "date":
        return any(_days(want) & _days(m.group()) for m in DATE.finditer(text))
    if what == "number":
        return any(_number(want) & _number(m.group()) for m in NUMBER.finditer(text))
    if what == "phone":  # with or without the code of the country
        return any(_digits(m.group())[-9:] == _digits(want)[-9:] for m in PHONE.finditer(text))
    return any(len(m.group(1)) >= 8 and mine.startswith(m.group(1).strip()) for m in re.finditer(rf"({re.escape(mine[:8])}[^\n]*?)(?:\u2026|\.\.\.)", plain))


# What to compare -------------------------------------------------------------------------------------------------------


def typed(job: WebJob, values: dict[str, str]) -> list[dict[str, Any]]:
    """What the run put into the fields of the site: {"key", "label", "want", "on"?, "calls", "finds"}. `finds`: it was only typed to find something."""
    from nightskill import web_job as W
    from nightskill.studio.flow import control, fact

    out: dict[str, dict[str, Any]] = {}
    for n, line in enumerate(job.steps):
        f = fact(job, n)
        name = f.get("input", "")
        if f.get("how") == "radio":  # the one that was chosen is ticked
            f = {**f, "kind": "tick", "on": True, "how": "", "label": str(W.fill(f["value"], values))}
        elif f["kind"] == "tick" and name:
            f = {**f, "on": W.ticked(values.get(name, ""))}
        if f["kind"] not in ("type", "choose", "tick") or "<<login." in line:
            continue
        calls = W.filled(line, values) if f.get("how") != "keys" else []
        label = str(job.inputs.get(name, {}).get("label") or f["label"] or name.partition(".")[0].replace("_", " ")).strip(" :*")
        key = name or f"{f['kind']} {label}"
        want = values.get(name, "") if name else str(W.fill(f.get("value", ""), values))
        if not label or f["kind"] != "tick" and not want.strip():
            continue
        after = W.parse(job.steps[n + 1]) if n + 1 < len(job.steps) else []
        seeks = bool(after) and after[-1][0] == "press" and n + 2 < len(job.steps) and control(after) == control(W.parse(line))
        about = control(calls) if calls else {}
        seeks = seeks or about.get("role") == "searchbox" or bool(FINDS.search(f["label"]))
        was = out.get(key) or {"calls": [], "finds": True}
        out[key] = {"key": key, "label": label, "want": want, "calls": [*was["calls"], *([calls] if calls and not f.get("how") and not seeks else [])],
                    "finds": was["finds"] and seeks, **({"on": f["on"]} if f["kind"] == "tick" else {})}
    return list(out.values())


def _base(key: str) -> str:
    """A list has one key for all of its entries."""
    return re.sub(r"\.\d+$", "", key)


async def quiet(page: Any, went: Any) -> None:
    """Waits until what the last step sent has an answer."""
    with contextlib.suppress(Exception):
        await page.wait_for_timeout(120)  # a click may send a moment later
        until = time.monotonic() + SENT_S
        while went.waits() and time.monotonic() < until:
            await page.wait_for_timeout(50)


class Sent:
    """Waits until the site has answered what a run sent to it."""

    def __init__(self, context: Any) -> None:
        self.open: set[Any] = set()
        self.context, self.last = context, 0.0
        context.on("request", self._goes)
        context.on("requestfinished", self._came)
        context.on("requestfailed", self._came)

    def _goes(self, request: Any) -> None:
        if request.method not in ("GET", "HEAD", "OPTIONS") and request.resource_type in ("document", "xhr", "fetch"):
            self.open.add(request)

    def _came(self, request: Any) -> None:
        if request in self.open:
            self.open.discard(request)
            self.last = time.monotonic()

    async def taken(self, page: Any) -> None:
        await page.wait_for_timeout(120)  # a click may send a moment later
        until = time.monotonic() + SENT_S
        while time.monotonic() < until and (self.open or time.monotonic() - self.last < 0.15):
            await page.wait_for_timeout(50)

    def end(self) -> None:
        for event, heard in (("request", self._goes), ("requestfinished", self._came), ("requestfailed", self._came)):
            with contextlib.suppress(Exception):
                self.context.remove_listener(event, heard)


# Looking ---------------------------------------------------------------------------------------------------------------


def _safe(url: str, host: str, wants: list[str]) -> bool:
    """Whether opening an address only shows something. One that has what was typed in it may be the form itself, sent once more."""
    to = urlparse(url)
    asked = _plain(unquote_plus(to.query))
    return to.scheme in ("http", "https") and to.netloc == host and not RISKY.search(f"{to.path}?{to.query}") and not any(_plain(w) in asked for w in wants if len(w) >= 3)


async def _own(page: Any, item: dict[str, Any]) -> str | bool | None:
    """What the field that was typed into has in it on this page. None: it is not here."""
    from nightskill.web_job import control

    found: list[str | bool] = []
    for calls in item["calls"]:
        with contextlib.suppress(Exception):  # not this kind of page
            at = control(page, calls)
            if await at.count() != 1:
                continue
            got = await at.evaluate(VALUE, timeout=1000)
            if "on" in item:
                found += [got["on"]] if "on" in got else []
            elif "choice" in got:
                found.append(next((c for c in got["choice"] if _plain(c) == _plain(item["want"])), got["choice"][0] if got["choice"] else ""))
            elif "text" in got:
                found.append(got["text"])
    return next((x for x in found if _fits(item, x)), found[0] if found else None)


def _fits(item: dict[str, Any], value: str | bool | None) -> bool:
    return value is not None and (value == item["on"] if "on" in item else within(item["want"], str(value)))


def _tells(want: str) -> bool:
    """Whether it says something that a page has this text. A short word or a number can stand there for something else."""
    return _names_one(want) or kind(want) in ("date", "phone")


def _heads(cells: list[list[str]] | None) -> dict[str, str]:
    """What a row has under each heading of its table."""
    return {_plain(head).strip(" :*"): cell for head, cell in cells or []}


def _is_it(items: list[dict[str, Any]], sure: list[dict[str, Any]], text: str, cells: list[list[str]] | None = None) -> bool:
    """Whether a text is about the record that was typed, and not about another one that has a department or a city in common with it."""
    asked = [i for i in items if "on" not in i]
    hits = [i for i in asked if within(i["want"], text)]
    heads = _heads(cells)
    against = sum(1 for i in asked if (cell := heads.get(_plain(i["label"]), "")).strip() and not within(i["want"], cell))
    if not hits or against > len(hits):
        return False
    return len(hits) > 1 or len(asked) < 3 or hits[0] in (sure[0], max(sure, key=lambda i: len(i["want"])))


async def _view(page: Any, items: list[dict[str, Any]], known: dict[str, str]) -> dict[str, Any]:
    """{"by": {key: how it was seen}, "empty": [...], "other": {key: text}, "link": of the row, "record": whether this is about the record at all,
    None when there are two that could be it}. `known`: how this page showed the fields before."""
    from nightskill.web_job import plain

    out: dict[str, Any] = {"by": {}, "empty": [], "other": {}, "link": "", "record": False}
    sure = [i for i in items if "on" not in i and kind(i["want"]) == "text" and _names_one(i["want"])]
    own = {i["key"]: await _own(page, i) for i in items}
    fits = {i["key"]: _fits(i, own[i["key"]]) for i in items}
    form = any(fits[i["key"]] for i in sure)
    # Its own page, also when no field is as typed: the fields that were here before are here, and what was typed is somewhere on it.
    page_of_it = form or any(known.get(_base(i["key"])) == "field" and own[i["key"]] is not None for i in items)
    text, rows = "", []
    if not page_of_it:
        for i in sorted(sure, key=lambda i: -len(i["want"])):
            found = [r for r in await page.evaluate(ROWS, i["want"]) if _is_it(items, sure, r["text"], r.get("cells"))]
            score = [sum(within(o["want"], r["text"]) for o in items if "on" not in o) for r in found]
            if found and score.count(max(score)) == 1:  # two that look the same: nobody can say which one it is
                rows = [found[score.index(max(score))]]
                break
            if found:
                return out | {"record": None}
    if rows:
        text, out["link"] = rows[0]["text"], rows[0]["href"]
    else:
        lines = plain(await page.aria_snapshot(mode="ai", timeout=3000)).splitlines()
        text = "\n".join(x for x in lines if not x.startswith(("option ", "url:")))
    out["record"] = bool(form or rows or any(within(i["want"], text) for i in sure) and _is_it(items, sure, text))
    if not out["record"]:
        return out
    heads = _heads(rows[0].get("cells")) if rows else {}
    for i in items:
        key, mine = i["key"], own[i["key"]]
        if page_of_it and fits[key]:
            out["by"][key] = "field"
            continue
        if page_of_it and mine is not None:
            shown = ("on" if mine else "off") if "on" in i else " ".join(str(mine).split())[:80]
            if shown:
                out["other"][key] = shown
            else:
                out["empty"].append(key)
        under = "on" not in i and _plain(heads.get(_plain(i["label"]).strip(" :*"), "")) == _plain(i["want"]) != ""  # a short word, such as VIP, says enough there
        if under or "on" not in i and _tells(i["want"]) and within(i["want"], text):
            out["by"][key] = "row" if rows else "text"
    return out


async def _open(context: Any, url: str, items: list[dict[str, Any]], known: dict[str, str], leads: bool) -> tuple[dict[str, Any], str]:
    """(what an address shows, `url` or the link of the row it is in). Looks until all that is known to come is there, or nothing more comes."""
    page = await context.new_page()
    idle = None
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=LOOK_S * 1000)
        idle = asyncio.ensure_future(page.wait_for_load_state("networkidle", timeout=LOOK_S * 2000))
        view, seen, since, until = {"by": {}, "empty": [], "other": {}, "link": "", "record": False}, None, time.monotonic(), time.monotonic() + LOOK_S
        while time.monotonic() < until:
            with contextlib.suppress(Exception):  # it is just changing
                view = await _view(page, items, known)
                now = (tuple(view["by"]), tuple(view["empty"]), tuple(view["other"].items()), view["link"], view["record"])
                if now != seen:
                    seen, since = now, time.monotonic()
            if known and all(view["by"].get(i["key"]) == known[_base(i["key"])] for i in items if _base(i["key"]) in known) or len(view["by"]) == len(items) or leads and view["link"]:
                break
            if time.monotonic() - since > (STILL_S if idle.done() else BUSY_S):
                break
            await page.wait_for_timeout(80)
        return view, page.url
    finally:
        await page.close()
        if idle:
            with contextlib.suppress(Exception):  # the page went before it was idle
                await idle


def _better(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return len(a["by"]) > len(b["by"])


async def _find(page: Any, items: list[dict[str, Any]], first: str, way: str, known: dict[str, str]) -> tuple[dict[str, Any], str]:
    """(what the site shows of the record, the way to it). `way`: the one that worked before."""
    host, wants = urlparse(page.url).netloc, [i["want"] for i in items]
    best: tuple[dict[str, Any], str] = ({"by": {}, "empty": [], "other": {}, "link": "", "record": False}, "")
    seen: set[str] = set()

    async def look(url: str, name: str, more: bool = True) -> None:
        nonlocal best
        if not url or url in seen or not _safe(url, host, wants):
            return
        seen.add(url)
        on = way == name or not way
        try:
            view, at = await _open(page.context, url, items, known if way == name else {}, way == f"{name}>link")
        except Exception:  # noqa: BLE001 - a page that does not open: there may be another way
            return
        if on and view["record"] and _better(view, best[0]):
            best = view, name
        if more and view["link"] and len(view["by"]) < len(items) and (not way or way == f"{name}>link"):
            await look(urljoin(at, view["link"]), f"{name}>link", False)

    if not way or way.startswith("link"):
        with contextlib.suppress(Exception):
            now = await _view(page, items, {})
            if not now["link"]:
                for i in sorted((i for i in items if "on" not in i and _names_one(i["want"])), key=lambda i: -len(i["want"])):
                    if len(found := await page.evaluate(ROWS, i["want"])) == 1 and found[0]["href"]:
                        now["link"] = found[0]["href"]
                        break
            await look(now["link"], "link", False)
    if (not way or way.startswith("here")) and len(best[0]["by"]) < len(items):
        await look(page.url, "here")
    if (not way or way.startswith("first")) and len(best[0]["by"]) < len(items):
        await look(first, "first")
    return best


def _judge(items: list[dict[str, Any]], view: dict[str, Any], mine: dict[str, Any]) -> dict[str, Any]:
    """{"same": [labels], "wrong": [{"key", "label", "typed", "is"}], "unseen": [labels]}. `mine`: what the job knows from its last runs."""
    out: dict[str, Any] = {"same": [], "wrong": [], "unseen": []}
    known, sure = mine.get("by", {}), mine.get("runs", 0) >= SURE
    if view["record"] is False and sure and mine.get("way") == "here" and "row" not in known.values():
        return out | {"wrong": [{"key": "", "label": "", "typed": "", "is": None}]}  # its own page has always been there
    for i in items:
        key, base = i["key"], _base(i["key"])
        by, field, now = view["by"].get(key), known.get(base) == "field", None
        if by == "field" or by and not (field and (key in view["empty"] or key in view["other"])):
            out["same"].append(i["label"])
            continue
        if key in view["empty"]:
            now = ""
        elif key in view["other"] and field:
            now = view["other"][key]
        elif not (view["record"] and sure and known.get(base) in ("row", "text") and "on" not in i and _tells(i["want"]) and kind(i["want"]) != "date"):
            out["unseen"].append(i["label"])
            continue
        out["wrong"].append({"key": base, "label": i["label"], "typed": i["want"] if "on" not in i else "on" if i["on"] else "off", "is": now})
    return {k: (list(dict.fromkeys(v)) if k != "wrong" else v) for k, v in out.items()}


def told(wrong: list[dict[str, Any]]) -> str:
    """In one line what the site has, for a log and a result file."""
    if not wrong[0]["label"]:
        return "the site says that it was saved, but opened again the record is not there"

    def one(w: dict[str, Any]) -> str:
        return f"{w['label']} is " + ("empty" if w["is"] == "" else "not there" if w["is"] is None else repr(w["is"])) + f", not {w['typed'][:80]!r}"
    return "it was saved, but opened again the site has something else: " + "; ".join(map(one, wrong))


async def check(page: Any, job: WebJob, values: dict[str, str], sent: Sent, first: str) -> dict[str, Any] | None:
    """Opens the record again and compares it. None: this job has nothing to compare, or no place to find it. Else what `_judge` gives,
    with "way" and "by" for `learn`."""
    mine = job.reopen
    if not job.acts or mine.get("off") or not mine.get("way") and mine.get("tries", 0) >= TRIES:
        return None
    items = [i for i in typed(job, values) if _base(i["key"]) not in mine.get("fine", [])]
    if not any("on" not in i and kind(i["want"]) == "text" and _names_one(i["want"]) for i in items):
        return None
    if all(i["finds"] for i in items):
        return None  # that it is there was known before
    known = {k: v for k, v in mine.get("by", {}).items() if k not in mine.get("fine", [])}
    await sent.taken(page)
    for attempt in range(2):
        view, way = await _find(page, items, first, mine.get("way", ""), known)
        out = _judge([i for i in items if not i["finds"]], view, {**mine, "by": known})
        if not out["wrong"]:
            break
        if not attempt:
            await asyncio.sleep(AGAIN_S)
    return {**out, "way": way, "by": {_base(k): v for k, v in view["by"].items() if k not in [w["key"] for w in out["wrong"]]}}


def line(said: dict[str, Any] | None) -> str:
    """What came of it in a sentence. Empty when nothing was looked at."""
    if not said or said["wrong"]:
        return ""
    if not said["same"]:
        return "It was not found again on the site, so nothing was compared"
    return f"Opened again on the site, as typed: {', '.join(said['same'])}" + (f". Not compared: {', '.join(said['unseen'])}" if said["unseen"] else "")


def learn(job: WebJob, said: dict[str, Any] | None) -> bool:
    """Keeps where the record was found and what could be compared there. Whether that is new."""
    if said is None:
        return False
    was = dict(job.reopen)
    if not said["way"]:
        if not was.get("way"):
            job.reopen = {**was, "tries": was.get("tries", 0) + 1}
    elif not said["wrong"]:
        runs = was.get("runs", 0) if was.get("way") else 0
        by = {k: v for k, v in was.get("by", {}).items() if runs >= SURE or v == "field" or said["by"].get(k) == v} if runs else {}
        job.reopen = {k: v for k, v in was.items() if k != "tries"} | {"way": said["way"], "by": {**(said["by"] if runs < SURE else {}), **by}, "runs": min(runs + 1, SURE)}
    return job.reopen != was

