"""RemoteDriver: the worker side of a sandbox slot.

The real driver (AT-SPI, UI Automation, macOS AX or Playwright) runs in the slot
daemon, next to the app: in the Linux desktop container, or on a Windows or
macOS machine running `nightskill daemon`. The worker and the generated MCP servers talk to it over HTTP
through this class, so exploration never touches the host desktop.
"""

from __future__ import annotations

import os
from typing import Any

import httpx

from nightskill.drivers.base import Action, ActionResult, Snapshot, UIDriver


class SandboxError(RuntimeError):
    pass


class RemoteDriver(UIDriver):
    name = "remote"

    def __init__(self, base_url: str, timeout: float = 60.0, token: str | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        token = token if token is not None else os.environ.get("NIGHTSKILL_DAEMON_TOKEN", "")
        headers = {"X-Nightskill-Token": token} if token else None
        self.client = httpx.AsyncClient(base_url=self.base_url, timeout=timeout, headers=headers)
        self._app: dict[str, Any] = {}

    async def _post(self, path: str, body: dict[str, Any], timeout: float | None = None) -> dict[str, Any]:
        r = await self.client.post(path, json=body, **({"timeout": timeout} if timeout else {}))
        if r.status_code >= 400:
            raise SandboxError(f"{path} failed ({r.status_code}): {r.text[:300]}")
        return r.json()

    async def health(self) -> dict[str, Any]:
        r = await self.client.get("/health", timeout=3)
        r.raise_for_status()
        return r.json()

    def _startup_wait(self) -> float:
        # The daemon waits up to the app's startup_timeout for its window: wait longer than that here,
        # or a slow app (LibreOffice) turns into a bare ReadTimeout instead of the daemon's own error.
        return max(60.0, float(self._app.get("startup_timeout", 20)) + 30)

    async def launch(self, app: dict[str, Any]) -> None:
        from nightskill.sessions import with_session

        self._app = app
        # A saved login for the site goes with the launch only (never into the run's state): nightskill/sessions.py.
        await self._post("/launch", {"app": with_session(app)}, timeout=self._startup_wait())

    async def snapshot(self) -> Snapshot:
        r = await self.client.get("/snapshot")
        if r.status_code >= 400:
            raise SandboxError(f"/snapshot failed ({r.status_code}): {r.text[:300]}")
        return Snapshot.model_validate(r.json())

    async def act(self, action: Action) -> ActionResult:
        return ActionResult.model_validate(await self._post("/act", action.model_dump()))

    async def screenshot(self) -> bytes:
        r = await self.client.get("/screenshot")
        r.raise_for_status()
        return r.content

    # Page access (web apps, agents/access.py). An older daemon without these endpoints answers 404.
    async def page_status(self) -> dict[str, Any]:
        r = await self.client.get("/page")
        if r.status_code >= 400:
            raise SandboxError(f"/page failed ({r.status_code}): {r.text[:300]}")
        return r.json()

    async def page_screenshot(self) -> bytes:
        r = await self.client.get("/page/screenshot")
        r.raise_for_status()
        return r.content

    async def page_op(self, op: str, **args: Any) -> dict[str, Any]:
        # trust_tls starts the browser again: as long as a launch.
        return await self._post("/page/op", {"op": op, "args": args}, timeout=self._startup_wait())

    async def watch_ticks(self, on: bool = True) -> None:
        """Notes how check boxes were before they are clicked. An older daemon cannot: then nothing is put back."""
        await self.client.post("/ticks", json={"on": on})

    async def ticks(self) -> list[dict[str, Any]]:
        r = await self.client.get("/ticks")
        return r.json() if r.status_code == 200 else []

    async def reset(self, hard: bool = False) -> None:
        await self._post("/reset", {"hard": hard}, timeout=self._startup_wait())

    async def close(self) -> None:
        await self.client.aclose()
