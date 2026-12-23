"""Uses the learned tools for a request in your own words: "tell Ada I am on my way". Slack and WhatsApp (chat.py) use it.

A small model picks one tool at a time and its arguments, sees what the tool returned, and answers. Each call runs in a
process of its own through the app's own runtime (outputs/<app>/mcp_server/ns_runtime.py), so its policy, approvals and
audit log hold here as they do for a coding agent.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import sys
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

CALL_S = 240.0  # seconds a tool may take: a CAPTCHA in its way takes up to 150
MAX_CALLS = 8  # tool calls for one request
BUDGET_USD = 0.05  # for one request (NIGHTSKILL_CHAT_MAX_USD)
SEEN = 6000  # characters of a tool's answer the model reads
MAX_TOOLS = 600

# What runs in the app's folder: {"app", "spec", "params"} on stdin, {"result"...} or {"error"} as the last line.
WORKER = """
import json, sys
sys.path.insert(0, sys.argv[1])
import ns_runtime as rt
job = json.load(sys.stdin)
try:
    out = rt.call_tool(job["app"], job["spec"], job["params"])
except Exception as exc:
    out = {"error": str(exc) or type(exc).__name__}
print("\\n" + json.dumps(out, default=str))
"""


@dataclass
class Tool:
    app: dict[str, Any]
    spec: dict[str, Any]
    folder: Path

    @property
    def name(self) -> str:
        return self.spec["name"]

    def line(self) -> str:
        """The tool as the model reads it: name(argument: type or its options, optional ones with ?): what it does."""
        args = ", ".join(f"{p['name']}{'?' if p.get('optional') else ''}: "
                         + ("|".join(map(str, p["options"][:12])) if p.get("options") else p.get("type") or "string")
                         for p in self.spec.get("params") or [])
        return f"{self.name}({args}): {' '.join((self.spec.get('description') or '').split())[:160]}"


def learned_tools() -> dict[str, Tool]:
    """The tools of every app learned on this computer, by name."""
    from nightskill import approvals, export

    found: dict[str, Tool] = {}
    for d in approvals.server_dirs():
        try:
            app, specs = export.load(d.parent)
        except (export.ExportError, OSError, ValueError, SyntaxError):
            continue
        for spec in specs:
            if spec.get("name"):
                found.setdefault(spec["name"], Tool(app, spec, d))
    return found


class BadArguments(ValueError):
    """The call does not fit the tool; the text says what is wrong."""


def arguments(tool: Tool, given: dict[str, Any]) -> dict[str, Any]:
    """`given` as the types the tool takes. A missing, unknown or wrong argument is refused, not guessed."""
    params = {p["name"]: p for p in tool.spec.get("params") or []}
    if unknown := [k for k in given if k not in params]:
        raise BadArguments(f"{tool.name} has no argument {', '.join(unknown)}. It is {tool.line()}")
    if missing := [n for n, p in params.items() if n not in given and not p.get("optional")]:
        raise BadArguments(f"{tool.name} needs {', '.join(missing)}. It is {tool.line()}")
    out: dict[str, Any] = {}
    for name, value in given.items():
        kind, options = params[name].get("type") or "string", params[name].get("options")
        try:
            if kind in ("integer", "number") and isinstance(value, str):
                value = int(value) if kind == "integer" else float(value)
            elif kind == "boolean" and isinstance(value, str):
                value = {"true": True, "yes": True, "false": False, "no": False}[value.strip().lower()]
        except (ValueError, KeyError):
            raise BadArguments(f"{name} of {tool.name} must be of type {kind}, not {value!r}") from None
        if options and str(value) not in map(str, options):
            same = [o for o in options if str(o).casefold() == str(value).casefold()]
            if not same:
                raise BadArguments(f"{name} of {tool.name} must be one of: {', '.join(map(str, options))}")
            value = same[0]
        out[name] = value
    return out


async def call(tool: Tool, params: dict[str, Any], env: dict[str, str] | None = None) -> dict[str, Any]:
    """{"result", "explanation"?, "warning"?} of the call, or {"error"}."""
    proc = await asyncio.create_subprocess_exec(sys.executable, "-c", WORKER, str(tool.folder), stdin=subprocess.PIPE,
                                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
    job = json.dumps({"app": tool.app, "spec": tool.spec, "params": params})
    try:
        out, _ = await asyncio.wait_for(proc.communicate(job.encode()), CALL_S)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        return {"error": f"{tool.name} took longer than {CALL_S:.0f} seconds and was stopped. It may have done its work."}
    try:
        return json.loads(out.decode(errors="ignore").strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"error": f"{tool.name} ended without an answer (exit code {proc.returncode})"}


def waiting_for(answer: dict[str, Any]) -> dict[str, Any] | None:
    """The approval request a call stopped at, when that is why it did not run."""
    from nightskill import approvals

    m = re.search(r"approve request (\w+)|approval \(request (\w+)\)", str(answer.get("error") or ""))
    return next((a for a in approvals.requests() if m and a["id"] in m.groups()), None)


# the model -------------------------------------------------------------------------------------------------------


class Arg(BaseModel):
    name: str
    value: str


class Next(BaseModel):
    tool: str = Field("", description="the tool to call now, by its exact name; empty when you answer")
    args: list[Arg] = Field(default_factory=list, description="its arguments")
    answer: str = Field("", description="the message to the user, when no tool has to be called now")


@dataclass
class Job:
    """One request, and what was done for it so far."""

    text: str
    before: list[str] = field(default_factory=list)  # the conversation it continues
    done: list[str] = field(default_factory=list)
    ran: set[str] = field(default_factory=set)  # calls that worked: never made twice for one request
    calls: int = 0
    usd: float = 0.0
    waits: tuple[Tool, dict[str, Any]] | None = None  # the call that waits for an approval


@dataclass
class Stopped:
    """The job waits for this approval request."""

    request: dict[str, Any]


Say = Callable[[str], Awaitable[None]]


def shown(tool: Tool, params: dict[str, Any]) -> str:
    return f"{tool.name}({', '.join(f'{k}={json.dumps(v, ensure_ascii=False)}' for k, v in params.items())})"


async def step(job: Job, tool: Tool, params: dict[str, Any], env: dict[str, str] | None) -> Stopped | None:
    """Makes one call and notes what came back."""
    out = await call(tool, params, env)
    if request := waiting_for(out):
        job.waits = (tool, params)
        return Stopped(request)
    job.waits = None
    if "error" not in out:
        job.ran.add(shown(tool, params))
    job.done.append(f"{shown(tool, params)}\n-> {json.dumps(out, ensure_ascii=False)[:SEEN]}")
    return None


async def work(job: Job, tools: dict[str, Tool], say: Say, env: dict[str, str] | None = None) -> str | Stopped:
    """Goes on with the job until there is an answer, or a call that needs an approval."""
    from langchain_core.messages import HumanMessage, SystemMessage

    from nightskill.models import llm
    from nightskill.prompts import render

    budget = float(os.environ.get("NIGHTSKILL_CHAT_MAX_USD") or BUDGET_USD)
    if job.waits:  # approved meanwhile: the same call, with the same arguments
        if stopped := await step(job, *job.waits, env):
            return stopped
    system = render("assistant", tools="\n".join(t.line() for t in list(tools.values())[:MAX_TOOLS]))
    for _ in range(2 * MAX_CALLS):
        if job.usd >= budget or job.calls >= MAX_CALLS:
            break
        ask = render("assistant_step", before="\n".join(job.before) or "(nothing)", text=job.text,
                     done="\n".join(job.done) or "(nothing yet)")
        raw, move = await llm.invoke(llm.CallContext(role="assistant", persist=False),
                                     [SystemMessage(content=system), HumanMessage(content=ask)], schema=Next)
        job.usd += float((raw.response_metadata.get("nightskill") or {}).get("cost_usd") or 0)
        if move is None:
            continue
        if not move.tool:
            if move.answer.strip():
                return move.answer.strip()
            continue
        tool = tools.get(move.tool)
        if tool is None:
            job.done.append(f"{move.tool}\n-> there is no such tool")
            continue
        try:
            params = arguments(tool, {a.name: a.value for a in move.args})
        except BadArguments as exc:
            job.done.append(f"{move.tool}\n-> not called: {exc}")
            continue
        if shown(tool, params) in job.ran:
            job.done.append(f"{shown(tool, params)}\n-> not called again: it worked already, its result is above")
            continue
        job.calls += 1
        await say(f"Running {shown(tool, params)}")
        if stopped := await step(job, tool, params, env):
            return stopped
    said = "\n".join(d[:400] for d in job.done[-3:])
    return "I stopped before this was finished." + (f" The last steps:\n{said}" if said else "")
