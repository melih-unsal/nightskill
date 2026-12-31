"""Every generated test starts the app anew, but an agent calls a tool on the screen the last tool left. In a football manager
a click on a player picks them for the line-up, and while the transfer list is on the screen the same click puts them up for
sale. So the tools that click rows, or answer with them, are tested again on the screens the reading tools of the same app leave (a read changes no
data, so the same answer is right). A tool that fails there first goes to a screen it works from, by the steps of the tool that
shows that screen. No model is asked.
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from typing import Any

from nightskill.agents.catalog import ITEM_ROLES
from nightskill.generation.specs import Step, ToolSpec, test_args
from nightskill.runtime.ns_runtime import PICTURE_CHANGED

CLICKS = ("click", "double_click", "select")
MAX_SCREENS = 6
MAX_WAYS = 3

Results = dict[str, dict[str, Any]]
Run = Callable[[list[str], dict[str, Any] | None], Awaitable[tuple[Results, dict[str, list[dict[str, Any]]]]]]


def clicks_rows(spec: ToolSpec) -> bool:
    return any(st.op in CLICKS and st.role in ITEM_ROLES for st in spec.steps)


def answers_rows(spec: ToolSpec) -> bool:
    """Whether a tool answers with the table on the screen, whichever that is."""
    last = next((st for st in reversed(spec.steps) if st.op == "read"), None)
    return last is not None and last.source == "rows" and not last.name


def way_to(spec: ToolSpec) -> list[Step]:
    """The steps that bring up the screen a tool reads, without its reads."""
    return [st for st in spec.steps if st.op != "read"]


def screens(tools: list[ToolSpec], reads: Callable[[str], bool]) -> list[ToolSpec]:
    """The reading tools that take the app to another screen, without arguments and without a click on a row."""
    return [t for t in tools if reads(t.name) and not t.params and not t.destructive and not clicks_rows(t)
            and any(st.op in CLICKS for st in t.steps)][:MAX_SCREENS]


def after(spec: ToolSpec) -> dict[str, Any]:
    """What a test does before it starts, for NIGHTSKILL_TEST_AFTER."""
    return {"steps": [st.model_dump() for st in spec.steps], "params": test_args(spec, spec.tests[0]) if spec.tests else {}}


def windows_left(calls: list[dict[str, Any]], tool: str) -> set[str]:
    """The windows on the screen when the first call of a tool ended."""
    seen = next((c.get("seen") or [] for c in calls if c.get("tool") == tool), [])
    return {w.strip() for w in seen[-1].get("windows") or []} if seen else set()


def only_unproven(why: str) -> bool:
    """The answer was right and the test only could not tell it from what this other screen showed before, though the picture
    changed: the list with the player in it was open already."""
    return PICTURE_CHANGED in why and ("inconclusive:" in why or "not new:" in why)


def columns(calls: list[dict[str, Any]], tool: str) -> list[str]:
    """The columns of the rows the first call of a tool answered with."""
    return next((c["columns"] for c in calls if c.get("tool") == tool and c.get("columns")), [])


def own_tests(tool: str, names: Any) -> list[str]:
    return [n for n in names if n.startswith(f"test_{tool}_") and n[len(f"test_{tool}_"):].isdigit()]


def news(calls: list[dict[str, Any]], tool: str) -> tuple[set[str], set[str]]:
    """What the app said before the first call of a tool, and the sentences it said only after it."""
    old, new = next((c["said"] for c in calls if c.get("tool") == tool and c.get("said")), ([], []))
    before = {" ".join(str(t).split()) for t in old}
    after_it = {" ".join(str(t).split()) for t in new}
    return before, {t for t in after_it - before if len(re.findall(r"[^\W\d_]{2,}", t)) >= 3}


async def settle(tools: list[ToolSpec], reads: Callable[[str], bool], run: Run) -> dict[str, str]:
    """Tests the tools that click rows after each reading tool and mends their steps. `run(names, after)` renders the server of
    these specs and runs the tests of `names`. Returns why a tool cannot be used from every screen: {} when all can.

    A test may pass while the app did something else ("You haven't selected a player."), so what the app says after the call is
    compared too, and so are the columns of its rows: with another tab open the squad came back without the positions. That
    alone sends a tool to another screen first, but never takes it away."""
    rows, views = [t for t in tools if clicks_rows(t) or answers_rows(t) and not reads(t.name)], screens(tools, reads)
    if not rows or not views:
        return {}
    normal, traces = await run([t.name for t in rows], None)
    tests = {n: t.name for t in rows for n in own_tests(t.name, normal)}
    left = {n: windows_left(traces.get(n, []), tool) for n, tool in tests.items()}
    by_name = {t.name: t for t in rows}
    cols = {n: columns(traces.get(n, []), tool) for n, tool in tests.items()}
    said = {n: news(traces.get(n, []), tool) for n, tool in tests.items()}

    def other_columns(tool: str, n: str, calls: dict[str, list[dict[str, Any]]], out: dict[str, tuple[bool, str]]) -> None:
        if cols.get(n) and (here := columns(calls.get(n, []), tool)) and here != cols[n]:
            out.setdefault(tool, (False, f"its rows have other columns there: {', '.join(here)[:120]}"))

    async def problems(names: list[str], view: ToolSpec | None) -> dict[str, tuple[bool, str]]:
        """Why each tool has a problem on this screen, and whether its test failed."""
        ran, calls = await run(names, after(view) if view else None)
        out: dict[str, tuple[bool, str]] = {}
        for tool in names:
            mine = own_tests(tool, ran)
            if not mine:
                out[tool] = (True, "its test did not run")
            for n in mine:
                gone = left.get(n, set()) - windows_left(calls.get(n, []), tool)
                before, now = news(calls.get(n, []), tool)
                was, then = said.get(n, (set(), set()))
                other = (now - then - was) or (then - now - before)
                if not ran[n]["passed"] and not only_unproven(ran[n]["message"]):
                    out[tool] = (True, ran[n]["message"][:300])
                elif gone and calls.get(n):
                    out[tool] = (True, f"the window {sorted(gone)[0]!r} did not open")
                elif other and calls.get(n):
                    out.setdefault(tool, (False, f"the app answers differently: {sorted(other)[0][:120]!r}"))
                else:
                    other_columns(tool, n, calls, out)
        # The setup of a test may bring up the tool's own table. These are asked for their rows on the other screen itself.
        late = [n for n in names if view and n not in out and by_name[n].tests[0].setup and answers_rows(by_name[n])]
        if late:
            ran, calls = await run(late, {**after(view), "late": True})
            for tool in late:
                for n in own_tests(tool, ran):
                    other_columns(tool, n, calls, out)
        return out

    # A test that fails on a fresh start now is no news about other screens.
    rows = [t for t in rows if (mine := own_tests(t.name, normal)) and all(normal[n]["passed"] for n in mine)]
    bad: dict[str, dict[str, tuple[bool, str]]] = {t.name: {} for t in rows}
    for view in views:
        for tool, why in (await problems([t.name for t in rows], view)).items():
            bad[tool][view.name] = why
    lost: dict[str, str] = {}
    for t in rows:
        if not bad[t.name]:
            continue
        steps, wrong = t.steps, [v for v in views if v.name in bad[t.name]]
        ways = [[Step(op="key", keys="Escape")], *sorted((way_to(v) for v in views if v.name not in bad[t.name]), key=len)[:MAX_WAYS]]
        for way in ways:
            t.steps = [*[st.model_copy() for st in way], *steps]
            for view in [*wrong, None]:
                if await problems([t.name], view):
                    break
            else:
                break
        else:
            t.steps = steps
            failed = next(((v, why) for v, (hard, why) in bad[t.name].items() if hard), None)
            if failed:
                lost[t.name] = f"it works on a fresh start and not on the screen {failed[0]} leaves: {failed[1]}"
    return lost
