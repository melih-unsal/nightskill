"""Drives the real apps of a Windows computer through nightskill's daemon and its UI Automation driver. No model.

    python scripts/windows/real_apps.py --out shots

For each app that is there (Notepad, Calculator, Paint) it opens it, reads its controls, clicks, types and checks what the
app shows afterwards. The screenshots and what was read go to --out. It ends with 1 when a check fails or no app was there.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx

PORT = 7101
TEXT = "Written by nightskill: 3 + 4 = 7, \u015feker \u20ac"


class App:
    def __init__(self, c: httpx.Client, out: Path, spec: dict[str, Any]) -> None:
        self.c, self.out, self.name, self.shots, self.done = c, out, spec["name"], 0, []
        self.app = {"kind": "desktop", "platform": "windows", **spec}
        self._post("/launch", {"app": self.app, "fresh": True})
        self.shot("open")

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        r = self.c.post(path, json=body)
        if r.status_code != 200:
            raise AssertionError(f"{path}: {r.status_code} {r.text[:300]}")
        return r.json()

    def read(self) -> dict[str, Any]:
        return self.c.get("/snapshot").json()

    def named(self, *roles: str) -> list[str]:
        return [e["name"] for e in self.read()["elements"] if e["role"] in roles]

    def act(self, kind: str, role: str = "", name: str = "", **kw: Any) -> None:
        said = self._post("/act", {"kind": kind, **({"selector": {"role": role, "name": name}} if role else {}), **kw})
        if not said["ok"]:
            raise AssertionError(f"{kind} {role} {name!r}: {said['error']}")
        time.sleep(0.5)

    def shot(self, what: str) -> None:
        self.shots += 1
        (self.out / f"{self.name}-{self.shots}-{what}.png").write_bytes(self.c.get("/screenshot").content)
        (self.out / f"{self.name}-{self.shots}-{what}.json").write_text(json.dumps(self.read(), indent=1), encoding="utf-8")

    def check(self, what: str, ok: bool, saw: Any = "") -> None:
        self.shot("check")
        if not ok:
            raise AssertionError(f"{what}: the app shows {str(saw)[:600]}")
        self.done.append(what)
        print(f"  ok   {what}")


    def value(self, role: str, name: str) -> str:
        return next((e["value"] or "" for e in self.read()["elements"] if (e["role"], e["name"]) == (role, name)), "")

    def states(self, role: str, name: str) -> list[str]:
        return next((e["states"] for e in self.read()["elements"] if (e["role"], e["name"]) == (role, name)), ["not there"])


def notepad(c: httpx.Client, out: Path) -> App:
    app = App(c, out, {"name": "notepad", "launch": "notepad.exe", "process": ["notepad.exe"]})
    page = ("text", "Text Editor")
    app.act("type", *page, text=TEXT)
    app.check("the text that was typed is in the document", app.value(*page) == TEXT, app.value(*page))
    app.act("click", "menu", "Edit")
    items = app.named("menu item")
    app.check("the Edit menu opens and lists its items", {"Undo", "Paste", "Select All"} <= set(items), items)
    app.act("click", "menu item", "Replace...")
    app.act("type", "text", "Find what:", text="nightskill", clear=True)
    app.act("type", "text", "Replace with:", text="a tool", clear=True)
    app.act("click", "push button", "Replace All")
    want = TEXT.replace("nightskill", "a tool")
    app.check("Replace All in the dialog changed the document", app.value(*page) == want, app.value(*page))
    app.act("click", "push button", "Cancel")
    app.act("type", *page, text="", clear=True)
    app.check("the document is empty again", app.value(*page) == "", app.value(*page))
    return app


def calculator(c: httpx.Client, out: Path) -> App:
    app = App(c, out, {"name": "calculator", "launch": "start calc.exe", "process": ["CalculatorApp.exe", "calc.exe", "win32calc.exe"],
                       "window_title": "^Calculator$"})
    for key in ("1", "2", "Add", "3", "4", "Equals"):
        app.act("click", "push button", key)
    app.check("12 + 34 with the buttons is 46", "46" in app.read()["texts"], app.read()["texts"])
    app.act("click", "menu", "View")
    app.act("click", "menu item", "Scientific")
    app.check("View > Scientific shows more buttons", "Sine" in app.named("push button"), app.named("push button"))
    app.act("click", "menu", "View")
    app.act("click", "menu item", "Standard")
    # The same as a learned tool does it: its steps, run by the runtime that every generated server has.
    os.environ["NIGHTSKILL_SANDBOX_URL"] = str(c.base_url)
    from nightskill.generation.specs import ToolSpec
    from nightskill.runtime import ns_runtime

    press = [{"op": "click", "role": "push button", "name": n} for n in ("Clear", "{a}", "Multiply", "{b}", "Equals")]
    tool = ToolSpec.model_validate({"name": "calculator_multiply", "description": "Multiplies two digits.", "returns": "the result",
                                    "params": [{"name": n, "type": "string", "description": "a digit"} for n in ("a", "b")],
                                    "steps": [*press, {"op": "read", "source": "texts"}], "tests": []})
    said = str(ns_runtime.call_tool(app.app, tool.model_dump(), {"a": "7", "b": "8"})["result"])
    app.check("a tool spec with 7 and 8 answers 56", "56" in said, said)
    return app


def paint(c: httpx.Client, out: Path) -> App:
    app = App(c, out, {"name": "paint", "launch": "start mspaint.exe", "process": ["mspaint.exe"]})
    app.act("click", "page tab", "View")
    boxes = app.named("check box")
    app.check("the View tab shows its check boxes", {"Rulers", "Gridlines"} <= set(boxes), boxes)
    before = app.states("check box", "Gridlines")
    app.act("click", "check box", "Gridlines")
    app.check("a click turns the gridlines on", "checked" not in before and "checked" in app.states("check box", "Gridlines"),
              app.states("check box", "Gridlines"))
    return app


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="shots")
    out = Path(parser.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
    log = (out / "daemon.log").open("w")
    daemon = subprocess.Popen([sys.executable, "-m", "nightskill", "daemon", "--port", str(PORT)], env=env, stdout=log, stderr=subprocess.STDOUT)
    failed, worked = [], []
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{PORT}", timeout=90) as c:
            for _ in range(60):
                try:
                    print("daemon:", c.get("/health").json())
                    break
                except httpx.HTTPError:
                    time.sleep(1)
            for look in (notepad, calculator, paint):
                print(look.__name__)
                try:
                    app = look(c, out)
                    worked.append(f"{look.__name__} ({len(app.done)} checks)")
                except Exception as exc:  # noqa: BLE001 - the next app is still looked at
                    failed.append(look.__name__)
                    print(f"  FAILED {exc}")
                    s = c.get("/snapshot").json()
                    print("  windows:", s.get("windows"), "controls:", [(e["role"], e["name"], e["value"], e["states"]) for e in s.get("elements", [])][:90])
                    (out / f"{look.__name__}-failed.png").write_bytes(c.get("/screenshot").content)
                finally:
                    c.post("/close")
    finally:
        daemon.terminate()
        log.close()
    print(f"\nworked: {worked}, failed: {failed}")
    return 1 if failed or not worked else 0


if __name__ == "__main__":
    sys.exit(main())
