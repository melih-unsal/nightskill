"""The desktop sandbox image ships nightskill/drivers and nightskill/sandbox only (docker/desktop/Dockerfile).
The browser driver and the daemon must work there: no import of the rest of nightskill on their way."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CODE = r"""
import asyncio, nightskill
assert nightskill.__file__.startswith(IMAGE), nightskill.__file__
import nightskill.sandbox.daemon
from nightskill.drivers.base import Action
from nightskill.drivers.browser import BrowserDriver

async def main():
    d = BrowserDriver(headless=True, profile_dir="", cdp_url="")
    await d.launch({"name": "x", "kind": "web", "url": "about:blank"})
    await d.page.set_content("<h1>Sign in</h1><input type=email placeholder=Email><input type=password>"
                             "<button onclick=\"r.textContent=confirm('Save this line?')?'saved':'kept'\">Save</button>"
                             "<button onclick=\"q.textContent=confirm('Log off now?')?'out':'in'\">Off</button><p id=r></p><p id=q></p>")
    await d.act(Action(kind="click", selector={"role": "button", "name": "Save"}))
    await d.act(Action(kind="click", selector={"role": "button", "name": "Off"}))
    print(d.human_mouse, await d.page.text_content("#r"), await d.page.text_content("#q"),
          (await d.page_op("login_state"))["stage"])
    await d.close()

asyncio.run(main())
"""


def test_the_browser_driver_runs_with_only_what_the_sandbox_image_has(tmp_path: Path, chromium: None) -> None:
    image = tmp_path / "opt"
    (image / "nightskill").mkdir(parents=True)
    shutil.copy(ROOT / "nightskill" / "__init__.py", image / "nightskill")
    for part in ("drivers", "sandbox"):
        shutil.copytree(ROOT / "nightskill" / part, image / "nightskill" / part)
    env = {**os.environ, "PYTHONPATH": str(image)}
    r = subprocess.run([sys.executable, "-c", f"IMAGE = {str(image)!r}\n" + CODE], cwd=image, env=env,
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    assert r.stdout.strip().splitlines()[-1] == "auto saved in login"
