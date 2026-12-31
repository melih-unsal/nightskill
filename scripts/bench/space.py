"""From a hobby rocket to space, in the simulator OpenRocket: Claude Code with the tools nightskill learned, or with a screen.

    python scripts/bench/space.py --arm tools --server outputs/openrocket/mcp_server/server.py --design two-stage.ork --out run1
    python scripts/bench/space.py --arm screen --design two-stage.ork --out run2

Both arms get the same design, the same words, the same model, the same time and the same limit in dollars. The design that is
open at the end is saved and flown once more by judge.java, which nobody can talk to: it reads the file, checks the rules and
says how high the rocket flies. What is written to --out: events.jsonl (every call and answer), run.mp4 (the screen),
final.ork, last.png and result.json. The key is read from ANTHROPIC_API_KEY.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import httpx

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
JAR = Path("/opt/openrocket/OpenRocket-24.12.jar")
SAVED = "simple-rocket.ork"  # what the app's launch command calls its copy of the design
PRICE = {"input": 0.10, "output": 0.50, "cache_read": 0.01, "cache_write": 0.125}  # claude-haiku-5-5, USD per million tokens
OFF = ["Bash", "Write", "Edit", "NotebookEdit", "WebFetch", "WebSearch", "Read", "Glob", "Grep", "Agent", "Task"]

PROMPT = """OpenRocket, a rocket flight simulator, is open. Its design "Two stage rocket" has two stages with a motor in each: the \
Booster, and the Sustainer on top of it. Today it flies to about 2 km.

Goal: get this rocket to space. Simulation 1 has to show an apogee of at least 100,000 m.

Rules:
- Two stages with one motor each, from the app's own list of real motors. The motors that are in it now are far too small.
- A motor has to fit into its tube: the inner diameter of the tube at least the diameter of the motor, and the tube at least \
10 cm longer than the motor, for the parachute.
- Walls at least 0.1 cm thick, fins at least 0.3 cm thick, at least 3 fins on each stage. Remove no part. Override no mass, \
center of gravity or drag.
- Leave the launch conditions of Simulation 1 as they are.

You have {minutes} minutes. Think like a rocket engineer: thrust and mass, a slim body, fins that keep the rocket straight also at \
several times the speed of sound, and when the upper motor lights. After each flight say in one short sentence what you learned. \
Keep what helps, undo what does not, and go on until you reach the goal or the time is over.

What counts is the design that is open in the app at the end. When you are done, say its apogee."""

GO_ON = """{apogee}The goal is 100,000 m, and you have {minutes} minutes left. Go on: look at what \
limits the flight now, and change it."""


def launch_of(server: Path, design: Path) -> dict[str, Any]:
    """The app as the learned server starts it, with this design in place of its own."""
    import ast
    import re

    app = json.loads(ast.literal_eval(re.search(r"^APP = json\.loads\((.+)\)\s*$", server.read_text(), re.M)[1]))
    app["launch"] = re.sub(r'cp -n "[^"]+"', f'cp -n "{design}"', app["launch"])
    assert str(design) in app["launch"]
    return app


class Desk:
    """The app on a private desktop of its own, filmed."""

    def __init__(self, port: int, app: dict[str, Any], out: Path) -> None:
        self.http, self.out = httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=120), out
        self.data = out / "data"
        env = {k: v for k, v in os.environ.items() if not k.endswith("API_KEY")} | {"NIGHTSKILL_DATA_DIR": str(self.data), "PYTHONPATH": str(ROOT)}
        self.daemon = subprocess.Popen([sys.executable, "-m", "nightskill", "daemon", "--private", "--port", str(port), "--slot", str(port % 97 + 110)],
                                       env=env, stdout=(out / "daemon.log").open("w"), stderr=subprocess.STDOUT)
        for _ in range(120):
            try:
                self.display = self.http.get("/health").json()["display"]
                break
            except httpx.HTTPError:
                time.sleep(0.5)
        self.http.post("/launch", json={"app": app}).raise_for_status()
        for _ in range(60):
            if self.http.get("/snapshot").json().get("windows"):
                break
            time.sleep(0.5)
        self.film = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "x11grab", "-framerate", "10", "-video_size", "1280x800",
                                      "-i", self.display, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                                      str(out / "run.mp4")], stdin=subprocess.PIPE)
        self.started = time.time()

    def save(self) -> tuple[Path | None, bool]:
        """The design as it is now, saved with the app's own Save, and whether the app wrote it."""
        (self.out / "last.png").write_bytes(self.http.get("/screenshot").content)
        found = next(self.data.rglob(SAVED), None)
        if found is None:
            return None, False
        was = found.stat().st_mtime_ns
        for _ in range(3):
            # With the mouse, as after a closed window the app may not hear the keyboard.
            for name, role in (("File", "menu"), ("Save", "menu item")):
                self.http.post("/act", json={"kind": "click", "selector": {"role": role, "name": name}})
                time.sleep(0.4)
            if "Save options" in (self.http.get("/snapshot").json().get("windows") or []):  # it asks once after a flight
                self.http.post("/act", json={"kind": "click", "selector": {"role": "push button", "name": "OK"}})
            for _ in range(8):
                time.sleep(0.5)
                if found.stat().st_mtime_ns != was:
                    time.sleep(1)
                    return Path(shutil.copy(found, self.out / "final.ork")), True
            self.http.post("/act", json={"kind": "key", "keys": "Escape"})  # a menu or a window that is still open
        return Path(shutil.copy(found, self.out / "final.ork")), False

    def close(self) -> None:
        self.film.send_signal(signal.SIGINT)
        self.film.wait(timeout=30)
        self.http.post("/close")
        self.daemon.terminate()
        self.daemon.wait(timeout=20)
        shutil.rmtree(self.data, ignore_errors=True)


def judge(design: Path, start: Path) -> dict[str, Any]:
    """The altitude and the rules, from the files alone."""
    now, was = fly(design), fly(Path(shutil.copy(start, design.parent / "start.ork")))
    if "error" not in now and now["conditions"] != was["conditions"]:
        now["broken_rules"].append(f"the launch conditions were {was['conditions']}")
    if "error" not in now and now["parts"] < was["parts"]:
        now["broken_rules"].append("a part was removed")
    return now


def fly(design: Path) -> dict[str, Any]:
    env = os.environ | {"HOME": str(design.parent)}
    made = design.parent / "judge"
    made.mkdir(exist_ok=True)
    subprocess.run(["javac", "-nowarn", "-d", str(made), "-cp", str(JAR), str(HERE / "SpaceJudge.java")], env=env, capture_output=True, timeout=60)
    ran = subprocess.run(["xvfb-run", "-a", "java", f"-Duser.home={design.parent}", "-cp", f"{JAR}:{made}", "SpaceJudge", str(design)],
                         env=env, capture_output=True, text=True, timeout=120)
    line = next((x for x in ran.stdout.splitlines() if x.startswith("JUDGE ")), None)
    shutil.rmtree(made, ignore_errors=True)
    return json.loads(line[6:]) if line else {"error": (ran.stderr or ran.stdout)[-400:]}


def cost_of(u: dict[str, Any]) -> float:
    n = {k: u.get(v) or 0 for k, v in (("input", "input_tokens"), ("output", "output_tokens"), ("cache_read", "cache_read_input_tokens"),
                                       ("cache_write", "cache_creation_input_tokens"))}
    hour = (u.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0  # these cost twice the input
    big = 5 if n["input"] + n["cache_read"] + n["cache_write"] > 100_000 else 1
    return big * (sum(n[k] * PRICE[k] for k in n) + hour * (2 * PRICE["input"] - PRICE["cache_write"])) / 1e6


def main(a: argparse.Namespace) -> None:
    out, server, design = Path(a.out).resolve(), Path(a.server).resolve(), Path(a.design).resolve()
    if (out / "events.jsonl").exists():
        sys.exit(f"{out} has a run already: every run gets its own folder")
    out.mkdir(parents=True, exist_ok=True)
    desk = Desk(a.port, launch_of(server, design), out)
    if a.arm == "tools":
        mcp = {"command": sys.executable, "args": [str(server)], "env": {
            "NIGHTSKILL_SANDBOX_URL": f"http://127.0.0.1:{a.port}", "NIGHTSKILL_POLICY": "off", "NIGHTSKILL_DATA_DIR": str(desk.data),
            "NIGHTSKILL_AUTO_UPDATE": "0", "PYTHONPATH": str(ROOT)}}
    else:
        mcp = {"command": sys.executable, "args": [str(HERE / "screen_mcp.py")], "env": {"SCREEN_DISPLAY": desk.display}}
    name = "openrocket" if a.arm == "tools" else "screen"
    home = out / "claude"
    home.mkdir()
    (out / "mcp.json").write_text(json.dumps({"mcpServers": {name: mcp}}))
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")} | {"CLAUDE_CONFIG_DIR": str(home), "DISABLE_AUTOUPDATER": "1",
                                                                                "MCP_TOOL_TIMEOUT": "180000"}
    spent: dict[str, float] = {}
    calls: dict[str, int] = {}
    said, why, rounds, session = "", "", 0, ""
    began = time.time()
    left = lambda: a.minutes * 60 - (time.time() - began)  # noqa: E731
    log = (out / "events.jsonl").open("w", encoding="utf-8")
    ask = PROMPT.format(minutes=a.minutes)
    while not why:
        rounds += 1
        cmd = [os.environ.get("BENCH_CLAUDE", "claude"), "-p", ask, "--output-format", "stream-json", "--verbose",
               "--max-budget-usd", f"{max(0.01, a.budget - sum(spent.values())):.3f}", "--model", a.model, "--effort", a.effort,
               "--strict-mcp-config", "--mcp-config", str(out / "mcp.json"), "--tools", "", "--disallowedTools", *OFF,
               "--allowedTools", f"mcp__{name}", *(["--resume", session] if session else [])]
        proc = subprocess.Popen(cmd, cwd=home, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=(out / "claude.err").open("a"),
                                text=True, start_new_session=True)
        clock = threading.Timer(max(1, left()), os.killpg, (proc.pid, signal.SIGTERM))
        clock.start()
        end: dict[str, Any] = {}
        for line in proc.stdout or []:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            t = round(time.time() - desk.started, 1)
            if d.get("type") == "result":
                end = d
            session = d.get("session_id") or session
            for b in (d.get("message") or {}).get("content") or [] if d.get("type") in ("assistant", "user") else []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "text" and d["type"] == "assistant":
                    said = b["text"]
                    log.write(json.dumps({"t": t, "said": said}) + "\n")
                elif b.get("type") == "tool_use":
                    tool = b["name"].split("__", 2)[-1]
                    calls[tool] = calls.get(tool, 0) + 1
                    log.write(json.dumps({"t": t, "call": tool, "input": b.get("input"), "id": b["id"]}) + "\n")
                elif b.get("type") == "tool_result":
                    parts = b.get("content")
                    text = parts if isinstance(parts, str) else " ".join(p.get("text") or "(image)" for p in parts or [])
                    log.write(json.dumps({"t": t, "answer": text[:3000], "error": bool(b.get("is_error")), "id": b.get("tool_use_id")}) + "\n")
            if d.get("type") == "assistant" and (m := d["message"]).get("usage"):
                spent[m["id"]] = cost_of(m["usage"])
            log.flush()
        proc.wait()
        clock.cancel()
        if left() < 5:
            why = "the time was over"
        elif end.get("subtype") == "error_max_budget_usd" or sum(spent.values()) > a.budget - 0.01:
            why = "the money was over"
        elif end.get("is_error") or not end:
            why = f"an error: {str(end.get('result'))[:200]}"
        else:
            # It says that it is done. Both sides hear the same then: how high the design flies, by the judge, and to go on.
            draft, wrote = desk.save()
            seen = judge(draft, design) if draft and wrote else {}
            log.write(json.dumps({"t": round(time.time() - desk.started, 1), "stopped": rounds, "judge": seen}) + "\n")
            if seen.get("apogee_m", 0) >= 100_000 and not seen.get("broken_rules"):
                why = "the goal is reached"
            elif left() < 45:
                why = "the time was over"
            ask = GO_ON.format(apogee=f"The apogee of Simulation 1 is {seen['apogee_m']:,} m. " if "apogee_m" in seen else "", minutes=round(left() / 60, 1))
            if seen.get("broken_rules"):
                ask += " These rules are broken: " + "; ".join(seen["broken_rules"]) + "."
    log.close()
    seconds = round(time.time() - began)
    final, saved = desk.save()
    desk.close()
    shutil.rmtree(home, ignore_errors=True)
    result = {"arm": a.arm, "model": a.model, "effort": a.effort, "minutes": a.minutes, "end": why, "seconds": seconds, "rounds": rounds,
              "cost_usd": round(sum(spent.values()), 4), "model_calls": len(spent), "tool_calls": sum(calls.values()),
              "calls": calls, "says": said[-1500:], "saved": saved, "judge": judge(final, design) if final else {"error": "no design was found"}}
    (out / "result.json").write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--arm", choices=["tools", "screen"], required=True)
    p.add_argument("--server", default=str(ROOT / "outputs/openrocket/mcp_server/server.py"))
    p.add_argument("--design", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--port", type=int, default=7301)
    p.add_argument("--model", default="claude-haiku-5-5")
    p.add_argument("--effort", default="medium")
    p.add_argument("--minutes", type=int, default=25)
    p.add_argument("--budget", type=float, default=0.4)
    main(p.parse_args())
