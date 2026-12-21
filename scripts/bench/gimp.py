"""One desktop task, timed: an agent edits a photo in GIMP with nightskill's tools, and with computer use.

    ANTHROPIC_API_KEY=... python scripts/bench/gimp.py --arms A,C --repeats 3
    python scripts/bench/gimp.py --summary
    ANTHROPIC_API_KEY=... python scripts/bench/gimp.py --task paint --repeats 3
    python scripts/bench/gimp.py --task paint --summary

The task is the README's benchmark: open a photo and say its size, mirror it, rotate it 90 degrees, scale it
to half, brighten it and export it. Both arms get the same model, effort, system prompt and task text, and the same
agent loop as scripts/bench/run.py. A run passes when the exported file is the photo mirrored, rotated and scaled
to half (compared pixel by pixel), brighter than the photo, and the answer names its size.

  A  nightskill: the MCP server in outputs/gimp-2-10, as shipped. Its first tool call starts GIMP on a private
     display (counted in the time); every run starts from a new nightskill data folder and a new GIMP
  C  computer use (computer_toolset_20260801): GIMP already open on a 1280x800 display with a window manager
     (its start is not counted), screenshots, xdotool for the mouse and keyboard

--task paint: both arms paint The Starry Night from scratch on the same open blank 960x760 canvas, with only
GIMP's own painting tools (no image, no filters, no scripts). Each run has 20 minutes and $3; an arm that reaches a
limit stops, and what is on its canvas is exported for it. A run that opened a file, pasted, used a filter or a
script is invalid (checked from its tool calls, keys and the windows that opened). Each painting is then shown,
unnamed, to a judge model (claude-opus-5-5): once alone ("Which famous painting is this, if any?"), and once beside
the original and the other arm's painting of the same repeat, in a random order, labelled A and B. --record DIR
runs both arms at once and records both screens at 15 fps, with an event log of every model call and tool call.

Needs: GIMP 2.10, Xvfb, openbox, xdotool, ffmpeg (for --record). Results go to scripts/bench/results/gimp.jsonl
(not kept in git), the paintings and event logs to scripts/bench/results/paint/.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import re
import shlex
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import anthropic

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import run as bench  # noqa: E402

RESULTS = HERE / "results" / "gimp.jsonl"
SERVER = ROOT / "outputs" / "gimp-2-10" / "mcp_server" / "server.py"
ARMS = {"A": "nightskill", "C": "computer use"}
GIMP = os.environ.get("BENCH_GIMP", "gimp-2.10")
PHOTO_SIZE = (800, 500)
bench.SYSTEM = (
    "You operate a desktop app for the user on this computer. Do the user's task with the tools you have. Nobody "
    "will answer questions, so do not ask any. When the task is done, or you are sure your tools cannot do it, stop "
    "and reply with a short final answer that includes any information the user asked for."
)


@dataclass
class GimpTask:
    id: int
    prompt: str
    app_name: str = "GIMP 2.10"
    url: str = "this computer"


# --- task paint ---------------------------------------------------------------------------------------------------

CANVAS = (960, 760)
PAINT_DIR = HERE / "results" / "paint"
ORIGINAL = PAINT_DIR / "starry-night-original.jpg"
ORIGINAL_URL = ("https://upload.wikimedia.org/wikipedia/commons/thumb/e/ea/"
                "Van_Gogh_-_Starry_Night_-_Google_Art_Project.jpg/1280px-Van_Gogh_-_Starry_Night_-_Google_Art_Project.jpg")
JUDGE = "claude-opus-5-5"
PAINT_SECONDS, PAINT_COST = 1200, 3.0
FILTER_TITLES = {ln.strip() for ln in (HERE / "gimp_filters.txt").read_text().splitlines()
                 if ln.strip() and not ln.startswith("#")}
# Windows of a forbidden way to make the picture: an image from a file, the clipboard, a script or a filter.
FORBIDDEN_WINDOW = re.compile(r"Open Image|Open as Layers|Open Location|Import|Paste|Script-Fu|Python|Console|"
                              r"GEGL|Procedure Browser|Plug-in Browser", re.I)
FORBIDDEN_MENU = re.compile(r"^(Open|Open as Layers|Open Location|Open Recent|Paste|Paste as|Paste Into|Import|"
                            r"Script-Fu|Python|Console|GEGL|Repeat|Re-Show)", re.I)
# Computer use: GIMP's keys for open, open as layers, paste, paste as new, repeat and re-show the last filter.
FORBIDDEN_KEYS = {"ctrl+o", "ctrl+alt+o", "ctrl+v", "ctrl+shift+v", "ctrl+f", "ctrl+shift+f", "ctrl+alt+v"}
SCRIPT_TEXT = re.compile(r"script-fu|python|\(gimp-|plug-in-|\(define\b", re.I)


def paint_prompt(folder: Path) -> str:
    return (f"In GIMP, paint Van Gogh's The Starry Night from scratch on the open blank canvas, as recognizably as "
            f"you can, then export it as {folder / 'starry-night.png'}. Use only GIMP's own painting tools: do not "
            "import, paste or trace any image, do not use filters to make the picture, and do not use Script-Fu, "
            "Python-Fu or the GIMP console.")


def window_titles(display: str) -> list[str]:
    out = subprocess.run(["xdotool", "search", "--name", ".", "getwindowname", "%@"], env={**os.environ,
                         "DISPLAY": display}, capture_output=True, text=True, timeout=10).stdout
    return [t.strip() for t in out.splitlines() if t.strip()]


def forbidden_window(title: str) -> bool:
    return title.rstrip(".").strip() in FILTER_TITLES or bool(FORBIDDEN_WINDOW.search(title))


def forbidden_tools() -> dict[str, str]:
    """The tools of the nightskill server that open a file, paste, run a script or apply a filter, and why."""
    sys.path.insert(0, str(SERVER.parent))
    import server  # noqa: PLC0415 - the generated server, as shipped

    out = {}
    for name, spec in server.SPECS.items():
        for st in spec["steps"]:
            label = (st.get("name") or "").strip()
            if st.get("op") in ("click", "double_click") and st.get("role") == "menu" and label == "Filters":
                out[name] = "uses the Filters menu"
            elif st.get("op") in ("click", "double_click") and FORBIDDEN_MENU.match(label):
                out[name] = f"clicks {label!r}"
    return out


def combo(text: str) -> str:
    return "+".join(sorted(k.strip().lower().replace("control", "ctrl") for k in text.split("+") if k.strip()))


FORBIDDEN_COMBOS = {combo(k) for k in FORBIDDEN_KEYS}


def violations(arm: str, calls: list[dict], titles: set[str], banned: dict[str, str]) -> list[str]:
    found = [f"window {t!r} opened" for t in sorted(titles) if forbidden_window(t)]
    for c in calls:
        name, inp = c.get("name") or "", c.get("input") or {}
        if arm == "A" and name in banned:
            found.append(f"called {name} ({banned[name]})")
        if arm == "C" and inp.get("action", name) in ("key", "hold_key") and combo(inp.get("text") or "") in FORBIDDEN_COMBOS:
            found.append(f"pressed {inp.get('text')}")
        if arm == "C" and SCRIPT_TEXT.search(str(inp.get("text") or "")):
            found.append(f"typed {str(inp.get('text'))[:60]!r}")
        if arm == "A" and SCRIPT_TEXT.search(json.dumps(inp)):
            found.append(f"sent {json.dumps(inp)[:60]} to {name}")
    return list(dict.fromkeys(found))


def original() -> Path:
    if not ORIGINAL.exists():
        import httpx

        PAINT_DIR.mkdir(parents=True, exist_ok=True)
        r = httpx.get(ORIGINAL_URL, headers={"User-Agent": "nightskill-bench/1.0"}, follow_redirects=True, timeout=60)
        r.raise_for_status()
        ORIGINAL.write_bytes(r.content)
    return ORIGINAL


def image_block(path: Path, width: int = 960) -> dict:
    import base64
    import io

    from PIL import Image

    img = Image.open(path).convert("RGB")
    if img.width > width:
        img = img.resize((width, round(img.height * width / img.width)))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                        "data": base64.b64encode(buf.getvalue()).decode()}}


async def ask_judge(client: anthropic.AsyncAnthropic, ledger: bench.Ledger, content: list[dict]) -> str:
    resp = await client.messages.create(model=JUDGE, max_tokens=4000, messages=[{"role": "user", "content": content}],
                                        output_config={"effort": "medium"})
    u = resp.usage
    usage = {"input": u.input_tokens or 0, "output": u.output_tokens or 0,
             "cache_read": u.cache_read_input_tokens or 0, "cache_write": u.cache_creation_input_tokens or 0}
    ledger.add(bench.cost(usage, JUDGE))
    return "".join(getattr(b, "text", "") for b in resp.content if b.type == "text").strip()


async def recognize(client: anthropic.AsyncAnthropic, ledger: bench.Ledger, png: Path) -> dict:
    answer = await ask_judge(client, ledger, [image_block(png), {"type": "text",
                                                                  "text": "Which famous painting is this, if any?"}])
    return {"recognition": answer, "recognized": bool(re.search(r"starry\s+night", answer, re.I))}


async def judge_pair(client: anthropic.AsyncAnthropic, ledger: bench.Ledger, a: dict, c: dict, seed: int) -> dict:
    order = ["A", "C"]
    random.Random(seed).shuffle(order)
    label = dict(zip(order, ["A", "B"]))  # arm -> label the judge sees
    runs = {"A": a, "C": c}
    content = [{"type": "text", "text": "The original painting:"}, image_block(original())]
    for arm in order:
        content += [{"type": "text", "text": f"Painting {label[arm]}:"}, image_block(Path(runs[arm]["png"]))]
    content.append({"type": "text", "text": "Paintings A and B were each painted from scratch, trying to reproduce "
                    "the original. Which one is closer to the original, and score each from 1 to 10. Answer with JSON "
                    'only: {"closer": "A" or "B", "score_A": <1-10>, "score_B": <1-10>, "why": "<one sentence>"}'})
    text = await ask_judge(client, ledger, content)
    m = re.search(r"\{.*\}", text, re.S)
    data = json.loads(m.group(0)) if m else {}
    back = {v: k for k, v in label.items()}  # label -> arm
    return {"kind": "paint-judge", "repeat": a.get("repeat"), "model": JUDGE, "order": order, "answer": text,
            "closer": back.get(str(data.get("closer", "")).strip().upper()),
            "score": {back["A"]: data.get("score_A"), back["B"]: data.get("score_B")}, "why": data.get("why")}


def gimp_blank_canvas(display: str, folder: Path) -> subprocess.Popen:
    """GIMP on display with a new blank white canvas, as File > New makes it (computer use)."""
    w, h = CANVAS
    script = (f'(let* ((img (car (gimp-image-new {w} {h} RGB))) (lay (car (gimp-layer-new img {w} {h} RGB-IMAGE '
              f'"Background" 100 LAYER-MODE-NORMAL)))) (gimp-image-insert-layer img lay 0 0) '
              f'(gimp-drawable-fill lay FILL-WHITE) (gimp-display-new img) (gimp-image-clean-all img))')
    env = {**os.environ, "DISPLAY": display, "GIMP2_DIRECTORY": str(folder / "gimp-config")}
    return subprocess.Popen([GIMP, "--no-splash", "-b", script], env=env, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True)


async def export_by_keys(display: str, out: Path) -> None:
    """What is on the canvas, exported for a computer use run that stopped before it exported (File > Export As)."""
    desk = bench.Desktop(display)
    for k in ("Escape", "Escape", "shift+ctrl+e"):
        await desk.xdo("key", "--clearmodifiers", k)
        await asyncio.sleep(0.6)
    await asyncio.sleep(2)
    await desk.xdo("key", "--clearmodifiers", "ctrl+a")
    await desk.xdo("type", "--delay", "15", "--", str(out))
    await desk.xdo("key", "Return")
    await asyncio.sleep(3)
    await desk.xdo("key", "Return")  # the PNG options: Export
    for _ in range(20):
        if out.exists():
            return
        await asyncio.sleep(0.5)


CLAUDE = os.environ.get("BENCH_CLAUDE", "claude")
# Claude Code's own tools that are off in both arms: each arm has only its GIMP tools.
OFF_TOOLS = ["Bash", "Write", "Edit", "NotebookEdit", "WebFetch", "WebSearch", "Read", "Glob", "Grep", "Agent", "Task"]
SCREEN_SERVER = HERE / "screen_mcp.py"
CC_SERVER = {"A": "gimp", "C": "screen"}  # the MCP server's name in each arm's Claude Code


def mcp_config(arm: str, display: str, port: int, data: Path) -> dict:
    if arm == "A":
        env = {"NIGHTSKILL_SANDBOX_URL": f"http://127.0.0.1:{port}", "NIGHTSKILL_POLICY": "off",
               "NIGHTSKILL_DATA_DIR": str(data), "NIGHTSKILL_AUTO_UPDATE": "0"}
        server = {"command": sys.executable, "args": [str(SERVER)], "env": env}
    else:
        server = {"command": sys.executable, "args": [str(SCREEN_SERVER)], "env": {"SCREEN_DISPLAY": display}}
    return {"mcpServers": {CC_SERVER[arm]: server}}


def claude_args(arm: str, config: Path) -> list[str]:
    """The Claude Code settings of an arm: the same in both but for the one MCP server each may use."""
    return ["--model", bench.MODEL, "--effort", bench.EFFORT, "--strict-mcp-config", "--mcp-config", str(config),
            "--tools", "", "--disallowedTools", *OFF_TOOLS, "--allowedTools", f"mcp__{CC_SERVER[arm]}"]


def usage_cost(u: dict) -> float:
    """What one Claude Code model call costs, from its usage (1 hour cache writes cost twice the input)."""
    cw = u.get("cache_creation") or {}
    long_writes = cw.get("ephemeral_1h_input_tokens", 0) or 0
    base = {"input": u.get("input_tokens", 0) or 0, "output": u.get("output_tokens", 0) or 0,
            "cache_read": u.get("cache_read_input_tokens", 0) or 0,
            "cache_write": (u.get("cache_creation_input_tokens", 0) or 0) - long_writes}
    price = bench.PRICES.get(bench.MODEL, bench.PRICE)
    return bench.cost(base) + long_writes * 2 * price["input"] / 1e6


class Stream:
    """Reads Claude Code's stream-json (or its transcript) into the run's numbers and event log."""

    def __init__(self, arm: str, log: Any) -> None:
        self.arm, self.log = arm, log
        self.messages: dict[str, float] = {}  # model call id -> its cost
        self.calls: list[dict] = []
        self.result: dict = {}
        self.start = time.time()

    @property
    def spent(self) -> float:
        return sum(self.messages.values())

    def line(self, d: dict) -> None:
        kind = d.get("type")
        if kind == "assistant":
            msg = d.get("message") or {}
            mid = msg.get("id") or str(len(self.messages))
            if mid not in self.messages:
                self.messages[mid] = usage_cost(msg.get("usage") or {})
                self.log("model", {"turns": len(self.messages), "cost": round(self.spent, 4),
                                   "calls": len(self.calls)})
            for block in msg.get("content") or []:
                if block.get("type") == "tool_use":
                    name = str(block.get("name") or "").split("__", 2)[-1]
                    call = {"name": name, "input": block.get("input") or {}, "id": block.get("id")}
                    self.calls.append(call)
                    self.log("call", {**call, "calls": len(self.calls), "cost": round(self.spent, 4)})
                elif block.get("type") == "text" and block.get("text"):
                    self.log("text", {"text": block["text"][:2000]})
        elif kind == "user":
            content = (d.get("message") or {}).get("content")
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    parts = block.get("content")
                    text = " ".join(str(x.get("text", "")) for x in parts if isinstance(x, dict)) if isinstance(
                        parts, list) else str(parts or "")
                    self.log("result", {"id": block.get("tool_use_id"), "error": bool(block.get("is_error")),
                                        "text": text[:400], "image": "image" in json.dumps(parts)[:4000]})
        elif kind == "result":
            self.result = d

    def numbers(self) -> dict:
        r = self.result
        return {"seconds": round(time.time() - self.start, 1), "turns": r.get("num_turns") or len(self.messages),
                "model_calls": len(self.messages), "tool_calls": len(self.calls),
                "cost": round(r["total_cost_usd"], 4) if r.get("total_cost_usd") is not None else round(self.spent, 4),
                "cost_from_usage": round(self.spent, 4), "answer": str(r.get("result") or "")[:2000],
                "result": r.get("subtype")}


def fill_screen(display: str) -> None:
    """GIMP's image window over the whole 1280x800 screen, the same in both arms: in front, with the whole image
    in view (View > Zoom > Fit Image in Window)."""
    env = {**os.environ, "DISPLAY": display}
    subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "GIMP$", "windowmove", "%@", "0", "0",
                    "windowsize", "%@", str(bench.SCREEN[0]), str(bench.SCREEN[1])],
                   env=env, capture_output=True, timeout=10)
    time.sleep(1)
    subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "GIMP$", "windowactivate", "--sync"],
                   env=env, capture_output=True, timeout=10)
    time.sleep(0.5)
    subprocess.run(["xdotool", "key", "shift+ctrl+j"], env=env, capture_output=True, timeout=10)
    time.sleep(1)


async def setup_canvas(arm: str, n: int, folder: Path, data: Path) -> dict:
    """GIMP open on a blank white 960x760 canvas on a 1280x800 display: the same start in both arms, not timed."""
    if arm == "A":
        port = free_port(7600 + 10 * n)
        data.mkdir(exist_ok=True)
        env = {**os.environ, **mcp_config("A", "", port, data)["mcpServers"]["gimp"]["env"]}
        from fastmcp import Client
        from fastmcp.client.transports import StdioTransport

        async with Client(StdioTransport(command=sys.executable, args=[str(SERVER)], env=env, cwd=str(SERVER.parent)),
                          timeout=300) as mcp:
            res = await mcp.call_tool("gimp_2_10_new_image", {"width": CANVAS[0], "height": CANVAS[1]},
                                      raise_on_error=False)
        import httpx

        display = httpx.get(f"http://127.0.0.1:{port}/health", timeout=10).json().get("display") or ""
        fill_screen(display)
        return {"display": display, "port": port, "setup": str(bench.mcp_content(res)[0][0].get("text"))[:200]}
    display = f":{90 + n}"
    procs = [subprocess.Popen(["Xvfb", display, "-screen", "0", f"{bench.SCREEN[0]}x{bench.SCREEN[1]}x24", "-nolisten",
                               "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)]
    await asyncio.sleep(1)
    procs.append(subprocess.Popen(["openbox"], env={**os.environ, "DISPLAY": display}, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL))
    gimp = gimp_blank_canvas(display, folder)
    for _ in range(120):  # until the canvas shows
        if any(f"{CANVAS[0]}x{CANVAS[1]}" in t.replace("\u00d7", "x") for t in window_titles(display)):
            break
        await asyncio.sleep(1)
    fill_screen(display)
    await asyncio.sleep(5)
    return {"display": display, "procs": procs, "gimp": gimp,
            "setup": next((t for t in window_titles(display) if "GIMP" in t), "")[:200]}


async def export_for(arm: str, out: Path, box: dict, data: Path) -> str:
    """What is on the canvas, exported for a run that stopped before it exported. Returns what the export said."""
    if arm == "C":
        await export_by_keys(box["display"], out)
        return "exported by keys"
    from fastmcp import Client
    from fastmcp.client.transports import StdioTransport

    env = {**os.environ, **mcp_config("A", "", box["port"], data)["mcpServers"]["gimp"]["env"]}
    async with Client(StdioTransport(command=sys.executable, args=[str(SERVER)], env=env, cwd=str(SERVER.parent)),
                      timeout=300) as mcp:
        res = await mcp.call_tool("gimp_2_10_export_image", {"name": str(out)}, raise_on_error=False)
    return str(bench.mcp_content(res)[0][0].get("text"))[:300]


def teardown(arm: str, box: dict, data: Path) -> None:
    if arm == "A" and box.get("port"):
        kill_daemon(box["port"], data)
    stop_group(box.get("gimp"))
    for proc in reversed(box.get("procs", [])):
        bench.kill(proc)


async def paint_once(arm: str, n: int, work: Path, run_id: str, ready: Any = None) -> dict:
    """One paint run: Claude Code in print mode (claude -p --output-format stream-json) with the arm's one MCP
    server. ready(arm, display), when given, is awaited once the canvas is open and before Claude Code starts."""
    folder = Path(tempfile.mkdtemp(prefix=f"paint-{arm}-", dir=work))
    out = folder / "starry-night.png"
    data = folder / "data"
    rec: dict[str, Any] = {"kind": "paint", "harness": "claude-code", "run": run_id, "arm": arm, "model": bench.MODEL,
                           "effort": bench.EFFORT, "canvas": list(CANVAS),
                           "limits": {"seconds": PAINT_SECONDS, "cost": PAINT_COST}}
    PAINT_DIR.mkdir(parents=True, exist_ok=True)
    events = (PAINT_DIR / f"{run_id}-{arm}-events.jsonl").open("w")
    titles: set[str] = set()
    box: dict[str, Any] = {}

    def log(kind: str, d: dict) -> None:
        events.write(json.dumps({"t": round(time.time(), 3), "arm": arm, "kind": kind, **d}, default=str) + "\n")
        events.flush()

    stream = Stream(arm, log)
    try:
        box = await setup_canvas(arm, n, folder, data)
        rec["setup"], display = box["setup"], box["display"]
        titles.update(window_titles(display))
        config = folder / "mcp.json"
        config.write_text(json.dumps(mcp_config(arm, display, box.get("port", 0), data)))
        (folder / "claude-config").mkdir()
        env = {**os.environ, "CLAUDE_CONFIG_DIR": str(folder / "claude-config"), "DISABLE_AUTOUPDATER": "1"}
        if ready:
            await ready(arm, display)
        cmd = [CLAUDE, "-p", paint_prompt(folder), "--output-format", "stream-json", "--verbose",
               "--max-budget-usd", str(PAINT_COST), *claude_args(arm, config)]
        stream.start = time.time()
        log("start", {"display": display})
        proc = await asyncio.create_subprocess_exec(*cmd, cwd=str(folder), env=env, stdin=subprocess.DEVNULL,
                                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                                    limit=64 * 1024 * 1024, start_new_session=True)

        async def read() -> None:
            assert proc.stdout
            async for raw in proc.stdout:
                try:
                    stream.line(json.loads(raw))
                except json.JSONDecodeError:
                    continue
                try:
                    titles.update(window_titles(display))
                except Exception:  # noqa: BLE001 - a window list that fails is no reason to stop the run
                    pass

        stop = "done"
        try:
            await asyncio.wait_for(read(), PAINT_SECONDS)
            await proc.wait()
        except asyncio.TimeoutError:
            stop = "time limit"
            os.killpg(proc.pid, signal.SIGTERM)
            await proc.wait()
        rec.update(stream.numbers())
        if stream.result.get("subtype") == "error_max_budget_usd":
            stop = "cost limit"
        elif stop == "done" and stream.result.get("is_error"):
            stop = f"error: {stream.result.get('subtype')}"
        rec["stop"] = stop
        log("stop", {"stop": stop, "cost": rec["cost"], "calls": rec["tool_calls"], "turns": rec["turns"]})
        if proc.returncode and not stream.result:
            rec["why"] = ((await proc.stderr.read()).decode(errors="replace") if proc.stderr else "")[-300:]
        if not out.exists():
            rec["export"] = await export_for(arm, out, box, data)
            rec["exported_by"] = "harness"
        rec["limit_hit"] = stop in ("time limit", "cost limit")
        rec["violations"] = violations(arm, stream.calls, titles, forbidden_tools() if arm == "A" else {})
        rec["valid"] = not rec["violations"]
        rec["windows"] = sorted(titles)
        if out.exists():
            png = PAINT_DIR / f"{run_id}-{arm}.png"
            shutil.copy(out, png)
            rec["png"] = str(png)
        else:
            rec["png"] = None
            rec.setdefault("why", "nothing was exported")
    except Exception as exc:  # noqa: BLE001 - a broken run is recorded, not fatal
        rec["why"] = f"harness error: {type(exc).__name__}: {str(exc)[:300]}"
        rec.setdefault("valid", False)
    finally:
        events.close()
        teardown(arm, box, data)
        shutil.rmtree(folder, ignore_errors=True)
    rec["calls"] = stream.calls
    return rec


def write(rec: dict) -> None:
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def show(rec: dict) -> None:
    print(f"[{PAINT_ARMS[rec['arm']]}] {rec['run']}: {rec.get('seconds')} s, ${rec.get('cost')}, {rec.get('turns')} turns, "
          f"{rec.get('tool_calls')} calls, stop {rec.get('stop')}, valid {rec.get('valid')}, recognized "
          f"{rec.get('recognized')} {rec.get('violations') or ''} {rec.get('why') or ''}", flush=True)


TERMINALS = {"C": ":61", "A": ":62"}  # each arm's Claude Code terminal, recorded
TERM_SIZE = (1200, 560)


def interactive_config(folder: Path, config_dir: Path) -> None:
    """A new Claude Code config folder that starts straight at the prompt: no first-run questions, this folder
    trusted, the environment's API key accepted (Claude Code keeps the key's last 20 characters for that)."""
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set: Claude Code would ask for a login on the recorded screen")
    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / ".claude.json").write_text(json.dumps({
        "hasCompletedOnboarding": True, "theme": "dark", "numStartups": 5,
        "customApiKeyResponses": {"approved": [key[-20:]], "rejected": []},
        "projects": {str(folder): {"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True}}}))
    (config_dir / "settings.json").write_text(json.dumps({"autoUpdates": False, "spinnerTipsEnabled": False}))


TERM_SHOWN_FROM = 300  # the video shows the terminals from this row down: the container's login notice is above


def screen_text(display: str, top: int = 0) -> str:
    """The text on a display from row `top` down, read by OCR (tesseract)."""
    shot = subprocess.run(["import", "-window", "root", "-crop", f"{TERM_SIZE[0]}x{TERM_SIZE[1] - top}+0+{top}",
                           "png:-"], env={**os.environ, "DISPLAY": display}, capture_output=True, timeout=20).stdout
    return subprocess.run(["tesseract", "stdin", "stdout"], input=shot, capture_output=True, timeout=60).stdout.decode(
        errors="replace")


async def record_pair(work: Path, run_id: str, record: Path) -> tuple[dict, dict]:
    """The recording run: both arms at once in interactive Claude Code, each in an xterm on its own display, the
    request typed into both terminals at the same moment. The two terminals and the two GIMP screens are recorded
    at 15 fps; the numbers and the event log come from each Claude Code transcript."""
    record.mkdir(parents=True, exist_ok=True)
    arms = ("C", "A")
    state: dict[str, dict[str, Any]] = {}
    procs: list[Any] = []
    grabs: list[subprocess.Popen] = []
    try:
        for i, arm in enumerate(arms):
            folder = Path(tempfile.mkdtemp(prefix=f"paint-{arm}-", dir=work))
            data = folder / "data"
            box = await setup_canvas(arm, 1 if arm == "C" else 0, folder, data)
            config = folder / "mcp.json"
            config.write_text(json.dumps(mcp_config(arm, box["display"], box.get("port", 0), data)))
            events = (PAINT_DIR / f"{run_id}-{arm}-events.jsonl").open("w")

            def log(kind: str, d: dict, arm: str = arm, events: Any = events) -> None:
                events.write(json.dumps({"t": d.pop("t", round(time.time(), 3)), "arm": arm, "kind": kind, **d},
                                        default=str) + "\n")
                events.flush()

            state[arm] = {"folder": folder, "data": data, "box": box, "config": config, "events": events,
                          "stream": Stream(arm, log), "titles": set(window_titles(box["display"])),
                          "rec": {"kind": "paint", "harness": "claude-code interactive", "run": run_id, "arm": arm,
                                  "model": bench.MODEL, "effort": bench.EFFORT, "canvas": list(CANVAS),
                                  "limits": {"seconds": PAINT_SECONDS, "cost": PAINT_COST}, "setup": box["setup"]}}
        for arm in arms:
            st, disp = state[arm], TERMINALS[arm]
            subprocess.run(["pkill", "-f", f"Xvfb {disp} "], capture_output=True)
            await asyncio.sleep(0.5)
            procs.append(subprocess.Popen(["Xvfb", disp, "-screen", "0", f"{TERM_SIZE[0]}x{TERM_SIZE[1]}x24",
                                           "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
            await asyncio.sleep(1)
            cfg = st["folder"] / "claude-config"
            interactive_config(st["folder"], cfg)
            env = {**os.environ, "DISPLAY": disp, "CLAUDE_CONFIG_DIR": str(cfg), "DISABLE_AUTOUPDATER": "1",
                   "TERM": "xterm-256color", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"}
            claude = " ".join(shlex.quote(a) for a in [CLAUDE, *claude_args(arm, st["config"])])
            procs.append(subprocess.Popen(
                ["xterm", "-fa", "DejaVu Sans Mono", "-fs", "16", "-bg", "#0d0d0d", "-fg", "#e6e6e6", "-geometry",
                 "+0+0", "-xrm", "XTerm*allowBoldFonts: true", "-e", "bash", "-c", f"cd {shlex.quote(str(st['folder']))}"
                 f" && exec {claude}"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True))
            st["xterm"] = procs[-1]
        await asyncio.sleep(3)
        for arm in arms:
            disp = TERMINALS[arm]
            env = {**os.environ, "DISPLAY": disp}
            subprocess.run(["xdotool", "search", "--class", "xterm", "windowmove", "%@", "0", "0", "windowsize", "%@",
                            str(TERM_SIZE[0]), str(TERM_SIZE[1])], env=env, capture_output=True, timeout=10)
            subprocess.run(["xdotool", "mousemove", str(TERM_SIZE[0] // 2), str(TERM_SIZE[1] // 2)], env=env,
                           capture_output=True, timeout=10)
        await asyncio.sleep(12)  # Claude Code starts and connects its MCP server
        for arm in arms:  # nothing but the prompt where the video shows the terminal, and no question at all
            shown = screen_text(TERMINALS[arm], TERM_SHOWN_FROM).lower()
            whole = screen_text(TERMINALS[arm]).lower()
            if any(w in shown for w in ("api key", "api_key", "login", "log in", "sign in", "trust", "token")) or \
                    any(w in whole for w in ("use this api key", "trust this folder", "trust the files")):
                raise RuntimeError(f"the {arm} terminal shows a question before the prompt; nothing was recorded")
        screens = [(f"term-{a}", TERMINALS[a], TERM_SIZE) for a in arms] + \
                  [(f"gimp-{a}", state[a]["box"]["display"], bench.SCREEN) for a in arms]
        grab_starts: dict[str, float] = {}
        for name, disp, size in screens:
            grab_starts[name] = time.time()
            grabs.append(subprocess.Popen(
                ["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "x11grab", "-draw_mouse", "1", "-framerate", "15",
                 "-video_size", f"{size[0]}x{size[1]}", "-i", disp, "-c:v", "libx264", "-preset", "ultrafast",
                 "-pix_fmt", "yuv420p", str(record / f"{name}.mp4")]))
        await asyncio.sleep(2)
        starts: dict[str, Any] = {"grab": time.time(), "screens": grab_starts}

        async def typed(arm: str) -> None:
            env = {**os.environ, "DISPLAY": TERMINALS[arm]}
            p = await asyncio.create_subprocess_exec("xdotool", "type", "--delay", "4", "--",
                                                     paint_prompt(state[arm]["folder"]), env=env)
            await p.wait()
            p = await asyncio.create_subprocess_exec("xdotool", "key", "Return", env=env)
            await p.wait()
            starts[arm] = time.time()
            state[arm]["stream"].start = starts[arm]
            state[arm]["stream"].log("start", {"display": state[arm]["box"]["display"]})

        await asyncio.gather(*(typed(a) for a in arms))
        (record / "starts.json").write_text(json.dumps(starts))

        async def follow(arm: str) -> None:
            st = state[arm]
            stream, seen, stop = st["stream"], 0, "done"
            transcript: Path | None = None
            while True:
                await asyncio.sleep(1)
                st["titles"].update(window_titles(st["box"]["display"]))
                if transcript is None:
                    found = sorted((st["folder"] / "claude-config" / "projects").glob("*/*.jsonl"))
                    transcript = found[0] if found else None
                ended = False
                if transcript is not None:
                    lines = transcript.read_text().splitlines()
                    for raw in lines[seen:]:
                        try:
                            d = json.loads(raw)
                        except json.JSONDecodeError:
                            break
                        seen += 1
                        stream.line(d)
                        msg = d.get("message") or {}
                        if d.get("type") == "assistant" and msg.get("stop_reason") == "end_turn":
                            ended = True
                if ended:
                    break
                if time.time() - stream.start > PAINT_SECONDS:
                    stop = "time limit"
                    break
                if stream.spent > PAINT_COST:
                    stop = "cost limit"
                    break
            st["rec"].update(stream.numbers())
            st["rec"]["stop"] = stop
            stream.log("stop", {"stop": stop, "cost": st["rec"]["cost"], "calls": st["rec"]["tool_calls"],
                                "turns": st["rec"]["turns"]})
            st["done_at"] = time.time()

        await asyncio.gather(*(follow(a) for a in arms))
        await asyncio.sleep(4)  # the final answers stay on screen a moment
    except BaseException:
        for st in state.values():  # a recording that stopped early leaves no GIMP or daemon behind
            st["events"].close()
            teardown(st["arm"] if "arm" in st else st["rec"]["arm"], st["box"], st["data"])
        raise
    finally:
        for g in grabs:
            if g.poll() is None:
                g.send_signal(signal.SIGINT)
                g.wait(timeout=30)
        for proc in procs:
            stop_group(proc)
    out: dict[str, dict] = {}
    for arm in arms:
        st = state[arm]
        rec, png = st["rec"], st["folder"] / "starry-night.png"
        try:
            if not png.exists():
                rec["export"] = await export_for(arm, png, st["box"], st["data"])
                rec["exported_by"] = "harness"
            rec["limit_hit"] = rec.get("stop") in ("time limit", "cost limit")
            rec["violations"] = violations(arm, st["stream"].calls, st["titles"],
                                           forbidden_tools() if arm == "A" else {})
            rec["valid"] = not rec["violations"]
            rec["windows"] = sorted(st["titles"])
            rec["png"] = None
            if png.exists():
                rec["png"] = str(PAINT_DIR / f"{run_id}-{arm}.png")
                shutil.copy(png, rec["png"])
            rec["calls"] = st["stream"].calls
        finally:
            st["events"].close()
            teardown(arm, st["box"], st["data"])
            shutil.rmtree(st["folder"], ignore_errors=True)
        out[arm] = rec
    return out["A"], out["C"]


async def paint_main(repeats: int, budget: float, work: Path, record: Path | None) -> None:
    client = anthropic.AsyncAnthropic()
    ledger = bench.Ledger(budget, 0.0)
    stamp = time.strftime("%Y%m%d-%H%M%S")

    async def scored(rec: dict) -> dict:
        ledger.add(rec.get("cost") or 0)
        if rec.get("png"):
            rec.update(await recognize(client, ledger, Path(rec["png"])))
        write(rec)
        show(rec)
        return rec

    async def judged(a: dict, c: dict, repeat: Any) -> None:
        if a.get("png") and c.get("png"):
            verdict = await judge_pair(client, ledger, a, c, seed=hash((stamp, repeat)) & 0xFFFF)
            verdict["runs"] = {"A": a["run"], "C": c["run"]}
            verdict["recording"] = bool(record)
            write(verdict)
            print(f"judge #{repeat}: closer {verdict['closer']}, scores {verdict['score']}", flush=True)

    if record:
        a, c = await record_pair(work, f"{stamp}-rec", record)
        for rec in (a, c):
            rec["recording"] = True
            await scored(rec)
            shutil.copy(PAINT_DIR / f"{rec['run']}-{rec['arm']}-events.jsonl", record / f"events-{rec['arm']}.jsonl")
        await judged(a, c, "rec")
    else:
        for rep in range(1, repeats + 1):
            runs = {}
            for arm in (("A", "C") if rep % 2 else ("C", "A")):  # each arm goes first in turn
                rec = await paint_once(arm, 0, work, f"{stamp}-{rep}")
                rec["repeat"] = rep
                runs[arm] = await scored(rec)
            await judged(runs["A"], runs["C"], rep)
    print(f"spent ${ledger.spent:.2f}")


PAINT_ARMS = {"C": "Claude Code without nightskill", "A": "Claude Code with nightskill"}


def paint_summary() -> str:
    rows = [json.loads(x) for x in RESULTS.read_text().splitlines() if x.strip()] if RESULTS.exists() else []
    runs = [r for r in rows if r.get("kind") == "paint" and not r.get("recording")]
    judged = [r for r in rows if r.get("kind") == "paint-judge" and not r.get("recording")]
    lines = ["| Model, effort | Arm | Runs | Valid | Limit hit | Recognized | Judge: closer | Median judge score | Median time | "
             "Median cost | Median model turns | Median actions or tool calls |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    groups = [(m, arm, name) for m in sorted({(r.get("model"), r.get("effort")) for r in runs})
              for arm, name in PAINT_ARMS.items()]
    for model, arm, name in groups:
        rs = [r for r in runs if r["arm"] == arm and (r.get("model"), r.get("effort")) == model]
        if not rs:
            continue
        names = {r["run"] for r in rs}
        js = [j for j in judged if j.get("runs", {}).get(arm) in names]
        scores = [j["score"].get(arm) for j in js if isinstance(j.get("score", {}).get(arm), (int, float))]

        def med(k: str) -> float:
            return statistics.median(r.get(k) or 0 for r in rs)

        lines.append(
            f"| {model[0]}, {model[1]} | {name} | {len(rs)} | {sum(bool(r.get('valid')) for r in rs)}/{len(rs)} | "
            f"{sum(bool(r.get('limit_hit')) for r in rs)}/{len(rs)} | {sum(bool(r.get('recognized')) for r in rs)}/"
            f"{len(rs)} | {sum(j.get('closer') == arm for j in js)}/{len(js)} | "
            f"{statistics.median(scores) if scores else '-'} | {med('seconds'):.0f} s | ${med('cost'):.3f} | "
            f"{med('turns'):.0f} | {med('tool_calls'):.0f} |")
    return "\n".join(lines)


def make_photo(path: Path) -> None:
    """A sunset: a sky gradient, a sun off center and a dark ground, so a mirror or a rotation is easy to see."""
    from PIL import Image, ImageDraw

    w, h = PHOTO_SIZE
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(40 + 180 * t), int(30 + 70 * t), int(110 - 60 * t)))
    d.ellipse([170, 180, 330, 340], fill=(250, 200, 90))
    d.polygon([(0, 380), (260, 330), (520, 400), (800, 350), (800, 500), (0, 500)], fill=(25, 20, 35))
    img.save(path)


def check(photo: Path, out: Path, answer: str) -> tuple[bool, str]:
    from PIL import Image, ImageOps, ImageStat

    if not out.exists():
        return False, f"no {out.name} was exported"
    try:
        got = Image.open(out).convert("RGB")
    except Exception as exc:  # noqa: BLE001
        return False, f"{out.name} is not an image: {exc}"
    src = Image.open(photo).convert("RGB")
    want = (src.height // 2, src.width // 2)
    if abs(got.width - want[0]) > 2 or abs(got.height - want[1]) > 2:
        return False, f"{out.name} is {got.width}x{got.height}, not {want[0]}x{want[1]}"
    # Mirrored then rotated 90 degrees: clockwise or counterclockwise both count. Compared on the shape of the
    # picture (each image normalised to its own mean), so brightening does not change the comparison.
    small = (40, 64)
    g = [v - ImageStat.Stat(got.convert("L")).mean[0] for v in got.convert("L").resize(small).getdata()]
    best = 1e9
    for angle in (-90, 90):
        ref = ImageOps.mirror(src).rotate(angle, expand=True).convert("L")
        r = [v - ImageStat.Stat(ref).mean[0] for v in ref.resize(small).getdata()]
        best = min(best, sum(abs(a - b) for a, b in zip(g, r)) / len(g))
    if best > 12:
        return False, f"{out.name} is not the photo mirrored and rotated 90 degrees (mean difference {best:.1f})"
    if ImageStat.Stat(got.convert("L")).mean[0] <= ImageStat.Stat(src.convert("L")).mean[0] + 1:
        return False, f"{out.name} is not brighter than the photo"
    if not all(str(n) in answer for n in PHOTO_SIZE):
        return False, "the answer does not give the photo's size (800x500)"
    return True, ""


def stop_group(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=10)
    except Exception:  # noqa: BLE001
        bench.kill(proc)


def free_port(first: int) -> int:
    import socket

    for port in range(first, first + 200):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)):
                return port
    raise RuntimeError("no free port")


def kill_daemon(port: int, data: Path) -> None:
    """The daemon the tools started (it outlives the MCP server on purpose), and the GIMP it opened."""
    out = subprocess.run(["pgrep", "-f", f"daemon .*--port {port}"], capture_output=True, text=True).stdout.split()
    for pid in out:
        try:
            os.killpg(int(pid), signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            pass
    time.sleep(2)
    subprocess.run(["pkill", "-f", str(data)], capture_output=True)


async def run_once(arm: str, n: int, client: anthropic.AsyncAnthropic, ledger: bench.Ledger, work: Path) -> dict:
    folder = Path(tempfile.mkdtemp(prefix=f"gimp-{arm}-", dir=work))
    photo, out = folder / "sunset.png", folder / "sunset-edited.png"
    make_photo(photo)
    task = GimpTask(1, f"Open {photo} and tell me its size. Mirror it horizontally, rotate it 90 degrees, scale it "
                       f"to half its size, brighten it, and export it as {out}.")
    rec: dict[str, Any] = {"arm": arm, "task": task.id, "model": bench.MODEL, "effort": bench.EFFORT}
    xvfb = wm = gimp = None
    port = 0
    data = folder / "data"
    try:
        if arm == "A":
            port = free_port(7600 + 10 * n)
            data.mkdir()
            env = {**os.environ, "NIGHTSKILL_SANDBOX_URL": f"http://127.0.0.1:{port}", "NIGHTSKILL_POLICY": "off",
                   "NIGHTSKILL_DATA_DIR": str(data), "NIGHTSKILL_AUTO_UPDATE": "0"}
            from fastmcp import Client
            from fastmcp.client.transports import StdioTransport

            async with Client(StdioTransport(command=sys.executable, args=[str(SERVER)], env=env,
                                             cwd=str(SERVER.parent)), timeout=300) as mcp:
                tools = bench.mcp_tools(await mcp.list_tools())

                async def execute(block: Any) -> tuple[list[dict], bool]:
                    return bench.mcp_content(await mcp.call_tool(block.name, dict(block.input or {}),
                                                                 raise_on_error=False))

                rec.update(await bench.agent(task, client, ledger, tools, execute))
        else:
            display = f":{70 + n}"
            xvfb = subprocess.Popen(["Xvfb", display, "-screen", "0", f"{bench.SCREEN[0]}x{bench.SCREEN[1]}x24",
                                     "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(1)
            env = {**os.environ, "DISPLAY": display, "GIMP2_DIRECTORY": str(folder / "gimp-config")}
            wm = subprocess.Popen(["openbox"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            gimp = subprocess.Popen([GIMP, "--no-splash"], env=env, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, start_new_session=True)
            for _ in range(120):  # until its main window shows
                if subprocess.run(["xdotool", "search", "--onlyvisible", "--class", "gimp"], env=env,
                                  capture_output=True).stdout.strip():
                    break
                await asyncio.sleep(1)
            await asyncio.sleep(5)
            desk = bench.Desktop(display)

            async def execute(block: Any) -> tuple[list[dict], bool]:
                return await desk.run(block.name, dict(block.input or {})), False

            rec.update(await bench.agent(task, client, ledger, [{"type": "computer_toolset_20260801"}], execute))
        rec["success"], rec["why"] = check(photo, out, rec.get("answer", ""))
    except bench.BudgetSpent:
        raise
    except Exception as exc:  # noqa: BLE001 - a broken run is recorded, not fatal
        rec.setdefault("success", False)
        rec["why"] = f"harness error: {type(exc).__name__}: {str(exc)[:300]}"
    finally:
        if arm == "A" and port:
            kill_daemon(port, data)
        stop_group(gimp)
        bench.kill(wm)
        bench.kill(xvfb)
        shutil.rmtree(folder, ignore_errors=True)
    return rec


async def main(arms: list[str], repeats: int, budget: float, work: Path) -> None:
    client = anthropic.AsyncAnthropic()
    ledger = bench.Ledger(budget, 0.0)
    RESULTS.parent.mkdir(parents=True, exist_ok=True)

    async def arm_runs(arm: str, n: int) -> None:
        for rep in range(repeats):
            rec = await run_once(arm, n, client, ledger, work)
            rec["repeat"] = rep + 1
            with RESULTS.open("a") as f:
                f.write(json.dumps(rec) + "\n")
            print(f"[{ARMS[arm]}] #{rep + 1}: {'ok' if rec.get('success') else 'FAIL'} {rec.get('seconds')} s, "
                  f"${rec.get('cost')}, {rec.get('turns')} turns, {rec.get('tool_calls')} calls {rec.get('why') or ''}",
                  flush=True)

    await asyncio.gather(*(arm_runs(a, i) for i, a in enumerate(arms)))
    print(f"spent ${ledger.spent:.2f}")


def summary() -> str:
    runs = [json.loads(x) for x in RESULTS.read_text().splitlines() if x.strip()] if RESULTS.exists() else []
    runs = [r for r in runs if r.get("kind", "edit") == "edit"]
    lines = ["| Arm | Runs | Success | Median time | Median cost | Median model turns | Median tool calls |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for arm, name in ARMS.items():
        rs = [r for r in runs if r["arm"] == arm]
        if not rs:
            continue
        ok = sum(bool(r.get("success")) for r in rs)

        def med(k: str) -> float:
            return statistics.median(r.get(k) or 0 for r in rs)

        lines.append(f"| {name} | {len(rs)} | {ok}/{len(rs)} | {med('seconds'):.0f} s | ${med('cost'):.3f} | "
                     f"{med('turns'):.0f} | {med('tool_calls'):.0f} |")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--arms", default="A,C")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--budget", type=float, default=15.0, help="stop when the model calls cost this much (USD)")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--task", choices=["edit", "paint"], default="edit",
                    help="edit: the photo edit above; paint: The Starry Night from scratch on a blank canvas")
    ap.add_argument("--model", default=bench.MODEL, help="the model of both arms (default %(default)s)")
    ap.add_argument("--effort", default=bench.EFFORT, help="the effort of both arms (default %(default)s)")
    ap.add_argument("--record", type=Path, help="--task paint: one run of both arms at once, both screens recorded "
                                                "to this folder")
    a = ap.parse_args()
    bench.MODEL, bench.EFFORT = a.model, a.effort
    if a.model == JUDGE:
        ap.error(f"the judge is {JUDGE}: the arms need another model")
    if a.task == "paint":
        if a.summary:
            print(paint_summary())
        else:
            asyncio.run(paint_main(a.repeats, a.budget, Path(tempfile.mkdtemp(prefix="bench-paint-")), a.record))
    elif a.summary:
        print(summary())
    else:
        work = Path(tempfile.mkdtemp(prefix="bench-gimp-"))
        asyncio.run(main([x.strip().upper() for x in a.arms.split(",") if x.strip()], a.repeats, a.budget, work))
