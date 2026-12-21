"""The comparison benchmark: the same 10 tasks for an agent with nightskill tools, with Playwright MCP, and with
computer use. Results go to scripts/bench/results/runs.jsonl (not kept in git).

    ANTHROPIC_API_KEY=... python scripts/bench/run.py --arms A,B,C --tasks 2 --repeats 1   # a dry run
    ANTHROPIC_API_KEY=... python scripts/bench/run.py --repeats 3 --budget 60              # the full run
    python scripts/bench/run.py --summary                                                  # the tables

Only the tools differ between the arms. Every run gets the same model, effort, system prompt and task text, a fresh
Chromium on its own X display (1280x800) with a new profile, so a new CRM database and an empty todo list, and the
same limits. The agent loop is a plain Anthropic SDK loop. After the agent stops, a script reads the CRM database of
that browser's session and the todo list from the browser's localStorage, and decides success.

  A  nightskill: the MCP server nightskill generated for the app (outputs/admin-panel, outputs/todo), over the
     nightskill daemon, which drives the same Chromium through CDP
  B  Playwright MCP (@playwright/mcp), connected to the same Chromium through CDP
  C  computer use (computer_toolset_20260801): screenshots of the display, xdotool for the mouse and keyboard

Needs: Xvfb, xdotool, a Chromium, node (npx) for arm B, and the demo extra (Django) for the CRM.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import io
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import anthropic
import httpx

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from tasks import CRM_URL, TASKS, TODO_URL, State, Task, read_crm  # noqa: E402

MODEL = "claude-sonnet-5-5"
EFFORT = "medium"
# USD per million tokens, Claude Sonnet 5.5 list prices; a 5 minute cache write costs 1.25x the input price.
PRICE = {"input": 2.00, "output": 10.00, "cache_read": 0.10, "cache_write": 2.50}
MAX_TURNS = 40
MAX_SECONDS = 600
SCREEN = (1280, 800)
CHROME = os.environ.get("BENCH_CHROME", "/opt/pw-browsers/chromium-1260/chrome-linux64/chrome")
PLAYWRIGHT_MCP = os.environ.get("BENCH_PLAYWRIGHT_MCP", "npx -y @playwright/mcp@0.0.88").split()
RESULTS = HERE / "results" / "runs.jsonl"
ARMS = {"A": "nightskill", "B": "Playwright MCP", "C": "computer use"}

SYSTEM = (
    "You operate a web app for the user, in a browser on this computer. Do the user's task with the tools you "
    "have. Nobody will answer questions, so do not ask any. When the task is done, or you are sure your tools "
    "cannot do it, stop and reply with a short final answer that includes any information the user asked for."
)


class BudgetSpent(Exception):
    pass


class Ledger:
    def __init__(self, budget: float, spent: float) -> None:
        self.budget, self.spent = budget, spent

    def add(self, usd: float) -> None:
        self.spent += usd
        if self.spent >= self.budget:
            raise BudgetSpent(f"the budget of ${self.budget:.2f} is spent (${self.spent:.2f})")


# USD per million tokens. Claude Haiku 5.5 has two rate cards, by the length of the prompt (input with cache).
PRICES = {
    "claude-sonnet-5-5": PRICE,
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50, "cache_read": 0.01, "cache_write": 0.125},
    "claude-haiku-5-5 long": {"input": 0.50, "output": 2.50, "cache_read": 0.05, "cache_write": 0.625},
    "claude-opus-5-5": {"input": 4.00, "output": 20.00, "cache_read": 0.20, "cache_write": 5.00},
}


def cost(u: dict[str, int], model: str | None = None) -> float:
    model = model or MODEL
    if model == "claude-haiku-5-5" and u["input"] + u["cache_read"] + u["cache_write"] > 100_000:
        model = "claude-haiku-5-5 long"
    p = PRICES.get(model, PRICE)
    return (u["input"] * p["input"] + u["output"] * p["output"] + u["cache_read"] * p["cache_read"]
            + u["cache_write"] * p["cache_write"]) / 1e6


async def wait_http(url: str, timeout: float = 60) -> None:
    end = time.monotonic() + timeout
    async with httpx.AsyncClient() as c:
        while time.monotonic() < end:
            try:
                if (await c.get(url, timeout=2)).status_code < 500:
                    return
            except httpx.HTTPError:
                pass
            await asyncio.sleep(0.3)
    raise RuntimeError(f"{url} did not answer in {timeout:.0f}s")


def kill(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


# --- arm C: the computer, driven through xdotool -----------------------------------------------------------------

KEYS = {"enter": "Return", "return": "Return", "esc": "Escape", "escape": "Escape", "backspace": "BackSpace",
        "pagedown": "Page_Down", "pageup": "Page_Up", "arrowdown": "Down", "arrowup": "Up", "arrowleft": "Left",
        "arrowright": "Right", "del": "Delete", "delete": "Delete", "cmd": "super", "command": "super",
        "meta": "super", "control": "ctrl", "space": "space", "tab": "Tab", "home": "Home", "end": "End"}
BUTTONS = {"left_click": ("1", 1), "right_click": ("3", 1), "middle_click": ("2", 1), "double_click": ("1", 2),
           "triple_click": ("1", 3)}
WHEEL = {"up": "4", "down": "5", "left": "6", "right": "7"}


def keysym(combo: str) -> str:
    return "+".join(KEYS.get(k.strip().lower(), k.strip()) for k in combo.split("+") if k.strip())


class Desktop:
    def __init__(self, display: str) -> None:
        self.display = display
        self.env = {**os.environ, "DISPLAY": display}

    async def xdo(self, *args: str) -> str:
        p = await asyncio.create_subprocess_exec("xdotool", *args, env=self.env, stdout=subprocess.PIPE,
                                                 stderr=subprocess.PIPE)
        out, err = await p.communicate()
        if p.returncode:
            raise RuntimeError(err.decode().strip() or f"xdotool {args[0]} failed")
        return out.decode().strip()

    async def image(self, region: list[int] | None = None) -> list[dict]:
        from PIL import ImageGrab

        img = await asyncio.to_thread(ImageGrab.grab, xdisplay=self.display)
        if region:
            x0, y0, x1, y1 = (int(v) for v in region)
            img = img.crop((max(0, x0), max(0, y0), min(SCREEN[0], x1), min(SCREEN[1], y1)))
            scale = min(SCREEN[0] / img.width, SCREEN[1] / img.height)
            img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))))
        buf = io.BytesIO()
        img.convert("RGB").save(buf, "PNG")
        return [{"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                             "data": base64.b64encode(buf.getvalue()).decode()}}]

    async def mods(self, down: bool, text: str | None) -> None:
        for k in [keysym(m) for m in (text or "").split("+") if m.strip()]:
            await self.xdo("keydown" if down else "keyup", k)

    async def run(self, name: str, inp: dict[str, Any]) -> list[dict]:
        ok = [{"type": "text", "text": "OK"}]
        if name == "screenshot":
            return await self.image()
        if name == "zoom":
            return await self.image(inp["region"])
        if name == "cursor_position":
            loc = dict(p.split(":") for p in (await self.xdo("getmouselocation")).split()[:2])
            return [{"type": "text", "text": f"X={loc['x']}, Y={loc['y']}"}]
        if name == "mouse_move":
            await self.xdo("mousemove", str(inp["coordinate"][0]), str(inp["coordinate"][1]))
        elif name in BUTTONS:
            button, times = BUTTONS[name]
            if inp.get("coordinate"):
                await self.xdo("mousemove", str(inp["coordinate"][0]), str(inp["coordinate"][1]))
            await self.mods(True, inp.get("text"))
            try:
                await self.xdo("click", "--repeat", str(times), "--delay", "80", button)
            finally:
                await self.mods(False, inp.get("text"))
        elif name == "left_click_drag":
            (sx, sy), (x, y) = inp["start_coordinate"], inp["coordinate"]
            await self.mods(True, inp.get("text"))
            try:
                await self.xdo("mousemove", str(sx), str(sy), "mousedown", "1", "mousemove", str(x), str(y),
                               "mouseup", "1")
            finally:
                await self.mods(False, inp.get("text"))
        elif name in ("left_mouse_down", "left_mouse_up"):
            await self.xdo("mousedown" if name == "left_mouse_down" else "mouseup", "1")
        elif name == "scroll":
            if inp.get("coordinate"):
                await self.xdo("mousemove", str(inp["coordinate"][0]), str(inp["coordinate"][1]))
            await self.mods(True, inp.get("text"))
            try:
                await self.xdo("click", "--repeat", str(int(inp.get("scroll_amount") or 3)), "--delay", "40",
                               WHEEL[inp["scroll_direction"]])
            finally:
                await self.mods(False, inp.get("text"))
        elif name == "type":
            await self.xdo("type", "--delay", "15", "--", inp["text"])
        elif name == "key":
            await self.xdo("key", "--repeat", str(int(inp.get("repeat") or 1)), "--", keysym(inp["text"]))
        elif name == "hold_key":
            await self.xdo("keydown", keysym(inp["text"]))
            await asyncio.sleep(min(float(inp.get("duration") or 1), 30))
            await self.xdo("keyup", keysym(inp["text"]))
        elif name == "wait":
            await asyncio.sleep(min(float(inp.get("duration") or 1), 30))
        else:
            raise RuntimeError(f"unknown computer action {name}")
        await asyncio.sleep(0.4)  # let the page react, as a person's next look would
        return ok


# --- arms A and B: MCP servers ----------------------------------------------------------------------------------

def mcp_tools(tools: list[Any]) -> list[dict]:
    return [{"name": t.name, "description": (t.description or "")[:4000], "input_schema": getattr(t, "input_schema", None) or t.inputSchema}
            for t in tools]


def mcp_content(res: Any) -> tuple[list[dict], bool]:
    out: list[dict] = []
    for c in getattr(res, "content", None) or []:
        if getattr(c, "type", "") == "text":
            out.append({"type": "text", "text": c.text or "(empty)"})
        elif getattr(c, "type", "") == "image":
            out.append({"type": "image", "source": {"type": "base64", "media_type": c.mimeType, "data": c.data}})
    return out or [{"type": "text", "text": "(no output)"}], bool(getattr(res, "is_error", False))


# --- one run ----------------------------------------------------------------------------------------------------

class Worker:
    """One arm's machine: its own X display, Chromium debugging port and nightskill daemon port."""

    def __init__(self, arm: str, n: int, work: Path) -> None:
        self.arm, self.n, self.work = arm, n, work
        self.display = f":{80 + n}"
        self.cdp_port, self.daemon_port = 9300 + n, 7030 + n
        self.xvfb: subprocess.Popen | None = None

    def start(self) -> None:
        self.xvfb = subprocess.Popen(["Xvfb", self.display, "-screen", "0", f"{SCREEN[0]}x{SCREEN[1]}x24",
                                      "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1)

    def stop(self) -> None:
        kill(self.xvfb)

    @property
    def cdp(self) -> str:
        return f"http://127.0.0.1:{self.cdp_port}"

    async def browser(self, task: Task, profile: Path) -> subprocess.Popen:
        proc = subprocess.Popen(
            [CHROME, f"--user-data-dir={profile}", f"--remote-debugging-port={self.cdp_port}", "--no-sandbox",
             "--test-type", "--no-first-run", "--no-default-browser-check", "--password-store=basic",
             "--disable-features=Translate", "--window-position=0,0", f"--window-size={SCREEN[0]},{SCREEN[1]}",
             task.url], env={**os.environ, "DISPLAY": self.display}, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        await wait_http(f"{self.cdp}/json/version")
        from playwright.async_api import async_playwright

        async with async_playwright() as pw:
            b = await pw.chromium.connect_over_cdp(self.cdp)
            ctx = b.contexts[0]
            page = ctx.pages[0] if ctx.pages else await ctx.new_page()
            await page.wait_for_load_state("load")
            if task.seed_todos:
                await page.evaluate("t => localStorage.setItem('nightskill-tasks', JSON.stringify(t))",
                                    task.seed_todos)
                await page.reload(wait_until="load")
        return proc

    async def state(self, answer: str) -> State:
        from playwright.async_api import async_playwright

        st = State(answer=answer)
        async with async_playwright() as pw:
            b = await pw.chromium.connect_over_cdp(self.cdp)
            ctx = b.contexts[0]
            sid = next((c["value"] for c in await ctx.cookies(CRM_URL) if c["name"] == "acme_db"), "")
            db = self.work / "crm" / "sessions" / f"{sid}.sqlite3"
            if sid and db.exists():
                st.customers, st.orders = read_crm(db)
            page = await ctx.new_page()
            await page.goto(TODO_URL, wait_until="load")
            raw = await page.evaluate("localStorage.getItem('nightskill-tasks')")
            st.todos = json.loads(raw) if raw else []
        return st

    async def run(self, task: Task, client: anthropic.AsyncAnthropic, ledger: Ledger) -> dict:
        profile = Path(tempfile.mkdtemp(prefix=f"bench-{self.arm}-"))
        chrome = daemon = None
        rec: dict[str, Any] = {"arm": self.arm, "task": task.id, "model": MODEL, "effort": EFFORT}
        try:
            chrome = await self.browser(task, profile)
            if self.arm == "A":
                daemon = subprocess.Popen(
                    [sys.executable, "-m", "nightskill.sandbox.daemon", "--slot", str(400 + self.n), "--port",
                     str(self.daemon_port), "--host", "127.0.0.1", "--web-only"],
                    env={**os.environ, "NIGHTSKILL_BROWSER_CDP_URL": self.cdp}, cwd=self.work,
                    stdout=(self.work / f"daemon-{self.arm}.log").open("ab"), stderr=subprocess.STDOUT)
                await wait_http(f"http://127.0.0.1:{self.daemon_port}/health", timeout=120)
                server = ROOT / "outputs" / ("admin-panel" if task.app == "crm" else "todo") / "mcp_server"
                env = {**os.environ, "NIGHTSKILL_SANDBOX_URL": f"http://127.0.0.1:{self.daemon_port}",
                       "NIGHTSKILL_APP_URL": task.url, "NIGHTSKILL_POLICY": "off",
                       "NIGHTSKILL_DATA_DIR": str(self.work / f"data-{self.arm}")}
                rec.update(await self.mcp_run(task, client, ledger, sys.executable, [str(server / "server.py")],
                                              env, str(server)))
            elif self.arm == "B":
                rec.update(await self.mcp_run(task, client, ledger, PLAYWRIGHT_MCP[0],
                                              [*PLAYWRIGHT_MCP[1:], "--cdp-endpoint", self.cdp], dict(os.environ),
                                              str(self.work)))
            else:
                desk = Desktop(self.display)

                async def execute(block: Any) -> tuple[list[dict], bool]:
                    return await desk.run(block.name, dict(block.input or {})), False

                rec.update(await agent(task, client, ledger, [{"type": "computer_toolset_20260801"}], execute))
            st = await self.state(rec.get("answer", ""))
            rec["success"], rec["why"] = task.check(st)
        except BudgetSpent:
            raise
        except Exception as exc:  # noqa: BLE001 - a broken run is recorded, not fatal
            rec.setdefault("success", False)
            rec["why"] = f"harness error: {type(exc).__name__}: {str(exc)[:300]}"
        finally:
            kill(daemon)
            kill(chrome)
            shutil.rmtree(profile, ignore_errors=True)
        return rec

    async def mcp_run(self, task: Task, client: anthropic.AsyncAnthropic, ledger: Ledger, cmd: str,
                      args: list[str], env: dict[str, str], cwd: str) -> dict:
        from fastmcp import Client
        from fastmcp.client.transports import StdioTransport

        async with Client(StdioTransport(command=cmd, args=args, env=env, cwd=cwd), timeout=180) as mcp:
            tools = mcp_tools(await mcp.list_tools())

            async def execute(block: Any) -> tuple[list[dict], bool]:
                res = await mcp.call_tool(block.name, dict(block.input or {}), raise_on_error=False)
                return mcp_content(res)

            return await agent(task, client, ledger, tools, execute)


async def agent(task: Task, client: anthropic.AsyncAnthropic, ledger: Ledger, tools: list[dict],
                execute: Any, max_turns: int | None = None, max_seconds: float | None = None,
                max_cost: float | None = None, on_event: Any = None) -> dict:
    """The agent loop both arms share. max_cost stops the run before a model call that would likely pass it (the
    last call's cost is the estimate); on_event(kind, data) hears each model call, tool call and the stop."""
    max_turns = MAX_TURNS if max_turns is None else max_turns
    max_seconds = MAX_SECONDS if max_seconds is None else max_seconds

    def event(kind: str, **data: Any) -> None:
        if on_event is not None:
            on_event(kind, {"elapsed": round(time.monotonic() - start, 2), "cost": round(spent, 4), "turns": turns,
                            "calls": calls, **data})

    messages: list[dict] = [{"role": "user", "content": f"{task.prompt}\n\nThe app: {task.app_name}, at {task.url}"}]
    usage = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}
    turns = calls = 0
    answer = stop = ""
    start = time.monotonic()
    spent = last = 0.0
    try:
        while True:
            if turns >= max_turns:
                stop = "turn limit"
                break
            if time.monotonic() - start > max_seconds:
                stop = "time limit"
                break
            if max_cost is not None and spent + last > max_cost:
                stop = "cost limit"
                break
            resp = await client.messages.create(
                model=MODEL, max_tokens=16000, system=SYSTEM, tools=tools, messages=messages,
                output_config={"effort": EFFORT}, cache_control={"type": "ephemeral"})
            turns += 1
            u = resp.usage
            step = {"input": u.input_tokens or 0, "output": u.output_tokens or 0,
                    "cache_read": u.cache_read_input_tokens or 0, "cache_write": u.cache_creation_input_tokens or 0}
            for k, v in step.items():
                usage[k] += v
            last = cost(step)
            spent += last
            event("model", tokens=step, stop_reason=resp.stop_reason)
            ledger.add(last)
            messages.append({"role": "assistant", "content": resp.content})
            text = "".join(getattr(b, "text", "") for b in resp.content if b.type == "text").strip()
            answer = text or answer
            if resp.stop_reason == "refusal":
                stop = "refusal"
                break
            uses = [b for b in resp.content if b.type == "tool_use"]
            if not uses:
                stop = resp.stop_reason or "end_turn"
                break
            results, failed = [], False
            for b in uses:
                toolset = getattr(b, "toolset_name", None)
                if failed and toolset:
                    content, err = [{"type": "text",
                                     "text": "Not executed: an earlier computer action in this turn failed."}], True
                elif time.monotonic() - start > max_seconds:
                    content, err = [{"type": "text", "text": "Not executed: the time limit is reached."}], True
                    stop = "time limit"
                else:
                    calls += 1
                    try:
                        content, err = await execute(b)
                    except Exception as exc:  # noqa: BLE001 - the agent sees the error, as with any tool
                        content, err = [{"type": "text", "text": f"Error: {exc}"[:2000]}], True
                    failed = failed or (err and bool(toolset))
                    event("call", name=b.name, input=b.input, error=bool(err))
                r: dict[str, Any] = {"type": "tool_result", "tool_use_id": b.id, "content": content}
                if toolset:
                    r["toolset_name"] = toolset
                if err:
                    r["is_error"] = True
                results.append(r)
            messages.append({"role": "user", "content": results})
            if stop:
                break
    finally:
        seconds = time.monotonic() - start
        event("stop", stop=stop)
    return {"answer": answer, "stop": stop, "turns": turns, "tool_calls": calls, "seconds": round(seconds, 1),
            "usage": usage, "cost": round(spent, 4)}


# --- the shared apps --------------------------------------------------------------------------------------------

def start_apps(work: Path) -> subprocess.Popen:
    from rich.console import Console

    from nightskill.demo.run import DemoOptions, seed_crm, start_crm
    from nightskill.drivers.bundled_pages import serve

    folder = work / "crm"
    folder.mkdir(parents=True, exist_ok=True)
    seed_crm(folder, Console())
    crm = start_crm(DemoOptions(), folder)
    asyncio.run(wait_http(CRM_URL))
    serve("todoapp")
    return crm


def done_runs() -> list[dict]:
    if not RESULTS.exists():
        return []
    return [json.loads(line) for line in RESULTS.read_text().splitlines() if line.strip()]


async def main(arms: list[str], task_ids: list[int], repeats: int, budget: float, work: Path) -> None:
    runs = done_runs()
    ledger = Ledger(budget, sum(r.get("cost", 0) for r in runs))
    have: dict[tuple[str, int], int] = {}
    for r in runs:
        have[(r["arm"], r["task"])] = have.get((r["arm"], r["task"]), 0) + 1
    client = anthropic.AsyncAnthropic(max_retries=4)
    RESULTS.parent.mkdir(parents=True, exist_ok=True)

    async def lane(i: int, arm: str) -> None:
        w = Worker(arm, i, work)
        w.start()
        try:
            for rep in range(repeats):
                for tid in task_ids:
                    if have.get((arm, tid), 0) > rep:
                        continue
                    task = next(t for t in TASKS if t.id == tid)
                    rec = await w.run(task, client, ledger)
                    rec["repeat"] = rep + 1
                    with RESULTS.open("a") as f:
                        f.write(json.dumps(rec) + "\n")
                    print(f"[{ARMS[arm]}] task {tid} #{rep + 1}: {'ok' if rec.get('success') else 'FAIL'} "
                          f"{rec.get('seconds', 0):.0f}s ${rec.get('cost', 0):.3f} {rec.get('why', '')[:120]} "
                          f"(total ${ledger.spent:.2f})", flush=True)
        finally:
            w.stop()

    await asyncio.gather(*(lane(i, a) for i, a in enumerate(arms)))


# --- the tables -------------------------------------------------------------------------------------------------

def summary() -> str:
    runs = done_runs()
    lines = ["| Arm | Runs | Success | Median time | p90 time | Median cost | Total cost | Median model turns |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for arm, name in ARMS.items():
        rs = [r for r in runs if r["arm"] == arm]
        if not rs:
            continue
        secs = sorted(r.get("seconds", 0) for r in rs)
        costs = [r.get("cost", 0) for r in rs]
        p90 = secs[min(len(secs) - 1, int(round(0.9 * (len(secs) - 1))))]
        ok = sum(1 for r in rs if r.get("success"))
        lines.append(f"| {name} | {len(rs)} | {ok}/{len(rs)} ({100 * ok / len(rs):.0f}%) | "
                     f"{statistics.median(secs):.0f} s | {p90:.0f} s | ${statistics.median(costs):.3f} | "
                     f"${sum(costs):.2f} | {statistics.median(r.get('turns', 0) for r in rs):.0f} |")
    lines += ["", "| Task | " + " | ".join(ARMS[a] for a in ARMS) + " |", "| --- |" + " --- |" * len(ARMS)]
    for t in TASKS:
        cells = []
        for arm in ARMS:
            rs = [r for r in runs if r["arm"] == arm and r["task"] == t.id]
            if not rs:
                cells.append("")
                continue
            ok = sum(1 for r in rs if r.get("success"))
            cells.append(f"{ok}/{len(rs)}, {statistics.median(r.get('seconds', 0) for r in rs):.0f} s, "
                         f"${statistics.median(r.get('cost', 0) for r in rs):.3f}")
        lines.append(f"| {t.id}. {t.prompt} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--arms", default="A,B,C")
    ap.add_argument("--tasks", default=",".join(str(t.id) for t in TASKS))
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--budget", type=float, default=60.0, help="USD; the run stops when the total reaches it")
    ap.add_argument("--summary", action="store_true", help="print the tables of the runs so far")
    a = ap.parse_args()
    if a.summary:
        print(summary())
        raise SystemExit(0)
    work = Path(tempfile.mkdtemp(prefix="nightskill-bench-"))
    crm = start_apps(work)
    try:
        asyncio.run(main(a.arms.split(","), [int(t) for t in a.tasks.split(",")], a.repeats, a.budget, work))
    except BudgetSpent as exc:
        print(f"stopped: {exc}")
    finally:
        kill(crm)
        shutil.rmtree(work, ignore_errors=True)
