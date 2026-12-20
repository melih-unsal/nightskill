"""One desktop task, timed: an agent edits a photo in GIMP with nightskill's tools, and with computer use.

    ANTHROPIC_API_KEY=... python scripts/bench/gimp.py --arms A,C --repeats 3
    python scripts/bench/gimp.py --summary

The task is the one in the README's video: open a photo and say its size, mirror it, rotate it 90 degrees, scale it
to half, brighten it and export it. Both arms get the same model, effort, system prompt and task text, and the same
agent loop as scripts/bench/run.py. A run passes when the exported file is the photo mirrored, rotated and scaled
to half (compared pixel by pixel), brighter than the photo, and the answer names its size.

  A  nightskill: the MCP server in outputs/gimp-2-10, as shipped. Its first tool call starts GIMP on a private
     display (counted in the time); every run starts from a new nightskill data folder and a new GIMP
  C  computer use (computer_toolset_20260801): GIMP already open on a 1280x800 display with a window manager
     (its start is not counted), screenshots, xdotool for the mouse and keyboard

Needs: GIMP 2.10, Xvfb, openbox, xdotool. Results go to scripts/bench/results/gimp.jsonl (not kept in git).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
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
    a = ap.parse_args()
    if a.summary:
        print(summary())
    else:
        work = Path(tempfile.mkdtemp(prefix="bench-gimp-"))
        asyncio.run(main([x.strip().upper() for x in a.arms.split(",") if x.strip()], a.repeats, a.budget, work))
