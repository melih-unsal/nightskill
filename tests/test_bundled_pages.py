"""The example todo app outside Compose: served on 127.0.0.1 by the process that drives the browser."""

import tomllib
from pathlib import Path

import httpx
import pytest

from nightskill.drivers import bundled_pages as B

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def no_compose(monkeypatch):
    monkeypatch.setattr(B, "resolves", lambda host: False)
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        free = s.getsockname()[1]
    monkeypatch.setenv("NIGHTSKILL_TODOAPP_PORT", str(free))
    yield free
    B.stop_all()


def test_the_todo_app_is_served_on_this_machine_when_its_compose_host_is_not_here(no_compose):
    url = B.local_url("http://todoapp/")
    assert url == f"http://127.0.0.1:{no_compose}/"
    page = httpx.get(url, timeout=5).text
    assert page == (ROOT / "docker" / "todoapp" / "index.html").read_text()
    assert B.local_url("http://todoapp/") == url  # served once per process


def test_compose_and_other_sites_keep_their_url(monkeypatch):
    monkeypatch.setattr(B, "resolves", lambda host: True)
    assert B.local_url("http://todoapp/") == "http://todoapp/"  # in Compose nginx serves it, as before
    monkeypatch.setattr(B, "resolves", lambda host: False)
    assert B.local_url("https://example.com/a") == "https://example.com/a"


def test_the_bundled_page_is_the_app_not_another_site(monkeypatch) -> None:  # noqa: ANN001
    from nightskill.agents.subagent import _left_start_page, off_app
    from nightskill.drivers.base import Snapshot

    monkeypatch.delenv("NIGHTSKILL_TODOAPP_PORT", raising=False)
    app = {"name": "todo", "kind": "web", "url": "http://todoapp/"}

    def at(url: str) -> Snapshot:
        return Snapshot(app="todo", driver="browser", platform="web", url=url)

    # served from this machine: the run went "back" from it to a blank tab and learned nothing
    assert not off_app(at("http://127.0.0.1:8097/"), app) and not off_app(at("http://todoapp/"), app)
    assert not _left_start_page(at("http://127.0.0.1:8097/#/active"), {"app_spec": app})
    assert off_app(at("http://127.0.0.1:9999/"), app) and off_app(at("https://example.com/"), app)


def test_a_port_held_by_something_else_says_how_to_move(no_compose):
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", no_compose))
        s.listen()
        with pytest.raises(B.BundledPageError, match="NIGHTSKILL_TODOAPP_PORT"):
            B.serve("todoapp")


def test_the_wheel_and_the_sdist_carry_the_todo_page():
    cfg = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["hatch"]["build"]["targets"]
    assert cfg["wheel"]["force-include"]["docker/todoapp"] == "nightskill/drivers/_pages/todoapp"
    assert "/docker/todoapp" in cfg["sdist"]["include"]


def test_the_sandbox_container_gets_the_page_so_its_own_browser_can_serve_it(tmp_path):
    from nightskill.sandbox_container import build_context

    ctx = build_context(tmp_path / "ctx")
    assert (ctx / "nightskill" / "drivers" / "_pages" / "todoapp" / "index.html").is_file()


async def test_the_browser_opens_the_todo_app_from_this_machine(no_compose, monkeypatch):
    import nightskill.drivers.browser as br

    class Opened(Exception):
        pass

    def stop(*a, **kw):  # noqa: ANN002, ANN003
        raise Opened  # only the URL the launch chose is under test, not a browser

    monkeypatch.setattr(br, "_mouse_mode", stop)
    d = br.BrowserDriver.__new__(br.BrowserDriver)
    d.app, d._session, d._human_mouse_arg = {}, None, None
    with pytest.raises(Opened):
        await br.BrowserDriver.launch(d, {"name": "todo", "kind": "web", "url": "http://todoapp/"})
    assert d.app["url"] == f"http://127.0.0.1:{no_compose}/"
