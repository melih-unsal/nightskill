"""The tools that any agent gets: a browser in which it does a task once, and the flows that came of it.

An MCP server over stdin and stdout, written out here: it starts in a moment and needs nothing that is not there already. What the agent
does is told to the app through a file (live.jsonl), so a person sees the flow grow."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

from nightskill.studio import home, practice, repair

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
NAMES = {"claude-code": "Claude Code", "claude-ai": "Claude", "claude-desktop": "Claude", "codex": "Codex", "cursor": "Cursor", "gemini": "Gemini CLI", "copilot": "Copilot",
         "openclaw": "OpenClaw", "visual studio code": "VS Code", "vscode": "VS Code", "windsurf": "Windsurf"}
INSTRUCTIONS = """nightskill turns a task on a website into a flow that runs again without a model, for free and in seconds.

When the person wants something done on a website, first look at my_flows. If one does it, call run_flow, or run_flow_table for a CSV or Excel file.
If none does and the task may come again, do it once with the browser tools here (not with another browser: only this one writes down the steps):
browser_open, then browser_fill with all fields of a form in one call, browser_click. Then call save_flow and name each value that will be another one next time as an input.
For many rows, do the first one with the browser, save the flow, and give the whole file to run_flow_table with skip=1: never do them one by one.
Never ask for a password. browser_sign_in types the login that the person has saved in nightskill. Before something is sent, paid or deleted for the first time, ask the person."""


def _tool(name: str, description: str, needs: tuple[str, ...] = (), /, **props: Any) -> dict[str, Any]:
    return {"name": name, "description": description, "inputSchema": {"type": "object", "properties": props, "required": list(needs)}}


def _text(description: str) -> dict[str, Any]:
    return {"type": "string", "description": description}


TOOLS = [
    _tool("browser_open", "Opens a web page in nightskill's own browser and gives it as text, with a ref for each control. The first step of a flow.", ("url",),
          url=_text("the address"), new={"type": "boolean", "description": "true to begin a new task: what was done before is forgotten"}),
    _tool("browser_look", "The page as it is now. Nothing is written down.", find=_text("only the lines around this text")),
    _tool("browser_click", "Clicks a control.", ("ref",), ref=_text("its ref, such as e12")),
    _tool("browser_fill", "Fills in fields, chooses options of lists and ticks boxes. Give all fields of a form at once.", ("fields",),
          fields={"type": "array", "items": {"type": "object", "properties": {"ref": _text("the ref of the field"), "value": {
              "type": "string", "description": "the text, the option, or true and false for a box"}}, "required": ["ref", "value"]}}),
    _tool("browser_press", "Presses a key in a control, such as Enter in a search field.", ("key", "ref"), key=_text("Enter, Escape, ArrowDown ..."), ref=_text("the control")),
    _tool("browser_sign_in", "Types the login that the person has saved for this site into its sign-in form. You never see it.", ("user_ref", "password_ref"),
          user_ref=_text("the field for the name or e-mail address"), password_ref=_text("the password field")),
    _tool("save_flow", "Saves what you just did as a flow that runs without a model. One that only reads is tried again at once.", ("title",),
          title=_text("short, as the person would call it, in their language"), description=_text("one sentence: what it does"),
          inputs={"type": "array", "description": "each value that will be another one next time, also one that was set with clicks: on an arrow or a plus until it was there, or on keys of the page", "items": {"type": "object", "properties": {
              "label": _text("what a person calls it, such as Email"), "value": _text("the value that you used now, exactly"),
              "other": _text("when the task only looks something up: another real value of the same kind, as unlike the first as there is, such as a city in another country. The flow is tried with it, too")}, "required": ["label", "value"]}},
          read={"type": "array", "description": "each value of the last pages that is the answer", "items": {"type": "object", "properties": {
              "name": _text("a short name, such as rate"), "value": _text("the value as the page says it now, exactly")}, "required": ["name", "value"]}},
          answer=_text("a sentence with the names in braces, such as: One euro is {rate} pounds. It is said for every other value, too: nothing in it that is only true for this page, such as a year"),
          done_text=_text("the words with which the page says that it worked"),
          changes={"type": "boolean", "description": "true when it changed something on the site: ordered, sent, booked, cancelled, saved or deleted. Then it is not tried again. false when it only looked something up"},
          leave_out={"type": "array", "items": {"type": "integer"}, "description": "numbers of steps that were a mistake or not needed"}),
    _tool("my_flows", "The flows that are there, with their inputs."),
    _tool("run_flow", "Runs a flow once. No model works in it.", ("name",), name=_text("its name in my_flows"), inputs={"type": "object", "description": "a value for each input"}),
    _tool("run_flow_table", "Runs a flow once for each row of a CSV or Excel file. A row that is done is not done twice.", ("name", "file"), name=_text("its name in my_flows"),
          file=_text("the whole path of the file"), columns={"type": "object", "description": "input: column, when they are not called the same"},
          skip={"type": "integer", "description": "so many rows at the top are on the site already, such as 1 when you did the first one yourself"},
          rows={"type": "integer", "description": "only so many rows, for a first try"}),
]


def live_file() -> Path:
    return home.folder() / "live.jsonl"


class Tools:
    def __init__(self) -> None:
        self.by, self._hands, self.asked_other = "agent", None, False
        self.id = f"{os.getpid()}-{int(time.time())}"

    @property
    def hands(self) -> Any:
        from nightskill.studio.hands import Hands

        if self._hands is None:
            self._hands = Hands(self._tell, self.by)
        self._hands.by = self.by
        return self._hands

    def _tell(self, what: dict[str, Any]) -> None:
        with contextlib.suppress(OSError):
            file = live_file()
            if file.exists() and file.stat().st_size > 300_000:
                file.unlink()
            home.add_line(file, {"agent": self.by, "session": self.id, "at": time.time(), **what})

    def _flow(self, name: str) -> Any:
        from nightskill import web_job as W

        job = W.load(name)
        if job is None or job.shared:  # a stranger wrote it: its texts are not for a model
            raise ValueError(f"there is no flow {name}: my_flows lists them")
        return job

    async def call(self, name: str, a: dict[str, Any]) -> str:
        from nightskill.studio import runs

        h = self.hands
        if name.startswith("browser_") or name == "save_flow":
            async with h.turn:
                if name == "browser_open":
                    practice.wanted(str(a.get("url") or ""))
                    self.asked_other = self.asked_other and not a.get("new")
                    return await h.open(str(a["url"]), bool(a.get("new")))
                if name == "browser_look":
                    return await h.look(str(a.get("find") or ""))
                if name == "browser_click":
                    return await h.click(str(a["ref"]))
                if name == "browser_fill":
                    return await h.fill(list(a["fields"]))
                if name == "browser_press":
                    return await h.press(str(a["key"]), str(a["ref"]))
                if name == "browser_sign_in":
                    return await h.sign_in(str(a["user_ref"]), str(a["password_ref"]))
                missing = a.get("read") and a.get("inputs") and not a.get("changes") and not any(i.get("other") for i in a["inputs"] if isinstance(i, dict))
                asked, self.asked_other = self.asked_other, True
                if missing and not asked:  # once: there may be no other one
                    raise ValueError("not saved yet: give at least one input a second real value as `other`, as unlike the first as there is. The flow is tried with it, so that it does not only work "
                                     "for what you used now. If there is no second value, call save_flow again as it is")
                known = {k: a[k] for k in ("title", "description", "inputs", "read", "answer", "done_text", "leave_out", "changes") if a.get(k) is not None}
                job, said = await h.save(**known)
                return said + f"\nRun it with run_flow name={job.name}" + (f" and inputs {', '.join(job.inputs)}" if job.inputs else "")
        if name == "my_flows":
            from nightskill import web_job as W

            out = []
            for n in W.names():
                with contextlib.suppress(Exception):
                    job = W.load(n)
                    if not job.shared:
                        out.append(f"{n}: {job.title or job.description[:120]} ({job.site})" + (f". Inputs: {', '.join(job.inputs)}" if job.inputs else ""))
            return "\n".join(out) or "There are no flows yet. Do a task once with the browser tools and save it with save_flow."
        job = self._flow(str(a["name"]))
        runner = runs.Runner(lambda e: None)
        try:
            if name == "run_flow":
                given = {self._input(job, k): v for k, v in (a.get("inputs") or {}).items()}
                r = await runner.once(job, given, self.by)
                if r["status"] == "done":
                    mended = "; ".join(f"{m['was']} is {m['now']} now" for m in r.get("repaired", []) if not m["front"])
                    return (r["answer"] or ("Done: it is on the site now." if job.acts else "Done.")) + (f"\nThe page had changed and the flow was repaired: {mended}" if mended else "")
                if repair.waiting(job):
                    raise ValueError(f"{r['status']}: {r['detail']} Tell the person: the page looks different now. In the nightskill app, at this flow, one click settles it.")
                raise ValueError(f"{r['status']}: {r.get('detail', '')}" + (" It may have been done all the same: look before you run it again." if r["status"] == "unsure" else ""))
            columns = {self._input(job, k): v for k, v in (a.get("columns") or {}).items()} or runs.look(job, Path(a["file"]))["match"]
            r = await runner.table(job, Path(a["file"]).expanduser(), columns, {}, by=self.by, limit=int(a.get("rows") or 0), skip=int(a.get("skip") or 0))
            counts = ", ".join(f"{n} {k}" for k, n in r["rows"].items())
            return f"{counts}. What became of each row: {r['result']}" + (f". It stopped: {r['detail']}" if r.get("detail") else "")
        finally:
            await runner.close()

    @staticmethod
    def _input(job: Any, name: str) -> str:
        """An input by its name, or by what a person calls it."""
        if name in job.inputs:
            return name
        same = [n for n, v in job.inputs.items() if str(v.get("label", "")).lower() == name.lower() or n == re.sub(r"\W+", "_", name.lower())]
        if len(same) != 1:
            raise ValueError(f"{job.name} has no input {name}: {', '.join(job.inputs) or 'it takes none'}")
        return same[0]

    async def answer(self, q: dict[str, Any]) -> dict[str, Any] | None:
        method, ident, params = q.get("method"), q.get("id"), q.get("params") or {}
        if ident is None:
            return None
        if method == "initialize":
            who = str((params.get("clientInfo") or {}).get("name") or "agent")
            self.by = next((v for k, v in NAMES.items() if k in who.lower()), who[:40])
            asked = params.get("protocolVersion")
            result: Any = {"protocolVersion": asked if asked in VERSIONS else VERSIONS[0], "capabilities": {"tools": {}},
                           "serverInfo": {"name": "nightskill", "version": _version()}, "instructions": INSTRUCTIONS}
            self._tell({"op": "connected"})
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            tool = next((t for t in TOOLS if t["name"] == params.get("name")), None)
            args = params.get("arguments") or {}
            if tool is None:
                return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32602, "message": f"unknown tool {params.get('name')}"}}
            try:
                if missing := [n for n in tool["inputSchema"]["required"] if n not in args]:
                    raise ValueError(f"{', '.join(missing)} is missing")
                said, wrong = await self.call(tool["name"], args), False
            except Exception as exc:  # noqa: BLE001 - the agent reads it and goes on
                said, wrong = str(exc)[:2000] or type(exc).__name__, True
            result = {"content": [{"type": "text", "text": said}], "isError": wrong}
        else:
            return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": f"no method {method}"}}
        return {"jsonrpc": "2.0", "id": ident, "result": result}

    async def close(self) -> None:
        if self._hands is not None:
            await self._hands.close()


def _version() -> str:
    from importlib.metadata import PackageNotFoundError, version

    try:
        return version("nightskill")
    except PackageNotFoundError:
        return "0"


async def serve() -> None:
    from nightskill.studio.engine import lines_of, pipe

    send, tools, work = pipe(), Tools(), set()

    async def one(q: dict[str, Any]) -> None:
        if (said := await tools.answer(q)) is not None:
            send(said)
    async for raw in lines_of(sys.stdin.buffer):
        try:
            q = json.loads(raw)
        except ValueError:
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "not JSON"}})
            continue
        if isinstance(q, dict) and q.get("method") == "initialize":
            await one(q)
        elif isinstance(q, dict):
            task = asyncio.ensure_future(one(q))
            work.add(task)
            task.add_done_callback(work.discard)
    await tools.close()
