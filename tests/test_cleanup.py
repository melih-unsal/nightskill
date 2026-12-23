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
