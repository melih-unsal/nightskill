"""Web apps: the lists, the records and the forms behind them, found, proven and turned into tools without a model.

The web counterpart of agents/forms.py. Most apps people work with in a browser are the same few pages again and
again: a list of records with a search box and filters, a record's form with a Save button, a form that adds one. An
explorer finds them one screen at a time and codegen writes a tool for the one field it saw change. This does:

    1. find     from the start page the app's own links are followed, one or two pages per route (ids folded: every
                customer's page is one page), and each page read: a table of records, its search box and filters, the
                form a row opens, the form that adds a record
    2. prove    only on an app that runs on this computer or its private network, never in your own account: every field
                of one record gets another value, Save, the page is opened again, and a field that kept it is one a tool
                can set; then the old values are put back. A new record is added and looked for in its list
    3. tools    (generation/webforms.py) list a kind of record, read one, change any of its fields, add one

On a public site nothing is submitted: its lists are read and its forms only looked at.
"""

from __future__ import annotations

import asyncio
import ipaddress
import re
import socket
import time
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import parse_qsl, urlparse

from pydantic import BaseModel, Field

from nightskill.agents.forms import FormField, same_value
from nightskill.agents.safety import forbidden_by_rules, is_hard_danger
from nightskill.agents.survey import NO_SWEEP
from nightskill.drivers.base import Action, Element, Snapshot
from nightskill.drivers.statehash import normalize_route
from nightskill.log import get_logger
from nightskill.runtime.ns_runtime import SCREENS, SCROLL_S, web_form, web_value

log = get_logger(__name__)

MAX_PAGES = 45
FIND_SECONDS = 300.0
PROVE_SECONDS = 420.0
MAX_OPTIONS = 40   # of a filter: more than these are data
ALONE_MAX = 4      # fields of a form tried one at a time after the round that sets them all
# Pages that end the session or are about it, whatever they are called in the address.
AVOID = re.compile(r"(log|sign)[-_ ]?(out|off|in|up)|delete|remove|destroy|password|unsubscribe|export|download|"
                   r"\.(pdf|csv|xlsx?|zip|xml|json)$", re.I)
# Records that decide who may use the app: changing one can lock the run out, so they are only read.
ACCESS = re.compile(r"\b(auth|users?|accounts?|groups?|roles?|permissions?|profile|tokens?|keys?|settings|config|billing)\b", re.I)
CREATE = re.compile(r"\b(add|new|create)\b", re.I)
EDIT = re.compile(r"^(edit|change|modify)\b", re.I)
OPENS_ROW = re.compile(r"^(edit|change|modify|open|view|show|details?)\b", re.I)  # the same link in every row of a list
PLACEHOLDER = re.compile(r"^\W*(select|choose|pick|please|none|any|all)\b|^\W*$", re.I)
CHROME = re.compile(r"/(nav|header|footer|aside)\d+(/|$)")  # the page around the content
UNTYPED = ("date", "time", "datetime-local", "month", "week", "file", "color", "hidden")

Relaunch = Callable[[], Awaitable[Snapshot]]


class WebFilter(BaseModel):
    name: str
    options: list[str]
    sample: str = ""       # an option seen to change the rows
    sample_row: str = ""   # a row it shows


class WebForm(BaseModel):
    path: str = ""         # the page of the form: one record's for a form that changes it
    title: str = ""
    save: str = ""
    save_css: str = ""
    save_role: str = "button"
    fields: list[FormField] = Field(default_factory=list)
    works: bool = False    # create: a record added with it showed in the list
    made: dict[str, str] = Field(default_factory=dict)  # create: what that record held, by field


class WebList(BaseModel):
    path: str
    title: str = ""
    subject: str = ""      # customer
    columns: list[str] = Field(default_factory=list)
    rows: int = 0
    first: dict[str, str] = Field(default_factory=dict)  # its first record, by column
    item: str = ""         # the name of the link that opens the first record
    item_column: str = ""
    row_link: str = ""     # the name of the link that opens a record when every row has the same ("Edit")
    opens: str = ""        # the link on a record's page that leads to its form ("Edit"), "" when the page is the form
    search: dict[str, str] = Field(default_factory=dict)  # {"role", "name", "css"}
    finds_item: bool = False  # searching for a record's name shows it
    filters: list[WebFilter] = Field(default_factory=list)
    record: str = ""       # the path of the first record's page
    detail: bool = False   # that page shows the record and no form
    edit: WebForm | None = None
    create: WebForm | None = None


def private(url: str) -> bool:
    """Whether the app runs on this computer or a private network: the only place where forms are submitted."""
    host = urlparse(url).hostname or ""
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".test")):
        return True
    try:
        found = {ipaddress.ip_address(i[4][0]) for i in socket.getaddrinfo(host, None)}
    except (OSError, ValueError):
        return False
    return bool(found) and all(a.is_private or a.is_loopback for a in found)


def _dump(elements: list[Element]) -> list[dict[str, Any]]:
    return [e.model_dump() for e in elements]


async def whole_page(driver: Any) -> tuple[Snapshot, list[Element]]:
    """The page and every control on it: a snapshot lists the ones on the screen, so a long page is scrolled."""
    snap = await driver.snapshot()
    seen = {e.path: e for e in snap.elements}
    for _ in range(SCREENS):
        await driver.act(Action(kind="scroll", delta=5))
        await asyncio.sleep(SCROLL_S)
        new = [e for e in (await driver.snapshot()).elements if e.path not in seen]
        if not new:
            break
        seen.update({e.path: e for e in new})
    return snap, list(seen.values())


async def go(driver: Any, path: str) -> bool:
    return (await driver.act(Action(kind="navigate", text=path))).ok


def _path(url: str) -> str:
    u = urlparse(url)
    return u.path or "/"


def _address(url: str) -> str:
    """The path with its query: a record's page may be /product/edit?id=1."""
    u = urlparse(url)
    return (u.path or "/") + (f"?{u.query}" if u.query else "")


def _href(e: Element) -> str:
    href = "" if e.attrs.get("external") or e.attrs.get("popup") else str(e.attrs.get("href") or "")
    return href if href.startswith("/") else ""


def subject_of(path: str, title: str = "") -> str:
    """What a list's records are called: '/admin/crm/customers/' holds customer records."""
    words = [w for w in re.split(r"[/_.-]+", path) if w and not w.isdigit()]
    names = [w for w in words if w.lower() not in ("admin", "list", "index", "all", "view", "app", "html", "php", "aspx")]
    name = re.sub(r"[^a-z0-9]+", "_", (names[-1] if names else title.split("|")[0].split(" - ")[0]).lower()).strip("_") or "record"
    if name.endswith("ies") and len(name) > 4:
        return name[:-3] + "y"
    if re.search(r"(x|ch|sh|ss)es$", name):
        return name[:-2]
    return name[:-1] if name.endswith("s") and not name.endswith("ss") and len(name) > 3 else name


def main_table(snap: Snapshot) -> dict[str, Any] | None:
    """The page's table of records: headers over at least two columns, and rows."""
    tables = [t for t in snap.tables if sum(bool(str(c).strip()) for c in t.get("columns") or []) >= 2 and t.get("rows")]
    return max(tables, key=lambda t: len(t["rows"]), default=None)


def record(columns: list[str], row: list[Any]) -> dict[str, str]:
    return {c: str(v or "").strip() for c, v in zip(columns, row) if str(c).strip()}


def row_links(table: dict[str, Any], elements: list[Element]) -> tuple[int, list[tuple[str, Element]]]:
    """(the column that names the records, each record's name with the link that opens it): the links named after a
    cell, else the link every row has ("Edit")."""
    links = [e for e in elements if e.role == "link" and _href(e) and re.search(r"/(tbody|tr)\d+(/|$)", e.path)]
    column, named = _named_links(table, links)
    return (column, [(e.name.strip(), e) for e in named]) if named else _same_links(table, links)


def _same_links(table: dict[str, Any], links: list[Element]) -> tuple[int, list[tuple[str, Element]]]:
    rows = [[str(v or "").strip() for v in r] for r in table["rows"]]
    for name in dict.fromkeys(e.name.strip() for e in links if OPENS_ROW.search(e.name.strip())):
        at = {int(m.group(1)): e for e in links if e.name.strip() == name and (m := re.search(r"/tr(\d+)(/|$)", e.path))}
        if set(at) != set(range(len(rows))) or len({_href(e) for e in at.values()}) != len(rows):
            continue
        # One page for all of them, told apart by an id or a query: an index of sections opens a page of its own each.
        routes = {normalize_route(_path(_href(e))) for e in at.values()}
        if len(routes) != 1 or not ("#" in next(iter(routes)) or all("?" in _href(e) for e in at.values())):
            continue
        # Named by the column that tells the rows apart best, words before numbers. Two may share a name.
        apart = {c: len({r[c] for r in rows}) for c, head in enumerate(table["columns"]) if str(head).strip()
                 and all(len(r) > c and r[c] for r in rows)}
        apart = {c: n for c, n in apart.items() if n * 2 > len(rows)}
        words = [c for c in apart if not any(re.fullmatch(r"[-\d.,:/ ]+|true|false", r[c]) for r in rows)]
        if apart:
            column = max(words or apart, key=lambda c: apart[c])
            return column, [(rows[i][column], at[i]) for i in range(len(rows))]
    return -1, []


def _named_links(table: dict[str, Any], links: list[Element]) -> tuple[int, list[Element]]:
    best: tuple[int, list[Element]] = (-1, [])
    for c in range(len(table["columns"])):
        cells = {str(r[c] or "").strip() for r in table["rows"] if c < len(r)} - {""}
        named = [e for e in links if e.name.strip() in cells]
        if len({_href(e) for e in named}) == len(named) and len(named) > len(best[1]):
            best = c, named
    # Records of one kind share a route (/customer/#/) or, named by words, a folder. An index of the app's sections
    # links each row to a list of its own.
    routes = {normalize_route(_path(_href(e))) for e in best[1]}
    folders = {_path(_href(e)).rstrip("/").rsplit("/", 1)[0] for e in best[1]}
    alike = len(routes) == 1 and "#" in next(iter(routes)) or len(best[1]) >= 4 and len(folders) == 1
    return best if alike and len(best[1]) * 2 >= len(table["rows"]) else (-1, [])


def find_filters(path: str, elements: list[Element], shown: set[str]) -> list[tuple[str, dict[str, str]]]:
    """(query argument, {option: address}) of the links that narrow this list: they stay on its page and set one
    argument of the address. Sorting and paging are not filters, nor is an option two filters share."""
    groups: dict[str, dict[str, str]] = {}
    for e in elements:
        href = _href(e)
        u = urlparse(href)
        query = parse_qsl(u.query)
        name = e.name.strip()
        if e.role == "link" and u.path == path and len(query) == 1 and name and name not in shown \
                and not re.search(r"^(o|ord|order|order_?by|sort|sort_?by|dir|p|page|per_?page|limit|offset|start|_\w+)$", query[0][0], re.I):
            groups.setdefault(query[0][0], {}).setdefault(name, href)
    names = [n for g in groups.values() for n in g] + [e.name.strip() for e in elements if e.role == "link" and CHROME.search(e.path)]
    out = []
    for arg, options in groups.items():
        options = {n: h for n, h in options.items() if names.count(n) == 1}
        if 2 <= len(options) <= MAX_OPTIONS:
            out.append((arg, options))
    return out


def fields_of(found: dict[str, dict[str, Any]]) -> list[FormField]:
    out = []
    for name, e in found.items():
        attrs, value = e.get("attrs") or {}, web_value(e)
        out.append(FormField(
            key=name, label=e.get("name") or name, role=e["role"], value="" if isinstance(value, bool) else str(value),
            checked=value if isinstance(value, bool) else None, options=[o for o in (attrs.get("options") or "").split(" | ") if o],
            enabled="insensitive" not in (e.get("states") or []), css=attrs.get("css") or "", kind=attrs.get("type") or "",
            required=bool(attrs.get("required"))))
    return out


def read_web_form(snap: Snapshot, elements: list[Element]) -> WebForm | None:
    found, save = web_form(_dump(elements))
    if not found or save is None:
        return None
    return WebForm(path=_address(snap.url), title=snap.window_title.split("|")[0].strip(), save=save["name"],
                   save_css=(save.get("attrs") or {}).get("css") or "", fields=fields_of(found))


def _may_open(e: Element, start: str, rules: list[str]) -> bool:
    href, name = _href(e), e.name.strip()
    if not href or AVOID.search(href) or AVOID.search(name):
        return False
    base = start.rsplit("/", 1)[0] + "/"  # an app under /admin/ is not the site's front page
    if not (_path(href) + "/").startswith(base):
        return False
    return not (NO_SWEEP.search(name) or is_hard_danger(name) or forbidden_by_rules(name, rules))


async def discover(driver: Any, start_url: str, *, rules: list[str] | None = None,
                   on_step: Callable[[str], None] | None = None, seconds: float = FIND_SECONDS) -> list[WebList]:
    """The app's lists, each with what it opens. Links are followed and searches made, nothing is submitted."""
    step = on_step or (lambda _m: None)
    rules, deadline = rules or [], time.monotonic() + seconds
    snap, elements = await whole_page(driver)
    start = _path(snap.url or start_url)
    queue, asked = [start], {start}
    seen_routes: dict[str, int] = {}
    lists: list[WebList] = []
    creates: dict[str, WebForm] = {}
    pages = 0

    def follow(found: list[Element]) -> None:
        for e in found:
            href = _href(e).split("#")[0]
            # A page once, whatever its query says: /orders?sort=2 is the page of orders.
            if href and _path(href) not in asked and _may_open(e, start, rules):
                asked.add(_path(href))
                queue.append(href)
    while queue and pages < MAX_PAGES and time.monotonic() < deadline:
        path = queue.pop(0)
        route = normalize_route(_path(path))
        if seen_routes.get(route, 0) >= (1 if "#" in route else 2):
            continue
        if not await go(driver, path):
            continue
        pages += 1
        seen_routes[route] = seen_routes.get(route, 0) + 1
        snap, elements = await whole_page(driver)
        if normalize_route(_path(snap.url)) != route and AVOID.search(snap.url):
            continue  # sent to a login page
        table, form = main_table(snap), read_web_form(snap, elements)
        column, links = row_links(table, elements) if table is not None else (-1, [])
        if form is not None and (CREATE.search(form.title) or CREATE.search(path)):
            creates[_path(path)] = form
        elif table is not None and links:
            found = await _read_list(driver, snap, elements, table, column, links)
            lists.append(found)
            step(f"list '{found.title}': {found.rows} rows of {found.subject}, columns {', '.join(found.columns[:6])}"
                 + (", with search" if found.search else "")
                 + (f", filters {', '.join(f.name for f in found.filters)}" if found.filters else "")
                 + (f", a record's form with {len(found.edit.fields)} fields" if found.edit else ""))
        in_rows = {e.path for _, e in links}
        follow([e for e in elements if e.role == "link" and e.path not in in_rows])
    for found in lists:  # the form that adds a record lives under its list's address, or is named after it
        near = [f for p, f in creates.items() if p.startswith(found.path.rstrip("/") + "/")
                or found.subject in re.split(r"[^a-z0-9]+", f.title.lower())]
        if near:
            found.create = near[0]
    step(f"{pages} pages opened: {len(lists)} lists, {sum(bool(x.edit) for x in lists)} with a record's form, "
         f"{sum(bool(x.create) for x in lists)} with a form that adds one")
    return lists


async def _rows(driver: Any) -> list[dict[str, str]]:
    snap = await driver.snapshot()
    table = main_table(snap)
    return [record(table["columns"], r) for r in table["rows"]] if table else []


async def _read_list(driver: Any, snap: Snapshot, elements: list[Element], table: dict[str, Any], column: int,
                     links: list[tuple[str, Element]]) -> WebList:
    path = _path(snap.url)
    columns = [str(c).strip() for c in table["columns"]]
    rows = [record(columns, r) for r in table["rows"]]
    names = [n for n, _ in links]
    links = [x for x in links if names.count(x[0]) == 1] or links  # the sample record: one no other shares its name with
    found = WebList(path=path, title=snap.window_title.split("|")[0].strip(), subject=subject_of(path, snap.window_title),
                    columns=[c for c in columns if c], rows=len(rows), first=next((r for r in rows if r.get(columns[column]) == links[0][0]), rows[0]), item=links[0][0],
                    item_column=columns[column], record=_address(_href(links[0][1])),
                    row_link="" if links[0][1].name.strip() == links[0][0] else links[0][1].name.strip())
    item_row = next((r for r in rows if r.get(found.item_column) == found.item), rows[0])
    box = next((e for e in elements if e.role == "textbox" and not CHROME.search(e.path)
                and (e.attrs.get("search") or e.attrs.get("type") == "search")), None)
    if box is not None:
        for text in dict.fromkeys([found.item, *(v for v in item_row.values() if len(v) > 3)]):
            await go(driver, path)
            await _type(driver, box, text)
            await driver.act(Action(kind="key", keys="Return"))
            now = await _rows(driver)
            if now and len(now) < len(rows) and item_row in now:
                found.search = {"role": box.role, "name": box.name, "css": str(box.attrs.get("css") or ""), "text": text,
                                "row": item_row.get(found.item_column) or ""}
                found.finds_item = text == found.item
                break
            if len(rows) == 1:
                break
    shown = {v for r in rows for v in r.values()} & set(names)
    for arg, options in find_filters(path, elements, shown):
        await_changed = WebFilter(name=re.sub(r"[^a-z0-9]+", "_", arg.split("__")[0].lower()).strip("_") or "filter",
                                  options=list(options))
        for option, href in list(options.items())[:5]:
            await go(driver, href)
            now = await _rows(driver)
            if now and now != rows and len(now) < len(rows):
                await_changed.sample, await_changed.sample_row = option, now[0].get(found.item_column) or ""
                same = [c for c in found.columns if all(r.get(c) == option for r in now)]
                if same:  # named after the column it narrows, as a person would call it
                    await_changed.name = re.sub(r"[^a-z0-9]+", "_", same[0].lower()).strip("_") or await_changed.name
                break
        if await_changed.sample:
            found.filters.append(await_changed)
    await go(driver, found.record)
    snap, elements = await whole_page(driver)
    found.edit = read_web_form(snap, elements)
    if found.edit is None:
        button = next((e for e in elements if e.role in ("link", "button") and EDIT.search(e.name.strip())
                       and not CHROME.search(e.path)), None)
        found.detail = bool(snap.texts)
        if button is not None and (await driver.act(_on("click", button))).ok:
            snap, elements = await whole_page(driver)
            if (form := read_web_form(snap, elements)) is not None:
                found.edit, found.opens = form, button.name.strip()
    return found


def _on(kind: str, e: Element, **more: Any) -> Action:
    return Action(kind=kind, selector=e.selector(), **more)


def _field_action(f: FormField, value: str) -> Action | None:
    sel = {"role": f.role, "name": f.label, **({"css": f.css} if f.css else {})}
    if f.checked is not None:
        return Action(kind="click", selector=sel)
    if f.role == "combobox":
        return Action(kind="select", selector=sel, text=value)
    return Action(kind="type", selector=sel, text=value, clear=True)


async def _type(driver: Any, e: Element, text: str) -> None:
    await driver.act(_on("type", e, text=text, clear=True))


def other_value(f: FormField) -> str | None:
    """Another value the field may hold, near the one it has; None when it cannot be told."""
    if not f.enabled or f.kind in UNTYPED:
        return None
    if f.checked is not None:
        return "off" if f.checked else "on"
    if f.role == "combobox":
        return next((o for o in f.options if o != f.value and not PLACEHOLDER.search(o)), None)
    v = f.value.strip()
    if f.kind == "number" or re.fullmatch(r"-?\d+(\.\d+)?", v):
        if not v:
            return "2"
        return str(int(v) + 1) if "." not in v else f"{float(v) + 1:.{len(v.split('.')[1])}f}"
    if f.kind == "email" or re.fullmatch(r"[^@\s]+@[^@\s]+\.\w+", v):
        return "nightskill.test@example.com"
    if f.kind == "url":
        return "https://example.com/nightskill"
    if f.kind == "tel":
        return "5550100"
    return f"{v} two" if v else f"Test {f.key.lower()}"


async def _fill(driver: Any, form: WebForm, values: list[tuple[FormField, str]]) -> bool:
    """Sets the fields on the open page and saves."""
    for f, value in values:
        if f.checked is not None and (value == "on") == f.checked:
            continue
        act = _field_action(f, value)
        if act is None or not (await driver.act(act)).ok:
            return False
    sel = {"role": form.save_role, "name": form.save, **({"css": form.save_css} if form.save_css else {})}
    return (await driver.act(Action(kind="click", selector=sel))).ok


async def _state(driver: Any, path: str) -> dict[str, FormField] | None:
    if not await go(driver, path):
        return None
    form = read_web_form(*await whole_page(driver))
    return {f.key: f for f in form.fields} if form else None


def _held(now: dict[str, FormField], f: FormField, want: str) -> bool:
    g = now.get(f.key)
    if g is None:
        return False
    return (g.checked == (want == "on")) if f.checked is not None else same_value(g.value, want)


def _value(f: FormField) -> str:
    return ("on" if f.checked else "off") if f.checked is not None else f.value


async def prove(driver: Any, lists: list[WebList], *, on_step: Callable[[str], None] | None = None,
                seconds: float = PROVE_SECONDS) -> int:
    """Changes one record of each list and puts it back, and adds one: the number of proven fields. The caller has
    checked that the app is a private one."""
    step, deadline, total = on_step or (lambda _m: None), time.monotonic() + seconds, 0
    for found in lists:
        if ACCESS.search(re.sub(r"[/_-]+", " ", found.path)):
            for f in (found.edit.fields if found.edit else []):
                f.why = "it decides who may use the app: not tried"
            continue
        if time.monotonic() > deadline:
            break
        if found.edit is not None:
            total += (n := await _prove_edit(driver, found.edit))
            step(f"form '{found.edit.title}' of '{found.subject}': {n} of {len(found.edit.fields)} fields hold a new value")
        if found.create is not None:
            await _prove_create(driver, found)
            step(f"form '{found.create.title}': " + ("a new record shows in its list" if found.create.works else
                                                     "a new record did not show in its list"))
    return total


async def _prove_edit(driver: Any, form: WebForm) -> int:
    before = await _state(driver, form.path)
    if before is None:
        return 0
    todo = [(f, v) for f in form.fields if (v := other_value(f)) is not None]
    for f in form.fields:
        if other_value(f) is None:
            f.why = "greyed out" if not f.enabled else "no other value to try is known"

    async def attempt(values: list[tuple[FormField, str]]) -> None:
        if not await go(driver, form.path) or not await _fill(driver, form, values):
            return
        now = await _state(driver, form.path) or {}
        for f, v in values:
            if _held(now, f, v):
                f.proven = v if f.checked is not None else now[f.key].value
            else:
                f.why = f"it did not keep {v!r}"
        # Back as it was. A field that did not hold is set too: another one may have worked it out.
        back = [(now[f.key], _value(before[f.key])) for f, _ in values if f.key in now and f.key in before
                and _value(now[f.key]) != _value(before[f.key])]
        if back and await go(driver, form.path) and await _fill(driver, form, back):
            left = await _state(driver, form.path) or {}
            if any(k in left and _value(left[k]) != _value(b) for k, b in before.items()):
                log.warning("record_not_restored", path=form.path)
    await attempt(todo)
    for f, v in [(f, v) for f, v in todo if f.proven is None][:ALONE_MAX]:  # one refused value keeps the page from saving
        await attempt([(f, v)])
    return sum(f.proven is not None for f in form.fields)


def stamp() -> str:
    return str(int(time.time()))[-6:]


def _new(value: str, mark: str) -> str:
    """A test value no earlier run left in the app: its record would be refused (an email used twice) or taken for the
    new one."""
    if value == "nightskill.test@example.com":
        return f"nightskill.test{mark}@example.com"
    return f"{value} {mark}" if value.startswith("Test ") else value


async def _prove_create(driver: Any, found: WebList) -> None:
    form = found.create
    assert form is not None
    if not await go(driver, form.path):
        return
    values, mark = [], stamp()
    for f in form.fields:
        v = f.value if f.role == "combobox" and f.value and not PLACEHOLDER.search(f.value) else other_value(f)
        v = _new(v, mark) if v is not None else None
        if v is not None and f.checked is None:
            values.append((f, v))
        elif f.required:
            return  # a field that must be given and cannot be (a file, a date)
    if not await _fill(driver, form, values):
        return
    text = next((v for f, v in values if f.role == "textbox" and not f.kind and f.required), "") or next(
        (v for f, v in values if f.role == "textbox" and not f.kind), "")
    if not text:
        return
    await go(driver, found.path)
    form.works = any(text in r.values() for r in await _rows(driver))
    form.made = {f.key: v for f, v in values} if form.works else {}
    for f, v in values:
        f.proven = v if form.works else None


def text(lists: list[WebList]) -> str:
    """What is learned already, for the planner."""
    lines = []
    for x in lists:
        kept = [f.key for f in (x.edit.fields if x.edit else []) if f.proven is not None]
        lines.append(f"- the list of {x.subject} records at {x.path}" + (", searched by text" if x.search else "")
                     + (f", filtered by {', '.join(f.name for f in x.filters)}" if x.filters else "")
                     + (f"; reading a {x.subject}" if x.edit or x.detail else "")
                     + (f"; changing its {', '.join(kept[:12])}" if kept else "")
                     + (f"; adding a {x.subject}" if x.create and x.create.works else ""))
    return "\n".join(lines)
