"""Live test of nightskill's pipeline entry point, with recording.

Real Chromium (headed, on the virtual screen), nightskill's BrowserDriver, run_screen_task
with the screen_agent role (Claude Haiku through nightskill's model layer). Needs DISPLAY,
ffmpeg and ANTHROPIC_API_KEY. Run: python tests/clicker/live/run_pipeline.py
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from site_server import serve  # noqa: E402

from nightskill.clicker.pipeline import run_screen_task  # noqa: E402
from nightskill.drivers.browser import BrowserDriver  # noqa: E402
from nightskill.models.llm import CallContext  # noqa: E402

PORT = 8765
DISPLAY = os.environ.get("DISPLAY", ":99")
OUT = HERE / "out"
OUT.mkdir(parents=True, exist_ok=True)

TASK = "On the test page, press the Count button three times. After the counter reaches 3, press the Next button."
# Optional: run the same pipeline on another page, e.g. LIVE_URL=https://github.com/... LIVE_TASK="Click the Issues tab."
URL = os.environ.get("LIVE_URL", "")
TASK = os.environ.get("LIVE_TASK", TASK)


def events() -> list[dict]:
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/events") as response:
        return json.loads(response.read())


async def main() -> int:
    serve(PORT)
    driver = BrowserDriver(screen=(1280, 800))
    await driver.launch({"name": "clicker-test-page", "kind": "web", "url": URL or f"http://127.0.0.1:{PORT}/"})
    await asyncio.sleep(2)
    video = OUT / ("pipeline-web-run.mp4" if URL else "pipeline-run.mp4")
    recorder = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab", "-video_size", "1280x800",
         "-framerate", "10", "-i", DISPLAY, "-pix_fmt", "yuv420p", str(video)])
    await asyncio.sleep(1)

    ctx = CallContext(role="screen_agent", run_id="live-pipeline", agent_id="live-agent",
                      group_id="live-group", tags=["live"], persist=False)

    def show(update: dict) -> None:
        for line in update.get("history", [])[-1:]:
            print(f"  {line}", flush=True)

    try:
        result = await run_screen_task(driver, TASK, ctx=ctx, max_steps=15, on_update=show)
    finally:
        await asyncio.sleep(2)
        recorder.terminate()
        recorder.wait(timeout=20)
        await driver.close()

    print(f"status: {result['status']} after {result['steps']} step(s) {result['error']}")
    if URL:
        # Any terminal status is a clean end. Only "done" means the goal was reached.
        passed = result["status"] in {"done", "stuck", "max_steps", "needs_human", "gave_up"}
        print(f"web page run: ended as {result['status']}; no page log to check")
    else:
        seen = events()
        print("page events:", seen)
        counts = [e["value"] for e in seen if e["kind"] == "count"]
        nexts = [e for e in seen if e["kind"] == "next"]
        passed = counts[-3:] == ["1", "2", "3"] and len(nexts) == 1 and result["status"] == "done"
    print("PASS" if passed else "FAIL", f"video: {video}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
