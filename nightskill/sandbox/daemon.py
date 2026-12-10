"""Sandbox slot daemon. Runs inside the desktop container, one process per X display.

It owns the real driver for the app running on its display and exposes it
over HTTP: /launch, /snapshot, /act, /screenshot, /reset, /health.
The worker reaches it through `RemoteDriver`; generated MCP servers do too.

Usage: python -m nightskill.sandbox.daemon --slot 1 --port 7001
"""

from __future__ import annotations

import argparse
import asyncio
import os
import time
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from nightskill.drivers.base import Action, ActionResult, Snapshot, UIDriver


class LaunchBody(BaseModel):
    app: dict[str, Any]


class ResetBody(BaseModel):
    hard: bool = False


def _screen() -> tuple[int, int]:
    w, h = os.environ.get("SCREEN", "1280x800").split("x")
    return int(w), int(h)


def create_app(slot: int) -> FastAPI:
    api = FastAPI(title=f"nightskill sandbox slot {slot}")
    state: dict[str, Any] = {"driver": None, "app": None, "started": time.time(), "actions": 0}
    lock = asyncio.Lock()

    def make_driver(app: dict[str, Any]) -> UIDriver:
        if app.get("kind") == "web" or app.get("driver") == "browser":
            from nightskill.drivers.browser import BrowserDriver

            return BrowserDriver(screen=_screen())
        from nightskill.drivers.atspi import LinuxAtspiDriver

        return LinuxAtspiDriver()

    def driver() -> UIDriver:
        if state["driver"] is None:
            raise HTTPException(409, "no app launched in this slot, call /launch first")
        return state["driver"]

    @api.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "ok": True,
            "slot": slot,
            "display": os.environ.get("DISPLAY"),
            "app": (state["app"] or {}).get("name"),
            "actions": state["actions"],
            "uptime_s": int(time.time() - state["started"]),
        }

    @api.post("/launch")
    async def launch(body: LaunchBody) -> dict[str, Any]:
        async with lock:
            old = state["driver"]
            same_kind = old is not None and state["app"] and state["app"].get("kind") == body.app.get("kind")
            if old is not None and not same_kind:
                await old.close()
                state["driver"] = None
            if state["driver"] is None:
                state["driver"] = make_driver(body.app)
            elif state["app"] and state["app"].get("name") != body.app.get("name"):
                await state["driver"].close()
            state["app"] = body.app
            drv = state["driver"]
            if body.app.get("kind") == "web":
                await drv.launch(body.app)
            else:
                # A previous instance is killed so every launch starts from a clean, known state.
                drv.app = body.app
                if _running(body.app):
                    await drv.reset()
                else:
                    await drv.launch(body.app)
            return {"ok": True, "app": body.app.get("name")}

    @api.post("/reset")
    async def reset(body: ResetBody) -> dict[str, Any]:
        async with lock:
            await driver().reset(hard=body.hard)
            return {"ok": True}

    @api.get("/snapshot")
    async def snapshot() -> Snapshot:
        async with lock:
            return await driver().snapshot()

    @api.post("/act")
    async def act(action: Action) -> ActionResult:
        async with lock:
            state["actions"] += 1
            return await driver().act(action)

    @api.get("/screenshot")
    async def screenshot() -> Response:
        if state["driver"] is None:
            from nightskill.drivers.atspi import take_screenshot_png

            png = await asyncio.to_thread(take_screenshot_png)
        else:
            png = await driver().screenshot()
        return Response(content=png, media_type="image/png")

    return api


def _running(app: dict[str, Any]) -> bool:
    import subprocess

    process = app.get("process")
    if not process:
        return False
    return subprocess.run(["pgrep", "-x", process], capture_output=True).returncode == 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--slot", type=int, required=True)
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    uvicorn.run(create_app(args.slot), host="0.0.0.0", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
