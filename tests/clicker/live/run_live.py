"""Live end-to-end run: real screen, real mouse, real Claude Haiku, recorded to video.

Needs: Xvfb on DISPLAY (default :99), google-chrome, ffmpeg, and an Anthropic key in
ANTHROPIC_API_KEY. Run it as: python tests/clicker/live/run_live.py ai|fixed
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from site_server import serve  # noqa: E402

PORT = 8765
DISPLAY = os.environ.get("DISPLAY", ":99")
OUT = Path(os.environ.get("LIVE_OUT", HERE / "out"))
OUT.mkdir(parents=True, exist_ok=True)


def events() -> list[dict]:
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/events") as response:
        return json.loads(response.read())


def start_recording(path: Path) -> subprocess.Popen:
    return subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab", "-video_size", "1280x800",
         "-framerate", "10", "-i", DISPLAY, "-pix_fmt", "yuv420p", str(path)],
    )


def stop_recording(proc: subprocess.Popen) -> None:
    proc.terminate()  # SIGTERM lets ffmpeg write the moov atom, so the file plays
    proc.wait(timeout=20)


def main(mode: str) -> int:
    env = dict(os.environ)
    if mode in ("ai", "form", "web"):
        key = os.environ.get("ANTHROPIC_APP_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            print("no key: set ANTHROPIC_APP_API_KEY or ANTHROPIC_API_KEY")
            return 2
        env["ANTHROPIC_API_KEY"] = key
        env["DISPLAY"] = DISPLAY

    serve(PORT)
    start_page = "form.html" if mode == "form" else ""
    if mode == "web":
        url = sys.argv[2]
        task = sys.argv[3]
    start_url = url if mode == "web" else f"http://127.0.0.1:{PORT}/{start_page}"
    chrome = subprocess.Popen(
        ["google-chrome", "--no-sandbox", "--disable-gpu", "--no-first-run",
         f"--user-data-dir={OUT / 'chrome-profile'}", "--window-position=0,0",
         "--window-size=1280,800", start_url],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    time.sleep(5)  # let the window draw
    video = OUT / f"{mode}-run.mp4"
    recorder = start_recording(video)
    time.sleep(1)

    try:
        if mode == "web":
            result = subprocess.run(
                ["nightskill", "click", "ai", task, "--max-steps", "15", "--stop-file", str(OUT / "stop-web")],
                env=env, capture_output=True, text=True, timeout=900,
            )
            print(result.stdout)
            print(result.stderr[-2000:] if result.stderr else "")
        elif mode == "form":
            task = ("On the form page, type the name Ada into the Name field, "
                    "then click the Submit button.")
            result = subprocess.run(
                [sys.executable, "-m", "nightskill.clicker.cli", "ai", task,
                 "--max-steps", "12", "--stop-file", str(OUT / "stop-form")],
                env=env, capture_output=True, text=True, timeout=900,
            )
            print(result.stdout)
            if result.returncode not in (0, 1):
                print(result.stderr)
        elif mode == "ai":
            task = ("On the test page, press the Count button three times. "
                    "After the counter reaches 3, press the Next button.")
            result = subprocess.run(
                [sys.executable, "-m", "nightskill.clicker.cli", "ai", task,
                 "--max-steps", "15", "--stop-file", str(OUT / "stop-ai")],
                env=env, capture_output=True, text=True, timeout=900,
            )
            print(result.stdout)
            if result.returncode not in (0, 1):
                print(result.stderr)
        else:
            result = subprocess.run(
                [sys.executable, "-m", "nightskill.clicker.cli", "fixed", "--interval", "0.5", "--count", "3", "--x", "131", "--y", "424"],
                env=env, capture_output=True, text=True, timeout=120,
            )
            print(result.stdout, result.stderr)
        time.sleep(2)
    finally:
        stop_recording(recorder)
        chrome.terminate()

    seen = events()
    print("page events:", seen)
    counts = [e for e in seen if e["kind"] == "count"]
    nexts = [e for e in seen if e["kind"] == "next"]
    submits = [e for e in seen if e["kind"] == "submit"]
    if mode == "web":
        print("web run: see the step log above; the pass check is the status line")
        passed = result.returncode == 0 and "finished: done" in result.stdout
    elif mode == "form":
        passed = submits == [{"kind": "submit", "value": "Ada"}]
    elif mode == "ai":
        passed = [e["value"] for e in counts][-3:] == ["1", "2", "3"] and len(nexts) == 1
    else:
        passed = len(counts) == 3
    print("PASS" if passed else "FAIL", f"video: {video}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "ai"))
