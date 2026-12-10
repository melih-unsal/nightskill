"""RemoteDriver: the worker side of a sandbox slot.

The real driver (AT-SPI or Playwright) runs inside the sandbox desktop, next
to the app. The worker and the generated MCP servers talk to it over HTTP
through this class, so exploration never touches the host desktop.
"""

from __future__ import annotations

from typing import Any

import httpx

from nightskill.drivers.base import Action, ActionResult, Snapshot, UIDriver


class SandboxError(RuntimeError):
    pass


class RemoteDriver(UIDriver):
    name = "remote"

    def __init__(self, base_url: str, timeout: float = 60.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.client = httpx.AsyncClient(base_url=self.base_url, timeout=timeout)

    async def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        r = await self.client.post(path, json=body)
        if r.status_code >= 400:
            raise SandboxError(f"{path} failed ({r.status_code}): {r.text[:300]}")
        return r.json()

    async def health(self) -> dict[str, Any]:
        r = await self.client.get("/health", timeout=3)
        r.raise_for_status()
        return r.json()

    async def launch(self, app: dict[str, Any]) -> None:
        await self._post("/launch", {"app": app})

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

    async def reset(self, hard: bool = False) -> None:
        await self._post("/reset", {"hard": hard})

    async def close(self) -> None:
        await self.client.aclose()
