"""Tool specifications produced by the codegen model from verified knowledge."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field


class Step(BaseModel):
    op: Literal["click", "double_click", "type", "key", "click_each_char", "select", "read", "wait"]
    role: str | None = None
    name: str | None = None
    text: str | None = None
    keys: str | None = None
    param: str | None = None
    clear: bool = False
    seconds: float | None = None
    source: Literal["text0", "texts", "element", "items", "window"] | None = None
    css: str | None = Field(default=None, description="web only: stable selector shown on the screen (#id, [data-testid=...])")


class Param(BaseModel):
    name: str
    type: Literal["string", "number", "integer"]
    description: str


class ArgValue(BaseModel):
    name: str
    value: str


class SetupCall(BaseModel):
    """Another tool of the same set, called first to create what the test needs (a task to delete)."""

    tool: str
    args: list[ArgValue] = Field(default_factory=list)


class TestCase(BaseModel):
    args: list[ArgValue]
    setup: list[SetupCall] = Field(default_factory=list)
    expect_contains: str | None = None
    expect_equals: str | None = None


class ToolSpec(BaseModel):
    name: str
    description: str
    params: list[Param] = Field(default_factory=list)
    steps: list[Step]
    returns: str = Field(description="what the tool returns")
    tests: list[TestCase] = Field(default_factory=list)
    evidence: list[int] = Field(default_factory=list, description="L2 ids that support the tool")
    confidence: float = 0.8


class CodegenOutput(BaseModel):
    tools: list[ToolSpec]


PY_TYPES = {"string": "str", "number": "float", "integer": "int"}


def coerce(value: str, type_: str) -> Any:
    if type_ == "integer":
        return int(float(value))
    if type_ == "number":
        f = float(value)
        return int(f) if f.is_integer() else f
    return value


def test_args(spec: ToolSpec, case: TestCase) -> dict[str, Any]:
    types = {p.name: p.type for p in spec.params}
    return {a.name: coerce(a.value, types.get(a.name, "string")) for a in case.args if a.name in types}


def setup_problem(spec: ToolSpec, available: dict[str, "ToolSpec"]) -> str | None:
    """A test may only set up state with tools that are shipped too."""
    for case in spec.tests:
        for call in case.setup:
            if call.tool == spec.name:
                return "a test cannot set itself up"
            if call.tool not in available:
                return f"test setup uses {call.tool}, which is not a verified tool"
    return None


def clean_name(name: str, prefix: str) -> str:
    n = re.sub(r"[^a-z0-9_]+", "_", name.lower()).strip("_")
    if not n.startswith(prefix + "_"):
        n = f"{prefix}_{n}"
    return n[:60]


NOT_READABLE_ROLES = {"push button", "button", "menu", "menu item", "menuitem", "toggle button", "link", "page tab", "tab"}


def validate_spec(spec: ToolSpec, allowed_evidence: set[int]) -> str | None:
    """Static checks before a spec is rendered. Returns a reason when rejected."""
    if not spec.steps:
        return "no steps"
    if not any(e in allowed_evidence for e in spec.evidence):
        return "no supporting evidence from confident knowledge"
    params = {p.name for p in spec.params}
    last_target = None
    for st in spec.steps:
        if st.op == "read" and st.source == "element" and not st.role and last_target is not None:
            # "Read what I just typed into": the element of the previous step.
            st.role, st.name = last_target.role, last_target.name
        if st.op in ("click", "double_click", "type", "select") and st.role:
            last_target = st
        if st.op in ("click", "double_click", "type", "select") and not st.role:
            return f"step {st.op} has no role"
        if st.op == "read" and st.source == "element" and not st.role:
            return "read of an element needs its role"
        if st.op == "read" and st.source == "element" and st.role in NOT_READABLE_ROLES:
            return f"read of a {st.role} returns its label, not a result: read the text, label or document instead"
        if st.op == "click_each_char" and st.param not in params:
            return f"click_each_char uses unknown param {st.param}"
        for field in (st.name, st.text, st.keys, st.css):
            for ph in re.findall(r"\{(\w+)\}", field or ""):
                if ph not in params:
                    return f"placeholder {{{ph}}} is not a parameter"
    for p in spec.params:
        if not p.name.isidentifier():
            return f"bad parameter name {p.name}"
    return None


def expectation_met(output: str, case: TestCase) -> bool:
    out = (output or "").strip()
    if case.expect_equals is not None:
        if out == case.expect_equals.strip():
            return True
        try:
            return abs(float(out.replace(",", ".")) - float(case.expect_equals)) < 1e-9
        except ValueError:
            return False
    if case.expect_contains is not None:
        return case.expect_contains.strip().lower() in out.lower()
    return bool(out)
