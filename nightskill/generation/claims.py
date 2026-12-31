"""A tool passed its test and still told the agent something untrue: a football manager's "Rearrange team" was described as
"the best line-up", it only puts the players in order, and the agent left a much better player on the bench all season. So the
descriptions of the tools that act are read once more, next to what the tests saw them change. One call to a small model."""

from __future__ import annotations

import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from nightskill.generation.other_screens import news, own_tests
from nightskill.generation.specs import ToolSpec
from nightskill.models.llm import CallContext, invoke
from nightskill.prompts import render


class Claim(BaseModel):
    tool: str = Field(description="the name of the tool")
    verdict: str = Field(description="ok or fix")
    description: str = Field(default="", description="for fix: the description with only what holds")
    returns: str = Field(default="", description="for fix: what the tool returns")


class Claims(BaseModel):
    tools: list[Claim] = Field(default_factory=list)


def step_line(spec: ToolSpec) -> str:
    return " > ".join(" ".join(str(x) for x in (st.op, st.role, st.name or st.keys or st.text or st.source) if x) for st in spec.steps)


def seen_text(spec: ToolSpec, traces: dict[str, list[dict[str, Any]]]) -> str:
    """A tool with what its tests saw it change and what the app said after it."""
    calls = [c for n in own_tests(spec.name, traces) for c in traces[n] if c.get("tool") == spec.name]
    changed = next((c["changed"] for c in calls if c.get("changed")), "")
    said = sorted(news(calls, spec.name)[1])
    return "\n".join([f"{spec.name}: {spec.description}", f"    returns: {spec.returns}", f"    steps: {step_line(spec)[:600]}",
                      f"    changed in its test: {re.sub(r'\\s+', ' ', changed)[:500] or 'not noted'}",
                      *([f"    the app said after it: {' '.join(said)[:300]}"] if said else [])])


async def only_what_holds(title: str, tools: list[ToolSpec], traces: dict[str, list[dict[str, Any]]],
                          run_id: str | None = None) -> list[str]:
    """Corrects the descriptions that promise more than was seen. Returns the names of the tools it changed."""
    if not tools:
        return []
    prompt = render("claims", app=title, tools="\n\n".join(seen_text(t, traces) for t in tools))
    _, parsed = await invoke(CallContext(role="cataloger", run_id=run_id, agent_id="claims", tags=["generation", "claims"]),
                             [SystemMessage(content="You check that a tool's description promises only what the tool was seen to do."),
                              HumanMessage(content=prompt)], schema=Claims)
    by_name, changed = {t.name: t for t in tools}, []
    for c in parsed.tools if parsed else []:
        t = by_name.get(c.tool.strip())
        if t is None or c.verdict.strip().lower() != "fix" or not c.description.strip():
            continue
        t.description, t.returns = c.description.strip(), c.returns.strip() or t.returns
        changed.append(t.name)
    return changed
