"""`nightskill run "order the products in input.csv for Ada Park, zip 80202"`: a request in your own words.

A small model picks the learned job and its inputs, mostly in one short call. The job then runs as always, without a model. For what
stands between a request and the inputs of a job there are a few tools of its own: it reads a file, runs Python or a shell command,
or does a job once for each row of a table.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import Field

from nightskill import assistant as A
from nightskill import web_job as W

BUDGET_USD = 0.05  # for one request (--budget)
MAX_TURNS = 10
CODE_S = 120.0  # seconds a command of the model may take
FILE_CHARS = 6000  # of a file the model reads at once
PREVIEW_CHARS = 2500  # of a file that the request names
SECRET = re.compile(r"KEY|TOKEN|SECRET|PASSW|CREDENTIAL|AUTH", re.I)


class Move(A.Next):
    last: bool = Field(False, description="this call does the rest of the request, and its own answer is what the person wants to know")


@dataclass
class Asked:
    """What came of a request."""

    answer: str = ""
    failed: bool = False
    usd: float = 0.0
    model_calls: int = 0
    commands: list[str] = field(default_factory=list)  # the same jobs as commands that need no model
    helped: list[str] = field(default_factory=list)  # steps of a job that a model helped with
    more: bool = False  # something was done after the last job, which its command does not do


def read_file(path: str, chars: int = FILE_CHARS) -> str:
    """A file as the model reads it. A table says how many rows it has."""
    from nightskill.table_run import TableError, read_table

    file = Path(path).expanduser()
    if not file.is_file():
        raise ValueError(f"there is no file {path}")
    head = ""
    if file.suffix.lower() in (".csv", ".tsv", ".xlsx", ".xlsm"):
        try:
            columns, rows = read_table(file)
            head = f"a table with {len(rows)} rows. Columns: {', '.join(columns)}\n"
            if file.suffix.lower().startswith(".xls"):
                text = "\n".join("\t".join(r) for r in [columns, *(list(r.values()) for r in rows)])
                return head + _cut(text, chars)
        except TableError as exc:
            head = f"{exc}\n"
    raw = file.read_bytes()[:chars * 4 + 4]
    if b"\0" in raw[:1000] and raw[:2] not in (b"\xff\xfe", b"\xfe\xff"):
        raise ValueError(f"{path} is not a text file: read it with python")
    return head + _cut(raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", errors="replace"), chars)


def _cut(text: str, chars: int) -> str:
    return text if len(text) <= chars else text[:chars] + "\n(there is more: read it with python)"


def named_files(text: str) -> list[str]:
    """The files of this computer that a request names."""
    words = [a or b or c for a, b, c in re.findall(r"\"([^\"]+)\"|'([^']+)'|(\S+)", text)]
    found = [w if Path(w).expanduser().is_file() else w.rstrip(".,;:!?)").lstrip("(@") for w in words if len(w) < 300]
    return [w for w in dict.fromkeys(found) if re.search(r"\.\w{1,5}$", w) and Path(w).expanduser().is_file()]


async def _code(cmd: list[str]) -> dict[str, Any]:
    """Runs what the model wrote, in this folder. The keys and tokens of the environment stay out of it."""
    env = {k: v for k, v in os.environ.items() if not SECRET.search(k)}
    proc = await asyncio.create_subprocess_exec(*cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), CODE_S)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        return {"error": f"it took longer than {CODE_S:.0f} seconds and was stopped"}
    said = _cut(out.decode(errors="replace").strip(), FILE_CHARS)
    return {"error": f"exit code {proc.returncode}: {said}"} if proc.returncode else {"result": said or "(it printed nothing)"}


def _own(name: str, params: dict[str, str], description: str, here: Callable[[dict[str, Any]], Any]) -> A.Tool:
    given = [{"name": n.rstrip("?"), "type": t, **({"optional": True} if n.endswith("?") else {})} for n, t in params.items()]
    return A.Tool({"name": "nightskill"}, {"name": name, "description": description, "params": given}, Path(), here)


def own_tools(jobs: list[str], code: bool) -> dict[str, A.Tool]:
    """What nightskill itself can do for a request."""
    async def read(p: dict[str, Any]) -> dict[str, Any]:
        try:
            return {"result": read_file(p["path"])}
        except (OSError, ValueError) as exc:
            return {"error": str(exc)}

    async def rows(p: dict[str, Any]) -> dict[str, Any]:
        if p["job"] not in jobs:
            return {"error": f"there is no job {p['job']}"}
        pairs = [line.strip() for line in str(p.get("columns") or "").splitlines() if "=" in line]
        same = [line.strip() for line in str(p.get("same") or "").splitlines() if "=" in line]
        cmd = ["run", p["job"], *same, "--from", str(p["file"]), *(x for pair in pairs for x in ("--map", pair))]
        proc = await asyncio.create_subprocess_exec(sys.executable, "-P", "-m", "nightskill", *cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                                    stderr=subprocess.STDOUT, env={**os.environ, "NO_COLOR": "1", "COLUMNS": "200"})
        out, _ = await proc.communicate()
        said = out.decode(errors="replace").strip()
        return {"error" if proc.returncode else "result": said[-FILE_CHARS:], "command": shlex.join(["nightskill", *cmd])}

    found = [_own("read_file", {"path": "string"}, "the text of a file: a CSV, an Excel sheet, a note", read)]
    if jobs:
        found.append(_own("for_each_row", {"job": "|".join(jobs), "file": "a CSV or .xlsx file", "columns?": "COLUMN=input, one per line, for a column "
                          "with another name than the input", "same?": "input=value, one per line, for what is the same in every row"},
                          "does a job once for each row of a table, without a model. Rows that are done are not done again", rows))
    if code:
        found.append(_own("python", {"code": "string"}, "runs Python here and gives what it prints", lambda p: _code([sys.executable, "-c", p["code"]])))
        if shell := shutil.which("bash"):
            found.append(_own("bash", {"command": "string"}, "runs a shell command here and gives what it prints", lambda p: _code([shell, "-c", p["command"]])))
    return {t.name: t for t in found}


def job_tools(browser: W.Browser, helper: Any = None) -> dict[str, A.Tool]:
    """The saved jobs: those of websites, and those of tool calls. `helper` looks at a step that does not work. Jobs from a link are
    left out: a model that can run commands here does not read a stranger's words."""
    from nightskill import jobs as J
    from nightskill.reopen import line

    def web(job: W.WebJob) -> A.Tool:
        async def here(p: dict[str, Any]) -> dict[str, Any]:
            try:
                seen: dict[str, Any] = {}
                said = await W.run(job, p, browser, helper=helper, reopened=seen)
                return {"result": said, **({"compared": line(seen)} if line(seen) else {}), "command": W.command(job, p)}
            except W.WebJobError as exc:
                if W.row_failed(job, exc) == "unsure":
                    return {"error": f"{exc}. The site may have it already: look there before you run it again", "stop": True}
                return {"error": f"{exc}. Nothing was changed on the site"}
        given = {n: f"{'list of texts' if v.get('list') else 'text'}, such as {json.dumps(v.get('example', ''), ensure_ascii=False)}" for n, v in job.inputs.items()}
        return _own(job.name, given, f"a job on {job.site}. {job.description}", here)

    def saved(job: Any) -> A.Tool:
        async def here(p: dict[str, Any]) -> dict[str, Any]:
            cmd = ["run", job.name, *(f"{k}={v}" for k, v in p.items())]
            proc = await asyncio.create_subprocess_exec(sys.executable, "-P", "-m", "nightskill", *cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                                        stderr=subprocess.STDOUT, env={**os.environ, "NO_COLOR": "1", "COLUMNS": "200"})
            out, _ = await proc.communicate()
            return {"error" if proc.returncode else "result": out.decode(errors="replace").strip()[-FILE_CHARS:], "command": shlex.join(["nightskill", *cmd]),
                    "stop": bool(proc.returncode)}
        return _own(job.name, {f"{n}?": f"text, such as {v}" for n, v in job.inputs.items()}, f"a saved job of {len(job.steps)} calls in "
                    f"{', '.join(dict.fromkeys(s['app'] for s in job.steps))}", here)

    out: dict[str, A.Tool] = {}
    for name in J.names():
        try:
            if job := W.load(name):
                if not job.shared:
                    out[name] = web(job)
            elif other := J.load(name):
                out[name] = saved(other)
        except (W.WebJobError, J.JobError):
            continue
    return out


async def ask(text: str, say: Callable[[str], None], budget: float = BUDGET_USD, code: bool = True, dry_run: bool = False, show: bool = False,
              model: Any = None) -> Asked:
    """Does what the request says. `say` gets each call before it is made. `dry_run` stops before the first job."""
    from nightskill.prompts import render
    from nightskill.step_help import Helper
    from nightskill.watch import Reader

    browser, done, ran, out = W.Browser(headless=not show), [], set(), Asked()
    helper = Helper()
    jobs = job_tools(browser, helper)
    own = own_tools(list(jobs), code)
    tools = {**A.learned_tools(), **jobs, **own}
    if len(tools) == len(own):
        return Asked("Nothing was learned on this computer yet. Connect your agent with nightskill watch, let it do this once in its browser, and then ask again.", True)
    model = helper.reader = model or Reader(budget, "assistant")
    system = render("ask", tools="\n".join(t.line(400) for t in list(tools.values())[-A.MAX_TOOLS:]))
    files = "\n\n".join(f"{name}: {_preview(name)}" for name in named_files(text)) or "(none)"
    # The browser takes a moment to start, and so does the model's answer: both at the same time.
    ready = asyncio.ensure_future(browser.start()) if W.names() and not dry_run else None
    try:
        for _ in range(MAX_TURNS):
            if model.spent.usd >= budget:
                break
            move = await model(system, render("ask_step", text=text, files=files, done="\n".join(done) or "(nothing yet)"), Move)
            out.model_calls, out.usd = out.model_calls + 1, model.spent.usd
            if move is None:
                continue
            if not move.tool:
                if move.answer.strip():
                    out.answer = move.answer.strip()
                    return out
                continue
            tool = tools.get(move.tool)
            if tool is None:
                done.append(f"{move.tool}\n-> there is no such tool")
                continue
            try:
                params = A.arguments(tool, {a.name: a.value for a in move.args})
                for p in tool.spec.get("params") or []:  # a list as a list, to read it and to compare it. A column of a file stays what it is
                    if str(p.get("type")).startswith("list") and not str(params.get(p["name"], "@")).lstrip().startswith("@"):
                        params[p["name"]] = W.items(params[p["name"]], p["name"])
            except (A.BadArguments, W.WebJobError) as exc:
                done.append(f"{move.tool}\n-> not called: {exc}")
                continue
            call = A.shown(tool, params)
            if call in ran:
                done.append(f"{call}\n-> not called again: it worked already, its result is above")
                continue
            if dry_run and tool.name not in ("read_file", "python", "bash"):
                out.answer = f"Would run {call}. Nothing was run."
                return out
            say(call)
            if ready:
                await asyncio.wait({ready})
                ready.exception()  # without a browser the job says so itself
            result = await A.call(tool, params)
            out.failed = "error" in result
            if not out.failed:
                ran.add(call)
                if tool.name in jobs or tool.name == "for_each_row":
                    out.commands.append(result["command"])
                    out.more = False
                elif tool.name != "read_file":
                    out.more = True
            if out.failed and result.get("stop") or not out.failed and move.last:
                out.answer = str(result.get("error") or result.get("result"))
                return out
            seen = {k: v for k, v in result.items() if k != "command"}
            done.append(f"{call}\n-> {json.dumps(seen, ensure_ascii=False)[:A.SEEN]}")
        out.failed = True
        out.answer = "I stopped before this was finished." + (f" The last step:\n{done[-1][:600]}" if done else "")
        return out
    finally:
        out.model_calls, out.usd, out.helped = out.model_calls + helper.asked, model.spent.usd, helper.said
        if ready:
            await asyncio.wait({ready})
            ready.exception()
        await browser.close()


def _preview(name: str) -> str:
    try:
        return read_file(name, PREVIEW_CHARS)
    except (OSError, ValueError) as exc:
        return str(exc)


def summary(asked: Asked, began: float) -> list[str]:
    """What it took, and how to have the same without a model."""
    calls = f"{asked.model_calls} model call{'s' if asked.model_calls != 1 else ''}" if asked.model_calls else "no model"
    out = [f"{time.monotonic() - began:.1f} s, {calls}, ${asked.usd:.4f}." if asked.model_calls else "$0."]
    out += [f"Helped with {h}." for h in asked.helped]
    return out + ([f"The same without a model, $0: {asked.commands[0]}"] if len(asked.commands) == 1 and not (asked.failed or asked.more) else [])
