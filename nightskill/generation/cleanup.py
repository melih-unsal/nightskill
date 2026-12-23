"""Takes away what learning added to a website.

A site has no fresh copy: the example items the explorers and the tests added ("nightskill test 7") stay there. After the
tests this deletes them again, with the delete tool the run just learned or with the Delete button of their own row, and
says which ones it could not delete. Only names with the word "nightskill" in them are touched: nobody else's item has it.

It runs in its own process (`python -m nightskill.generation.cleanup`), as the tests do, against the same daemon.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import time
from typing import Any, Iterable

from nightskill.generation.specs import no_item_named
from nightskill.log import get_logger

log = get_logger(__name__)
MARK = "nightskill"
MAX_NAMES = 20
MAX_COPIES = 6
MAX_PAGES = 8
SECONDS = 75.0


def example_names(values: Iterable[str]) -> list[str]:
    """The values that name an example item, each once: "nightskill test 7", not "Ada" and not "7"."""
    return list(dict.fromkeys(v.strip() for v in values if v and MARK in v.lower() and len(v.strip()) > len(MARK)))[:MAX_NAMES]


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


def _deleted(app: dict[str, Any], name: str, tool: dict[str, Any], rt: Any) -> bool:
    try:
        rt.run_tool(app, tool["spec"], {tool["param"]: name})
        return True
    except rt.ToolError:
        return False  # none by that name (any more)


async def clean_up(app: dict[str, Any], names: list[str], tools: list[dict[str, Any]], sandbox_url: str) -> dict[str, list[str]]:
    """What was deleted and what is left, both by name. Never raises: the tools ship either way."""
    if not names:
        return {"removed": [], "left": []}
    env = {**os.environ, "NIGHTSKILL_SANDBOX_URL": sandbox_url, "NIGHTSKILL_POLICY": "off", "NIGHTSKILL_FIND_WAIT": "1.5",
           "NIGHTSKILL_NO_FAILURE_LOG": "1"}
    try:
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "nightskill.generation.cleanup", env=env,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        try:
            out, err = await asyncio.wait_for(
                proc.communicate(json.dumps({"app": app, "names": names, "tools": tools}).encode()), SECONDS + 45)
        except TimeoutError:
            proc.kill()
            raise
        lines = out.decode(errors="ignore").strip().splitlines()
        if not lines:
            raise RuntimeError(err.decode(errors="ignore")[-300:])
        result = json.loads(lines[-1])
    except Exception as exc:  # noqa: BLE001 - said in the log and in the report, never at the cost of the run
        log.warning("cleanup_failed", error=str(exc)[:300])
        return {"removed": [], "left": names}
    log.info("cleanup_done", **result)
    return {"removed": result["removed"], "left": result["left"]}


if __name__ == "__main__":
    asked = json.loads(sys.stdin.read())
    print(json.dumps(clean(asked["app"], asked["names"], asked["tools"])))
