"""Common workflows: chains of verified tools that a user task strings together, for the skills.

A user's task often takes more than one tool (in a rocket simulator: set the motor, run the simulations, read the
apogee). The best evidence that tool A then tool B is a real sequence is a passing test that set up B by calling
A first: the app took A's result and B worked on it. The chains here come only from such tests, so each one has
an example call sequence with arguments that were checked on the app. Deterministic, no model call.
"""

from __future__ import annotations

import json
from typing import Any

from nightskill.generation.specs import TestCase, ToolSpec, test_args

PER_SKILL = 2  # workflows shown in one tool's skill: the section stays short
TESTS_RUN = 2  # render_server runs the first two tests of a tool: only those passed


def _call(name: str, args: dict[str, Any]) -> str:
    return f"{name}({', '.join(f'{k}={json.dumps(v, ensure_ascii=True)}' for k, v in args.items())})"


def _inside(short: tuple[str, ...], long: tuple[str, ...]) -> bool:
    n = len(short)
    return n < len(long) and any(long[i:i + n] == short for i in range(len(long) - n + 1))


def _first_sentence(text: str) -> str:
    head = (text or "").strip().split(". ")[0].rstrip(".")
    return head if len(head) <= 100 else head[:97].rstrip() + "..."


def _feeds(calls: list[tuple[str, dict[str, Any]]], i: int, returns: str) -> str:
    """What step i hands on: an argument value a later step takes again (the task it added is the one the next
    step marks done), else the state it leaves the app in for the next step."""
    if i == len(calls) - 1:
        return f"returns {returns.rstrip('.')}." if returns else "returns the result."
    name, args = calls[i]
    for later_name, later in calls[i + 1:]:
        if later_name == name:
            continue
        for k, v in args.items():
            same = [k2 for k2, v2 in later.items() if v2 == v and str(v).strip()]
            if same:
                return f"its `{k}` goes on to `{later_name}` as `{same[0]}`."
    return f"leaves the app ready for `{calls[i + 1][0]}`."


def workflows(tools: list[ToolSpec], status: dict[str, str]) -> list[dict[str, Any]]:
    """The chains of verified tools that passing tests ran in order, the longest first. A chain that is part of a
    longer one is left out: the longer one shows it. Each: {tools, title, steps: [{tool, what, feeds}], example}."""
    by_name = {t.name: t for t in tools}
    ok = {t.name for t in tools if status.get(t.name) == "verified" and not t.untested}
    found: dict[tuple[str, ...], dict[str, Any]] = {}
    for t in sorted(tools, key=lambda x: x.name):
        if t.name not in ok:
            continue
        for case in t.tests[:TESTS_RUN]:
            if not case.setup or any(c.tool not in ok for c in case.setup):
                continue
            calls = [(c.tool, test_args(by_name[c.tool], TestCase(args=c.args))) for c in case.setup]
            calls.append((t.name, test_args(t, case)))
            chain: list[str] = []
            for name, _ in calls:  # a setup that adds two tasks is one step of the chain
                if not chain or chain[-1] != name:
                    chain.append(name)
            if len(set(chain)) < 2:
                continue
            key = tuple(chain)
            if key in found:
                continue
            expect = case.expect_equals if case.expect_equals is not None else case.expect_contains
            example = [_call(n, a) for n, a in calls]
            if expect:
                example[-1] += f"  # {'returns' if case.expect_equals is not None else 'shows'} {json.dumps(expect)}"
            steps = []
            for i, (name, _) in enumerate(calls):
                if i + 1 < len(calls) and calls[i + 1][0] == name:
                    continue  # the last call of a run of the same tool stands for the run
                spec = by_name[name]
                steps.append({"tool": name, "what": _first_sentence(spec.description),
                              "feeds": _feeds(calls, i, spec.returns)})
            found[key] = {"tools": list(key), "title": " -> ".join(key), "steps": steps, "example": example}
    keys = [k for k in found if not any(_inside(k, other) for other in found)]
    return [found[k] for k in sorted(keys, key=lambda k: (-len(k), k))]


def for_tool(flows: list[dict[str, Any]], tool: str) -> list[dict[str, Any]]:
    """The workflows a tool takes part in, for its skill."""
    return [w for w in flows if tool in w["tools"]][:PER_SKILL]
