"""A web app's data stays between the agent's sessions: every MCP server process launches the app, and that
launch goes on in the browser the app is open in, so a task added in one session is there in the next (the todo
app keeps its tasks in the browser's local storage). A test still starts from a clean browser."""

from __future__ import annotations

import functools
import http.server
import threading
from pathlib import Path
from typing import Any

import pytest

from nightskill.drivers.base import Action
from nightskill.drivers.browser import BrowserDriver
from nightskill.runtime import ns_runtime

pytest.importorskip("playwright.async_api")

ADD = [Action(kind="type", selector={"role": "textbox", "name": "New task title"}, text="Pay rent"),
       Action(kind="key", keys="Return")]


@pytest.fixture
def todo_site():
    folder = Path(__file__).resolve().parent.parent / "docker" / "todoapp"
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(folder))
    handler.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/"
    srv.shutdown()


def _shows(snap: Any, text: str) -> bool:
    return any(text in (e.name or "") for e in snap.elements)


async def test_the_next_launch_of_the_same_app_keeps_its_data(todo_site) -> None:
    app = {"name": "todo", "kind": "web", "url": todo_site}
    drv = BrowserDriver(headless=True)
    try:
        try:
            await drv.launch(app)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"no browser: {exc}")
        for a in ADD:
            assert (await drv.act(a)).ok
        assert _shows(await drv.snapshot(), "Pay rent")

        await drv.launch(app, keep=True)  # the agent's next session
        assert _shows(await drv.snapshot(), "Pay rent")
        assert len(drv._context.pages) == 1  # a new tab in the same browser, the old one closed

        await drv.launch(app)  # a test: a clean browser
        assert not _shows(await drv.snapshot(), "Pay rent")

        # Another app in the slot is never "kept": it starts clean.
        await drv.launch({**app, "name": "other"}, keep=True)
        assert not _shows(await drv.snapshot(), "Pay rent")
    finally:
        await drv.close()


def test_a_new_mcp_server_process_sees_what_the_last_one_did(todo_site, monkeypatch) -> None:
    from fastapi.testclient import TestClient

    from nightskill.sandbox import daemon

    monkeypatch.setenv("NIGHTSKILL_BROWSER_HEADLESS", "1")
    monkeypatch.delenv("NIGHTSKILL_DAEMON_TOKEN", raising=False)
    app = {"name": "todo", "kind": "web", "url": todo_site}
    with TestClient(daemon.create_app(301, web_only=True), raise_server_exceptions=False) as c:
        r = c.post("/launch", json={"app": app, "keep": True})  # the first session: nothing open yet
        if r.status_code >= 400:
            pytest.skip(f"no browser: {r.text[:200]}")
        for a in ADD:
            assert c.post("/act", json=a.model_dump()).json()["ok"]
        assert c.post("/launch", json={"app": app, "keep": True}).status_code == 200  # the next session
        assert "Pay rent" in c.get("/snapshot").text
        assert c.post("/launch", json={"app": app}).status_code == 200  # a daemon client that asks nothing
        assert "Pay rent" not in c.get("/snapshot").text


def test_a_tool_call_keeps_the_app_and_a_test_starts_it_clean(monkeypatch) -> None:
    sent: list[dict[str, Any]] = []

    class Fake:
        status_code = 200
        text = ""

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, path: str, json: dict[str, Any]):
            sent.append(json)
            return self

    monkeypatch.setattr(ns_runtime, "_client", lambda: Fake())
    here = {"slot": 1, "platform": "web", "app": None, "open": False}
    monkeypatch.setattr(ns_runtime, "health", lambda url=None: here)
    monkeypatch.setattr(ns_runtime, "_launched", set())
    monkeypatch.setattr(ns_runtime.time, "sleep", lambda s: None)
    monkeypatch.setattr(ns_runtime, "saved_session", lambda url: None)
    app = {"name": "todo", "kind": "web", "url": "http://todo/"}
    ns_runtime.launch(app)
    here.update(app="todo", open=True)
    ns_runtime.launch(app)  # open already
    ns_runtime.reset_app(app)
    assert [j["keep"] for j in sent] == [True, False]
    here.update(app="crm")
    ns_runtime.launch(app)  # the tools of another app took the slot: without this they clicked in that app
    here.update(app="todo", open=False)
    ns_runtime.launch(app)  # you closed the window
    assert [j["keep"] for j in sent] == [True, False, True, True]
