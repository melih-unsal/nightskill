"""What learning added to a website is deleted after the tests, and nothing else is."""

import http.server
import json
import threading
from typing import Any, Iterator
from urllib.parse import parse_qs, urlparse

import pytest

from nightskill.generation import cleanup
from nightskill.generation.specs import ToolSpec
from nightskill.runtime import ns_runtime as rt
from tests.test_autostart import machine  # noqa: F401 - a daemon the first call starts

PAGE = """<!doctype html><title>Tasks</title><h1>Tasks</h1><ul id="list"></ul><a href="/people">People</a>
<script>
const ask = %s;
async function render() {
  const rows = await (await fetch('/items?of=%s')).json();
  document.getElementById('list').innerHTML = '';
  for (const name of rows) {
    const li = document.createElement('li'), label = document.createElement('span'), b = document.createElement('button');
    label.textContent = name; b.textContent = 'Delete';
    const gone = async () => { await fetch('/delete?of=%s&name=' + encodeURIComponent(name)); render(); };
    b.onclick = () => {
      if (!ask) { if (confirm('Delete it?')) gone(); return; }
      const d = document.createElement('dialog');
      d.innerHTML = '<p>Delete this one?</p><button>Cancel</button><button>Yes, delete</button>';
      document.body.append(d); d.showModal();
      d.children[1].onclick = () => d.remove(); d.children[2].onclick = () => { d.remove(); gone(); };
    };
    li.append(label, ' ', b); document.getElementById('list').append(li);
  }
}
render();
</script>"""


@pytest.fixture
def shop() -> Iterator[tuple[str, dict[str, list[str]]]]:
    """Two pages with a server that keeps their items, as a real site does: tasks ask in the page, people in the browser."""
    held = {"tasks": ["Buy milk", "nightskill test 1", "nightskill test 12", "nightskill test 1"],
            "people": ["Ada", "nightskill Ada"]}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            url = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            body = b""
            if url.path in ("/", "/people"):
                of = "people" if url.path == "/people" else "tasks"
                body = (PAGE % ("false" if of == "people" else "true", of, of)).encode()
            elif url.path == "/items":
                body = json.dumps(held[q["of"]]).encode()
            elif url.path == "/delete":
                held[q["of"]].remove(q["name"])
            self.send_response(200)
            self.send_header("content-type", "application/json" if url.path == "/items" else "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a: Any) -> None:
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/", held
    srv.shutdown()


def _tool(**kw: Any) -> ToolSpec:
    step = {"op": "click", "role": "button", "name": "Delete", "row": "{title}"}
    return ToolSpec.model_validate({
        "name": "tasks_delete", "description": "d", "returns": "r", "tests": [], "destructive": True,
        "untested": "presses 'Delete', and what that deletes does not come back",
        "params": [{"name": "title", "type": "string", "description": "t"}],
        "steps": [step, {"op": "read", "source": "items"}], **kw})


@pytest.mark.parametrize("with_tool", [True, False])
def test_only_the_examples_are_deleted(machine: str, shop: Any, monkeypatch, chromium: None, with_tool: bool) -> None:  # noqa: F811
    url, held = shop
    monkeypatch.setenv("NIGHTSKILL_POLICY", "off")
    monkeypatch.setenv("NIGHTSKILL_FIND_WAIT", "1.5")
    app = {"name": "tasks", "title": "Tasks", "kind": "web", "url": url}
    names = cleanup.example_names(["nightskill test 1", "nightskill test 12", "nightskill Ada", "Buy milk", "1"])
    done = cleanup.clean(app, names, cleanup.delete_tools([_tool()]) if with_tool else [])
    assert held == {"tasks": ["Buy milk"], "people": ["Ada"]}, done
    assert done["left"] == [] and set(done["removed"]) == set(names)


def test_what_cannot_be_deleted_is_named(machine: str, shop: Any, monkeypatch, chromium: None) -> None:  # noqa: F811
    url, held = shop
    monkeypatch.setattr(rt, "delete_with", lambda controls: False)
    done = cleanup.clean({"name": "tasks", "title": "Tasks", "kind": "web", "url": url}, ["nightskill test 12"], [])
    assert done == {"removed": [], "left": ["nightskill test 12"]} and len(held["tasks"]) == 4


def test_only_a_tool_that_says_which_item_is_used() -> None:
    assert [t["param"] for t in cleanup.delete_tools([_tool()])] == ["title"]
    bare = {"op": "click", "role": "button", "name": "Delete"}
    read = {"op": "read", "source": "items"}
    assert cleanup.delete_tools([_tool(steps=[bare, read]), _tool(destructive=False),
                                 _tool(steps=[{**bare, "name": "Send {title}"}, read])]) == []


TICKS = """<!doctype html><title>Tasks</title><h1>Tasks</h1><ul id="list"></ul><a href="/">Open tasks</a> <a href="/finished">Finished</a>
<script>
const kind = '%s', finished = %s;
async function render() {
  const done = await (await fetch('/state')).json(), list = document.getElementById('list');
  list.innerHTML = '';
  for (const name of Object.keys(done)) {
    if (kind === 'moves' && done[name] !== finished) continue;
    const li = document.createElement('li'), label = document.createElement('span');
    const box = document.createElement(kind === 'switch' ? 'button' : 'input');
    if (kind === 'switch') { box.setAttribute('role', 'switch'); box.setAttribute('aria-checked', done[name]); box.textContent = 'Done'; }
    else { box.type = 'checkbox'; box.checked = done[name]; }
    if (kind !== 'switch') box.setAttribute('aria-label', kind === 'renames' && done[name] ? `Reopen ${name}` : `Mark ${name} as done`);
    box.onclick = async () => { await fetch('/tick?name=' + encodeURIComponent(name)); render(); };
    label.textContent = name; li.append(label, ' ', box); list.append(li);
  }
}
render();
</script>"""


@pytest.fixture
def ticked_site(request: Any) -> Iterator[tuple[str, dict[str, bool]]]:
    done = {"Buy milk": False, "Call Ada": False, "Pay rent": True}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            url = urlparse(self.path)
            body, page = b"", url.path in ("/", "/finished")
            if page:
                body = (TICKS % (request.param, str(url.path == "/finished").lower())).encode()
            elif url.path == "/state":
                body = json.dumps(done).encode()
            elif url.path == "/tick":
                name = parse_qs(url.query)["name"][0]
                done[name] = not done[name]
            self.send_response(200)
            self.send_header("content-type", "text/html; charset=utf-8" if page else "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a: Any) -> None:
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/", done
    srv.shutdown()


@pytest.mark.parametrize("ticked_site", ["plain", "renames", "moves", "switch"], indirect=True)
def test_a_box_that_learning_ticked_is_put_back(machine: str, ticked_site: Any, monkeypatch, chromium: None, request: Any) -> None:  # noqa: F811
    url, done = ticked_site
    was = dict(done)
    monkeypatch.setenv("NIGHTSKILL_POLICY", "off")
    monkeypatch.setenv("NIGHTSKILL_FIND_WAIT", "1.5")
    app = {"name": "tasks", "title": "Tasks", "kind": "web", "url": url}
    rt.launch(app)
    with rt._client() as c:
        c.post("/ticks", json={"on": True}).raise_for_status()
    switch = "switch" in request.node.name
    for name in ("Buy milk", "Call Ada"):
        sel = {"role": "switch", "name": "Done", "row": name} if switch else {"role": "checkbox", "name": f"Mark {name} as done"}
        rt._act({"kind": "click", "selector": sel})
    if switch:  # clicked a second time: how it was before the first click is what counts
        rt._act({"kind": "click", "selector": {"role": "switch", "name": "Done", "row": "Buy milk"}})
        rt._act({"kind": "click", "selector": {"role": "switch", "name": "Done", "row": "Buy milk"}})
    for _ in range(20):
        if done["Buy milk"] and done["Call Ada"]:
            break
        cleanup.time.sleep(0.1)
    assert done == {"Buy milk": True, "Call Ada": True, "Pay rent": True}
    with rt._client() as c:
        ticks = c.get("/ticks").json()
    assert [t["on"] for t in ticks] == [False, False]
    assert cleanup.untick(app, ticks) == [] and done == was


async def test_what_could_not_be_put_back_is_named_but_not_nightskills_own(monkeypatch) -> None:
    tick = {"url": "http://t/", "role": "checkbox", "name": "Mark Buy milk as done", "row": "Buy milk Home", "on": False}
    theirs = [tick, {**tick, "name": "Mark nightskill test 1 as done", "row": "nightskill test 1"}, {**tick, "name": "Done", "row": "Tea"}]

    class Driver:
        watching = True

        async def ticks(self) -> list[dict[str, Any]]:
            return theirs

        async def watch_ticks(self, on: bool = True) -> None:
            self.watching = on

    asked = []

    async def run(what: dict[str, Any], url: str) -> Any:
        asked.append(what["ticks"])
        return what["ticks"]

    monkeypatch.setattr(cleanup, "_run", run)
    driver = Driver()
    await cleanup.put_back({"kind": "web"}, driver, "http://d", "r1")
    assert asked == [[theirs[0], theirs[2]]] and not driver.watching
    assert cleanup.still_ticked("r1", ["Tea"]) == ["Mark Buy milk as done (was off)"]  # it added "Tea" itself
    assert cleanup.still_ticked("r1", []) == []
    await cleanup.put_back({"kind": "desktop"}, driver, "http://d", "r2")
    assert len(asked) == 1 and cleanup.about_tick(theirs[2]) == "Done Tea (was off)"


def _add_tool(name: str = "tasks_add", button: str = "Add", **test: Any) -> ToolSpec:
    return ToolSpec.model_validate({
        "name": name, "description": "d", "returns": "r", "params": [{"name": "title", "type": "string", "description": "t"}],
        "steps": [{"op": "type", "role": "textbox", "name": "New task", "text": "{title}"},
                  {"op": "click", "role": "button", "name": button}, {"op": "read", "source": "items"}],
        "tests": [{"args": [{"name": "title", "value": "Test task 1"}], "expect_contains": "Test task 1", **test}]})


def test_what_the_tests_add_can_always_be_found_again() -> None:
    add = _add_tool()
    mark = ToolSpec.model_validate({
        "name": "tasks_mark_done", "description": "d", "returns": "r", "params": add.model_dump()["params"],
        "steps": [{"op": "click", "role": "checkbox", "name": "Mark {title} as done"}, {"op": "read", "source": "items"}],
        "tests": [{"args": [{"name": "title", "value": "Test task 1"}], "expect_equals": "Test task 1: done", "setup": [
            {"tool": "tasks_add", "args": [{"name": "title", "value": "Test task 1"}]}]},
            {"args": [{"name": "title", "value": "Buy milk"}], "expect_contains": "Buy milk"}]})
    before = mark.tests[1].model_dump()
    for _ in range(2):  # every round of tests: once is enough
        cleanup.mark_examples([add, mark], lambda v: v == "Buy milk")
        assert add.tests[0].args[0].value == add.tests[0].expect_contains == "nightskill Test task 1"
        case = mark.tests[0]
        assert case.args[0].value == case.setup[0].args[0].value == "nightskill Test task 1"
        assert case.expect_equals == "nightskill Test task 1: done" and mark.tests[1].model_dump() == before
    for other in (_add_tool("words_translate", "Translate"), _add_tool(done=True)):
        cleanup.mark_examples([other], lambda v: False)
        assert other.tests[0].args[0].value == "Test task 1"
    mine = _add_tool()
    cleanup.mark_examples([mine], lambda v: True)
    assert mine.tests[0].args[0].value == "Test task 1"
    assert [cleanup._named(v) for v in ("ada@example.com", "ada", "Ada")] == ["nightskillada@example.com", "nightskillada", "nightskill Ada"]
