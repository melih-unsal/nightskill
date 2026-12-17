"""Record the CAPTCHA solver on real pages, as an mp4 for the README.

    ANTHROPIC_API_KEY=... python scripts/record_captcha_demo.py --out docs/captcha/captcha-solver.mp4

Scenes, each a fresh browser recording:
  1. the CAPTCHA lab gate (nightskill/demo/captcha_lab.py): the server checks the answer, a right one opens /members;
  2. the lab sign up form: the code goes into its field, the form is left to the agent;
  3. https://nopecha.com/demo/textcaptcha: real text CAPTCHAs of many styles (that page checks no answers).
A caption bar on the page says what the solver does; a red dot shows the mouse. Needs ffmpeg.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CAPTION_JS = """(text) => {
  let bar = document.getElementById('__ns_caption');
  if (!bar) {
    bar = document.createElement('div'); bar.id = '__ns_caption';
    bar.style.cssText = 'position:fixed;left:0;right:0;bottom:0;z-index:2147483646;pointer-events:none;padding:12px 18px;' +
      'font:600 17px system-ui,sans-serif;color:#fff;background:linear-gradient(90deg,rgba(76,29,149,.95),rgba(15,23,42,.95));' +
      'border-top:2px solid #a78bfa';
    document.documentElement.appendChild(bar);
  }
  bar.textContent = text;
}"""


async def caption(drv: Any, text: str, hold: float = 0.0) -> None:
    print("  >", text)
    for frame in [drv.page.main_frame]:
        try:
            await frame.evaluate(CAPTION_JS, text)
        except Exception:  # noqa: BLE001 - the page is navigating
            pass
    if hold:
        await asyncio.sleep(hold)


def describe(phase: str, d: dict[str, Any]) -> str | None:
    if phase == "found":
        return f"Found {d['count']} CAPTCHA(s) on the page ({d['kinds']}): no model call needed to find them"
    if phase == "answer":
        sent = "and submitted it" if d.get("submitted") else "into its field, not submitted (the rest of the page is the agent's)"
        return f"Vision model read \"{d['text']}\" (try {d['attempt']}), typed it {sent}"
    if phase == "tick":
        return f"Ticking the {d['kind']} box like a person"
    if phase == "pick":
        return f"Puzzle \"{d.get('prompt', '')}\": clicking tiles {d.get('tiles', '')}"
    if phase == "done":
        return f"Done: {d['solved']} of {d['tried']} answered, {d['calls']} model calls, ${d['cost_usd']:.4f}"
    return None


async def scene(url: str, video_dir: Path, title: str, *, limit: int = 6, after: float = 3.0) -> dict[str, Any]:
    from nightskill.agents.captcha import Solver
    from nightskill.drivers.browser import BrowserDriver
    from nightskill.models.llm import CallContext

    drv = BrowserDriver(headless=True, record_video_dir=str(video_dir))
    await drv.launch({"name": "captcha-demo", "kind": "web", "url": url})
    try:
        await caption(drv, title, hold=2.5)

        async def on_event(phase: str, data: dict[str, Any]) -> None:
            text = describe(phase, data)
            if text:
                await caption(drv, text, hold=1.2)

        res = await Solver(drv, CallContext(role="captcha", persist=False), limit=limit, on_event=on_event).solve_page(url)
        await drv.settle()
        title_now = await drv.page.title()
        await caption(drv, f"Now on \"{title_now}\" ({drv.page.url.split('//', 1)[-1]})", hold=after)
        res["final_url"], res["final_title"] = drv.page.url, title_now
        return res
    finally:
        await drv.close()


def to_mp4(webms: list[Path], out: Path, speed: float) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for i, w in enumerate(webms):
            part = Path(tmp) / f"part{i}.mp4"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(w), "-vf", f"setpts=PTS/{speed},fps=25,format=yuv420p",
                            "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "26", str(part)], check=True)
            parts.append(part)
        listing = Path(tmp) / "list.txt"
        listing.write_text("".join(f"file '{p}'\n" for p in parts))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy",
                        "-movflags", "+faststart", str(out)], check=True)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs/captcha/captcha-solver.mp4"))
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--nopecha", type=int, default=8, help="text CAPTCHAs to answer on the nopecha demo (0 skips it)")
    a = ap.parse_args()
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is needed")
    from nightskill.demo.captcha_lab import serve

    srv, lab = serve(0)
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    work = Path(tempfile.mkdtemp(prefix="captcha-demo-"))
    scenes = [(f"{base}/", "Scene 1: a members area behind a text CAPTCHA. The server checks the answer.", 6),
              (f"{base}/signup", "Scene 2: a sign up form with a security code among other fields.", 6)]
    if a.nopecha:
        scenes.append(("https://nopecha.com/demo/textcaptcha",
                       "Scene 3: nopecha.com demo, real text CAPTCHAs of many styles (this page checks no answers).", a.nopecha))
    results, webms = [], []
    for i, (url, title, limit) in enumerate(scenes):
        d = work / f"scene{i}"
        print(title)
        res = await scene(url, d, title, limit=limit)
        results.append({"url": url, **{k: v for k, v in res.items() if k != "results"},
                        "answers": [(r.get("status"), r.get("text"), r.get("tries")) for r in res.get("results", [])]})
        webms += sorted(d.glob("*.webm"))
    srv.shutdown()
    results.append({"lab_server_checks": lab.log})
    to_mp4(webms, Path(a.out), a.speed)
    Path(a.out).with_suffix(".json").write_text(json.dumps(results, indent=1, default=str))
    print(json.dumps(results, indent=1, default=str))
    print("wrote", a.out)


if __name__ == "__main__":
    asyncio.run(main())
