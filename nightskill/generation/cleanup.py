"""Takes away what learning added to a website.

A site has no fresh copy: the example items the explorers and the tests added ("nightskill test 7") stay there. After the
tests this deletes them again, with the delete tool the run just learned or with the Delete button of their own row, and
says which ones it could not delete. Only names with the word "nightskill" in them are touched: nobody else's item has it.

A check box that was clicked there ("mark a task as done") is put back as it was, on the page where it was clicked or
where the item went. That happens after each group of the exploration and after each round of tests (`put_back`).

It runs in its own process (`python -m nightskill.generation.cleanup`), as the tests do, against the same daemon.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import time
from typing import Any, Callable, Iterable

from nightskill.generation.specs import no_item_named
from nightskill.log import get_logger

log = get_logger(__name__)
MARK = "nightskill"
_NO_NAME_RX = re.compile(r"pass|date|time|phone|url|link|code|colou?r|amount|price", re.I)  # what no word fits in
MAX_NAMES = 20
MAX_COPIES = 6
MAX_PAGES = 8
SECONDS = 75.0
LOOK_S = 1.5  # how long a page that is up is given to show an item


def example_names(values: Iterable[str]) -> list[str]:
    """The values that name an example item, each once: "nightskill test 7", not "Ada" and not "7"."""
    return list(dict.fromkeys(v.strip() for v in values if v and MARK in v.lower() and len(v.strip()) > len(MARK)))[:MAX_NAMES]


def _named(value: str) -> str:
    """The name of an example as cleanup finds it again: "Test task 1" is "nightskill Test task 1"."""
    if re.fullmatch(r"[^\s@]+@[^\s@]+", value) or not (re.search(r"\s", value) or value[0].isupper()):
        return MARK + value  # an address, a user name
    return f"{MARK} {value}"


def _adds(tool: Any) -> bool:
    """Whether a tool adds an item: it fills in a field, and its name or a button it clicks says so. One that translates or
    counts what it types is no such tool."""
    from nightskill.agents.subagent import ADD_RX
    from nightskill.generation.specs import creates_data

    return creates_data(tool) and (any(w in ("add", "create", "new", "insert", "register") for w in tool.name.split("_"))
                                   or any(s.op == "click" and ADD_RX.search(s.name or "") for s in tool.steps))


def mark_examples(tools: Iterable[Any], held: Callable[[str], bool]) -> None:
    """Every item the tests add to a site carries the word, whatever the model wrote: the first name a tool that adds types
    into a field is changed in the whole test (its setup, its check and what it expects). A value the app `held` before is
    somebody's own and stays."""
    from nightskill.generation.specs import SEARCH_NAME

    tools = list(tools)
    param: dict[str, str] = {}
    for t in tools:
        if not _adds(t):
            continue
        strings = {p.name for p in t.params if p.type == "string" and not _NO_NAME_RX.search(p.name)}
        for s in t.steps:
            m = re.fullmatch(r"\s*\{(\w+)\}\s*", s.text or "") if s.op == "type" else None
            if m and m.group(1) in strings and not SEARCH_NAME.search(s.name or ""):
                param[t.name] = m.group(1)
                break
    for t in tools:
        for case in t.tests:
            if case.done:  # shown once by a person, with these values
                continue
            check = [case.check] if case.check else []
            given = [(t.name, case.args), (t.name, case.contrast or []), *((c.tool, c.args) for c in [*case.setup, *check])]
            added = {a.value for tool, args in given for a in args if param.get(tool) == a.name}
            new = {v: _named(v) for v in added if re.search(r"[^\W\d_]", v) and "://" not in v and MARK not in v.lower() and not held(v)}
            if not new:
                continue
            rx = re.compile("|".join(rf"(?<!\w){re.escape(v)}(?!\w)" for v in sorted(new, key=len, reverse=True)))
            for a in [a for _, args in given for a in args]:
                a.value = new.get(a.value, a.value)
            for of, key in [(case, "expect_contains"), (case, "expect_equals"), *((c, "expect_contains") for c in check)]:
                if text := getattr(of, key):
                    setattr(of, key, rx.sub(lambda m: new[m.group(0)], text))


def delete_tools(tools: Iterable[Any]) -> list[dict[str, Any]]:
    """The tools that delete one item by its name, each with the argument that takes it: the one in the name or the row
    of its Delete, or of the click that opens the item before it."""
    from nightskill.agents.safety import undoes

    out = []
    for t in tools:
        if not t.destructive or len(t.params) != 1:
            continue
        clicks = [s for s in t.steps if s.op in ("click", "double_click")]
        last = next((n for n, s in enumerate(clicks) if undoes(s.name or "")), None)
        if last is None or no_item_named(t):
            continue
        for s in reversed(clicks[:last + 1]):
            if m := re.search(r"\{(\w+)\}", f"{s.row or ''} {s.name or ''}"):
                out.append({"spec": t.model_dump(), "param": m.group(1)})
                break
    return out


def _about(name: str, text: str) -> bool:
    return bool(re.search(rf"(?<!\w){re.escape(name.lower())}(?!\w)", " ".join((text or "").split()).lower()))


def shown(names: list[str], snap: dict[str, Any]) -> list[str]:
    """The names the screen shows, in an entry or a text. What stands in a field is not an item."""
    texts = [*(snap.get("texts") or []), *(e.get("name") or "" for e in snap.get("elements") or []),
             *(str(c) for t in snap.get("tables") or [] for r in t.get("rows") or [] for c in r)]
    return [n for n in names if any(_about(n, t) for t in texts)]


def own_deletes(name: str, snap: dict[str, Any], alone: bool = False) -> list[dict[str, Any]]:
    """The controls that delete this item: "Delete nightskill test 7", or the Delete in its row. On the item's own page
    (`alone`) its only Delete."""
    from nightskill.runtime.ns_runtime import _DESTROY_RX

    found = [e for e in snap.get("elements") or [] if e.get("role") in ("button", "link") and _DESTROY_RX.search(e.get("name") or "")]
    own = [e for e in found if _about(name, e["name"]) or _about(name, (e.get("attrs") or {}).get("context") or "")]
    return own or (found if alone and len(found) == 1 else [])


def _links_to(name: str, snap: dict[str, Any]) -> list[dict[str, Any]]:
    """The links that open this item: its name, and nothing else in them."""
    return [e for e in snap.get("elements") or [] if e.get("role") == "link" and " ".join((e.get("name") or "").split()) == name]


def _pages(app: dict[str, Any], snap: dict[str, Any]) -> list[str]:
    """The start page and the pages it links to on the same site: an example may be on any of them."""
    from urllib.parse import urljoin, urlsplit

    from nightskill.drivers.words import HARD_RX
    from nightskill.runtime.ns_runtime import _DESTROY_RX

    start = str(app.get("url") or "")
    out = [start]
    for e in snap.get("elements") or []:
        href, label = str((e.get("attrs") or {}).get("href") or ""), e.get("name") or ""
        if e.get("role") != "link" or not href or any(rx.search(f"{label} {href}") for rx in (_DESTROY_RX, HARD_RX)):
            continue
        url = urljoin(start, href).split("#")[0]
        if urlsplit(url)[:2] == urlsplit(start)[:2] and url not in out:
            out.append(url)
    return out[:MAX_PAGES]


def clean(app: dict[str, Any], names: list[str], tools: list[dict[str, Any]]) -> dict[str, list[str]]:
    from nightskill.runtime import ns_runtime as rt

    end, removed = time.monotonic() + SECONDS, []
    rt.reset_app(app)
    rt.launch(app)
    for name in names:
        for tool in tools:
            for _ in range(MAX_COPIES):  # every round of tests added it once more
                if time.monotonic() > end or not _deleted(app, name, tool, rt):
                    break
                removed.append(name)
    rt.reset_app(app)
    rt.launch(app)
    left: list[str] = []
    for url in _pages(app, rt.snapshot()):

        def look(url: str = url) -> dict[str, Any]:
            rt._act({"kind": "navigate", "text": url})
            return rt.snapshot()

        try:
            snap = look()
            for name in shown(names, snap):
                for _ in range(MAX_COPIES):
                    if time.monotonic() > end:
                        break
                    if own_deletes(name, snap):
                        done = rt.delete_with(lambda s, n=name: own_deletes(n, s))
                    elif links := _links_to(name, snap):
                        rt._act(rt._this_one(links[0]))
                        done = rt.delete_with(lambda s, n=name: own_deletes(n, s, alone=bool(shown([n], s))))
                    else:
                        break
                    snap = look()
                    if not done:
                        break
                    removed.append(name)
            # A log of what happened ("Recent actions") still names an item that is gone: it neither opens nor deletes it.
            left += [n for n in shown(names, snap) if n not in removed or own_deletes(n, snap) or _links_to(n, snap)]
        except rt.ToolError as exc:
            print(f"{url}: {exc}", file=sys.stderr)
    return {"removed": list(dict.fromkeys(removed)), "left": list(dict.fromkeys(left))}


def _box(tick: dict[str, Any], snap: dict[str, Any]) -> dict[str, Any] | None:
    """The check box a tick was on: the one of that name, of several the one in the same row. A box that names its state
    ("Mark Buy milk as not done") is known by its row. None when it is not certain."""
    boxes = [e for e in snap.get("elements") or [] if e.get("role") == tick["role"]]
    row = lambda e: " ".join(str((e.get("attrs") or {}).get("context") or "").split())  # noqa: E731
    named = [e for e in boxes if (e.get("name") or "") == tick["name"]]
    if len(named) != 1 or not tick["name"]:
        named = [e for e in named or boxes if tick["row"] and row(e) == tick["row"]]
    return named[0] if len(named) == 1 else None


def untick(app: dict[str, Any], ticks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Puts check boxes back as they were. Returns the ones it could not."""
    from nightskill.runtime import ns_runtime as rt

    end = time.monotonic() + SECONDS
    rt.launch(app)
    pages: list[str] | None = None
    left: list[dict[str, Any]] = []
    found_on: list[str] = []  # where the last ones were: the next is likely there too
    for tick in reversed(ticks):  # the last one first: what one box shows may depend on another
        on, tried = None, []

        def state(url: str, tick: dict[str, Any] = tick) -> tuple[dict[str, Any] | None, bool]:
            rt._act({"kind": "navigate", "text": url})
            until = time.monotonic() + LOOK_S
            while (e := _box(tick, rt.snapshot())) is None and time.monotonic() < until:
                time.sleep(0.4)
            return e, "checked" in ((e or {}).get("states") or [])

        try:
            while on != tick["on"] and time.monotonic() < end:
                if tried and pages is None:
                    rt._act({"kind": "navigate", "text": str(app.get("url") or "")})
                    pages = _pages(app, rt.snapshot())
                url = next((u for u in [*found_on, tick["url"], *(pages or [])] if u not in tried), None)
                if url is None:
                    break
                tried.append(url)
                e, on = state(url)
                if e is None:
                    on = None
                elif on == tick["on"]:
                    found_on = []
                else:
                    found_on = [url]
                    rt._act(rt._this_one(e))
                    time.sleep(0.5)
                    e, on = state(url)
                    # Gone from this page by the click: it went where it belongs, as an item that is open again does.
                    on = tick["on"] if e is None else on
        except rt.ToolError as exc:
            print(f"{tick['name']}: {exc}", file=sys.stderr)
        if on != tick["on"]:
            left.append(tick)
    return left


def about_tick(tick: dict[str, Any]) -> str:
    """A tick for the report: "Mark Buy milk as done (was off)"."""
    name = tick["name"] if len(tick["name"]) > 3 and tick["name"].lower() not in ("done", "select") else f"{tick['name']} {tick['row']}".strip()
    return f"{name[:80]} (was {'on' if tick['on'] else 'off'})"


def _deleted(app: dict[str, Any], name: str, tool: dict[str, Any], rt: Any) -> bool:
    try:
        rt.run_tool(app, tool["spec"], {tool["param"]: name}, keep=False)
        return True
    except rt.ToolError:
        return False  # none by that name (any more)


async def _run(what: dict[str, Any], sandbox_url: str) -> Any:
    env = {**os.environ, "NIGHTSKILL_SANDBOX_URL": sandbox_url, "NIGHTSKILL_POLICY": "off", "NIGHTSKILL_FIND_WAIT": "1.5",
           "NIGHTSKILL_NO_FAILURE_LOG": "1"}
    proc = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "nightskill.generation.cleanup", env=env,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    try:
        out, err = await asyncio.wait_for(proc.communicate(json.dumps(what).encode()), SECONDS + 45)
    except TimeoutError:
        proc.kill()
        raise
    lines = out.decode(errors="ignore").strip().splitlines()
    if not lines:
        raise RuntimeError(err.decode(errors="ignore")[-300:])
    return json.loads(lines[-1])


async def clean_up(app: dict[str, Any], names: list[str], tools: list[dict[str, Any]], sandbox_url: str) -> dict[str, list[str]]:
    """What was deleted and what is left, both by name. Never raises: the tools ship either way."""
    if not names:
        return {"removed": [], "left": []}
    try:
        result = await _run({"app": app, "names": names, "tools": tools}, sandbox_url)
    except Exception as exc:  # noqa: BLE001 - said in the log and in the report, never at the cost of the run
        log.warning("cleanup_failed", error=str(exc)[:300])
        return {"removed": [], "left": names}
    log.info("cleanup_done", **result)
    return {"removed": result["removed"], "left": result["left"]}


_left: dict[str, list[dict[str, Any]]] = {}  # run -> the ticks its explorers could not put back


async def put_back(app: dict[str, Any], driver: Any, sandbox_url: str, run_id: str) -> None:
    """Puts the check boxes back that were clicked in this slot since `driver.watch_ticks`. Never raises. What it could not
    put back is named at the end (`still_ticked`)."""
    if app.get("kind") != "web" or not hasattr(driver, "ticks"):
        return
    ticks: list[dict[str, Any]] = []
    try:
        # An example nightskill added is deleted at the end: how its box stands does not matter.
        ticks = [t for t in await driver.ticks() if MARK not in f"{t['name']} {t['row']}".lower()]
        await driver.watch_ticks(False)
        left = await _run({"app": app, "ticks": ticks}, sandbox_url) if ticks else []
        if ticks:
            log.info("ticks_put_back", ticks=len(ticks), left=len(left))
    except Exception as exc:  # noqa: BLE001
        log.warning("put_back_failed", error=str(exc)[:300])
        left = ticks
    _left.setdefault(run_id, []).extend(left)


def still_ticked(run_id: str, added: Iterable[str]) -> list[str]:
    """The check boxes that are not as they were, for the report. Not those of items that learning `added` itself."""
    own = [a for a in added if len(a.strip()) > 2]
    return list(dict.fromkeys(about_tick(t) for t in _left.pop(run_id, []) if not shown(own, {"texts": [t["name"], t["row"]]})))


if __name__ == "__main__":
    asked = json.loads(sys.stdin.read())
    print(json.dumps(untick(asked["app"], asked["ticks"]) if "ticks" in asked else clean(asked["app"], asked["names"], asked["tools"])))
