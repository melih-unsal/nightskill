"""Web components, and files given to a site: a post with a picture is learned and made again, on a small site that is built
as many large ones are now (its fields and buttons are in shadow roots, "Post" is grey until the file has arrived)."""

import http.server
import json
import threading
import time
from pathlib import Path
from typing import Any, Iterator

import pytest

from nightskill.drivers.base import Snapshot
from nightskill import teach as T
from nightskill.drivers.browser import upload_file
from nightskill.generation.specs import ToolSpec, acts_for_real
from nightskill.runtime import ns_runtime as rt
from tests.test_autostart import machine  # noqa: F401 - a daemon the first call starts

PAGE = """<!doctype html><title>Club</title><h1>New post</h1><club-form></club-form><club-button>About us</club-button>
<label for="photo" style="cursor:pointer">Add photo</label><input id="photo" type="file" style="display:none">
<h2>Posts</h2><ul id="list"></ul>
<script>
customElements.define('club-button', class extends HTMLElement {
  connectedCallback() { this.attachShadow({mode: 'open'}).innerHTML = '<button><slot></slot></button>'; } });
customElements.define('club-form', class extends HTMLElement {
  connectedCallback() {
    const r = this.attachShadow({mode: 'open'});
    r.innerHTML = `<label for="t">Title</label><textarea id="t"></textarea><button aria-label="Upload files">+</button>
      <input type="file" style="display:none"><p></p><button id="go" disabled>Post</button>`;
    const [up, go] = r.querySelectorAll('button'), pick = r.querySelector('input'), said = r.querySelector('p');
    let name = '';
    up.onclick = () => pick.click();
    pick.onchange = async () => {
      said.textContent = 'Uploading'; name = pick.files[0].name;
      await fetch('/file?name=' + encodeURIComponent(name), {method: 'POST', body: await pick.files[0].arrayBuffer()});
      setTimeout(() => { said.textContent = 'Ready: ' + name; go.disabled = false; }, 1500);
    };
    go.onclick = async () => {
      await fetch('/post', {method: 'POST', body: JSON.stringify({title: r.querySelector('textarea').value, file: name})});
      r.querySelector('textarea').value = ''; said.textContent = ''; go.disabled = true; show();
    };
  } });
async function show() {
  const list = document.getElementById('list'); list.innerHTML = '';
  for (const p of await (await fetch('/posts')).json()) {
    const li = document.createElement('li'); li.textContent = p.title + ' (' + p.file + ')'; list.append(li); }
}
show();
</script>"""


@pytest.fixture
def club() -> Iterator[tuple[str, dict[str, Any]]]:
    held: dict[str, Any] = {"files": {}, "posts": []}

    class H(http.server.BaseHTTPRequestHandler):
        def _send(self, body: bytes, kind: str) -> None:
            self.send_response(200)
            self.send_header("content-type", kind)
            self.end_headers()
            self.wfile.write(body)

        def _member(self) -> bool:
            return not held.get("members_only") or "member=ada" in (self.headers.get("cookie") or "")

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/login":
                self.send_response(302)
                self.send_header("set-cookie", "member=ada; Max-Age=86400; Path=/")
                self.send_header("location", "/")
                return self.end_headers()
            if self.path == "/" and held.get("check"):  # asks for a person, and is gone when one has answered
                return self._send(b"<title>Club</title><h1>Prove your humanity</h1><button>I am here</button>"
                                  b"<script>setTimeout(() => location.reload(), 700)</script>", "text/html")
            if self.path == "/" and not self._member():  # open to all, with the way in behind a button: no login form
                person = "<script>setTimeout(() => location.href = '/login', 300)</script>" if held.get("person") else ""
                return self._send(f"<title>Club</title><h1>Welcome</h1><a href=/login>Log in</a>{person}".encode(), "text/html")
            if self.path == "/posts":
                return self._send(json.dumps(held["posts"]).encode(), "application/json")
            return self._send(PAGE.encode(), "text/html; charset=utf-8")

        def do_POST(self) -> None:  # noqa: N802
            body = self.rfile.read(int(self.headers["content-length"]))
            if not self._member():
                return self.send_error(403)
            if self.path.startswith("/file"):
                held["files"][self.path.split("name=")[1]] = body
            else:
                held["posts"].append(json.loads(body))
            self._send(b"{}", "application/json")

        def log_message(self, *a: Any) -> None:
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/", held
    srv.shutdown()


def _files(tmp_path: Path) -> tuple[Path, Path]:
    one, two = tmp_path / "cat.png", tmp_path / "dog.png"
    one.write_bytes(b"cat")
    two.write_bytes(b"dog")
    return one, two


async def test_a_post_with_a_file_is_shown_once_and_made_again(machine: str, club: Any, tmp_path: Path, monkeypatch, chromium: None) -> None:  # noqa: F811
    url, held = club
    cat, dog = _files(tmp_path)
    monkeypatch.setenv("NIGHTSKILL_POLICY", "off")
    app = {"name": "club", "title": "Club", "kind": "web", "url": url}
    me = T.Lesson(app, f"Post the picture {cat} with the title Our cat", tmp_path / "out")
    rt.launch(app)
    me.look()

    def id_of(role: str, name: str) -> str:
        return next(e.id for e in me.snap.elements if (e.role, e.name) == (role, name))

    for role, name in (("textbox", "Title"), ("button", "Post"), ("button", "About us"), ("button", "Add photo")):
        assert id_of(role, name)  # in a shadow root, or named by the words in its slot, or the label of a hidden field
    me.do("type", id_of("textbox", "Title"), "Our cat")
    with pytest.raises(T.TeachError, match="only a file that the task names"):
        me.do("upload", id_of("button", "Upload files"), str(dog))
    with pytest.raises(T.TeachError, match="no file chooser"):
        me.do("upload", id_of("button", "About us"), str(cat))
    me.do("upload", id_of("button", "Upload files"), str(cat))
    me.do("click", id_of("button", "Post"))  # grey for a moment more: waited for
    assert held["posts"] == [{"title": "Our cat", "file": "cat.png"}] and held["files"] == {"cat.png": b"cat"}

    notes = T.Notes(name="post_picture", description="Posts a picture.", inputs=[
        T.Input(name="title", value="Our cat"), T.Input(name="picture", value="cat.png")])
    spec = T.build("club", notes, me.shown, set(), "page", None)
    assert [p.name for p in spec.params] == ["title", "file"] and "Full path" in spec.params[1].description
    assert [(s.op, s.text) for s in spec.steps[:2]] == [("type", "{title}"), ("upload", "{file}")]
    assert "others may see it" in (acts_for_real(spec) or "")
    steps = [s.model_dump() for s in spec.steps]
    said = json.loads(rt.run_outward(steps, {"title": "Our dog", "file": str(dog)}))
    assert held["posts"][1:] == [{"title": "Our dog", "file": "dog.png"}] and held["files"]["dog.png"] == b"dog"
    assert said["status"] == "sent"
    with pytest.raises(rt.ToolError, match="no file at"):
        rt.run_steps(steps, {"title": "Nothing", "file": str(tmp_path / "none.png")})
    rt._act({"kind": "upload", "selector": {"role": "button", "name": "Add photo"}, "text": str(cat)})
    assert next(e for e in rt.snapshot()["elements"] if e["name"] == "Add photo")["value"] == "cat.png"
    assert len(held["posts"]) == 2


async def test_a_site_that_needs_a_sign_in_is_taught_as_you(machine: str, club: Any, tmp_path: Path, monkeypatch, chromium: None) -> None:  # noqa: F811
    from nightskill import accounts, config

    url, held = club
    cat, dog = _files(tmp_path)
    monkeypatch.setenv("NIGHTSKILL_POLICY", "off")
    config._base_settings.cache_clear()
    for name, value in (("SETTLE_QUIET_S", 0.5), ("SETTLE_MIN_S", 1.0)):
        monkeypatch.setattr(accounts, name, value)
    held.update(members_only=True, person=True)
    try:
        assert accounts.profile_for(url) is None
        said: list[str] = []
        assert await accounts.sign_in_window(url, accounts.profile_dir(url), said.append, lambda _: time.sleep(2) or "", headless=True)
        held["person"] = False
        app = {"name": "club", "title": "Club", "kind": "web", "url": url}
        me = T.Lesson(app, f"Post {cat} with the title Our cat", tmp_path / "out")
        monkeypatch.setattr(T, "Slot", lambda app: type("Here", (), {"stop": lambda self: None})())
        me.start()
        assert app["account"] is True

        def id_of(name: str) -> str:
            return next(e.id for e in me.snap.elements if e.name == name)

        me.do("type", id_of("Title"), "Our cat")
        me.do("upload", id_of("Upload files"), str(cat))
        me.do("click", id_of("Post"))
        assert held["posts"] == [{"title": "Our cat", "file": "cat.png"}]
        spec = T.build("club", T.Notes(name="post_picture", description="d", inputs=[T.Input(name="title", value="Our cat")]),
                       me.shown, set(), "page", None)
        rt.launch(app, force=True)  # another day: the window is opened again, and still signed in
        rt.run_steps([s.model_dump() for s in spec.steps], {"title": "Our dog", "file": str(dog)})
        assert held["posts"][1:] == [{"title": "Our dog", "file": "dog.png"}]
    finally:
        config._base_settings.cache_clear()


async def test_a_check_for_a_person_waits_for_the_person(machine: str, club: Any, tmp_path: Path, monkeypatch, chromium: None) -> None:  # noqa: F811
    from nightskill.drivers import browser

    url, held = club
    held["check"] = True
    app = {"name": "club", "title": "Club", "kind": "web", "url": url}
    me = T.Lesson(app, "Post Our cat", tmp_path / "out")
    rt.launch(app)
    with pytest.raises(T.TeachError, match="no window"):
        me.look()
    monkeypatch.setattr(browser, "headless_default", lambda: False)
    me.patience = 1.0  # another agent teaches: it asks its user, and does nothing itself
    me.look()
    assert "Prove your humanity" in me.screen() and "ask the user" in me.screen()
    with pytest.raises(T.TeachError, match="nothing was done"):
        me.do("click", next(e.id for e in me.snap.elements if e.name == "I am here"))
    steps = [{"op": "click", "role": "button", "name": "Post"}]
    with pytest.raises(rt.ToolError, match="Ask the user to do it"):
        rt.run_steps(steps, {})
    said: list[str] = []
    me.patience, me.tell = T.PERSON_WAIT_S, said.append
    threading.Timer(1.5, lambda: held.update(check=False)).start()
    me.look()
    assert "in the browser window" in said[0] and said[1] == "thank you, it goes on"
    assert any(e.name == "Title" for e in me.snap.elements) and not me.screen().startswith("The site asks")
    held["check"] = True  # it comes after the last button
    rt._act({"kind": "navigate", "text": url})
    assert "not confirmed" in rt.run_outward([{"op": "read", "source": "page"}], {}) and held["posts"] == []


def test_teach_asks_you_to_sign_in_where_a_site_shows_little_without(tmp_path: Path, monkeypatch) -> None:
    from typer.testing import CliRunner

    from nightskill import accounts, cli, config, lite
    from nightskill.demo import run as demo_run

    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path))
    config._base_settings.cache_clear()
    opened: list[str] = []
    taught: list[str] = []

    async def teach(target: str, *a: Any) -> dict[str, Any]:
        taught.append(target)
        raise T.TeachError("stop here")

    monkeypatch.setattr(T, "teach", teach)
    monkeypatch.setattr(lite, "account_window", lambda url, console: (opened.append(url), (tmp_path, True))[1])
    monkeypatch.setattr(cli, "_interactive", lambda: True)
    monkeypatch.setattr(demo_run, "has_screen", lambda: True)
    try:
        run = CliRunner().invoke
        assert run(cli.app, ["teach", "https://www.reddit.com", "--account"]).exit_code == 0
        assert opened == ["https://www.reddit.com"] and taught == []  # signed in, and no task yet
        res = run(cli.app, ["teach", "https://www.reddit.com", "Post it"], input="y\n")
        assert "sign in there once" in " ".join(res.output.split()) and len(opened) == 2 and len(taught) == 1
        run(cli.app, ["teach", "https://www.reddit.com", "Post it", "--no-account"])
        run(cli.app, ["teach", "https://excalidraw.com", "Draw a box"])
        assert len(opened) == 2 and len(taught) == 3
        accounts.profile_dir("https://www.reddit.com")
        accounts.mark_signed_in("https://www.reddit.com")
        run(cli.app, ["teach", "https://www.reddit.com", "Post it"])  # signed in before: no question
        assert len(opened) == 2 and len(taught) == 4
    finally:
        config._base_settings.cache_clear()


def test_hidden_files_are_never_uploaded(tmp_path: Path) -> None:
    keys = tmp_path / ".ssh"
    keys.mkdir()
    (keys / "id").write_text("x")
    (tmp_path / "innocent.txt").symlink_to(keys / "id")
    (tmp_path / "open.txt").write_text("x")
    assert "hidden" in (upload_file(str(keys / "id"))[1] or "") and "hidden" in (upload_file(str(tmp_path / "innocent.txt"))[1] or "")
    assert upload_file(str(tmp_path / "open.txt")) == (str((tmp_path / "open.txt").resolve()), None)
    assert "no file" in (upload_file("")[1] or "") and "no file" in (upload_file(str(tmp_path))[1] or "")


def test_a_button_that_sends_is_pressed_only_when_the_task_asks_for_it() -> None:
    assert T._asked("Send", "Send Ada the message On my way") and T._asked("Gönder", "Ada'ya selam mesajı gönder")
    assert T._asked("Send", "Open the chat with Ada and send her the picture") and T._asked("Satın al", "Bir bilet satın al")
    assert T._asked("Send", "Share the picture with Ada")
    assert not T._asked("Send", "Show the messages of Ada") and not T._asked("Buy now", "Send Ada a message")
    assert not T._asked("Pay", "Post a picture") and T._asked("Buy now", "Buy one ticket")
    assert not T._asked("Delete all", "Send Ada a message")
    for named in ("Add a task called Buy milk and mark it done", 'Add a task "Buy milk"', "Rename the list Send later to Old"):
        assert not T._asked("Buy now", named) and not T._asked("Send", named)


def test_an_upload_is_a_step_like_the_others() -> None:
    spec = ToolSpec.model_validate({"name": "club_set_picture", "description": "d", "returns": "r", "tests": [],
                                    "params": [{"name": "file", "type": "string", "description": "f"}], "steps": [
                                        {"op": "upload", "role": "button", "name": "Add photo", "text": "{file}"}]})
    from nightskill.generation.render import step_text

    assert step_text(spec.steps[0].model_dump()) == "Upload the file `{file}` with button 'Add photo'"


def test_the_lesson_goes_on_when_the_page_after_the_check_is_there(tmp_path: Path, monkeypatch) -> None:
    title = {"id": "e1", "role": "textbox", "name": "Title"}
    pages = [{"app": "club", "driver": "browser", **p} for p in ({"human_check": "Prove your humanity"}, {}, {"elements": [title]})]
    me = T.Lesson({"name": "club", "title": "Club", "kind": "web", "url": "http://127.0.0.1:1/"}, "Post", tmp_path)
    monkeypatch.setattr("nightskill.drivers.browser.headless_default", lambda: False)
    monkeypatch.setattr(T.time, "sleep", lambda s: None)
    monkeypatch.setattr(me, "rt", type("R", (), {"snapshot": lambda self: pages.pop(0)})())
    me.snap = Snapshot.model_validate(pages.pop(0))
    me.wait_for_you()
    assert [e.name for e in me.snap.elements] == ["Title"] and pages == []
