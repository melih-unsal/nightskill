"""Teach by demonstration and by description: `nightskill record` and `nightskill describe`."""

from __future__ import annotations

import asyncio
import json
import shutil
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from typer.testing import CliRunner

from nightskill import record as R
from nightskill.cli import app as cli

ROOT = Path(__file__).resolve().parent.parent

EVENTS = [
    {"op": "type", "value": "Buy", "role": "textbox", "name": "New task title", "css": "#new-todo"},
    {"op": "type", "value": "Buy milk", "role": "textbox", "name": "New task title", "css": "#new-todo"},
    {"op": "key", "keys": "Return"},
    {"op": "click", "role": "checkbox", "name": "Mark Buy milk as done", "css": None},
    {"op": "select", "role": "combobox", "name": "Sort", "css": "select[name=\"sort\"]", "value": "Newest"},
    {"op": "click", "role": "button", "name": "", "css": None},  # nothing to find it by: dropped
    {"op": "click", "role": "link", "name": "Completed", "css": None},
]


def test_events_become_steps_with_arguments() -> None:
    steps, params, values = R.to_steps(EVENTS)
    assert [s["op"] for s in steps] == ["type", "key", "click", "select", "click", "read"]
    assert steps[0] == {"op": "type", "role": "textbox", "name": "New task title", "css": "#new-todo",
                        "text": "{new_task_title}", "clear": True}
    assert steps[2]["name"] == "Mark {new_task_title} as done" and steps[2]["css"] is None
    assert steps[3]["text"] == "Newest"
    assert [p["name"] for p in params] == ["new_task_title"] and values == {"new_task_title": "Buy milk"}
    assert "recorded: Buy milk" in params[0]["description"]


def test_two_fields_two_arguments_and_nothing_recorded() -> None:
    events = [{"op": "type", "value": "Ada", "role": "textbox", "name": "Name"},
              {"op": "type", "value": "ada@x.test", "role": "textbox", "name": "Name"},  # typed again: the last counts
              {"op": "click", "role": "button", "name": "Save"},
              {"op": "type", "value": "Bob", "role": "textbox", "name": "Name"}]
    steps, params, values = R.to_steps(events)
    assert values == {"name": "ada@x.test", "name_2": "Bob"} and [p["name"] for p in params] == ["name", "name_2"]
    assert [s["op"] for s in steps] == ["type", "click", "type", "read"]
    with pytest.raises(R.RecordError, match="nothing was recorded"):
        R.to_steps([{"op": "click", "role": "button", "name": ""}])


def test_the_tool_spec_is_named_and_marked() -> None:
    spec = R.tool_spec("todo", "Finish task", "Add a task and mark it done. Then show the done ones.", EVENTS)
    assert spec.name == "todo_finish_task" and spec.tests[0].args[0].value == "Buy milk"
    assert spec.description.startswith("Add a task and mark it done") and spec.destructive is False
    wipe = R.tool_spec("todo", "wipe", "Remove every task.", [{"op": "click", "role": "button", "name": "Delete all"}])
    assert wipe.destructive is True


def test_save_adds_the_tool_and_keeps_the_others(tmp_path) -> None:
    app = tmp_path / "todo"
    shutil.copytree(ROOT / "outputs" / "todo", app, ignore=shutil.ignore_patterns("__pycache__"))
    before = set(json.loads((app / "mcp_server" / "tool_specs.json").read_text()))
    spec, rec = R.save(app, "finish-task", "Add a task and mark it done.", "http://127.0.0.1:8090/", EVENTS)
    specs = json.loads((app / "mcp_server" / "tool_specs.json").read_text())
    assert set(specs) == before | {"todo_finish_task"}
    assert "def todo_finish_task(new_task_title: str)" in (app / "mcp_server" / "server.py").read_text()
    skill = (app / "skills" / "todo-finish-task" / "SKILL.md").read_text()
    assert "Recorded by hand" in skill and "Mark {new_task_title} as done" in skill
    assert json.loads(rec.read_text())["events"] == EVENTS
    # recording the same tag again replaces it
    R.save(app, "finish-task", "Add a task.", "http://127.0.0.1:8090/", EVENTS[:3])
    assert len(json.loads((app / "mcp_server" / "tool_specs.json").read_text())) == len(before) + 1
    assert len(list((app / "recordings").glob("*.json"))) == 1


def test_a_new_app_from_a_link(tmp_path) -> None:
    assert R.app_name_for("http://localhost:3000/app") == "localhost-3000"
    apps = {"crm": {"kind": "web", "url": "http://localhost:3000/"}, "calc": {"kind": "desktop", "launch": "x"}}
    assert R.app_name_for("http://localhost:3000/app/new", apps) == "crm"  # the configured app at that address
    assert R.app_name_for("http://localhost:4000/", apps) == "localhost-4000"
    spec, _ = R.save(tmp_path / "localhost-3000", "add", "Add a task.", "http://localhost:3000/", EVENTS[:3])
    assert spec.name == "localhost_3000_add"
    assert (tmp_path / "localhost-3000" / "mcp_server" / "server.py").exists()


def test_a_described_skill_survives_a_new_run(tmp_path) -> None:
    from nightskill.generation import render as Rn
    from nightskill.generation.specs import ToolSpec

    app = tmp_path / "todo"
    shutil.copytree(ROOT / "outputs" / "todo", app, ignore=shutil.ignore_patterns("__pycache__"))
    R.describe(app, "weekly-cleanup", "Every Friday, show the completed tasks. Then delete the ones older than a week.")
    skill = app / "skills" / "todo-weekly-cleanup" / "SKILL.md"
    text = skill.read_text()
    assert text.startswith("---\nname: todo-weekly-cleanup\ndescription: \"Every Friday, show the completed tasks.\"")
    assert "`todo_show_completed`" in text
    tools = [ToolSpec(**s) for s in json.loads((app / "mcp_server" / "tool_specs.json").read_text()).values()]
    Rn.render_skills({"name": "todo", "title": "Tasks"}, tools, {}, "run2", [], root_dir=app)  # wipes skills/
    assert skill.exists()
    with pytest.raises(R.RecordError):
        R.describe(app, "x", "short")


# the commands ---------------------------------------------------------------------------------------------------


@pytest.fixture
def outputs(tmp_path, monkeypatch):
    from nightskill.config import get_settings

    settings = get_settings().model_copy(update={"outputs_dir": tmp_path})
    monkeypatch.setattr("nightskill.cli.get_settings", lambda: settings)
    shutil.copytree(ROOT / "outputs" / "todo", tmp_path / "todo", ignore=shutil.ignore_patterns("__pycache__"))
    return tmp_path


def test_record_command(outputs, monkeypatch) -> None:
    async def session(url, wait_for_enter=True):
        assert url == "http://127.0.0.1:8090/"
        return EVENTS

    monkeypatch.setattr(R, "record_session", session)
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.setenv("NIGHTSKILL_APP_URL", "http://127.0.0.1:8090/")
    res = CliRunner().invoke(cli, ["record", "todo", "--name", "finish-task", "--describe", "Finish a task."])
    assert res.exit_code == 0, res.output
    assert "Recorded todo_finish_task" in res.output and "new_task_title" in res.output
    assert (outputs / "todo" / "recordings" / "finish_task.json").exists()


def test_record_without_a_screen_or_with_nothing_done(outputs, monkeypatch) -> None:
    monkeypatch.setattr("sys.platform", "linux")
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    res = CliRunner().invoke(cli, ["record", "http://127.0.0.1:8090/", "--name", "x"])
    assert res.exit_code != 0 and "no screen" in res.output and "nightskill describe" in res.output

    async def nothing(url, wait_for_enter=True):
        return []

    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.setattr(R, "record_session", nothing)
    res = CliRunner().invoke(cli, ["record", "http://127.0.0.1:8090/", "--name", "x"])
    assert res.exit_code != 0 and "nothing was recorded" in res.output
    res = CliRunner().invoke(cli, ["record", "calculator", "--name", "x"])
    assert res.exit_code == 2 and "desktop app" in res.output


def test_describe_command(outputs) -> None:
    res = CliRunner().invoke(cli, ["describe", "todo", "--name", "tidy", "Show the completed tasks, then delete them."])
    assert res.exit_code == 0, res.output
    assert (outputs / "todo" / "skills" / "todo-tidy" / "SKILL.md").exists()
    res = CliRunner().invoke(cli, ["describe", "todo", "--name", "tidy", "hm"])
    assert res.exit_code == 2


# a real recording ------------------------------------------------------------------------------------------------

FORM = """<!doctype html><html lang="en"><head><title>Contacts</title></head><body>
<form onsubmit="event.preventDefault(); const li = document.createElement('li');
  li.innerHTML = '<span></span> <button>Remove ' + this.who.value + '</button>';
  li.firstChild.textContent = this.who.value; document.getElementById('list').appendChild(li); this.who.value='';">
  <label for="who">Contact name</label> <input id="who" name="who">
  <select name="kind" aria-label="Kind"><option>Friend</option><option>Work</option></select>
  <button type="submit">Add contact</button>
</form>
<ul id="list"></ul></body></html>"""


class Page(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        body = FORM.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a) -> None:
        pass


def test_a_real_recording_in_a_browser() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/"

    async def demo() -> list[dict]:
        rec = R.Recorder(url, headless=True)
        try:
            await rec.start()
        except Exception as exc:  # noqa: BLE001
            if "Executable doesn't exist" in str(exc) or "playwright install" in str(exc):
                pytest.skip(f"chromium not available: {exc}")
            raise
        p = rec.page
        await p.get_by_label("Contact name").fill("Ada Lovelace")
        await p.get_by_label("Kind").select_option("Work")
        await p.get_by_role("button", name="Add contact").click()
        await p.get_by_label("Contact name").fill("Bob")
        await p.get_by_label("Contact name").press("Enter")
        await p.get_by_role("button", name="Remove Ada Lovelace").click()
        return await rec.stop()

    try:
        events = asyncio.run(demo())
    finally:
        server.shutdown()
    steps, params, values = R.to_steps(events)
    ops = [(s["op"], s.get("name")) for s in steps]
    assert ops == [("type", "Contact name"), ("select", "Kind"), ("click", "Add contact"), ("type", "Contact name"),
                   ("key", None), ("click", "Remove {contact_name}"), ("read", None)], ops
    assert values == {"contact_name": "Ada Lovelace", "contact_name_2": "Bob"}
    assert steps[0]["css"] == "#who" and steps[1]["text"] == "Work"


def test_recordings_are_never_published() -> None:
    from nightskill.hub import _SKIP

    assert "recordings" in _SKIP


class _Window:
    """A recorder whose window the user closes after `after` seconds (None: never)."""

    after: float | None = 0.1

    def __init__(self, url: str) -> None:
        self.closed = asyncio.Event()

    async def start(self) -> None:
        if self.after is not None:
            asyncio.get_running_loop().call_later(self.after, self.closed.set)

    async def stop(self) -> list:
        return [{"op": "click", "role": "button", "name": "Add"}]


def test_the_window_or_an_enter_ends_the_recording(monkeypatch: pytest.MonkeyPatch) -> None:
    import os
    import sys

    r, w = os.pipe()
    monkeypatch.setattr(sys, "stdin", os.fdopen(r, "r"))
    monkeypatch.setattr(R, "Recorder", _Window)
    assert asyncio.run(asyncio.wait_for(R.record_session("http://x"), 5))  # closed, nobody pressed Enter

    class Open(_Window):
        after = None

    monkeypatch.setattr(R, "Recorder", Open)

    async def enter_later() -> list:
        asyncio.get_running_loop().call_later(0.1, os.write, w, b"\n")
        return await R.record_session("http://x")

    assert asyncio.run(asyncio.wait_for(enter_later(), 5))  # Enter in the terminal
    os.close(w)


def test_closing_the_window_exits_at_once_with_a_terminal(tmp_path) -> None:
    """With a real terminal on stdin, closing the window ends the program: nothing waits for an Enter."""
    import os
    import pty
    import subprocess
    import sys
    import time

    code = ("import asyncio, sys; sys.path.insert(0, sys.argv[1]); import test_record as T; "
            "from nightskill import record as R; R.Recorder = T._Window; "
            "print(len(asyncio.run(R.record_session('http://x'))), flush=True)")
    master, slave = pty.openpty()
    proc = subprocess.Popen([sys.executable, "-c", code, os.path.dirname(__file__)], stdin=slave,
                            stdout=subprocess.PIPE, text=True)
    os.close(slave)
    try:
        start = time.monotonic()
        out, _ = proc.communicate(timeout=20)
        assert out.strip() == "1" and proc.returncode == 0 and time.monotonic() - start < 20
    finally:
        os.close(master)
        if proc.poll() is None:
            proc.kill()
