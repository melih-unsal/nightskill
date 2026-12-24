"""The learned tools in the control room: run one, run one for each row of a table, connect an app to a coding agent.

A tool acts for real (it may send a message), and the API listens on this computer, where any website you visit could call
it from your browser. So every address here answers only the control room itself, or a program without a browser.
"""

from __future__ import annotations

import asyncio
import re
import threading
import time
import uuid
from collections import Counter, deque
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from nightskill import assistant as A
from nightskill import table_run as T
from nightskill.config import get_settings

MAX_TABLE = 20_000_000  # bytes
HERE = {"localhost", "127.0.0.1", "::1"}


def own_page(request: Request) -> None:
    """Refuses a request that a page of another site made, and one that came by a name another site gave this computer."""
    ours = HERE | {get_settings().public_host}
    origin, host = request.headers.get("origin"), urlparse(f"//{request.headers.get('host', '')}").hostname or ""
    # A name without a dot is one of the Docker network ("api"): the control room's own server asks by it.
    if (origin and urlparse(origin).hostname not in ours) or (host not in ours and "." in host):
        raise HTTPException(403, "only the control room on this computer may use the tools. If you open it by another name, "
                                 "set NIGHTSKILL_PUBLIC_HOST to that name")


router = APIRouter(dependencies=[Depends(own_page)])


def _tool(name: str) -> A.Tool:
    tool = A.learned_tools().get(name)
    if tool is None:
        raise HTTPException(404, f"there is no learned tool {name}")
    return tool


@router.get("/api/tools")
def tools() -> list[dict[str, Any]]:
    """Every learned tool of this computer, with what it takes."""
    from nightskill.runtime.ns_runtime import hints

    return [{"name": t.name, "app": t.app["name"], "title": t.app.get("title") or t.app["name"], "kind": t.app.get("kind"),
             "folder": t.folder.parent.name, "description": t.spec.get("description") or "", "params": t.spec.get("params") or [],
             "reads": hints(t.spec)[0], "untested": t.spec.get("untested") or ""}
            for t in A.learned_tools().values()]


class CallBody(BaseModel):
    params: dict[str, Any] = Field(default_factory=dict)


@router.post("/api/tools/{name}/call")
async def call(name: str, body: CallBody) -> dict[str, Any]:
    """Runs a tool once. {"result"} or {"error"}."""
    tool = _tool(name)
    try:
        params = A.arguments(tool, {k: v for k, v in body.params.items() if v not in (None, "")})
    except A.BadArguments as exc:
        raise HTTPException(400, str(exc)) from None
    return await A.call(tool, params)


# tables ----------------------------------------------------------------------------------------------------------


def _folder() -> Path:
    return Path(get_settings().data_dir).resolve() / "tables"


def _table(name: str) -> Path:
    path = _folder() / name
    if path.name != name or path.parent != _folder() or not path.is_file():
        raise HTTPException(404, f"there is no table {name}")
    return path


@router.post("/api/tables")
async def upload(name: str, request: Request, encoding: str | None = None) -> dict[str, Any]:
    """Keeps a table (the request's body). The same name again replaces it, and rows done before stay done."""
    stem, suffix = Path(name.replace("\\", "/")).stem, Path(name).suffix.lower()
    safe = re.sub(r"[^\w -]+", "_", stem).strip()[:80]
    if not safe or suffix not in (".csv", ".tsv", ".txt", ".xlsx", ".xlsm"):
        raise HTTPException(400, "the table must be a .csv or .xlsx file")
    body = bytearray()
    async for part in request.stream():
        body += part
        if len(body) > MAX_TABLE:
            raise HTTPException(413, f"the table is larger than {MAX_TABLE // 1_000_000} MB")
    _folder().mkdir(parents=True, exist_ok=True)
    path = _folder() / f"{safe}{suffix}"
    if any(r.running and r.table == path for r in _runs.values()):
        raise HTTPException(409, "this table runs now: wait for it, or stop it")
    path.write_bytes(bytes(body))
    try:
        columns, rows = await asyncio.to_thread(T.read_table, path, encoding)
    except T.TableError as exc:
        raise HTTPException(400, str(exc)) from None
    return {"name": path.name, "columns": columns, "rows": len(rows), "first": rows[:3]}


class TableBody(BaseModel):
    table: str
    columns: dict[str, str] = Field(default_factory=dict)  # {argument: column}; empty: matched by name
    fixed: dict[str, str] = Field(default_factory=dict)  # {argument: the value of every row}
    limit: int = Field(0, ge=0)
    pause: float = Field(0.0, ge=0, le=600)
    retry_unsure: bool = False
    encoding: str | None = None


class TableRun:
    """One table that runs in a thread, as the page sees it."""

    def __init__(self, tool: A.Tool, body: TableBody) -> None:
        self.id, self.tool, self.body, self.table = uuid.uuid4().hex[:12], tool, body, _table(body.table)
        self.columns, self.source = T.read_table(self.table, body.encoding)
        fixed = {k: v for k, v in body.fixed.items() if v != ""}
        self.used = T.match_columns(tool, self.columns, {c: p for p, c in body.columns.items() if c}, fixed)
        self.rows = T.prepare(tool, self.source, self.used, fixed)
        self.journal = T.Journal(self.table, tool.name)
        self.left = T.todo(self.rows, self.journal, body.retry_unsure, body.limit)
        self.report, self.stop = T.Report(), threading.Event()
        self.count: Counter = Counter()
        self.trouble: deque = deque(maxlen=50)
        self.running, self.error, self.started, self.ended, self.last = False, "", 0.0, 0.0, ""
        self.result = self.table.with_name(f"{self.table.stem}.{tool.name}.csv")

    def plan(self) -> dict[str, Any]:
        bad = [r for r in self.rows if r.problem]
        was = Counter(self.journal.status(r) for r in self.rows if not r.problem)
        return {"rows": len(self.rows), "columns": self.used, "unused": [c for c in self.columns if c not in self.used.values()],
                "left": len(self.left), "done": was["done"], "unsure": was["unsure"], "bad": len(bad),
                "problems": [{"row": r.line, "why": r.problem} for r in bad[:20]],
                "first": [{"row": r.line, "call": A.shown(self.tool, r.params)} for r in self.left[:3]]}

    def tell(self, row: T.Row, said: dict[str, str]) -> None:
        self.count[said["status"]] += 1
        self.last = A.shown(self.tool, row.params)
        if said["status"] != "done":
            self.trouble.append({"row": row.line, "status": said["status"], "why": said.get("detail", "")[:400]})

    def start(self) -> None:
        self.running, self.started = True, time.monotonic()
        threading.Thread(target=self._work, daemon=True, name=f"table-{self.id}").start()

    def _work(self) -> None:
        try:
            with self.journal:
                self.report = T.run_rows(self.tool, self.left, self.journal, self.tell, self.stop, self.body.pause)
            T.write_result(self.result, self.columns, self.source, self.rows, self.journal,
                           with_result=any(st.get("op") == "read" for st in self.tool.spec.get("steps") or []))
        except Exception as exc:  # noqa: BLE001 - the page shows it
            self.error = str(exc) or type(exc).__name__
        finally:
            self.ended, self.running = time.monotonic(), False

    def state(self) -> dict[str, Any]:
        ran = sum(self.count.values())
        took = (self.ended or time.monotonic()) - self.started
        return {"id": self.id, "tool": self.tool.name, "table": self.table.name, "running": self.running, "total": len(self.left),
                "ran": ran, "done": self.count["done"], "failed": self.count["failed"], "unsure": self.count["unsure"],
                "seconds": round(took, 1), "seconds_left": round(took / ran * (len(self.left) - ran), 1) if ran and self.running else None,
                "stopping": self.running and self.stop.is_set(), "stopped": self.report.stopped, "error": self.error,
                "trouble": list(self.trouble), "last": self.last, "has_result": not self.running and self.result.is_file(),
                "save_in": self.tool.app.get("title") if self.tool.app.get("kind") != "web" and self.count["done"] else None}


_runs: dict[str, TableRun] = {}


def _plan(name: str, body: TableBody) -> TableRun:
    try:
        return TableRun(_tool(name), body)
    except T.TableError as exc:
        raise HTTPException(400, str(exc)) from None


@router.post("/api/tools/{name}/check-table")
def check_table(name: str, body: TableBody) -> dict[str, Any]:
    """What running the table would do. Runs nothing."""
    return _plan(name, body).plan()


@router.post("/api/tools/{name}/run-table")
def run_table(name: str, body: TableBody) -> dict[str, Any]:
    """Starts the table. One at a time: there is one app with one mouse."""
    if busy := next((r for r in _runs.values() if r.running), None):
        raise HTTPException(409, f"{busy.table.name} runs now with {busy.tool.name}: wait for it, or stop it")
    run = _plan(name, body)
    if not run.left:
        raise HTTPException(400, "there is no row left to run")
    for old in list(_runs)[:-20]:
        del _runs[old]
    _runs[run.id] = run
    run.start()
    return run.state()


def _run(run_id: str) -> TableRun:
    if run_id not in _runs:
        raise HTTPException(404, "that table does not run any more")
    return _runs[run_id]


@router.get("/api/table-runs")
def table_runs() -> list[dict[str, Any]]:
    return [r.state() for r in reversed(_runs.values())]


@router.get("/api/table-runs/{run_id}")
def table_run(run_id: str) -> dict[str, Any]:
    return _run(run_id).state()


@router.post("/api/table-runs/{run_id}/stop")
def stop_table(run_id: str) -> dict[str, Any]:
    """Ends it after the row that runs."""
    run = _run(run_id)
    run.stop.set()
    return run.state()


@router.get("/api/table-runs/{run_id}/result")
def result(run_id: str) -> FileResponse:
    run = _run(run_id)
    if run.running or not run.result.is_file():
        raise HTTPException(409, "the table is not finished")
    return FileResponse(run.result, media_type="text/csv", filename=run.result.name)


# coding agents ---------------------------------------------------------------------------------------------------


class ConnectBody(BaseModel):
    agent: str


@router.get("/api/agents")
def agents() -> list[dict[str, Any]]:
    """The coding agents an app can be connected to, and whether each is on this computer."""
    from nightskill.generation.install import AGENTS, agent_path

    return [{"agent": a, "label": meta["label"], "here": agent_path(a, "home").exists()} for a, meta in AGENTS.items()]


@router.post("/api/tools-of/{app_name}/connect")
def connect(app_name: str, body: ConnectBody) -> dict[str, Any]:
    """Copies the app's skills into the agent's folder and registers its MCP server there."""
    import sys

    from nightskill.generation.install import AGENTS, ONE_SKILL, install, mcp_setup, register

    if body.agent not in AGENTS:
        raise HTTPException(400, f"unknown agent {body.agent!r}: use one of {', '.join(AGENTS)}")
    folder = next((t.folder for t in A.learned_tools().values() if t.app["name"] == app_name), None)
    if folder is None:
        raise HTTPException(404, f"no learned app {app_name}")
    server, name = str(folder.resolve() / "server.py"), folder.parent.name
    how = {"python": sys.executable, "data_dir": str(Path(get_settings().data_dir).resolve())}
    out: dict[str, Any] = {"agent": body.agent, "label": AGENTS[body.agent]["label"], "command": mcp_setup(name, body.agent, server, **how)}
    try:  # an app without skills (one you taught or recorded) still has its tools
        copied = install(name, agent=body.agent, outputs=folder.parent.parent) if body.agent in ONE_SKILL or (folder.parent / "skills").is_dir() \
            else {"installed": [], "skipped": []}
    except (FileNotFoundError, PermissionError) as exc:
        return {**out, "connected": False, "error": str(exc)}
    done, what = register(name, body.agent, server, **how)
    return {**out, "connected": done, "skills": len(copied["installed"]), "skipped": copied["skipped"],
            "error": "" if done else what or f"the command `{body.agent}` is not on this computer's PATH"}

