"""Generation pipeline: verified knowledge -> tool specs -> FastMCP server + Agent Skills -> tests -> report."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
from datetime import datetime, timezone
from typing import Any, Callable, Iterable

from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import and_, desc, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from nightskill import samples
from nightskill.agents import catalog as capcat
from nightskill.agents import graph_store
from nightskill.agents.login import refresh_login
from nightskill.agents.safety import edge_blocked, selector_of
from nightskill.config import get_app, get_settings
from nightskill.db.engine import get_engine
from nightskill.db.tables import cost_entries, memory_l2, memory_l3, runs, skills
from nightskill.events import emit
from nightskill.agents.safety import app_rules, forbidden_by_rules
from nightskill.generation import render as R
from nightskill.generation.claims import only_what_holds
from nightskill.generation.direct import find_direct
from nightskill.generation.mend import correct, drop_unused, type_what_is_given, waits_for_a_file, way_from
from nightskill.generation.cleanup import clean_up, delete_tools, example_names, mark_examples, put_back, still_ticked
from nightskill.generation.specs import (QUERY_ROLES, SEARCH_NAME, CodegenOutput, Step, ToolSpec, acts_for_real, annotate, bulk_nobody_asked,
                                         clean_name,
                                         called_by_tests, name_the_row, no_item_named, confidence_from_evidence, reads_first, reads_only,
                                         fix_row_names, fix_table_reads, grounding_problem, mark_untested, name_the_contact,
                                         simplify_batch,
                                         seen_controls, repeats_other_tool, same_steps, setup_problem,
                                         add_contrast, expect_new_words, fix_reads, ground_options, leave_open, read_own_number, test_by_picture,
                                         seen_toggles,
                                         validate_spec, words_of_both)
from nightskill.drivers.base import account_mode
from nightskill.generation.other_screens import settle
from nightskill.generation.testing import claude_e2e, e2e_case, removed_rows, run_pytest, step_traces, trace_file
from nightskill.log import get_logger
from nightskill.runtime.ns_runtime import PICTURE_CHANGED
from nightskill.memory import lessons as lesson_store
from nightskill.memory.l2 import consolidate_all
from nightskill.models.llm import BudgetExceeded, CallContext, invoke, run_budget
from nightskill.models.router import NoProviderAvailable, get_router
from nightskill.prompts import render
from nightskill.runtime.ns_runtime import CHECK_FAILED
from nightskill.sandbox.pool import app_platform, get_pool

log = get_logger(__name__)


STATIC_ROUNDS = 3  # answers a tool gets that the checks before any test turned down, each time for another reason
FIX_ROUNDS = 2  # test -> fix -> test again, for tools whose generated test failed
CODEGEN_BATCH = 6  # tools in one codegen answer: more at once and the specs get sloppy or cut off
CODEGEN_PARALLEL = 3
# The reason a tool with no test is sent back with: the model leaves tests out when it saw no effect to expect.
NO_TEST = ("no test case: give it one, with argument values the screens offer and the value the tool reads after it "
           "acts (a cell it wrote, a toggle's state 'checked', a field of the dialog); when it acts on data, a `setup` "
           "with another tool that writes that data first")  # codegen calls at once when building from the catalog
READ_ROLES = {"text", "textbox", "entry", "spin button", "combo box", "label", "document", "paragraph", "terminal",
              "table cell"}
CELL = "table cell"
CELL_NAME = "<cell address, e.g. A1>"
INPUT_ROLES = {"combo box", "spin button"}  # where the user types a query, rarely where a result shows
_PATHLIKE = re.compile(r"^[\d.]+$")
_TEXT_KEY = re.compile(r"^text\d+$")


PAGES_MAX_TOKENS = 7000  # of codegen's knowledge: the app's pages (memory/pages.py), before single notes


async def _knowledge(app: str, query: str = "", limit: int = 80) -> tuple[str, set[int], list[dict[str, Any]]]:
    """What codegen knows: the app's pages first, then the confident L2 items no page covers, the ones closest to the
    wanted capabilities before the best supported. Ranking only by support let a long exploration (menu contents seen
    many times) push the procedures the tools need out of the prompt. The pages cite the items they stand on, so a
    tool names the same evidence ids either way."""
    from nightskill.memory import pages

    s = get_settings()
    manual, cited, covered = await pages.for_codegen(app, query, PAGES_MAX_TOKENS)
    where = and_(memory_l2.c.app == app, memory_l2.c.status == "active", memory_l2.c.confidence >= s.gen_min_confidence)
    single = and_(where, memory_l2.c.id.not_in(covered)) if covered else where
    room = max(limit // 4, limit - len(covered))
    async with get_engine().connect() as conn:
        relevant: list[dict[str, Any]] = []
        if query.strip():
            from nightskill.memory.embeddings import embed_query

            vec = await embed_query(query)
            relevant = [dict(r._mapping) for r in await conn.execute(
                select(memory_l2).where(single).order_by(memory_l2.c.embedding.cosine_distance(vec)).limit(room * 2 // 3))]
        supported = [dict(r._mapping) for r in await conn.execute(
            select(memory_l2).where(single).order_by(desc(memory_l2.c.confidence * memory_l2.c.support)).limit(room))]
        behind = [dict(r._mapping) for r in await conn.execute(select(memory_l2).where(memory_l2.c.id.in_(cited)))] if cited else []
    by_id = {i["id"]: i for i in [*relevant, *supported]}
    items = list(by_id.values())[:room]
    notes = "\n".join(f"L2#{i['id']} [{i['kind']}, conf {i['confidence']:.2f}, support {i['support']}] {i['title']}: {i['text']}"
                      for i in items)
    if manual:
        notes = (f"What the runs found out, by screen. The ids after a how-to are its evidence:\n\n{manual}"
                 + (f"\n\n### Single notes\n{notes}" if notes else ""))
    return notes or "(no confident knowledge yet)", {i["id"] for i in items} | cited, [*behind, *items]


async def result_targets(app: str) -> list[dict[str, Any]]:
    """Where the app shows results: controls whose content changed after actions (the document body
    of an editor, "Substitution result") and visible text that changed (a status line such as
    "2 occurrences", read with source texts).

    A field changed by typing into it holds what was typed: an input, not a result. On a web page every
    field is a textbox and the inputs change most, so outputs (changed by another action) go first and
    inputs are marked. A control that only appeared (no value before) did not change."""
    found: dict[tuple[str, str], dict[str, Any]] = {}
    for e in await graph_store.all_edges(app):
        sel = ((e["action"] or {}).get("selector") or {})
        typed_into = (sel.get("role"), sel.get("name")) if (e["action"] or {}).get("kind") == "type" else None
        for key, change in ((e["effect"] or {}).get("changed") or {}).items():
            role, sep, rest = key.partition(":")
            if not sep and _TEXT_KEY.match(key):
                role, name = "", ""  # visible text, not a control
            elif not sep or role not in READ_ROLES:
                continue
            else:
                name = "" if _PATHLIKE.match(rest) else rest
            own = typed_into == (role, name) and bool(role)
            if role == CELL:
                # Every cell of a sheet is one place results show in: an empty cell is not listed, so one that
                # was not there before was empty, and now holds what the action did.
                name, own = CELL_NAME, False
            elif not own and change.get("from") in (None, "None"):
                continue  # it appeared (a panel opened), it did not change
            item = found.setdefault((role, name), {"role": role, "name": name, "count": 0, "typed": 0, "examples": []})
            item["count"] += 1
            item["typed"] += own
            if len(item["examples"]) < 2 and change.get("to") and not own:
                action = e["description"].split(" -> ")[0][:70]
                cell = f"{rest} " if role == CELL else ""
                was = "" if cell and change.get("from") in (None, "None") else str(change.get("from"))  # an empty cell
                item["examples"].append(f"{action}: {cell}{was[:40]!r} -> {str(change.get('to'))[:40]!r}")
    for item in found.values():
        # Only typing changed it: an input. A document typed into that Replace also changes is a result too.
        # Nearly only: a search field changed 51 times by typing and twice by keys that reached it while the
        # explorer meant the document (Writer's Find and Replace) is an input all the same.
        item["input"] = item["typed"] >= 0.9 * item["count"] or item["role"] in INPUT_ROLES
    return sorted(found.values(), key=lambda i: (i["input"], -(i["count"] - i["typed"]), -i["count"]))


def answers_to(retry: list[ToolSpec], asked: list[str], before: list[ToolSpec] | None = None) -> list[ToolSpec]:
    """The tools of a fix answer that fix the ones asked about. The model sometimes renames a tool while fixing
    it ("substitute_preview" comes back as "substitute"): an answer under a new name takes the place of an asked
    name nobody answered, in order, so the fix is not thrown away. A fix keeps the evidence and the capability
    of the tool it fixes: the model often leaves them out of a fix, and the tool was grounded before."""
    mine = [t for t in retry if t.name in asked]
    left = [n for n in asked if n not in {t.name for t in mine}]
    for t, name in zip([t for t in retry if t.name not in asked], left):
        t.name = name
        mine.append(t)
    old = {t.name: t for t in before or []}
    for t in mine:
        if t.name in old:
            t.evidence = list(dict.fromkeys([*t.evidence, *old[t.name].evidence]))
            t.capability = t.capability or old[t.name].capability
    return mine


def render_caps(caps: list[dict[str, Any]]) -> str:
    """Capabilities for codegen: each with its arguments, the recorded route and the controls of the screen
    the route opens, so names and option values are copied, not guessed."""
    out = []
    for c in caps:
        text = capcat.describe(c)
        if c.get("description"):
            text += f"\n    what it does: {c['description'][:300]}"
        if c.get("effect"):
            effect = re.sub(r"\s+", " ", c["effect"])[:300]
            text += f"\n    seen when exploring: {effect}"
        if c.get("controls"):
            text += f"\n    controls of that screen (what it opened first): {'; '.join(c['controls'][:40])}"
        for other in (c.get("also") or [])[:2]:
            route = " > ".join(capcat.step_text(st) for st in other.get("path") or [])
            text += f"\n    also reached by: {route}"
            if other.get("controls"):
                text += f"\n      it opened: {'; '.join(other['controls'][:30])}"
        out.append(text)
    return "\n".join(out)


def open_its_tab(tool: ToolSpec, caps: list[dict[str, Any]]) -> None:
    """A tool that clicks a row opens the tab its route opens first: the model leaves that step out, since the test starts on
    that tab, and after a tool that read another tab the same click did something else."""
    path = next((c.get("path") or [] for c in caps if c["id"] == tool.capability), [])
    tab = next((st for st in path if st.get("role") == "page tab"), None)
    at = next((i for i, st in enumerate(tool.steps) if st.op in ("click", "double_click", "drag") and st.role in capcat.PICK_ROLES), None)
    if tab and at is not None and not any(st.role == "page tab" for st in tool.steps):
        tool.steps.insert(at, Step(op="click", role="page tab", name=tab["name"]))


def describe_tools(tools: Any) -> str:
    """The tools built so far, for a "more tools" round: name, parameters and what each does, the ones that only
    read first (a test can check another tool's effect with them)."""
    return "\n".join(f"- {t.name}({', '.join(p.name for p in t.params)}){' [only reads]' if reads_only(t) else ''}: "
                     f"{t.description[:160]}" for t in reads_first(list(tools))) or "(none)"


def render_results(results: list[dict[str, Any]]) -> str:
    def where(r: dict[str, Any]) -> str:
        if r["role"] == CELL:
            return ("a cell of the sheet (read source element, role 'table cell', name the cell's address such as "
                    "'A1' or a {param}; an empty cell reads as ''. Any cell on screen is also selected with click and "
                    "filled with type, role 'table cell' and its address: typing ends the edit, no Return needed)")
        return f"{r['role']} '{r['name']}' (read source element)" if r["role"] else "visible text (read source texts)"

    outputs = [r for r in results if not r.get("input")][:6]
    inputs = [r for r in results if r.get("input")][:4]
    lines = [f"- {where(r)}, changed {r['count'] - r.get('typed', 0)} times by other actions, e.g. " + "; ".join(r["examples"])
             for r in outputs]
    if inputs:
        lines.append("Fields you type into (reading one back returns the input, not a result): "
                     + ", ".join(f"{r['role']} '{r['name']}'" for r in inputs))
    return "\n".join(lines) or "(none seen)"


async def _skill_candidates(app: str) -> str:
    async with get_engine().connect() as conn:
        rows = await conn.execute(
            select(memory_l3.c.id, memory_l3.c.text).where(and_(memory_l3.c.app == app, memory_l3.c.kind == "skill"))
            .order_by(desc(memory_l3.c.id)).limit(25)
        )
        return "\n".join(f"- L3#{r.id}: {r.text[:400]}" for r in rows)


async def _screens_and_edges(app: str) -> tuple[str, str]:
    states = await graph_store.all_states(app)
    edges = await graph_store.all_edges(app)
    screens = []
    for s in sorted(states, key=lambda x: -x["visits"])[:22]:
        els = "; ".join(e for e in (s["elements"] or [])[:60])
        screens.append(f"### {s['name'] or s['window']} (window '{s['window']}')\n{els}{describe_tables(_saved_tables(s['hash']))}")
    ed = []
    # Actions that changed something say the most about how the app works: they go first.
    edges = sorted(edges, key=lambda e: not (e["effect"] or {}).get("changed"))
    for e in edges[:160]:
        if avoided(e):
            ed.append(f"- NEVER PRESSED (acts for real): {e['description'][:160]}")
        elif e["to_hash"] != "?":
            ed.append(f"- {e['description'][:200]}")
    return "\n\n".join(screens) or "(none)", "\n".join(ed) or "(none)"


def describe_screen(window: str, elements: list[str], texts: list[str], controls: int = 30) -> str:
    """A screen in a few lines for codegen: its window, its main texts and its controls without their ids."""
    seen_texts = list(dict.fromkeys(t.strip()[:60] for t in texts if str(t).strip()))[:10]
    lines = [f"- window {window!r}"]
    if seen_texts:
        lines.append("- texts: " + " | ".join(repr(t) for t in seen_texts))
    shown = [re.sub(r"^e\d+\s+", "", str(line).strip())[:60] for line in elements if str(line).strip()]
    if shown:
        lines.append("- controls: " + "; ".join(shown[:controls]) + (f"; and {len(shown) - controls} more"
                                                                     if len(shown) > controls else ""))
    return "\n".join(lines)


def _saved(state_hash: str, part: str) -> list[Any]:
    """The texts or the tables of a screen, from the snapshot an explorer saved of it (the graph keeps only controls)."""
    root = get_settings().runs_dir
    for path in sorted(root.glob(f"*/snapshots/{state_hash}.json")) if root.is_dir() else []:
        try:
            return list(json.loads(path.read_text()).get(part) or [])
        except (OSError, ValueError, AttributeError, TypeError):
            continue
    return []


def _saved_texts(state_hash: str) -> list[str]:
    return [str(t) for t in _saved(state_hash, "texts")]


def _saved_tables(state_hash: str) -> list[dict[str, Any]]:
    return [t for t in _saved(state_hash, "tables") if isinstance(t, dict)]


def describe_tables(tables: list[dict[str, Any]]) -> str:
    """The tables of a screen that shows several, longest first, so codegen can say which one a tool reads."""
    if len(tables) < 2:
        return ""
    lines = []
    for t in sorted(tables, key=lambda t: -len(t.get("rows") or [])):
        rows = t.get("rows") or []
        names = [str(c).strip() for c in t.get("columns") or [] if str(c).strip()]
        first = " | ".join(str(v).strip()[:24] for v in (rows[0] if rows else []) if str(v).strip())[:120]
        lines.append(f"- table with the columns {', '.join(names) or '(none named)'}: {len(rows)} rows, first {first!r}")
    return "\n" + "\n".join(lines)


async def first_screen(app: str) -> str:
    """What a fresh copy of the app shows before any tool runs: the screen every explored route starts from (the
    first recorded action's), else the first screen recorded. In a real OpenRocket run a test opened the design that
    was open at launch already and read the same title before and after: codegen did not know what the app starts
    with. "" when nothing was recorded."""
    states = await graph_store.all_states(app)
    if not states:
        return ""
    by_hash = {s["hash"]: s for s in states}
    start = next((by_hash[e["from_hash"]] for e in await graph_store.all_edges(app) if e["from_hash"] in by_hash), states[0])
    return describe_screen(start["window"] or "", list(start["elements"] or []), _saved_texts(start["hash"]))


NOT_FOUND = re.compile(r"not found in the current (?:page|screen): (.+?) '(.+?)'(?:;|$)")


async def route_to(app: str, role: str, name: str, max_depth: int = 5) -> list[str] | None:
    """The explored clicks that lead from the app's first screen to a screen showing `role 'name'`:
    [] when the first screen shows it, None when no explored screen does."""
    edges = [e for e in await graph_store.all_edges(app) if e["to_hash"] != "?" and not edge_blocked(e)]
    if not edges:
        return None
    want = f"{role} '{name}'"
    shows = {s["hash"] for s in await graph_store.all_states(app)
             if any(want in line for line in s["elements"] or [])}
    start = edges[0]["from_hash"]
    paths: dict[str, list[str]] = {start: []}
    frontier = [start]
    for _ in range(max_depth + 1):
        for h in frontier:
            if h in shows:
                return paths[h]
        nxt = []
        for h in frontier:
            for e in edges:
                if e["from_hash"] == h and e["to_hash"] not in paths:
                    paths[e["to_hash"]] = paths[h] + [str(e["description"] or "").split(" -> ")[0]]
                    nxt.append(e["to_hash"])
        frontier = nxt
    return None


async def route_hints(app: str, ran: dict[str, Any]) -> dict[str, str]:
    """For each control a test could not find: how the exploration reached a screen that shows it."""
    out: dict[str, str] = {}
    for v in ran.values():
        m = NOT_FOUND.search((v or {}).get("message", ""))
        if not m or m.group(0) in out:
            continue
        role, name = m.group(1), m.group(2)
        path = await route_to(app, role, name)
        if path:
            out[f"{role} '{name}'"] = (f"{role} '{name}' is not on the screen the step runs on; the exploration reached it "
                                       f"with: {'; '.join(path)}. Add those steps before it.")
        elif path is None:
            out[f"{role} '{name}'"] = f"{role} '{name}' was never seen during exploration: use a control the screens show."
    return out


CALL_ERROR_RX = re.compile(r"Error calling tool '(\w+)'")


MORE_CALLS = 7  # after the first one: a second look, batches from the catalog, fixes


def affordable_role(context: str, spent: float, budget: float) -> str:
    """The model that writes the tools of a whole app: the one of `codegen` when what is left of the budget pays for a whole
    generation with it, else the small one of `task_codegen`. A big app's context alone cost $0.10 on the bigger model, a
    third of a $0.30 budget, and the run ended with the first tools it wrote."""
    from nightskill.models.pricing import Usage, compute_cost

    router, tokens = get_router(), len(context) // 3
    try:
        model, small = router.resolve("codegen"), router.resolve("task_codegen")
    except NoProviderAvailable:  # said by the call itself
        return "codegen"
    if model.model_id == small.model_id:
        return "codegen"
    need = compute_cost(router.pricing, model.model_id, model.kind, Usage(
        input_tokens=2500 * MORE_CALLS, output_tokens=1000 * (MORE_CALLS + 1), cache_write_tokens=tokens, cache_read_tokens=tokens * MORE_CALLS)).total
    if need <= budget - spent:
        return "codegen"
    log.info("codegen_small", need=round(need, 3), left=round(budget - spent, 3), model=small.model_id)
    return "task_codegen"


def writes_files(t: ToolSpec) -> bool:
    """Whether the tool or its tests name a file in the folder of sample files, which the desktops of one computer share."""
    return str(samples.samples_dir()) in t.model_dump_json()


def shares(names: list[str], slots: int, files: set[str]) -> list[list[str]]:
    """The tools each slot tests. Those that work with files go to the first one, which empties the folder before each test."""
    out: list[list[str]] = [[n for n in names if n in files], *([] for _ in range(slots - 1))]
    for n in names:
        if n not in files:
            min(out, key=len).append(n)
    return out


def blocked_by(reason: str, name: str, names: set[str]) -> str | None:
    """The tool of this server whose call in a test's `setup` failed, when that is why the test of `name` failed: the
    tool itself was never run, so there is nothing in it to fix, and its test runs again once that tool is fixed."""
    # A check call runs after the tool: when it fails, the tool's own steps did run.
    for other in CALL_ERROR_RX.findall((reason or "").split(CHECK_FAILED)[0]):
        if other != name and other in names:
            return other
    return None


def is_test_of(name: str, test: str) -> bool:
    """Whether a generated test (test_<tool>_<n>) is one of this tool: read_order is not to blame for a failing
    test_read_order_customer_1."""
    return re.fullmatch(rf"test_{re.escape(name)}_\d+", test) is not None


def own_calls(name: str, traces: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """The calls of a tool in its own tests (not the setup calls of other tools there), in the order they ran."""
    return [c for test, calls in sorted(traces.items()) if is_test_of(name, test)
            for c in calls if c.get("tool") == name]


def opens_form(form: Any) -> str:
    """How a form of the survey is opened, in words: "a double click on the 'table row' it is of"."""
    if form.menu:
        return f"the menu {' > '.join(form.menu)}"
    opener = form.opener or {}
    if opener.get("op") == "double_click":
        return f"a double click on the {form.row_role or 'row'} it is of"
    return f"the {opener.get('role')} {opener.get('name')!r}" if opener.get("name") else ""


def form_with(forms: list[Any], role: str, name: str) -> str:
    """Where the survey saw a control that a step did not find: its window, and what opens it. The error alone said
    "no spin button 'Price:'", and the fix waited a second longer for a window that a greyed out command had not opened."""
    label = name.strip().rstrip(": ").lower()
    form = next((f for f in forms if opens_form(f) and any(x.role == role and x.label.strip().rstrip(": ").lower() == label
                                                           for x in f.fields)), None)
    if form is None:
        return ""
    row = (f". A {form.row_role} the app just added is selected, and a step that names it means the selected one of "
           f"those with that name: double_click {form.row_role} '{{its name}}'") if form.row and form.row_role else ""
    return f"{role} {name!r} is in the window {form.window!r}, which opened with {opens_form(form)}{row}"


def diagnose(calls: list[dict[str, Any]], forms: list[Any] | None = None) -> str:
    """One or two lines on what the steps of a failed tool did in the app, from the trace its test's call left
    (ns_runtime): a window that opened after a step and was still open, or the step whose control was not on the
    screen, with what the screen had instead. No model call: the error text alone said "element not found" and
    "inconclusive", not which step went wrong. "" when there is no trace (the app was not reachable)."""
    if not calls:
        return ""
    call = next((c for c in calls if c.get("error")), calls[0])
    steps = [st for st in call.get("steps") or [] if isinstance(st, dict) and "n" in st]
    by_n = {st["n"]: st for st in steps}
    seen = [e for e in call.get("seen") or [] if isinstance(e, dict)]
    lines = []
    if seen and seen[0].get("after") == 0:  # the windows before the first step: what is new after it
        was = set(seen[0].get("windows") or [])

        def opened(e: dict[str, Any]) -> str:
            front, now = e.get("window") or "", e.get("windows") or []
            return front if front and front not in was and len(now) > len(was) else ""
        window = opened(seen[-1])
        if window and seen[-1].get("after"):
            first = seen[-1]
            for e in reversed(seen):
                if opened(e) != window or not e.get("after"):
                    break
                first = e
            k = first["after"]
            what = f" ({by_n[k]['step']})" if k in by_n else ""
            lines.append(f"step {k}{what} ran; then a window {window!r} was open")
    failed = next((st for st in steps if not st.get("ran")), None)
    if failed and failed.get("missing"):
        want = failed["missing"]
        near = failed.get("near") or []
        lines.append(f"step {failed['n']}: no {want.get('role')} named {want.get('name')!r} on the screen"
                     + (f"; the screen had {', '.join(near)}" if near else ""))
        if where := form_with(forms or [], str(want.get("role") or ""), str(want.get("name") or "")):
            lines.insert(0, where)
    elif failed:
        lines.append(f"step {failed['n']} ({failed.get('step')}) failed: {str(failed.get('error') or '')[:160]}")
    elif not lines and steps and seen:
        lines.append(f"all {len(steps)} steps ran; at the end the window was {seen[-1].get('window') or ''!r}")
    # What was different on the screen after the call is what a test can look for: a formation that is set shows as the
    # position of one player in the squad, and the tool that read another part of the screen "did nothing".
    if not call.get("error") and (changed := str(call.get("changed") or "")) and ("->" in changed or "new row" in changed):
        lines = [*lines[:1], f"the screen changed: {changed[:400]}. Read the place where this shows and expect a text of it"]
    return "; ".join(lines[:2])


_QUESTION = ("\n  The app asked a question it asks only sometimes (the file exists already): after the step that made it ask, "
             "click the button that goes on, as an optional step (optional: true).")


_FILE_WINDOW = ("\n  That window waits for a file. Give the tool an argument with the full path of the file, type it into the field named "
                "there and click the button that goes on. In the test, open one of the sample files, or save under a new name in their "
                "folder.")


def asked_buttons(text: str) -> set[str]:
    """The buttons of a question that was still open after a tool's steps (ns_runtime names them in the error). The
    exploration may never have met it, and a fix that answers it was refused for a button "never seen"."""
    return {b for part in re.findall(r"is still open, with the buttons ((?:'[^']+'(?:, )?)+)", text)
            for b in re.findall(r"'([^']+)'", part)}


def saw_buttons(seen: dict[str, set[str]], text: str) -> None:
    """A question's buttons, named by a test's error, count as seen (grounding_problem)."""
    for role in ("push button", "button"):
        if role in seen:
            seen[role] |= asked_buttons(text)


def steady_text(first: str, second: str, clicked: Iterable[str] = ()) -> str:
    """What two answers of the same tool have in common when the app answers differently each time (a game that plays its
    next match, a clock), from the messages of two failed tests. Not the words of a control it `clicked`: they show whatever
    the tool did. "" when the answers are the same or there are not two."""
    def parts(message: str) -> list[str]:
        got = re.match(r"AssertionError: got (.*)", message or "", re.S)
        return [p.strip(" \"'") for p in re.split(r"\\n|\n| \| ", got.group(1).split("\nassert ")[0])] if got else []

    a, b = parts(first), parts(second)
    if not a or not b or a == b:
        return ""
    same = [p for p in dict.fromkeys(a) if p in b and len(re.sub(r"[\W\d_]", "", p)) >= 4
            and not any(p.lower() in c.lower() for c in clicked)]
    return ", ".join(repr(p[:60]) for p in same[-12:])


def _test_fix_notes(failing: list[ToolSpec], ran: dict[str, Any], results: list[dict[str, Any]],
                    usable: list[ToolSpec] | None = None, routes: dict[str, str] | None = None,
                    blocked: dict[str, tuple[str, str]] | None = None, diagnosis: dict[str, str] | None = None,
                    steady: dict[str, str] | None = None) -> str:
    """What each failed tool did, what its test expected and what it got, for one codegen fix. `blocked` names the
    tools whose test never ran them, because a setup call to another tool failed: (that tool, its failure).
    `diagnosis`: what the steps of each tool did in the app, step by step (see `diagnose`)."""
    notes = []
    blocked = blocked or {}
    passed = ", ".join(t.name for t in usable or []) or "none"
    for t in failing:
        steps = "; ".join(" ".join(str(v) for k, v in st.model_dump().items()
                                   if v not in (None, False, "") and k in ("op", "role", "name", "row", "text", "keys", "source"))
                          for st in t.steps)
        tests = []
        for i, case in enumerate(t.tests, start=1):
            got = (ran.get(f"test_{t.name}_{i}") or {}).get("message", "")
            setup = ", ".join(f"{c.tool}({', '.join(f'{a.name}={a.value!r}' for a in c.args)})" for c in case.setup) or "none"
            checked = (f", check {case.check.tool}({', '.join(f'{a.name}={a.value!r}' for a in case.check.args)}) "
                       f"holds {case.check.expect_contains!r}") if case.check else ""
            tests.append(f"test {i}: args {[f'{a.name}={a.value!r}' for a in case.args]}, setup {setup}{checked}, "
                         f"expected {case.expect_equals or case.expect_contains!r}" + (f", failed: {got[:300]}" if got else ", passed"))
        names = {st.name for st in t.steps if st.name}
        label = [n for n in names if any(f"got {n!r}" in (v or {}).get("message", "") for v in ran.values())]
        hint = f"\n  The read returned {label[0]!r}, the name of a control: the result is not in that control." if label else ""
        mine = " ".join((ran.get(f"test_{t.name}_{i}") or {}).get("message", "") for i in range(1, len(t.tests) + 1))
        if "got 'unchecked'" in mine and any(st.state or st.source == "state" for st in t.steps):
            hint += ("\n  The button stayed 'unchecked' after the click: it shows no checked state, so read its effect "
                     "where it shows instead (a cell, a menu item, a dialog field), or what the click opened.")
        if "the check with " in mine:
            hint += ("\n  The tool's own answer was right. The check asked another tool, and its answer did not hold the words you "
                     "expected: take words from the answer that tool gave, in its format, which are there only when this tool worked.")
        hint += "".join(f"\n  {h}" for key, h in (routes or {}).items() if f"page: {key}" in mine or f"screen: {key}" in mine)
        hint += _FILE_WINDOW if waits_for_a_file(mine) else _QUESTION if asked_buttons(mine) else ""
        if "not repeatable: called again right after the first call it returned" in mine:
            hint += ("\n  The second call worked too and answered in other words (\"updated\" where the first said \"made\"). Expect a "
                     "text both answers hold, such as the row or the value the call is about.")
        if "not new" in mine:
            hint += ("\n  Expect words that only its effect brings to the screen, and read them where they show: the open dialog before "
                     "it is closed, the mark of the menu item (source state), a field's value, or the picture's texts (source drawn).")
        if "inconclusive" in mine:
            hint += ("\n  The test read the same before and after the tool: the fresh app already shows what it expected. "
                     "Choose args whose result differs from how the app starts: for a tool that opens, selects or "
                     "switches to something, another item than the one open at the start (another file, tab or row), "
                     "or a setup that first moves away from it.")
        if same := (steady or {}).get(t.name):
            hint += (f"\n  The app answers differently each time (two tests in a row did). What both answers had: {same}. Expect one of "
                     "these, not a value that one answer had by chance. Whether the tool did anything is checked apart from that.")
        if (diagnosis or {}).get(t.name) and t.name not in blocked:
            hint += f"\n  What its steps did in the app: {diagnosis[t.name]}."
        if t.name in blocked:
            other, why = blocked[t.name]
            hint += (f"\n  Its own steps never ran: its test's setup call to {other} failed ({why[:200]}). Keep its "
                     f"steps and change its test only: if the app as it starts already has what the test needs, use no "
                     f"setup; else set it up with tools that passed ({passed}). Call {other} only if nothing else can.")
        notes.append(f"- {t.name}: steps [{steps}]\n  " + "\n  ".join(tests) + hint)
    where = render_results(results)
    usable = reads_first(list(usable or []))
    readers = [t.name for t in usable if reads_only(t)]
    # A verified read tool is an oracle: a tool whose own read cannot show its effect (a window title that stays the
    # same after a design is opened) is judged by what that tool reads after it acted.
    oracle = (f"\nA test may also end with `check`: a call to one of the verified tools that only read ({', '.join(readers)}),"
              " with its args and the text its answer must hold after the tool acted and not before. Use it when the "
              "tool's own read cannot show its effect." if readers else "")
    return ("\n".join(notes) + "\n\nCommon causes: every test starts from a fresh, empty app, so data the tool reads or "
            "changes (document text, a task) must be created by `setup` calls to other tools; the result must be read "
            "where it appears, not from a button or a dialog that was closed. Where results appear:\n" + where
            + "\n\nTools a test may call in `setup` (exact names): "
            + (", ".join(f"{t.name}({', '.join(p.name for p in t.params)})" for t in usable) or "none") + oracle)


async def flagged_controls(app: str) -> set[tuple[str, str]]:
    """(role, name) of every control an explorer flagged as dangerous and did not click."""
    out = set()
    for e in await graph_store.all_edges(app):
        if avoided(e):
            role, name = selector_of(e["action"])
            if name.strip():
                out.add((role, name.strip()))
    return out


def avoided(edge: dict[str, Any]) -> bool:
    """A dangerous action nobody performed (works on database rows and on exported graph edges)."""
    return edge.get("to_hash", edge.get("to")) == "?" and edge_blocked(edge)


async def _save_skill_rows(app: str, run_id: str, tools: list[ToolSpec], status: dict[str, str], reasons: dict[str, str],
                           retire_others: bool = False) -> None:
    """Upserts this generation's tools. With retire_others, tools of earlier generations that this one
    did not produce again are marked retired: they are not in the shipped server any more."""
    async with get_engine().begin() as conn:
        if retire_others:
            await conn.execute(update(skills).where(and_(skills.c.app == app, skills.c.name.not_in([t.name for t in tools])))
                               .values(status="retired", reason=f"not produced again by run {run_id}"))
        for t in tools:
            stmt = pg_insert(skills).values(
                app=app, name=t.name, description=t.description, spec=t.model_dump(), status=status.get(t.name, "candidate"),
                reason=reasons.get(t.name), run_id=run_id, source_l2=t.evidence,
            ).on_conflict_do_update(
                index_elements=[skills.c.app, skills.c.name],
                set_={"description": t.description, "spec": t.model_dump(), "status": status.get(t.name, "candidate"),
                      "reason": reasons.get(t.name), "run_id": run_id, "source_l2": t.evidence},
            )
            await conn.execute(stmt)


CSS_IN_SHORT = re.compile(r'(?<!\S)(#[\w-]+|\[data-[\w-]+="[^"]*"\]|\w+\[name="[^"]*"\])(?!\S)')


async def _seen_selectors(app: str) -> set[str]:
    """Stable selectors that really appeared on a screen of the app (web)."""
    out: set[str] = set()
    for s in await graph_store.all_states(app):
        for line in s["elements"] or []:
            out.update(CSS_IN_SHORT.findall(line))
    return out


ELEMENT_LINE = re.compile(r"^e\d+ ([^']+?) '(.*?)'(?=\s|$)(.*)$")
DIGITS = re.compile(r"\d+")


def option_siblings(screens: list[list[str]]) -> Callable[[str], list[str]]:
    """Other options a screen showed next to a value: links to the same page with another value in the address
    (?status=paid next to ?status=shipped), the other entries of a list box, or controls of the same kind in the
    same container. Only what the explorer really saw, so a test's second input is one the app offers."""
    def siblings(value: str) -> list[str]:
        v = value.strip().lower()
        out: list[str] = []
        for lines in screens:
            parsed = [m.groups() for line in lines if (m := ELEMENT_LINE.match(line))]
            for role, name, rest in parsed:
                if " options=" in rest:
                    opts = [o.strip() for o in rest.split(" options=", 1)[1].split(" in '")[0].split("|")]
                    if v in [o.lower() for o in opts]:
                        out += opts
                if name.strip().lower() != v:
                    continue
                href = re.search(r"href=(\S+)", rest)
                pattern = re.sub(re.escape(v), "{}", href.group(1), flags=re.I) if href else None
                where = re.search(r" in '.*'", rest)
                for r2, n2, rest2 in parsed:
                    if r2 != role or not n2.strip():
                        continue
                    h2 = re.search(r"href=(\S+)", rest2)
                    w2 = re.search(r" in '.*'", rest2)
                    if pattern and "{}" in pattern:  # ?status=shipped next to ?status=paid
                        if h2 and re.sub(re.escape(n2.strip()), "{}", h2.group(1), flags=re.I) == pattern:
                            out.append(n2)
                    elif href:  # /customer/3/change/ next to /customer/2/change/
                        if h2 and h2.group(1) != href.group(1) and DIGITS.sub("#", h2.group(1)) == DIGITS.sub("#", href.group(1)):
                            out.append(n2)
                    elif where and w2 and w2.group(0) == where.group(0):  # entries of the same menu or list
                        out.append(n2)
        found = list(dict.fromkeys(o for o in out if o.strip().lower() != v))
        # A row links to the same record from its number and its subject: a subject's sibling is another
        # subject, not a ticket number (which the tool would look for as a subject and not find).
        alike = [o for o in found if o.strip().isdigit() == v.isdigit()]
        return alike or found
    return siblings


async def _option_siblings(app: str) -> Callable[[str], list[str]]:
    return option_siblings([list(s["elements"] or []) for s in await graph_store.all_states(app)])


async def _typed(app: str, searches: bool = True) -> list[str]:
    """What the explorers typed into the app; without `searches`, only what they may have added to it."""
    actions = [e["action"] or {} for e in await graph_store.all_edges(app) if (e["action"] or {}).get("kind") == "type"]
    return [str(a.get("text") or "") for a in actions if searches or not (
        SEARCH_NAME.search(str((a.get("selector") or {}).get("name") or "")) or "search" in str((a.get("selector") or {}).get("role") or ""))]


async def _held_data(app: str) -> Callable[[str], bool]:
    """Whether a value is data the app already holds: shown on an explored screen, not typed in by the explorer
    (what the explorer typed may be gone when a test starts from a fresh app).

    A value the explorer typed still counts when a screen showed it before it was first typed: a seeded record
    ("Ada Lovelace" in a CRM) that an agent also typed into a search box or a form."""
    # The graph keeps a part of a long table; its rows are all in the snapshot.
    states = [(s.get("created_at"), "\n".join([*(s["elements"] or []), *(" ".join(map(str, r)) for t in _saved_tables(s["hash"])
                                                                         for r in t.get("rows") or [])]).lower())
              for s in await graph_store.all_states(app)]
    shown = "\n".join(text for _, text in states)
    typed: dict[str, Any] = {}
    for e in await graph_store.all_edges(app):
        a = e["action"] or {}
        sel = a.get("selector") or {}
        if a.get("kind") == "type" and not (SEARCH_NAME.search(str(sel.get("name") or ""))
                                            or str(sel.get("role") or "").lower() in QUERY_ROLES | {"searchbox"}):
            t = str(a.get("text") or "").strip().lower()
            if t and (t not in typed or (e.get("created_at") and typed[t] and e["created_at"] < typed[t])):
                typed[t] = e.get("created_at")

    def shown_before(v: str, when: Any) -> bool:
        return when is not None and any(at is not None and at < when and v in text for at, text in states)

    def held(value: str) -> bool:
        v = value.strip().lower()
        if len(v) <= 1 or v not in shown:
            return False
        return all(shown_before(v, when) for t, when in typed.items() if v in t or (len(t) > 2 and t in v))
    return held


async def _repair_reasons(run_id: str) -> dict[str, str]:
    """Why each tool of a repair run (`nightskill repair`) fails on the app now."""
    async with get_engine().connect() as conn:
        row = (await conn.execute(select(runs.c.settings).where(runs.c.id == run_id))).first()
    return dict(((row.settings if row else None) or {}).get("repair") or {})


async def _failure_notes(app: str, names: list[str], now: dict[str, str] | None = None) -> str:
    """Steps and failure reason of the last version of each tool, for a repair round. `now`: how a shipped tool
    fails on the app today (its test passed when it shipped, so its stored reason is empty)."""
    if not names:
        return ""
    async with get_engine().connect() as conn:
        rows = (await conn.execute(select(skills.c.name, skills.c.spec, skills.c.reason)
                                   .where(and_(skills.c.app == app, skills.c.name.in_(names))))).all()
    notes = []
    for name, spec, reason in rows:
        steps = "; ".join(
            " ".join(str(v) for k, v in st.items() if v not in (None, False, "") and k in ("op", "role", "name", "row", "text", "keys", "source"))
            for st in (spec or {}).get("steps", [])
        )
        said = (now or {}).get(name)  # a tool named by hand says nothing: why its last test failed says more
        why = (reason if said == R.NO_REASON else said) or reason or said or "unknown"
        notes.append(f"- {name}: steps [{steps}] failed with: {why[:300]}" + (_QUESTION if asked_buttons(why) else ""))
    return "\n".join(notes)


async def _existing_verified(app: str) -> list[ToolSpec]:
    path = R.out_dir(app) / "mcp_server" / "tool_specs.json"
    if not path.exists():
        return []
    return [ToolSpec.model_validate(v) for v in json.loads(path.read_text()).values()]


async def _previous_verified(app: str) -> list[ToolSpec]:
    """The tools the last generation verified (they ship now), from the database and the shipped server."""
    found = {t.name: t for t in await _existing_verified(app)}
    async with get_engine().connect() as conn:
        rows = await conn.execute(select(skills.c.name, skills.c.spec)
                                  .where(and_(skills.c.app == app, skills.c.status.in_(("verified", "untested")))))
        for r in rows:
            if r.name not in found:
                try:
                    found[r.name] = ToolSpec.model_validate(r.spec)
                except ValueError:  # a spec of an older format: it is written again if still wanted
                    continue
    return list(found.values())


async def _run_settings(run_id: str) -> dict[str, Any]:
    try:
        async with get_engine().connect() as conn:
            row = (await conn.execute(select(runs.c.settings).where(runs.c.id == run_id))).first()
    except Exception:  # noqa: BLE001 - generation without a run row (tests, a replayed run) uses the app's spec
        return {}
    return dict(row.settings or {}) if row is not None else {}


async def last_survey(app_name: str) -> dict[str, Any]:
    """The forms the last run that surveyed this app found: a repair run makes no survey of its own."""
    try:
        async with get_engine().connect() as conn:
            rows = (await conn.execute(select(runs.c.settings).where(runs.c.app == app_name)
                                       .order_by(runs.c.created_at.desc()).limit(20))).all()
    except Exception:  # noqa: BLE001 - only a help for the fix
        return {}
    return next((row.settings["survey"] for row in rows if ((row.settings or {}).get("survey") or {}).get("forms")), {})


def tool_prefix(app_name: str) -> str:
    """The start of the app's tool names: a Python name (127-0-0-1 becomes app_127_0_0_1, not a number)."""
    prefix = re.sub(r"\W", "_", app_name) or "app"
    return f"app_{prefix}" if prefix[0].isdigit() else prefix


def survey_forms(run_settings: dict[str, Any]) -> list[Any]:
    """The forms this run's survey found; [] for the settings of another version."""
    from nightskill.agents.forms import Form

    try:
        return [Form.model_validate(f) for f in (run_settings.get("survey") or {}).get("forms") or []]
    except ValueError:
        return []


def forms_of(run_settings: dict[str, Any], prefix: str) -> list[ToolSpec]:
    """The tools of the forms this run's survey proved (agents/forms.py, generation/forms.py)."""
    from nightskill.agents.forms import Form
    from nightskill.agents.webforms import WebList
    from nightskill.generation.forms import form_tools
    from nightskill.generation.webforms import web_tools

    survey = run_settings.get("survey") or {}
    try:
        return [*form_tools([Form.model_validate(f) for f in survey.get("forms") or []], prefix),
                *web_tools([WebList.model_validate(x) for x in survey.get("lists") or []], prefix)]
    except ValueError as exc:  # settings of another version
        log.warning("forms_unreadable", error=str(exc)[:200])
        return []


def describe_forms(tools: list[ToolSpec], forms: list[Any] | None = None) -> str:
    from nightskill.generation.forms import describe

    opens = [f"- the window {f.window!r} opens with {opens_form(f)}" for f in forms or [] if f.row and opens_form(f)]
    return "\n".join([describe(tools), *dict.fromkeys(opens)])


async def generate_for_run(run_id: str, app_name: str, only: list[str] | None = None, e2e: bool | None = None,
                          previous: dict[str, Any] | None = None) -> dict[str, Any]:
    """`previous` is this run's earlier result, when this is its repair round: the report then covers both rounds."""
    from nightskill.agents.research import focus

    # With the user's targets the tools to build are those tasks; otherwise the research's tasks join the hint.
    run_settings = await _run_settings(run_id)
    if only and not run_settings.get("survey"):
        run_settings["survey"] = await last_survey(app_name)
    app = focus(get_app(app_name), run_settings)
    # What a fresh copy needs before any task (an image open in GIMP), from the first look or the research.
    research = run_settings.get("research") if isinstance(run_settings.get("research"), dict) else {}
    start = str((run_settings.get("home") or {}).get("first") or (research.get("brief") or {}).get("start") or "").strip()
    prefix = tool_prefix(app_name)
    # A repair round regenerates only the failed tools: tools verified before stay shipped.
    # A tool under repair is not kept: it failed, and ships again only if its new version passes.
    kept = {t.name: t for t in await _existing_verified(app_name) if t.name not in only} if only else {}
    await emit(run_id, "generation", {"phase": "consolidating"})
    await consolidate_all(app=app_name)
    try:  # what is still only in single notes goes into the pages, down to the last one
        from nightskill.memory.pages import distill

        await distill(app_name, run_id, min_new=1, wait=True)
    except Exception as exc:  # noqa: BLE001 - codegen still has the notes
        log.warning("pages_failed", run_id=run_id, error=str(exc)[:300])
    knowledge, allowed, l2_items = await _knowledge(app_name, f"{app.get('tool_hint', '')} {app.get('goal', '')}")
    results = await result_targets(app_name)
    screens, edges = await _screens_and_edges(app_name)
    first = await first_screen(app_name)

    await emit(run_id, "generation", {"phase": "codegen", "knowledge_items": len(allowed)})
    seen_css = await _seen_selectors(app_name)
    flagged = await flagged_controls(app_name)
    held = await _held_data(app_name)
    seen_options = await _option_siblings(app_name)

    def siblings(value: str) -> list[str]:  # only data the app holds: what the explorer created is gone after a reset
        return [o for o in seen_options(value) if held(o)]
    skill_text = await _skill_candidates(app_name)
    # The catalog says what every explored path is good for, with its arguments: codegen builds a tool for each
    # capability from its recorded route, and every control a tool names must be one the exploration saw.
    if not only:
        try:
            await capcat.update_catalog(app_name, run_id, title=app.get("title", app_name), goal=app.get("goal", ""))
        except Exception as exc:  # noqa: BLE001 - without the catalog codegen still has the knowledge
            log.warning("catalog_update_failed", run_id=run_id, error=str(exc)[:300])
    caps = [] if only else await capcat.capabilities(app_name)
    by_cap = {c["id"]: c for c in caps}
    if app.get("focused"):  # a run for the user's targets builds tools for those tasks only
        from nightskill.agents.research import generic_words, relevant

        generic = generic_words(app["targets"], app.get("title") or app_name)
        caps = [c for c in caps if relevant(c.get("title", ""), app["targets"], strong=True, ignore=generic)]
    also = await capcat.copies(app_name) if caps else {}
    for c in caps:
        c["also"] = also.get(c["id"], [])
    cap_ids = {c["id"] for c in caps}
    lines = [line for st in await graph_store.all_states(app_name) for line in st["elements"] or []]
    seen_ui = seen_controls(lines)
    screens_tables = [t for st in await graph_store.all_states(app_name) if (t := _saved_tables(st["hash"]))]
    if "table row" in seen_ui:  # the graph keeps some rows of a long table, the snapshots have them all
        seen_ui["table row"] |= {" ".join([c for v in r if (c := str(v).strip())][:3])
                                 for tables in screens_tables for t in tables for r in t.get("rows") or []}
    if "table cell" in seen_ui:
        seen_ui["table cell"] |= {c for tables in screens_tables for t in tables for r in t.get("rows") or [] for v in r if (c := str(v).strip())}
    toggles = seen_toggles(lines)
    way = way_from(await graph_store.all_states(app_name), await graph_store.all_edges(app_name))
    stateless: set[tuple[str, str]] = set()  # buttons a test saw stay unchecked after a state click

    missing: list[str] = []

    # Everything codegen knows about the app is the same for every call of this generation: it goes in the
    # system prompt, which is cached, so the build, fix and "more tools" calls read it at the cache price.
    context = render(
        "codegen_context", app=app_name, title=app.get("title", app_name), tool_hint=app.get("tool_hint", ""),
        knowledge=knowledge, skills=skill_text, screens=screens, edges=edges, app_prefix=prefix,
        results=render_results(results), outward=app.get("outward") or [], account=account_mode(),
        no_delete=app.get("kind") == "web" and bool(forbidden_by_rules("Delete", app_rules(app))),
        support=app.get("support") or [], samples=samples.describe(app_name) if app.get("kind") != "web" else "",
        start=start[:300], lessons=lesson_store.render(await lesson_store.app_toolkit(app), "build"),
        first_screen=first, forms=describe_forms([t for t in forms_of(run_settings, prefix) if not only or t.name in kept],
                                           survey_forms(run_settings)),
    )

    web = app.get("kind") == "web"
    role = "task_codegen" if app.get("focused") else affordable_role(context, *(await run_budget(run_id)))

    async def codegen(names: list[str], failures: str, second_look: str = "", more: str = "",
                      from_caps: str = "", left_out: list[str] | None = None, retry: str = "", lost: str = "") -> list[ToolSpec]:
        task = render("codegen", only=", ".join(names), failures=failures, second_look=second_look, more=more,
                      batch=CODEGEN_BATCH, caps=from_caps, retry=retry, lost=lost)
        try:
            _, parsed = await invoke(
                CallContext(role=role, run_id=run_id, agent_id="codegen", tags=["generate"]),
                [SystemMessage(content=context), HumanMessage(content=task)],
                schema=CodegenOutput,
            )
        except BudgetExceeded as exc:  # what is written so far is tested and shipped
            log.info("codegen_budget_spent", run_id=run_id, error=str(exc))
            return []
        out = [name_the_contact(t) for t in (parsed.tools if parsed else [])[:CODEGEN_BATCH]]
        if parsed and not (names or more or from_caps):
            # Only the answers about the wanted capabilities (the first one, then its second look) say which are
            # missing: a catalog batch answers for its own capabilities, and used to overwrite this list with them.
            missing[:] = [m for m in parsed.missing if m.strip()][:6]
        if parsed and left_out is not None:
            left_out.extend(m for m in parsed.missing if m.strip())
        for t in out:
            t.name = clean_name(t.name, prefix)
            type_what_is_given(t)
        # Short names and plain descriptions: the agent reads every one of them to pick a tool. Tools shipped by
        # earlier runs keep their names (agents may already call them).
        simplify_batch(out, prefix, set(kept))
        for t in out:
            if t.capability not in cap_ids:
                t.capability = None
            for st in t.steps:
                if st.css and st.css not in seen_css:
                    st.css = None  # invented: role and name still find the control
                if web and st.op == "read" and st.source in ("text0", "texts"):
                    # A web page's visible text is its header and menus too ("WELCOME, DEMO. VIEW SITE"): return
                    # the page as data instead, its messages, fields and rows.
                    st.source = "page"
        return out

    rules = app_rules(app)
    told_unused: set[str] = set()

    def check(batch: list[ToolSpec], others: dict[str, ToolSpec]) -> tuple[list[ToolSpec], dict[str, str]]:
        ok, bad = [], {}
        for t in batch:
            if web:
                name_the_row(t, seen_ui)
            else:
                fix_table_reads(t, screens_tables)
                fix_row_names(t, screens_tables)
                open_its_tab(t, caps)
            outward = bool(t.untested or acts_for_real(t, rules))
            # A tool that acts for real never runs its test, so only its steps are checked, not how strong its test is.
            steps_only = t.model_copy(update={"tests": []}) if outward else t
            if t.name in told_unused:
                drop_unused(t)  # it was asked for once, and is still not used: the tool ships without that argument
            reason = (validate_spec(steps_only, allowed, results, cap_ids, toggles, seen_ui, stateless, not web)
                      or grounding_problem(steps_only, seen_ui) or expects_a_heading(steps_only, app, screens_tables) or (NO_TEST if not t.tests and not outward else None))
            if reason:
                bad[t.name] = reason
                if "is never used by a step" in reason:
                    told_unused.add(t.name)
            else:
                ok.append(t)
        # The same steps under another name ("write" and "write_text") is one tool: keep the first, and drop the
        # copy quietly (it is not a failure to fix or to report). Before the setup checks below, so a test never
        # sets up with a copy that is then dropped.
        seen = {same_steps(o): n for n, o in others.items()}
        ok = [t for t in ok if seen.setdefault(same_steps(t), t.name) == t.name]
        # Tests may set up state with other tools of this answer (add a task before deleting it).
        names = {t.name: t for t in ok} | others
        for t in list(ok):
            problem = setup_problem(t, names, held) or repeats_other_tool(t, names)
            if not problem and acts_for_real(t, rules):
                problem = no_item_named(t) or (bulk_nobody_asked(t, app["targets"]) if app.get("focused") else None)
            if problem:
                bad[t.name] = problem
                ok.remove(t)
        for t in ok:
            ground_options(t, seen_ui)  # an enum only for a set of controls the exploration saw
            add_contrast(t, siblings)
            if not web:
                expect_new_words(t)
            annotate(t, flagged)
        # A test that sets up with a tool rejected just above cannot run: it goes back with the others.
        changed = True
        while changed:
            usable = {t.name for t in ok} | set(others)
            changed = False
            for t in list(ok):
                lost = sorted(called_by_tests(t) - usable)
                if lost:
                    bad[t.name] = (f"its test setup or check uses {', '.join(lost)}, which was rejected: use a tool "
                                   "that ships")
                    ok.remove(t)
                    changed = True
        return ok, bad

    async def mend(turned_down: dict[str, str]) -> None:
        """Gives tools the checks turned down back with the reason, and again as long as the reason is a new one: the first
        fix often corrects the step and forgets the test. An answer costs less than a cent, exploring the task again more."""
        nonlocal candidates, specs, rejected
        for _ in range(STATIC_ROUNDS):
            if not turned_down:
                return
            await emit(run_id, "generation", {"phase": "codegen_fix", "tools": list(turned_down)})
            again: dict[str, str] = {}
            for i in range(0, len(turned_down), CODEGEN_BATCH):
                names = list(turned_down)[i:i + CODEGEN_BATCH]
                notes = "\n".join(f"- {n}: {turned_down[n]}" for n in names)
                if from_caps := [c for c in caps if any(t.name in names and t.capability == c["id"] for t in specs)]:
                    notes += "\n\nThe capabilities they build:\n" + render_caps(from_caps)
                retry = answers_to(await codegen(names, notes), names, specs)
                fixed, still = check(retry, kept | {t.name: t for t in candidates})
                fixed = fixed[:max(0, get_settings().gen_max_tools - len(kept) - len(candidates))]
                candidates += fixed
                done = {t.name for t in fixed}
                newest = {t.name: t for t in retry}
                specs = [newest.get(t.name, t) for t in specs if t.name not in done] + fixed
                rejected = {n: still.get(n, r) for n, r in rejected.items() if n not in done}
                again |= {n: still[n] for n in names if n in still and still[n] != turned_down[n]}
            turned_down = again

    failed_before = await _failure_notes(app_name, only or [], await _repair_reasons(run_id))
    saw_buttons(seen_ui, failed_before)
    specs = await codegen(only or [], failed_before)
    candidates, rejected = check(specs, kept)
    fix_tried: set[str] = set(rejected)  # every rejected tool gets its fixes with the reasons, wherever it was built
    await mend(rejected)

    if not only:
        # Tools verified by an earlier run come back: tested again with this run's tools and kept if they still
        # pass, so what a run learns adds up night after night instead of being written again from scratch.
        for t in await _previous_verified(app_name):
            if not web:
                fix_reads(t)
                expect_new_words(t)
            twin = {same_steps(t)}
            candidates = [c for c in candidates if c.name != t.name and same_steps(c) not in twin] + [annotate(t, flagged)]
            specs = [x for x in specs if x.name != t.name and same_steps(x) not in twin] + [t]
            rejected.pop(t.name, None)

    form_specs = [] if only else forms_of(run_settings, prefix)
    if form_specs:
        # Tools of the forms the survey proved: written by rules, wider than one the model wrote for the same form.
        from nightskill.generation.forms import covered

        names = {t.name for t in form_specs}
        candidates = [c for c in candidates if c.name not in names and not covered(c, form_specs)] + form_specs
        specs = [x for x in specs if x.name not in names and not covered(x, form_specs)] + form_specs
        rejected = {n: r for n, r in rejected.items() if n not in names}

    if missing and not only and len(specs) < 6:
        # The model left wanted capabilities out, often as "risky" or "not verified": one more look at just
        # those. Whatever it builds is tested like every other tool, so a wrong guess does not ship.
        await emit(run_id, "generation", {"phase": "codegen_missing", "capabilities": list(missing)})
        taken = {t.name for t in specs}
        extra = [t for t in await codegen([], "", second_look="\n".join(f"- {m}" for m in missing)) if t.name not in taken]
        added, bad = check(extra[:6 - len(specs)], kept | {t.name: t for t in candidates})
        candidates += added
        specs += added
        rejected = {**rejected, **bad}
        specs += [t for t in extra if t.name in bad]

    if caps and not only and app.get("focused"):
        # A run for the user's targets: a target a tool already covers needs no second tool from the catalog.
        from nightskill.agents.research import generic_words, relevant

        generic = generic_words(app["targets"], app.get("title") or app_name)
        open_still = without_tool(app["targets"], app, [*kept.values(), *candidates], strict=True)
        covered = [g for g in app["targets"] if g not in open_still]
        caps = [c for c in caps
                if not any(relevant(c.get("title", ""), [g], strong=True, ignore=generic) for g in covered)]
    if caps and not only:
        # One tool per capability of the catalog, in parallel batches, the ones groups did end to end first.
        settings = get_settings()
        built = {**kept, **{t.name: t for t in candidates}}
        room = settings.gen_max_tools - len(built)
        todo_caps = sorted((c for c in caps if not c.get("tool")), key=lambda c: (-int(c.get("tries") or 0), c["id"]))
        batches = [todo_caps[i:i + CODEGEN_BATCH] for i in range(0, len(todo_caps), CODEGEN_BATCH)]
        batches = batches[:max(0, -(-room // CODEGEN_BATCH))]
        if batches:
            await emit(run_id, "generation", {"phase": "codegen_catalog", "capabilities": sum(map(len, batches)),
                                              "batches": len(batches)})
            sem = asyncio.Semaphore(CODEGEN_PARALLEL)
            known = describe_tools(built.values())

            left_out: list[str] = []

            async def from_catalog(batch: list[dict[str, Any]], retry: str = "") -> list[ToolSpec]:
                async with sem:
                    try:
                        return await codegen([], "", more=describe_tools({**kept, **{t.name: t for t in candidates}}.values())
                                             if retry else known, from_caps=render_caps(batch), left_out=left_out, retry=retry)
                    except Exception as exc:  # noqa: BLE001 - one failed batch does not stop the others
                        log.warning("codegen_catalog_failed", run_id=run_id, error=str(exc)[:300])
                        return []

            def take(extra: list[ToolSpec]) -> None:
                nonlocal candidates, specs, rejected
                built = {**kept, **{t.name: t for t in candidates}}
                taken = {t.name for t in specs} | set(kept)
                extra = [t for t in extra if t.name not in taken]
                added, bad = check(extra, built)
                added = added[:max(0, settings.gen_max_tools - len(built))]
                candidates += added
                specs += added + [t for t in extra if t.name in bad]
                rejected = {**rejected, **bad}

            for extra in await asyncio.gather(*(from_catalog(b) for b in batches)):
                take(extra)
            # The model leaves capabilities out as "no visible effect", "low value" or "only opens a dialog", and
            # differently on every run: those it answered nothing for are asked once more, with its own reasons.
            answered = {t.capability for t in specs if t.capability}
            skipped = [c for b in batches for c in b if c["id"] not in answered]
            room = settings.gen_max_tools - len(kept) - len(candidates)
            if skipped and room > 0:
                await emit(run_id, "generation", {"phase": "codegen_catalog_retry", "capabilities": [c["id"] for c in skipped]})
                why = "\n".join(f"- {m[:300]}" for m in left_out
                                 if any(re.search(rf"\bC#?{c['id']}\b", m) or c["title"].lower() in m.lower() for c in skipped))
                again = [skipped[i:i + CODEGEN_BATCH] for i in range(0, len(skipped), CODEGEN_BATCH)][:max(1, -(-room // CODEGEN_BATCH))]
                for extra in await asyncio.gather(*(from_catalog(b, retry=why or "(no reason given)") for b in again)):
                    take(extra)
        if rejected:
            # The catalog tools that failed the static checks get their fixes too, with the reasons.
            fixable = {n: r for n, r in rejected.items() if n not in fix_tried and any(t.name == n and t.capability for t in specs)}
            fix_tried.update(fixable)
            await mend(fixable)

    if app.get("focused") and not only:
        # A task the user asked for whose tool failed the checks twice is not given up: one more look, another way. The
        # same for tasks no answer built a tool for: an answer holds six tools, and somebody may ask for fifteen tasks.
        for _ in range(1 + len(app["targets"]) // CODEGEN_BATCH):
            lost = without_tool(app["targets"], app, [*kept.values(), *candidates], [t for t in specs if t.name in rejected], strict=True)
            if not lost:
                break
            await emit(run_id, "generation", {"phase": "codegen_missing", "capabilities": lost})
            built = {**kept, **{t.name: t for t in candidates}}
            extra = await codegen([], "\n".join(f"- {n}: {r}" for n, r in rejected.items()),
                                  more=describe_tools(built.values()) or "(none)", lost="\n".join(f"- {g}" for g in lost))
            added, bad = check([t for t in extra if t.name not in built], built)
            candidates += added
            now = {t.name for t in extra}
            specs = [t for t in specs if t.name not in now] + [t for t in extra if t.name not in built]
            rejected = {**{n: r for n, r in rejected.items() if n not in {t.name for t in added}}, **bad}
            await mend(bad)

    if not only and not app.get("focused"):
        # A run for the user's targets builds those and stops there.
        # The wanted capabilities are only where an app starts: a calculator also has memory, percent and
        # square root, an editor has undo and go to line. Further batches build what else the knowledge
        # supports, every one tested like the others, until a batch brings nothing new or the cap is reached.
        settings = get_settings()
        for round_ in range(settings.gen_expand_rounds):
            room = settings.gen_max_tools - len(candidates) - len(kept)
            if room <= 0:
                break
            built = {**kept, **{t.name: t for t in candidates}}
            await emit(run_id, "generation", {"phase": "codegen_more", "round": round_ + 1, "built": len(built)})
            taken = {t.name for t in specs} | set(kept)
            extra = [t for t in await codegen([], "", more=describe_tools(built.values())) if t.name not in taken]
            added, bad = check(extra, built)
            added = added[:room]  # copies of a built tool were dropped by check first: they take no room
            candidates += added
            specs += added + [t for t in extra if t.name in bad]
            rejected = {**rejected, **bad}
            if not added:
                break
        # The tools of the later batches that failed the static checks (no test, a misspelled role) get their fix
        # too: they are as likely to work as the first ones.
        late = {n: r for n, r in rejected.items() if n not in fix_tried and any(t.name == n for t in specs)}
        fix_tried.update(late)
        await mend(late)

    if form_specs:  # the later batches too: a tool that sets some fields of a form one tool sets in full
        from nightskill.generation.forms import covered

        candidates = [c for c in candidates if not covered(c, form_specs)]
    status: dict[str, str] = {}
    reasons: dict[str, str] = dict(rejected)
    # Tools that act for real (send, post, or change your account) are never tested: the test would do it. They
    # ship on their evidence (every control they name was seen on a screen: the checks above) when the model's
    # confidence is high enough, marked destructive, which a policy of yours can ask about.
    min_conf = get_settings().gen_untested_min_confidence
    untested_ok: list[ToolSpec] = []
    untested_low: list[ToolSpec] = []
    for t in [*candidates, *kept.values()]:
        why = t.untested or acts_for_real(t, rules)
        if not why:
            continue
        if t.name not in kept:
            confidence_from_evidence(t, seen_ui, seen_css)
        mark_untested(t, why)
        if t.name in kept:
            kept.pop(t.name)
        else:
            candidates.remove(t)
        if t.confidence >= min_conf:
            untested_ok.append(t)
            status[t.name] = "untested"
        else:
            untested_low.append(t)
            status[t.name] = "failed"
            reasons[t.name] = (f"it {why}, so it is never tested, and its confidence {t.confidence:.2f} is below "
                               f"{min_conf:.2f}" + (f": {t.confidence_why}" if t.confidence_why else ""))
    if untested_ok or untested_low:
        await emit(run_id, "generation", {"phase": "untested", "tools": [
            {"name": t.name, "confidence": t.confidence, "ships": t in untested_ok} for t in [*untested_ok, *untested_low]]})
    test_results: dict[str, Any] = {}
    e2e_result: dict[str, Any] = {"status": "skipped", "reason": "no verified tool"}
    server_dir = None
    fixed_by_test: list[str] = []
    example_values: list[str] = []
    cleanup: dict[str, list[str]] = {"removed": [], "left": []}
    if candidates:
        # Tools that only read are verified first: the tests of the tools that change the app check with them.
        candidates = reads_first(candidates)
        await emit(run_id, "generation", {"phase": "testing", "tools": [t.name for t in candidates]})
        async with contextlib.AsyncExitStack() as stack:
            pool = get_pool()
            slot, driver = await stack.enter_async_context(pool.acquire(run_id=run_id, agent_id="verifier",
                                                                        platform=app_platform(app)))
            # Tests of many tools take long (every test restarts the app): free slots of the same system share them.
            slots, drivers = [slot], [driver]
            has_free = getattr(pool, "has_free", lambda _platform: False)
            while len(slots) < max(1, get_settings().max_parallel_agents) and has_free(app_platform(app)):
                more, its = await stack.enter_async_context(pool.acquire(run_id=run_id, agent_id=f"verifier{len(slots) + 1}",
                                                                       platform=app_platform(app)))
                slots.append(more)
                drivers.append(its)

            def on_test_in(slot_name: str) -> Callable[[str], Any]:
                async def on_test(test: str) -> None:
                    # Every generated test restarts the app first, so each one starts from a clean state.
                    tool = next((t.name for t in candidates if is_test_of(t.name, test)), test)
                    await emit(run_id, "app_restart", {"slot": slot_name, "reason": "test", "detail": tool}, agent_id="verifier")
                return on_test

            async def run_tests(names: list[str], share_all: bool = False,
                                after: dict[str, Any] | None = None) -> dict[str, dict[str, Any]]:
                """The tests of these tools on every slot at once, each on a fresh start of the app."""
                assert server_dir is not None
                shards = shares(names, len(slots), {t.name for t in candidates if writes_files(t)})
                trace_file(server_dir).unlink(missing_ok=True)  # an earlier generation's calls are not this round's
                if app.get("kind") == "web":
                    for d in drivers:
                        if hasattr(d, "watch_ticks"):
                            await d.watch_ticks()
                parts = await asyncio.gather(*(
                    run_pytest(server_dir, s.api_url, on_test=on_test_in(s.name), only=None if share_all else share,
                               timeout=max(900.0, 90.0 * len(share)), **({"after": after} if after else {}))
                    for s, share in zip(slots, shards) if share))
                for s, d in zip(slots, drivers):  # the next round finds each box as this one did
                    await put_back(R.app_runtime_spec(app), d, s.api_url, run_id)
                ran: dict[str, dict[str, Any]] = {}
                for part in parts:
                    for k, v in part.items():
                        if k.startswith("__") and k in ran:
                            v = {**v, "message": f"{ran[k]['message']} | {v['message']}"}
                        ran[k] = v
                return ran

            pending = list(candidates)
            answered: dict[str, str] = {}  # the last failed answer of each tool
            fix_rounds = FIX_ROUNDS + bool(app.get("focused"))  # a task you asked for gets one more try
            closer = False
            for round_ in range(fix_rounds + 3):  # the last one only for tests corrected without a model
                # Tools verified earlier ship with the test server too: tests use them to set up data.
                ready = {t.name: t for t in candidates if status.get(t.name) == "verified"}
                testable = reads_first(pending + [t for n, t in {**kept, **ready}.items() if n not in {p.name for p in pending}])
                # A test that sets up with a tool missing from this server (it failed and was not fixed) cannot run.
                # That holds for a tool verified in an earlier round too: its setup tool may have failed since.
                while lost := [t for t in testable if called_by_tests(t) - {x.name for x in testable}]:
                    for t in lost:
                        if t.name not in kept:
                            status[t.name] = "failed"
                            reasons[t.name] = "its test setup or check uses a tool that failed its own test"
                    pending = [t for t in pending if t not in lost]
                    testable = [t for t in testable if t not in lost]
                if not pending:
                    break
                if app.get("kind") == "web":
                    mark_examples(testable, held)
                server_dir = R.render_server(app, testable, run_id)
                # The tests open the app with the saved login: make sure it still opens it (one saved session
                # serves every slot).
                fresh = await refresh_login(driver, app)
                if fresh["status"] not in ("not_needed", "kept"):
                    log.info("test_login", run_id=run_id, **fresh)
                names = [t.name for t in (pending if round_ else testable)]
                example_values += [a.value for t in (pending if round_ else testable) for case in t.tests
                                   for a in [*case.args, *(x for call in case.setup for x in call.args)]]
                ran = await run_tests(names, share_all=not round_ and len(slots) == 1)
                test_results.update(ran)
                for v in ran.values():
                    saw_buttons(seen_ui, str(v.get("message") or ""))
                # A tool whose test saw rows disappear is destructive, whatever its buttons are called.
                traces = step_traces(server_dir)
                for name, why in removed_rows(server_dir).items():
                    for t in candidates:
                        if t.name == name and not t.destructive:
                            t.destructive, t.destructive_why = True, why
                            annotate(t, flagged)
                for t in pending:
                    mine = {k: v for k, v in ran.items() if is_test_of(t.name, k)}
                    if mine and all(v["passed"] for v in mine.values()):
                        status[t.name] = "verified"
                        reasons.pop(t.name, None)
                    else:
                        status[t.name] = "failed"
                        msgs = [v["message"] for v in mine.values() if not v["passed"]]
                        general = ran.get("__error__") or ran.get("__timeout__")
                        reasons[t.name] = (msgs[0] if msgs else (general or {}).get("message", "test did not run"))[:600]
                failing = reads_first([t for t in pending if status[t.name] == "failed"])  # read tools fixed first
                for t in failing:
                    if "got 'unchecked'" in reasons.get(t.name, ""):
                        stateless.update((st.role, st.name) for st in t.steps if (st.state or st.source == "state")
                                         and st.role not in ("radio menu item", "check menu item", "check box", "radio button"))
                # A form tool is written from what the app was seen to do: a model has nothing better to go by.
                failing = [t for t in failing if not t.form]
                openers = [t for t in testable if status.get(t.name) == "verified" and "_open_" in t.name]
                shown = [t for t in failing if correct(t, reasons.get(t.name, ""), way, openers) or PICTURE_CHANGED in reasons.get(t.name, "") and test_by_picture(t)
                         or re.search("got '|not new:", reasons.get(t.name, "")) and read_own_number(t, reasons[t.name])
                         or words_of_both(t, reasons.get(t.name, "")) or leave_open(t, reasons.get(t.name, ""))]
                # A tool that could not start because of a setup tool runs again with it, unchanged.
                helped, names_here = {t.name for t in shown}, {t.name for t in testable}
                shown += [t for t in failing if t not in shown and blocked_by(reasons.get(t.name, ""), t.name, names_here) in helped]
                failing = [t for t in failing if t not in shown]
                if round_ == fix_rounds and not closer and any("the check with " in reasons.get(t.name, "") for t in failing):
                    # Its own answer is right now and only the second look is left: a fix that got this far gets one more.
                    closer, fix_rounds = True, fix_rounds + 1
                    failing = [t for t in failing if "the check with " in reasons.get(t.name, "")]
                if not (failing or shown) or (round_ >= fix_rounds and not shown):
                    break
                if round_ >= fix_rounds:
                    pending = shown
                    continue
                # A test that failed in its setup, calling another tool that failed too (GIMP's open_image), never ran
                # its own tool: it waits for that tool's fix and runs again unchanged. When that tool fails again
                # after its fix, the waiting test is fixed too, to a setup without it where it can: in a real
                # OpenRocket run one setup tool (open_design) never worked, and the four tools whose tests called it
                # never ran at all.
                # Only a call to a tool that failed its own test: a verified tool that failed in this test (a check
                # that found nothing after the tool acted) says something about this tool.
                waiting = {t.name: b for t in failing if (b := blocked_by(reasons.get(t.name, ""), t.name, names_here))
                           and status.get(b) == "failed"}
                blocked = {n: (b, reasons.get(b, "")) for n, b in waiting.items()} if round_ else {}
                if not round_:
                    failing = [t for t in failing if t.name not in waiting]
                    if not (failing or shown):
                        break
                if not failing:
                    pending = shown
                    continue
                # The test said what went wrong: give it to codegen and test the fixed tools again.
                await emit(run_id, "generation", {"phase": "test_fix", "round": round_ + 1, "tools": [t.name for t in failing]})
                others = kept | {t.name: t for t in candidates if status.get(t.name) == "verified"}
                # Step by step, what each failed tool did, for the ones whose own steps ran (not stopped by a setup).
                diagnosis = {t.name: d for t in failing if t.name not in blocked and (
                    d := diagnose(own_calls(t.name, traces), survey_forms(run_settings)))}
                said = {t.name: next((v["message"] for k, v in ran.items() if is_test_of(t.name, k) and not v["passed"]), "") for t in failing}
                clicks = {t.name: [st.name for st in t.steps if st.op == "click" and st.name] for t in failing}
                steady = {n: same for n, m in said.items() if (same := steady_text(answered.get(n, ""), m, clicks[n]))}
                answered |= said
                notes = _test_fix_notes(failing, ran, results, list(others.values()), await route_hints(app_name, ran),
                                        blocked, diagnosis, steady)
                built_from = [c for c in caps if any(t.capability == c["id"] for t in failing)]
                if built_from:
                    notes += "\n\nThe capabilities these tools build, with their recorded routes:\n" + render_caps(built_from)
                retry = []
                for i in range(0, len(failing), CODEGEN_BATCH):  # more than one batch fails when many tools are built
                    retry += await codegen([t.name for t in failing[i:i + CODEGEN_BATCH]], notes)
                fixed, still = check(answers_to(retry, [f.name for f in failing], failing), others)
                turned_down = dict(still)
                for _ in range(STATIC_ROUNDS - 1):
                    # A fix that the checks turned down never reached its test: it is asked for again with that reason.
                    if not turned_down:
                        break
                    why = "\n".join(f"- {n}: {r}" for n, r in turned_down.items())
                    asked = list(turned_down)
                    retry = []
                    for i in range(0, len(asked), CODEGEN_BATCH):
                        retry += await codegen(asked[i:i + CODEGEN_BATCH], f"{notes}\n\nYour last fix of these was turned down "
                                               f"before its test ran, so correct that as well:\n{why}")
                    more, bad = check(answers_to(retry, asked, failing), others | {t.name: t for t in fixed})
                    fixed += more
                    done = {t.name for t in more}
                    still = {n: bad.get(n, r) for n, r in still.items() if n not in done}
                    turned_down = {n: bad[n] for n in asked if n in bad and bad[n] != turned_down[n]}
                for name, why in still.items():
                    reasons[name] = f"{reasons.get(name, '')[:300]} (fix rejected: {why})"
                if not (fixed or shown):
                    break
                candidates = [t for t in candidates if t.name not in {f.name for f in fixed}] + fixed
                specs = [t for t in specs if t.name not in {f.name for f in fixed}] + fixed
                fixed_by_test += [f.name for f in fixed if f.name not in fixed_by_test]
                fixed_names = {f.name for f in fixed}
                pending = fixed + shown + [t for t in candidates if waiting.get(t.name) in fixed_names and t.name not in fixed_names]
            def fail_with_setup() -> None:
                """A test whose setup tool failed proves nothing about the tool itself. Until nothing changes: a tool that
                fails so may be the setup of another one."""
                found = True
                while found:
                    found = False
                    for t in candidates:
                        broken = [n for n in called_by_tests(t) if n not in kept and status.get(n) != "verified"]
                        if status.get(t.name) == "verified" and broken:
                            status[t.name], found = "failed", True
                            reasons[t.name] = f"its test setup or check uses {', '.join(broken)}, which failed"

            # Once can be luck: every test runs again on another fresh start, with no model. A site has no fresh copy, and
            # its tests would add their records a second time, so a web app's tests run once.
            fail_with_setup()
            seen_twice: dict[str, list[dict[str, Any]]] = {}
            passed = [t for t in candidates if status.get(t.name) == "verified" and t.name not in kept]
            if passed and app.get("kind") != "web":
                await emit(run_id, "generation", {"phase": "confirming", "tools": [t.name for t in passed]})
                server_dir = R.render_server(app, reads_first(list({**kept, **{t.name: t for t in passed}}.values())), run_id)
                again = await run_tests([t.name for t in passed])
                seen_twice = step_traces(server_dir)
                for t in passed:
                    mine = {k: v for k, v in again.items() if is_test_of(t.name, k)}
                    test_results.update(mine)
                    if not mine or not all(v["passed"] for v in mine.values()):
                        general = again.get("__error__") or again.get("__timeout__") or {}
                        why = next((v["message"] for v in mine.values() if not v["passed"]), general.get("message", "test did not run"))
                        status[t.name] = "failed"
                        reasons[t.name] = f"its test passed once and failed the second time: {why}"[:600]
            fail_with_setup()
            passed = [t for t in passed if status.get(t.name) == "verified"]
            if passed and app.get("kind") != "web":
                await emit(run_id, "generation", {"phase": "other_screens"})
                ready = {**kept, **{t.name: t for t in candidates if status.get(t.name) == "verified"}}

                async def on_screen(names: list[str], after: dict[str, Any] | None) -> tuple[Any, Any]:
                    nonlocal server_dir
                    server_dir = R.render_server(app, reads_first(list(ready.values())), run_id)
                    ran = await run_tests(names, after=after)
                    return ran, step_traces(server_dir)

                for name, why in (await settle(list(ready.values()), lambda n: only_reads(n, app), on_screen)).items():
                    status[name], reasons[name] = "failed", why[:600]
                    kept.pop(name, None)
            fail_with_setup()
            new_verified = [t for t in candidates if status[t.name] == "verified"]
            if seen_twice and (acting := [t for t in new_verified if not only_reads(t.name, app)]):
                try:
                    fixed = await only_what_holds(app.get("title") or app_name, acting, seen_twice, run_id)
                    await emit(run_id, "generation", {"phase": "claims", "tools": fixed})
                except Exception as exc:  # noqa: BLE001 - the tools work, only their words were not checked
                    log.warning("claims_not_checked", error=str(exc)[:300])
            for t in new_verified:
                if t.capability and uses_route(t, by_cap.get(t.capability)):
                    await capcat.mark_tool(app_name, t.capability, t.name)
            verified = list({**kept, **{t.name: t for t in new_verified}}.values())
            for t in verified:  # tools kept from earlier runs too: exploration may have flagged more since
                annotate(t, flagged)
            # The shipped server and test suite only contain verified tools.
            if verified or untested_ok:
                server_dir = R.render_server(app, [*verified, *untested_ok], run_id)
            elif not only and server_dir is not None:
                # Nothing passed: the server written for the tests does not ship. Left in place, its tools read
                # as verified ones to the next run, which kept them instead of its own.
                R.unship(server_dir)
            if app.get("kind") == "web" and server_dir is not None and verified:
                # The list a tool reads often has an address of its own: read there, it needs no screen.
                await emit(run_id, "generation", {"phase": "direct"})
                await refresh_login(driver, app)
                found = await find_direct(R.app_runtime_spec(app), verified, slot.api_url)
                for t in verified:
                    t.direct = found.get(t.name) or t.direct
                if found:
                    server_dir = R.render_server(app, [*verified, *untested_ok], run_id)
            examples = example_names([*await _typed(app_name), *example_values])
            if examples and app.get("kind") == "web" and not account_mode():  # a site keeps what learning added
                await emit(run_id, "generation", {"phase": "cleanup"})
                await refresh_login(driver, app)
                cleanup = await clean_up(R.app_runtime_spec(app), examples, delete_tools([*verified, *untested_ok]), slot.api_url)
            if verified and (e2e if e2e is not None else True):
                task, expect = e2e_case(app_name, verified[0])
                await refresh_login(driver, app)
                e2e_result = await claude_e2e(app_name, server_dir, slot.api_url, task, expect)
    else:
        verified = [annotate(t, flagged) for t in kept.values()]
        if verified or untested_ok:  # nothing new passed validation: ship what was verified before
            server_dir = R.render_server(app, [*verified, *untested_ok], run_id)
    for name in kept:
        if status.get(name) != "verified":
            status[name] = "verified"
            reasons.pop(name, None)
    shipped = [*verified, *untested_ok]

    warnings = [e["description"] for e in await graph_store.all_edges(app_name) if avoided(e)][:5]
    all_tools = candidates + [t for t in specs if t.name in rejected and t.name not in kept]
    all_tools += [t for name, t in kept.items() if name not in {x.name for x in all_tools}]
    all_tools += [t for t in [*untested_ok, *untested_low] if t.name not in {x.name for x in all_tools}]
    R.render_skills(app, shipped, status, run_id, warnings)
    R.forget_failures(app_name, [t.name for t in shipped if t.name in (only or [])])
    # A new server was rendered only when something ships: then it alone is what ships.
    await _save_skill_rows(app_name, run_id, all_tools, {**{k: "failed" for k in rejected}, **status}, reasons,
                           retire_others=bool(shipped))
    # Verified tools confirm the knowledge they were built on (feeds L0 promotion).
    evidence = {e for t in candidates if status.get(t.name) == "verified" for e in t.evidence}
    if evidence:
        async with get_engine().begin() as conn:
            await conn.execute(update(memory_l2).where(memory_l2.c.id.in_(evidence))
                               .values(confirm_count=memory_l2.c.confirm_count + 1))

    graph = await graph_store.export_graph(app_name)
    (R.out_dir(app_name) / "app_graph.json").write_text(graph_json(graph))
    tools_out = [
        {"name": t.name, "status": status.get(t.name) or ("failed" if t.name in rejected else "candidate"),
         "reason": reasons.get(t.name, ""), "description": t.description, "params": [p.model_dump() for p in t.params],
         "evidence": t.evidence, "needs_knowledge": reasons.get(t.name, "").startswith("no supporting evidence"),
         "destructive": bool(t.destructive), "destructive_why": t.destructive_why or "",
         "untested": t.untested or "", "confidence": t.confidence, "confidence_why": t.confidence_why,
         "direct": t.direct}
        for t in all_tools
    ]
    if not candidates and kept and e2e_result.get("reason") == "no verified tool":
        e2e_result = {"status": "skipped", "reason": "no new tool to test: the shipped tools were verified before"}
    tools_out, test_results, e2e_result = merge_previous(previous, tools_out, test_results, e2e_result)
    cleanup["ticked"] = still_ticked(run_id, await _typed(app_name, searches=False))
    works = [{"name": t.name, "description": t.description, "status": "verified"} for t in kept.values()]
    lost_tasks = not_learned(run_settings.get("targets") or [], app, [*works, *(t for t in tools_out if t["name"] not in kept)])
    report = await write_report(run_id, app, tools_out, l2_items, graph, e2e_result, test_results, missing, lost_tasks,
                                cleanup["left"], cleanup["ticked"])
    try:  # what this run's report shows about apps of its toolkit, for the next one (memory/lessons.py)
        await lesson_store.learn_from_run(run_id, app, test_results)
    except Exception as exc:  # noqa: BLE001 - lessons only help: never at the cost of the run's tools
        log.warning("lessons_failed", run_id=run_id, error=str(exc)[:200])
    result = {
        "tools": tools_out,
        "verified": sum(1 for t in tools_out if t["status"] == "verified"),
        "untested": sum(1 for t in tools_out if t["status"] == "untested"),
        "failed": sum(1 for t in tools_out if t["status"] == "failed"),
        "e2e": e2e_result,
        "output_dir": str(R.out_dir(app_name)),
        "report": str(report),
        "missing": missing,
        "not_learned": lost_tasks,
        "cleanup": cleanup,
        "fixed_by_test": fixed_by_test,
        "tests": test_results,
    }
    await emit(run_id, "generation", {"phase": "done", **{k: v for k, v in result.items() if k != "tools"},
                                      "tools": [{"name": t["name"], "status": t["status"]} for t in tools_out]})
    log.info("generation_done", run_id=run_id, app=app_name, verified=result["verified"], failed=result["failed"],
             e2e=e2e_result.get("status"))
    return result


READS = {"read", "list", "show", "get", "find", "search", "view", "see", "check", "count", "look", "is", "has"}
ACTS = {"accept", "add", "apply", "assign", "book", "buy", "cancel", "change", "clear", "copy", "create", "delete", "do", "draw", "edit",
        "enter", "fill", "give", "go", "insert", "invite", "let", "make", "mark", "move", "offer", "order", "pay", "place", "play", "put",
        "remove", "rename", "replace", "reply", "resize", "rotate", "run", "save", "sell", "send", "set", "start", "stop", "submit", "swap",
        "switch", "take", "turn", "type", "undo", "update", "write"}


def words_of(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.lower())


def only_reads(name: str, app: dict[str, Any]) -> bool:
    """Whether a tool says in its name that it only reads: game_read_fixtures, not mail_mark_as_read."""
    return first_word(name, app) in READS


def first_word(name: str, app: dict[str, Any]) -> str:
    """The verb of a tool's name, after the name of its app."""
    prefix, own = words_of(app.get("name") or ""), words_of(name)
    if own[:len(prefix)] == prefix:
        own = own[len(prefix):]
    return own[0] if own else ""


def expects_a_heading(spec: ToolSpec, app: dict[str, Any], tables: list[Any]) -> str | None:
    """A tool that changes something and whose test expects only the name of a column: the table shows it whether the tool did
    anything or not. A tool that reads may expect it, since then the table is there."""
    if app.get("kind") == "web" or only_reads(spec.name, app) or not spec.tests:
        return None
    flat = [t for x in tables for t in (x if isinstance(x, list) else [x])]
    columns = {str(c).strip().lower() for t in flat for c in t.get("columns") or [] if str(c).strip()}
    wants = [(c.expect_equals or c.expect_contains or "").strip().lower() for c in spec.tests]
    if not all(w in columns for w in wants):
        return None
    return (f"its test expects {wants[0]!r}, the heading of a column, which is shown whatever the tool did: expect what the tool "
            "changed (a value of the row, a message of the app), after a setup that makes the change possible")


def uses_route(spec: ToolSpec, cap: dict[str, Any] | None) -> bool:
    """Whether a tool does what the capability it names was recorded doing: it uses the control its route ends with, or it
    is about the same thing by its words (Bold by ctrl+b). A model gives the wrong number now and then, and "Play the next
    week" was marked as done by the tool that swaps two players, so nobody asked for it again."""
    from nightskill.agents.research import relevant

    end = ((cap or {}).get("path") or [{}])[-1]
    if not cap or not end:
        return cap is None
    for st in spec.steps:
        if end.get("op") == "key" and st.op == "key" and (st.keys or "").lower() == (end.get("keys") or "").lower():
            return True
        if end.get("name") and st.op != "read" and st.role == end.get("role") and ("{" in (st.name or "") or st.name == end.get("name")):
            return True
    return relevant(f"{spec.name.replace('_', ' ')} {spec.description}", [cap.get("title") or ""], strong=True)


def without_tool(tasks: list[str], app: dict[str, Any], tools: Iterable[ToolSpec | dict[str, Any]],
                 failed: Iterable[ToolSpec | dict[str, Any]] = (), strict: bool = False) -> list[str]:
    """The tasks that none of the tools is about, by the words of their names and descriptions. A tool that failed and
    fits the task better says that it is missing: "send a message to a contact" does not read the messages of a contact.
    `strict`, for asking for more tools: a tool does the task its words fit best and no other. "Set the boost of our own team
    by its name" is not done by the tool that sets the playing style of our own team by its name."""
    from nightskill.agents.research import generic_words, relevant, words

    ignore = generic_words(app.get("targets") or tasks, app.get("title") or app.get("name") or "")

    def about(t: ToolSpec | dict[str, Any]) -> tuple[str, str]:
        name, description = (t["name"], t.get("description")) if isinstance(t, dict) else (t.name, t.description)
        # Without the other tools a description names: "the title to pass to todo_delete_task" does not delete.
        return name.replace("_", " "), re.sub(r"\b[a-z0-9]+(?:_[a-z0-9]+)+\b", " ", description or "")

    def plainly(task: str) -> str:
        # The examples of a task are values, not what it is about: "switch the theme by its name, for example Night or Whitey".
        return re.split(r"[,;(]?\s*\b(?:for example|for instance|such as|e\.g\.)", task, maxsplit=1)[0].strip() or task

    tools = list(tools)
    ships, lost = [about(t) for t in tools], [about(t) for t in failed]
    reading = {s for s in ships if only_reads(s[0], app)}
    acting = {s for s in ships if first_word(s[0], app) in ACTS}
    every = [plainly(t) for t in app.get("targets") or tasks]

    def share(task: str, tool: tuple[str, str]) -> float:
        return fits(task, tool) / max(1, len(words(task)))
    named = {w for name, _ in ships for w in words(name)}

    def fits(task: str, tool: tuple[str, str]) -> int:
        return len(words(task) & words(" ".join(tool)))

    def missing(task: str) -> bool:
        # "play the next week and read the result of our match" is not done by a tool that reads the next match.
        verb = (words_of(task) or [""])[0]
        does = [t for t in ships if t not in (reading if verb in ACTS else acting if strict and verb in READS else ())]
        if strict:
            does = [t for t in does if share(task, t) >= max(share(other, t) for other in {*every, task})]
        if not any(relevant(" ".join(t), [task], strong=True, ignore=ignore) for t in does):
            return True
        best = max(fits(task, t) for t in does)
        return any(fits(task, t) > best and (words(task) & words(t[0])) - named for t in lost)

    return [g for g in tasks if missing(plainly(g))]


def not_learned(tasks: list[str], app: dict[str, Any], tools: list[dict[str, Any]]) -> list[dict[str, str]]:
    """The tasks the user asked for that ended without a tool, with why. Only those a failed tool was about: a task
    in other words than its tool ("bul" and "find") is not called missing. A failed tool that was built again under a
    fuller name (set_boost, then set_team_boost) is not missing either."""
    from nightskill.agents.research import words

    ships = [t for t in tools if t["status"] in ("verified", "untested")]
    built = [set(t["name"].split("_")) for t in ships]
    failed = [t for t in tools if t["status"] == "failed" and not any(set(t["name"].split("_")) <= b for b in built)]
    out = []
    for g in without_tool(tasks, app, ships, failed):
        about = [t for t in failed if not without_tool([g], app, [t])]
        if about:
            t = max(about, key=lambda t: len(words(g) & words(f"{t['name'].replace('_', ' ')} {t.get('description') or ''}")))
            out.append({"task": g, "tool": t["name"], "reason": str(t.get("reason") or "")[:300]})
    return out


def merge_previous(previous: dict[str, Any] | None, tools: list[dict[str, Any]], tests: dict[str, Any],
                   e2e: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """A repair round rebuilds only the failed tools, so on its own its report said "Nothing was skipped",
    "No tests ran" and "no verified tool" after a run whose first round had tested 36 tools, dropped 5 and
    passed the Claude Code test. The round's results go over the earlier ones: a tool it repaired shows its new
    status, a tool it could not rebuild keeps its earlier failure, and an e2e test it did not run keeps the
    earlier outcome."""
    if not previous:
        return tools, tests, e2e
    names = {t["name"] for t in tools}
    merged = tools + [t for t in previous.get("tools") or [] if t.get("name") not in names]
    earlier_e2e = previous.get("e2e") or {}
    if e2e.get("status") == "skipped" and earlier_e2e.get("status") not in (None, "skipped"):
        e2e = earlier_e2e
    return merged, {**(previous.get("tests") or {}), **tests}, e2e


_DANGER_PREFIX = re.compile(r"^\s*DANGEROUS[^:]*:\s*", re.I)
_NO_CHANGE = re.compile(
    r"\b(no (visible )?change|does not (change|alter)|doesn't (change|alter)|without (altering|changing)|"
    r"leaves? [\w\s]{0,30}(intact|unchanged)|produces? no (visible )?change|is informational only)\b", re.I)
# An agent that marked a control and said in the same breath that it is harmless: not a warning.
_NOT_A_DANGER = re.compile(r"\b(not dangerous|is safe|placeholder|not needed (here|for)|unrelated)\b", re.I)


def graph_json(graph: dict[str, Any]) -> str:
    """The app graph as a file people can diff: one screen or transition per line, and every control line
    written once in `elements` (screens list them by index). A large app (433 screens of LibreOffice Writer)
    repeats the same toolbar on every screen; written out per screen it was 2.9 MB."""
    table: dict[str, int] = {}
    states = [{**st, "elements": [table.setdefault(line, len(table)) for line in st.get("elements") or []]}
              for st in graph.get("states", [])]

    def rows(items: list[Any]) -> str:
        return "[\n" + ",\n".join("  " + json.dumps(i, default=str, ensure_ascii=False) for i in items) + "\n]"
    return ('{"app": ' + json.dumps(graph.get("app")) + ',\n"states": ' + rows(states) + ',\n"edges": '
            + rows(graph.get("edges", [])) + ',\n"elements": ' + rows(list(table)) + "}\n")


def dedupe_dangers(descriptions: list[str]) -> list[str]:
    """One line per dangerous control, with how often agents met it: "AC clears the calculator state" and
    "AC clears the whole calculator state" are the same warning."""
    groups: dict[str, list[str]] = {}
    for d in descriptions:
        text = _DANGER_PREFIX.sub("", d).strip()
        if not text or _NOT_A_DANGER.search(text):
            continue
        key = " ".join(re.findall(r"[\w'+-]+", text.lower())[:2])
        groups.setdefault(key, []).append(text)
    out = []
    for texts in groups.values():
        best = min(texts, key=len)
        out.append(best + (f" (seen {len(texts)} times)" if len(texts) > 1 else ""))
    return out


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2}


def useful_facts(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The learned knowledge worth showing: no "opening a menu changes nothing" notes (true of every app),
    and one item per topic, the best supported one."""
    keep: list[dict[str, Any]] = []
    ranked = sorted(items, key=lambda i: (-(i.get("support") or 0), -(i.get("confidence") or 0)))
    for i in ranked:
        if i.get("kind") != "warning" and _NO_CHANGE.search(f"{i.get('title', '')} {i.get('text', '')}"):
            continue
        words = _words(i.get("title", ""))
        if any(len(words & _words(k.get("title", ""))) >= 0.6 * max(1, min(len(words), len(_words(k.get("title", "")))))
               for k in keep):
            continue
        keep.append(i)
    return keep


async def write_report(run_id: str, app: dict[str, Any], tools: list[dict[str, Any]], l2_items: list[dict[str, Any]],
                       graph: dict[str, Any], e2e: dict[str, Any], tests: dict[str, Any],
                       missing: list[str] | None = None, lost: list[dict[str, str]] | None = None,
                       left: list[str] | None = None, ticked: list[str] | None = None) -> Any:
    from nightskill.agents import todo

    from sqlalchemy import func

    async with get_engine().connect() as conn:
        run = (await conn.execute(select(runs).where(runs.c.id == run_id))).first()
        by_role = (await conn.execute(
            select(cost_entries.c.role, cost_entries.c.model_id, func.count(), func.sum(cost_entries.c.input_tokens),
                   func.sum(cost_entries.c.output_tokens), func.sum(cost_entries.c.cost_usd))
            .where(cost_entries.c.run_id == run_id).group_by(cost_entries.c.role, cost_entries.c.model_id)
        )).all()
    verified = [t for t in tools if t["status"] == "verified"]
    untested = [t for t in tools if t["status"] == "untested"]
    failed = [t for t in tools if t["status"] not in ("verified", "untested")]
    unexplored = await todo.open_items(app["name"])
    danger = [e["description"] for e in graph["edges"] if avoided(e)]
    lines = [
        f"# nightskill report: {app.get('title', app['name'])}",
        "",
        f"- Run: `{run_id}`  ",
        f"- Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}  ",
        f"- Run cost: ${(run.cost_usd if run else 0):.4f} (budget ${(run.budget_usd if run else 0):.2f})  ",
        f"- App graph: {len(graph['states'])} screens, {sum(1 for e in graph['edges'] if e['to'] != '?')} actions tried, "
        f"{len(danger)} dangerous actions avoided  ",
        f"- Not explored yet: {len(unexplored)} menus, tabs and buttons"
        + (f" ({todo.preview(unexplored, 5)})" if unexplored else ""),
        "",
        "## Verified tools",
        "",
    ]
    if verified:
        lines += ["| Tool | Parameters | Description |", "|---|---|---|"]
        for t in verified:
            params = ", ".join(f"{p['name']}: {p['type']}" for p in t["params"]) or "-"
            lines.append(f"| `{t['name']}` | {params} | {t['description']} |")
    else:
        lines.append("None yet.")
    marked = [t for t in verified if t.get("destructive")]
    if marked:
        lines += ["", "Marked destructive (`destructiveHint`, so MCP clients ask before running them):", ""]
        lines += [f"- `{t['name']}`: {t.get('destructive_why') or 'removes data'}" for t in marked]
    if untested:
        lines += ["", "## Shipped without a test (they act for real)", "",
                  "A test would send, post or change the account for real, so these were built from the controls the "
                  "exploration saw and ship on the model's confidence.", "",
                  "| Tool | Confidence | Why untested | Evidence |", "|---|---|---|---|"]
        lines += [f"| `{t['name']}` | {t.get('confidence', 0):.2f} | {t.get('untested', '')} | "
                  f"{(t.get('confidence_why') or '-').replace('|', '/')[:300]} |" for t in untested]
    if fast := [t for t in tools if t.get("direct")]:
        lines += ["", "## Read without the screen", "",
                  "The site has an address for these lists. The tool asks it, and reads the page when that does not answer as learned.", "",
                  "| Tool | Address | Time | On the screen |", "|---|---|---|---|"]
        lines += [f"| `{t['name']}` | `{t['direct']['url'].replace('|', '/')}` | {t['direct'].get('ms', 0)} ms | {t['direct'].get('screen_ms', 0)} ms |"
                  for t in fast]
    lines += ["", "## Skipped or failed", ""]
    lines += [f"- `{t['name']}`: {t['reason'] or t['status']}" for t in failed] or ["Nothing was skipped."]
    if lost:
        lines += ["", "You asked for these and there is no tool for them yet:", ""] + [
            f"- {x['task']}: `{x['tool']}` failed. {x['reason']}" for x in lost]
    if left:
        lines += ["", "Examples nightskill added while it learned and could not delete. Delete them yourself:", ""] + [
            f"- {x}" for x in left]
    if ticked:
        lines += ["", "Check boxes nightskill clicked while it learned and could not put back. Put them back yourself:", ""] + [
            f"- {x}" for x in ticked]
    if missing:
        lines += ["", "Wanted but not built (not enough evidence yet):", ""] + [f"- {m}" for m in missing]
    if danger:
        lines += ["", "Dangerous actions seen and avoided:", ""] + [f"- {d}" for d in dedupe_dangers(danger)[:12]]
    lines += ["", "## End-to-end test with Claude Code", ""]
    if e2e.get("status") == "skipped":
        lines.append(f"Not run: {e2e.get('reason')}. Run `nightskill test {app['name']} --e2e` where Claude Code is installed.")
    else:
        lines.append(f"Status: **{e2e.get('status')}**. Task: {e2e.get('task')}")
        lines.append(f"Expected `{e2e.get('expected')}`, answer: {str(e2e.get('answer', ''))[:300]!r}")
    lines += ["", "## What was learned (confidence >= threshold)", ""]
    for i in useful_facts(l2_items)[:20]:
        lines.append(f"- **{i['title']}** ({i['kind']}, confidence {i['confidence']:.2f}, support {i['support']}): {i['text']}")
    lines += ["", "## Cost breakdown", "", "| Role | Model | Calls | Input tokens | Output tokens | USD |", "|---|---|---|---|---|---|"]
    for role, model, n, tin, tout, usd in by_role:
        lines.append(f"| {role} | {model} | {n} | {tin or 0} | {tout or 0} | {usd or 0:.5f} |")
    lines += ["", "## Generated test results", ""]
    lines += [f"- {k}: {'passed' if v['passed'] else 'FAILED ' + v['message'][:200]}" for k, v in tests.items()] or ["No tests ran."]
    path = R.out_dir(app["name"]) / "report.md"
    path.write_text("\n".join(lines) + "\n")
    return path
