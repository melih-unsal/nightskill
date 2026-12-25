"""A job done once becomes one command: `nightskill job save month-report`, then `nightskill run month-report`.

An agent did something with the learned tools, in one app or across several. Its calls are kept for a day next to each app's
server (`keep_call` in runtime/ns_runtime.py). `save` takes the last ones, finds out how each argument follows from the
results before it (job_fill.py), and writes a file you can read and change: data/jobs/month-report.yaml. `run` makes the same
calls with no model: what was read is read again, so new numbers in the first app give a new table in the second.
"""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from nightskill import job_fill as F
from nightskill.assistant import BadArguments, Tool, arguments, shown
from nightskill.runtime.ns_runtime import hints
from nightskill.table_run import Worker

GAP_S = 300  # a call that came longer after the one before it belongs to another job
STEP_S = 240.0

# Runs in an app's folder, one for each app of the job. A line is {"unsaved": true}, {"close": true} or {"spec", "params"}.
WORKER = """
import json, os, sys
out = os.fdopen(os.dup(1), "w")
os.dup2(2, 1)
sys.path.insert(0, sys.argv[1])
import ns_runtime as rt
app = json.loads(sys.stdin.readline())["app"]
for line in sys.stdin:
    job = json.loads(line)
    try:
        if job.get("unsaved"):
            said = {"unsaved": rt.unsaved(app) if hasattr(rt, "unsaved") else []}
        else:
            said = {"closed": rt.close_app(app)} if job.get("close") else rt.call_tool(app, job["spec"], job["params"])
    except Exception as exc:
        said = {"error": str(exc) or type(exc).__name__}
    out.write(json.dumps(said, default=str) + "\\n")
    out.flush()
"""


class JobError(ValueError):
    """The job cannot be saved or run; the text says why."""


@dataclass
class Job:
    name: str
    steps: list[dict[str, Any]]  # {"app", "tool", "args", "fresh"?, "reads"?, "unsure"?}
    inputs: dict[str, str] = field(default_factory=dict)
    saved: str = ""


# the calls that were made ----------------------------------------------------------------------------------------


def recent_calls(tools: dict[str, Tool], every: bool = False) -> list[dict[str, Any]]:
    """The kept calls of all learned apps, the oldest first. `every`: of these apps, also with tools that are not given."""
    out = []
    for folder in {t.folder for t in tools.values()}:
        try:
            text = (folder / "calls.jsonl").read_text(encoding="utf-8")
        except OSError:
            continue
        for line in text.split("\n"):
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and (every or row.get("tool") in tools and tools[row["tool"]].folder == folder):
                out.append(row)
    return sorted(out, key=lambda r: r["began"])


def last_job(calls: list[dict[str, Any]], last: int = 0) -> list[dict[str, Any]]:
    """The calls of the job done last: back to the first break of five minutes, or the `last` ones."""
    if last:
        return calls[-last:]
    start = len(calls) - 1
    while start > 0 and calls[start]["began"] - calls[start - 1]["ended"] < GAP_S:
        start -= 1
    return calls[max(start, 0):]


# saving ----------------------------------------------------------------------------------------------------------


def _unconfirmed(result: str) -> bool:
    try:
        data = json.loads(result)
    except ValueError:
        return False
    return isinstance(data, dict) and data.get("status") == "not confirmed"


def make(name: str, calls: list[dict[str, Any]], tools: dict[str, Tool], inputs: dict[str, str] | None = None,
         fresh: bool = False) -> tuple[Job, list[str]]:
    """(the job, what a person should know about it) from the calls."""
    links, steps, notes = F.Links(inputs=dict(inputs or {})), [], []
    opened: set[str] = set()
    for i, call in enumerate(calls, 1):
        tool = tools[call["tool"]]
        args, said = F.link(i, tool.spec, call["params"], links)
        notes += said
        step: dict[str, Any] = {"app": tool.app["name"], "tool": tool.name, "args": args}
        if tool.app["name"] not in opened and tool.app.get("kind") != "web":
            if call.get("opened") or fresh:
                step["fresh"] = True
                if all(c.get("changed") is False for c in calls if c["tool"] in tools and tools[c["tool"]].app["name"] == tool.app["name"]):
                    step["reads"] = True  # nothing of it was in the app afterwards: it can go on with what others changed there
            else:
                notes.append(f"step {i}: {tool.app.get('title') or tool.app['name']} was open already, so a run goes on with what is "
                             "open there. --fresh makes each run open it anew")
        opened.add(tool.app["name"])
        if _unconfirmed(call["result"]):
            step["unsure"] = True
        steps.append(step)
        links.seen.append((i, *F.records(call["result"])))
    used = {s["input"] for step in steps for a in step["args"].values() if isinstance(a, dict) for s in a["fill"].values() if "input" in s}
    if unused := [n for n in links.inputs if n not in used]:
        raise JobError(f"{', '.join(f'{n}={links.inputs[n]}' for n in unused)}: no argument of these calls has that value")
    return Job(name, steps, links.inputs, time.strftime("%Y-%m-%d")), notes


def home() -> Path:
    """Where jobs and what they need are kept. Installed from PyPI the data folder is the one nightskill runs in, but a command
    has to work from any folder: then it is ~/.nightskill."""
    from nightskill.config import INSTALLED, ROOT, get_settings

    data = Path(get_settings().data_dir)
    return Path.home() / ".nightskill" if INSTALLED and data == ROOT / "data" else data


def folder() -> Path:
    """Where jobs are saved."""
    return home() / "jobs"


def folders() -> list[Path]:
    """`folder()`, then the data folder, where 0.9.18 and 0.9.19 saved them."""
    from nightskill.config import get_settings

    return list(dict.fromkeys([folder(), Path(get_settings().data_dir) / "jobs"]))


def path(name: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name):
        raise JobError(f"{name!r} is not a name for a job: use letters, digits, - and _")
    files = [f / f"{name}.yaml" for f in folders()]
    return next((f for f in files if f.exists()), files[0])


def save(job: Job) -> Path:
    file = path(job.name)
    file.parent.mkdir(parents=True, exist_ok=True)
    data = {"name": job.name, "saved": job.saved, **({"inputs": job.inputs} if job.inputs else {}), "steps": job.steps}
    text = yaml.dump(data, Dumper=_Plain, sort_keys=False, allow_unicode=True, width=1000)
    tmp = file.with_name(f".{file.name}.{os.getpid()}")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, file)
    return file


class _Plain(yaml.SafeDumper):
    """No anchors: a slot that is used twice is written twice."""

    def ignore_aliases(self, data: Any) -> bool:
        return True


def load(name: str) -> Job | None:
    """The saved job, None when there is none of that name."""
    try:
        file = path(name)
        data = yaml.safe_load(file.read_text(encoding="utf-8"))
    except (JobError, FileNotFoundError):
        return None
    except (OSError, yaml.YAMLError) as exc:
        raise JobError(f"{file} cannot be read: {exc}") from None
    try:
        job = Job(name, list(data["steps"]), {str(k): str(v) for k, v in (data.get("inputs") or {}).items()}, str(data.get("saved", "")))
        for step in job.steps:
            step["tool"], step["args"], step["app"]  # noqa: B018 - a KeyError when one is missing
    except (KeyError, TypeError):
        raise JobError(f"{file} is not a job: it needs steps, each with app, tool and args") from None
    return job


def names() -> list[str]:
    return sorted({f.stem for d in folders() for f in d.glob("*.yaml")})


def told(job: Job, tools: dict[str, Tool]) -> list[str]:
    """The steps of a job, for a person."""
    out = []
    for i, step in enumerate(job.steps, 1):
        tool = tools.get(step["tool"])
        plain = {k: v["text"] if isinstance(v, dict) else v for k, v in step["args"].items()}
        out.append(f"{i}. {_call(step['tool'], plain)}" + ("" if tool else "  (not learned here)"))
        out += [f"     {line}" for v in step["args"].values() if isinstance(v, dict) for line in F.told(v)]
    return out


def _looks_up(tool: Tool) -> bool:
    """Whether the tool only reads. One from an older nightskill has no mark for it, and its name starts with the app's:
    admin_panel_filter_customers is a lookup by the rest of its name. Only what is printed depends on this."""
    reads, destroys, _ = hints(tool.spec)
    if tool.spec.get("read_only") is not None or reads or destroys:
        return reads
    app = re.sub(r"\W+", "_", str(tool.app.get("name") or "")).lower()
    return bool(re.match(r"(list|show|get|find|search|filter|read|view|count|lookup|check)(_|$)", tool.name.removeprefix(f"{app}_")))


def _call(tool: str, args: dict[str, Any]) -> str:
    return f"{tool}({', '.join(f'{k}={json.dumps(v, ensure_ascii=False)}' for k, v in args.items())})"


# running ---------------------------------------------------------------------------------------------------------


class AppProcess(Worker):
    """The process that holds one app's runtime through the whole job."""

    code = WORKER

    def ask(self, what: dict[str, Any]) -> dict[str, Any]:
        said = self.run(what, STEP_S)
        return {"error": said["detail"]} if said.get("status") == "unsure" and "detail" in said else said


@dataclass
class Ran:
    done: int = 0
    seconds: float = 0.0
    error: str = ""  # why it stopped
    result: str = ""  # of the last step
    answers: list[str] = field(default_factory=list)  # what was only looked up: no later step uses it


def check(job: Job, tools: dict[str, Tool], given: dict[str, str]) -> dict[str, str]:
    """The job's inputs with the ones given for this run. Refuses what cannot work before anything is touched."""
    if unknown := [n for n in given if n not in job.inputs]:
        raise JobError(f"{job.name} has no input {', '.join(unknown)}. " + (f"It has {', '.join(job.inputs)}" if job.inputs else
                       "It has none: save it with --input NAME=VALUE to give one"))
    if missing := sorted({s["tool"] for s in job.steps if s["tool"] not in tools}):
        raise JobError(f"{job.name} needs {', '.join(missing)}, which is not learned on this computer")
    return {**job.inputs, **given}


def _mark(app: str) -> Path:
    return folder() / f".{re.sub(r'[^A-Za-z0-9_-]', '_', app)}.ran"


def mine(app: str, until: float | None = None) -> None:
    """Notes that what is in the app until now (or `until`) is the work of a job."""
    file = _mark(app)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.touch()
    if until:
        os.utime(file, (until, until))


def _others_left(tool: Tool) -> str:
    """The tool that last changed something in the app after a job did, "" when none did."""
    try:
        since = _mark(tool.app["name"]).stat().st_mtime
    except OSError:
        since = 0.0
    calls = [c for c in recent_calls({tool.name: tool}, every=True) if c.get("changed") and float(c["ended"]) > since + 0.01]
    return calls[-1]["tool"] if calls else ""


def _anew(app: Any, tool: Tool, step: dict[str, Any], keep_open: bool | None) -> str:
    """Closes an app that the job wants to open anew; "" or why not. Changes that somebody made there and did not save are
    not thrown away: a job that only reads goes on with them, another one asks what to do."""
    if keep_open:
        return ""
    if keep_open is None and app.ask({"unsaved": True}).get("unsaved"):
        if step.get("reads"):
            return ""
        if by := _others_left(tool):
            return (f"{tool.app.get('title') or tool.app['name']} has changes that are not saved ({by} made some), and the job opens it "
                    "anew. Nothing was done. Save them there first, or run the job with --keep-open to go on with them, or with "
                    "--fresh to lose them")
    app.ask({"close": True})
    return ""


def run(job: Job, tools: dict[str, Tool], given: dict[str, str], tell: Callable[[int, str, float], None],
        process: Callable[[Tool], Any] = AppProcess, keep_open: bool | None = None) -> Ran:
    """Makes the job's calls one after the other and stops at the first that does not work. `tell(step, call, seconds)`
    hears of each: before it with 0 seconds, and after it. `keep_open`: True goes on with the desktop apps as they are,
    False opens each anew, None as the job was saved."""
    inputs, began, ran = check(job, tools, given), time.monotonic(), Ran()
    seen: dict[int, list[F.Record]] = {}
    ends: dict[str, int] = {}
    apps: dict[str, Any] = {}
    used = {s.get("from") for step in job.steps for v in step["args"].values() if isinstance(v, dict) for s in v["fill"].values()}
    try:
        for i, step in enumerate(job.steps, 1):
            tool, at = tools[step["tool"]], time.monotonic()
            try:
                args = arguments(tool, {k: F.fill(v, seen, ends, inputs) for k, v in step["args"].items()})
            except (BadArguments, F.FillError, KeyError) as exc:
                ran.error = f"step {i}, {tool.name}, was not run: {exc}"
                return ran
            for k, v in step["args"].items():
                if isinstance(v, dict):
                    ends[f"{i}.{k}"] = F.table_end(args, k)
            tell(i, shown(tool, args), 0.0)
            app = apps.get(tool.app["name"])
            if app is None:
                app = apps[tool.app["name"]] = process(tool)
                if (step.get("fresh") or keep_open is False and tool.app.get("kind") != "web") and \
                        (why := _anew(app, tool, step, keep_open)):
                    ran.error = f"step {i}, {tool.name}, was not run: {why}"
                    return ran
            said = app.ask({"spec": tool.spec, "params": args})
            if "error" in said:
                ran.error = f"step {i}, {tool.name}: {said['error']}"
                return ran
            ran.result = str(said.get("result", ""))
            if _unconfirmed(ran.result) and not step.get("unsure"):
                ran.error = f"step {i}, {tool.name}: {json.loads(ran.result).get('detail') or 'the app did not confirm it'}"
                return ran
            seen[i] = F.records(ran.result)[0]
            ran.done = i
            if _looks_up(tool) and i not in used:
                ran.answers.append(ran.result)
            tell(i, shown(tool, args), time.monotonic() - at)
        return ran
    finally:
        ran.seconds = time.monotonic() - began
        for name, app in apps.items():
            app.close()
            if ran.done:
                mine(name)
