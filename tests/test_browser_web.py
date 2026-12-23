"""BrowserDriver against a real (headless) Chromium: what the DOM adds beyond an accessibility tree."""

from __future__ import annotations

import pytest

from nightskill.drivers import browser as browser_mod
from nightskill.drivers.base import Action
from nightskill.drivers.browser import BrowserDriver
from nightskill.drivers.statehash import state_hash

pw_api = pytest.importorskip("playwright.async_api")

PAGE = """<!doctype html><title>Tasks</title>
<main>
  <h1>Tasks</h1>
  <form aria-label="New task"><input data-testid="new-task" placeholder="What needs doing?" required>
    <button type="button" id="add" onclick="addTask()">Add</button></form>
  <ul id="list"></ul>
  <input id="react-select-123-input" aria-label="Filter">
  <select name="sort"><option>Newest</option><option>Oldest</option></select>
  <a href="/settings">Settings</a> <a href="https://elsewhere.example/promo">Promo</a> <a href="/logout">Account</a>
  <a href="#/active">Active</a>
</main>
<script>
  const items = ['Buy milk', 'Walk dog'];
  function draw() {
    document.getElementById('list').innerHTML = items.map(t =>
      `<li><span>${t}</span> <button type="button" aria-label="Delete ${t}" onclick="del('${t}')">x</button></li>`).join('');
  }
  function addTask() { const i = document.querySelector('[data-testid=new-task]'); items.push(i.value); i.value = ''; draw(); }
  function del(t) { items.splice(items.indexOf(t), 1); draw(); }
  draw();
</script>"""


# The widgets of a modern web app that are not plain HTML controls, as regex101 builds them.
WIDGETS = """<!doctype html><title>Tester</title>
<style>.pick { cursor: pointer } .result { padding: 2px } .opt { cursor: pointer }</style>
<main>
  <div class="cm-editor"><div class="cm-content" contenteditable="true" role="textbox" aria-label="Test string">
    <div class="cm-line">abc 123</div><div class="cm-line">def 45</div></div></div>
  <div class="cm-content" contenteditable="true" role="textbox" aria-label="Pattern"><div class="cm-line">
    <span class="cm-placeholder" contenteditable="false"><span role="button">Insert your regular expression here</span></span></div></div>
  <div><code class="hljs" style="white-space: pre"><span class="kw">import</span> re
<span class="fn">compile</span>(<span class="str">"x+"</span>)</code></div>
  <div class="pick" onclick=""><div><div>g</div><div>Find all matches</div></div></div>
  <button aria-disabled="true">Export PRO</button>
  <button type="button">Upgrade to PRO</button>
  <div class="info"><span>2 matches</span> <span>(0.1ms)</span></div>
  <div role="region" aria-live="polite" aria-label="Notifications" id="toast"><div role="dialog"><p>v2 is here!</p>
    <button type="button" aria-label="Dismiss" onclick="document.getElementById('toast').innerHTML=''">x</button></div></div>
  <button type="button" role="combobox" aria-expanded="false" id="lang" onclick="openList()">Language: PHP</button>
  <button type="button" role="combobox" aria-label="Theme"><span>Dark</span></button>
  <div id="list" role="listbox" hidden></div>
  <input role="combobox" aria-label="Flavor" id="flavor" oninput="filter()">
  <div id="flavors" role="listbox"></div>
  <section aria-label="Reference">
    <button type="button">A single character of: a, b or c [abc]</button>
    <button type="button">A character except: a, b or c [^abc]</button>
    <button type="button">A character in the range: a-z [a-z]</button>
    <button type="button">Any whitespace \\s</button>
  </section>
  <div id="results"><div class="result">digits: 123 at 4-7</div><div class="result">digits: 45 at 12-14</div>
    <div class="result">digits: 9 at 20-21</div></div>
</main>
<script>
  const langs = ['PHP', 'Python', 'Golang'];
  function openList() {
    const l = document.getElementById('list'); l.hidden = false;
    l.innerHTML = langs.map(x => `<div role="option" class="opt" onclick="pick('${x}')">${x}</div>`).join('');
  }
  function pick(x) { document.getElementById('lang').textContent = 'Language: ' + x; document.getElementById('list').hidden = true; }
  function filter() {
    const v = document.getElementById('flavor').value.toLowerCase();
    document.getElementById('flavors').innerHTML = ['PCRE2', 'Python', 'Rust'].filter(x => v && x.toLowerCase().includes(v))
      .map(x => `<div role="option" onclick="document.getElementById('flavor').value='${x}';this.parentElement.innerHTML=''">${x}</div>`).join('');
  }
</script>"""


@pytest.fixture
async def driver():
    try:
        pw = await pw_api.async_playwright().start()
        browser = await pw.chromium.launch(headless=True)
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"chromium not available: {exc}")
    context = await browser.new_context()
    page = await context.new_page()

    async def serve(route):  # noqa: ANN001
        url = route.request.url
        body = "<title>Settings</title><h1>Settings</h1>" if url.endswith("/settings") else WIDGETS if url.endswith("/widgets") else PAGE
        await route.fulfill(content_type="text/html", body=body)

    await page.route("http://app.test/**", serve)
    await page.goto("http://app.test/")
    d = BrowserDriver()
    d.app = {"name": "tasks", "url": "http://app.test/", "kind": "web"}
    d._pw, d._browser, d._context, d.page = pw, browser, context, page
    yield d
    await browser.close()
    await pw.stop()


async def test_snapshot_carries_html_hints(driver: BrowserDriver) -> None:
    snap = await driver.snapshot()
    by_name = {e.name: e for e in snap.elements}
    task = by_name["What needs doing?"]
    assert task.attrs["css"] == '[data-testid="new-task"]' and task.attrs["required"] == "1"
    assert task.attrs["context"] == "New task"  # the form it belongs to
    assert by_name["Add"].attrs["css"] == "#add"
    assert "css" not in by_name["Filter"].attrs or not by_name["Filter"].attrs["css"].startswith("#")  # generated id
    delete = by_name["Delete Walk dog"]
    assert delete.attrs["context"].startswith("Walk dog")  # which row the button removes
    assert by_name["Settings"].attrs["href"] == "/settings" and "external" not in by_name["Settings"].attrs
    assert by_name["Promo"].attrs["external"] == "1"
    sort = next(e for e in snap.elements if e.role == "combobox")
    assert sort.attrs["options"] == "Newest | Oldest" and sort.attrs["css"] == 'select[name="sort"]'
    assert snap.url == "http://app.test/" and snap.platform == "web"
    text = snap.compact()
    assert "web hints" in text and "url: http://app.test/" in text and "(leaves the app)" in text
    assert "href=/settings" in by_name["Settings"].short()


async def test_stable_selector_survives_rerender(driver: BrowserDriver) -> None:
    snap = await driver.snapshot()
    add = next(e for e in snap.elements if e.name == "Add")
    box = next(e for e in snap.elements if e.attrs.get("css") == '[data-testid="new-task"]')
    r = await driver.act(Action(kind="type", selector=box.selector(), text="Call mum"))
    assert r.ok, r.error
    # The page re-renders its list (and loses every data-ns-id) before the click.
    await driver.page.evaluate("draw(); document.querySelectorAll('[data-ns-id]').forEach(e => e.removeAttribute('data-ns-id'))")
    r = await driver.act(Action(kind="click", selector=add.selector()))
    assert r.ok, r.error
    names = [e.name for e in (await driver.snapshot()).elements]
    assert "Delete Call mum" in names
    # Row buttons have no stable selector: found by ARIA role and name instead.
    r = await driver.act(Action(kind="click", selector={"role": "button", "name": "Delete Buy milk"}))
    assert r.ok, r.error
    assert "Delete Buy milk" not in [e.name for e in (await driver.snapshot()).elements]


async def test_two_links_to_the_same_page_are_one(driver: BrowserDriver) -> None:
    """The menu and the list both have a link to the add form, after another "Add": by its name the first one was clicked."""
    await driver.page.evaluate("""document.body.insertAdjacentHTML('afterbegin',
        '<a href="/group/add">New</a><a href="/customer/add" style="display:none">New</a>' +
        '<a href="/customer/add">New</a><a href="/customer/add">New</a>');
        document.querySelectorAll('a').forEach(a => a.addEventListener('click', e => {
            e.preventDefault(); document.title = a.getAttribute('href'); }))""")
    r = await driver.act(Action(kind="click", selector={"role": "link", "name": "New", "css": 'a[href="/customer/add"]'}))
    assert r.ok, r.error
    assert await driver.page.title() == "/customer/add"


async def test_links_and_navigation_stay_in_the_app(driver: BrowserDriver) -> None:
    snap = await driver.snapshot()
    promo = next(e for e in snap.elements if e.name == "Promo")
    r = await driver.act(Action(kind="click", selector=promo.selector()))
    assert not r.ok and "leaves the app" in r.error
    assert (await driver.act(Action(kind="navigate", text="https://elsewhere.example/"))).ok is False
    home_hash = state_hash(snap)
    r = await driver.act(Action(kind="navigate", text="#/active"))
    assert r.ok
    assert state_hash(await driver.snapshot()) != home_hash  # same widgets, another route: another screen
    r = await driver.act(Action(kind="navigate", text="/settings"))
    assert r.ok and (await driver.snapshot()).window_title == "Settings"


def test_dangerous_hrefs_are_caught() -> None:
    from nightskill.agents.subagent import _is_dangerous
    from nightskill.drivers.base import Element

    account = Element(id="e1", role="link", name="Account", attrs={"href": "/logout"})
    assert _is_dangerous(account, "learn the task list")
    assert not _is_dangerous(Element(id="e2", role="link", name="Settings", attrs={"href": "/settings"}), "x")


async def test_a_modal_on_top_hides_the_page_under_it(driver: BrowserDriver) -> None:
    # A paywall popup like regex101's "Upgrade To Pro": the page is still in the DOM, but every click lands on the overlay.
    await driver.page.evaluate("""() => {
      const o = document.createElement('div');
      o.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.4);z-index:10';
      o.innerHTML = '<div role="dialog" aria-modal="true" style="background:#fff;margin:80px auto;width:300px">' +
        '<h2>Upgrade To Pro</h2><button type="button" aria-label="Close" id="base-ui-_r_5b_">x</button></div>';
      document.body.appendChild(o);
    }""")
    snap = await driver.snapshot()
    names = [e.name for e in snap.elements]
    assert "Close" in names and "Add" not in names and "Settings" not in names  # only what a click can reach
    assert "Upgrade To Pro" in snap.texts and "Tasks" not in snap.texts
    close = next(e for e in snap.elements if e.name == "Close")
    assert "css" not in close.attrs  # React's useId changes on every render: not a stable selector
    r = await driver.act(Action(kind="click", selector={"role": "button", "name": "Delete Buy milk", "css": "#add"}))
    # Its Close does nothing here: the click fails, and the reason names the popup, so the explorer can react.
    assert not r.ok and "a popup is in the way" in r.error and "Upgrade To Pro" in r.error and "'Close'" in r.error
    assert "did not make it go away" in r.error and "left alone" not in r.error


async def test_web_widgets_that_are_not_html_controls(driver: BrowserDriver) -> None:
    from nightskill.agents import todo

    await driver.page.goto("http://app.test/widgets")
    snap = await driver.snapshot()
    by_name = {e.name: e for e in snap.elements}
    # A code editor is an editable <div>: its text is its value, so a tool can read back what it typed.
    editor = by_name["Test string"]
    assert editor.role == "textbox" and editor.value == "abc 123\ndef 45"
    assert not any(e.name in ("abc 123", "def 45") for e in snap.elements)  # its lines are not controls
    r = await driver.act(Action(kind="type", selector=editor.selector(), text="x1 y22", clear=True))
    assert r.ok, r.error
    assert next(e for e in (await driver.snapshot()).elements if e.name == "Test string").value == "x1 y22"
    # cursor: pointer is inherited: a clickable <div> is one control, not one per inner <div>.
    assert [e.name for e in snap.elements if "Find all matches" in e.name] == ["g Find all matches"]
    assert "insensitive" in by_name["Export PRO"].states  # aria-disabled: a click would time out
    assert "2 matches" in snap.texts  # result text in a <span>, not only headings and paragraphs
    assert by_name["Theme"].value == "Dark"  # what a combo box built from a button has chosen
    assert by_name["Pattern"].value == ""  # an empty editor's placeholder is not its text, nor a control
    assert not any(e.name.startswith("Insert your") for e in snap.elements)
    assert 'import re\ncompile("x+")' in snap.texts and "import" not in snap.texts  # code is one text
    # A list of <div>s is a list: reads of items see its entries.
    rows = [e.name for e in snap.elements if e.role == "listitem"]
    assert rows == ["digits: 123 at 4-7", "digits: 45 at 12-14", "digits: 9 at 20-21"]
    # Long, alike entries are content: one goes on the todo list, and the list is not part of the screen's identity.
    refs = [e for e in snap.elements if e.attrs.get("repeat") and e.role == "button"]
    assert len(refs) == 4 and "(one of 4 alike entries)" in refs[0].short()
    items = [i["describe"] for i in todo.screen_items(snap, "h", lambda el: False)]
    assert sum("character" in d for d in items) == 1
    assert not any("Upgrade" in d for d in items)  # selling the product teaches nothing about it
    assert by_name["Dismiss"].attrs.get("live") == "1"
    before = state_hash(snap)
    r = await driver.act(Action(kind="click", selector={"role": "button", "name": "Dismiss"}))
    assert r.ok, r.error
    assert state_hash(await driver.snapshot()) == before  # a notification that went away leaves the screen where it was
    await driver.page.evaluate("document.querySelector('section button').textContent = 'Any digit \\\\d'")
    assert state_hash(await driver.snapshot()) == before


async def test_select_in_a_combo_box_that_is_not_a_select(driver: BrowserDriver) -> None:
    await driver.page.goto("http://app.test/widgets")
    await driver.snapshot()
    r = await driver.act(Action(kind="select", selector={"role": "combobox", "name": "Language: PHP"}, text="Golang"))
    assert r.ok, r.error
    assert any(e.name == "Language: Golang" for e in (await driver.snapshot()).elements)
    # A searchable one shows its options only after typing.
    r = await driver.act(Action(kind="select", selector={"role": "combobox", "name": "Flavor"}, text="Rust"))
    assert r.ok, r.error
    assert await driver.page.input_value("#flavor") == "Rust"
    r = await driver.act(Action(kind="select", selector={"role": "combobox", "name": "Flavor"}, text="Cobol"))
    assert not r.ok and "no option 'Cobol'" in r.error


async def test_a_notification_on_top_does_not_block_a_click(driver: BrowserDriver) -> None:
    # regex101's "v14.6 is here!" toast slides over the Quick Reference entries a moment after the page loads.
    await driver.page.evaluate("""() => {
      const t = document.createElement('div'); t.setAttribute('role', 'region'); t.setAttribute('aria-live', 'polite');
      t.style.cssText = 'position:fixed;left:0;top:0;width:100vw;height:100vh;z-index:9';
      t.innerHTML = '<div role="dialog">v2 is here!</div>'; document.body.appendChild(t);
      window.clicked = 0; document.getElementById('add').addEventListener('click', () => window.clicked++);
    }""")
    r = await driver.act(Action(kind="click", selector={"role": "button", "name": "Add", "css": "#add"}))
    assert r.ok, r.error
    assert await driver.page.evaluate("window.clicked") == 1
    r = await driver.act(Action(kind="type", selector={"role": "button", "name": "Add", "css": "#add"}, text="x"))
    assert not r.ok and "not a text field" in r.error  # typing into a button fails at once, with the reason


async def test_launch_after_close_starts_a_new_browser(monkeypatch: pytest.MonkeyPatch) -> None:
    """The slot daemon closes the driver when the next run is for another web app, then launches with
    the same driver: that launch must start a new browser, not reuse the closed one."""
    real_launch = None

    async def headless(self, **kwargs):  # noqa: ANN001, ANN003
        kwargs["headless"] = True
        return await real_launch(self, **kwargs)

    from playwright.async_api._generated import BrowserType

    real_launch = BrowserType.launch
    monkeypatch.setattr(BrowserType, "launch", headless)
    d = BrowserDriver()
    try:
        await d.launch({"name": "one", "url": "data:text/html,<title>One</title><button>A</button>"})
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"chromium not available: {exc}")
    await d.close()
    await d.launch({"name": "two", "url": "data:text/html,<title>Two</title><button>B</button>"})
    snap = await d.snapshot()
    assert snap.window_title == "Two" and not snap.error
    await d._browser.close()
    await d.launch({"name": "two", "url": "data:text/html,<title>Again</title>"})  # a crashed browser is replaced too
    assert (await d.snapshot()).window_title == "Again"
    await d.close()


def test_xdotool_keys_map_to_playwright_names() -> None:
    from nightskill.drivers.browser import _pw_key

    assert _pw_key("alt+Left") == "Alt+ArrowLeft"
    assert _pw_key("ctrl+Return") == "Control+Enter"
    assert _pw_key("Page_Down") == "PageDown"
    assert _pw_key("a") == "a"


SPA = """<!doctype html><title>Crates</title><main id="app"><h1>Crates</h1>
<a href="/crates/serde" onclick="event.preventDefault(); go()">serde</a></main>
<script>
  async function go() {
    const data = await (await fetch('/api/serde')).json();   // the page is drawn only when the data is back
    history.pushState({}, '', '/crates/serde');
    document.title = data.name;
    document.getElementById('app').innerHTML = `<h1>${data.name}</h1><a href="#">Dependencies</a>`;
  }
</script>"""


@pytest.fixture
def slow_spa():
    """A single page app on a real local server whose data request takes 0.8 s."""
    import http.server
    import threading
    import time

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            if self.path.startswith("/api/"):
                time.sleep(0.8)
                body, ctype = b'{"name": "serde v1.0"}', "application/json"
            else:
                body, ctype = SPA.encode(), "text/html"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # noqa: ANN002
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/"
    server.shutdown()


async def test_a_click_waits_for_the_page_it_starts(slow_spa: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The snapshot after a click shows the page the click opened, not the old one: otherwise the effect
    of the click is credited to the next action (seen on crates.io)."""
    from playwright.async_api._generated import BrowserType

    real_launch = BrowserType.launch

    async def headless(self, **kwargs):  # noqa: ANN001, ANN003
        kwargs["headless"] = True
        return await real_launch(self, **kwargs)

    monkeypatch.setattr(BrowserType, "launch", headless)
    d = BrowserDriver()
    try:
        await d.launch({"name": "crates", "url": slow_spa})
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"chromium not available: {exc}")
    try:
        r = await d.act(Action(kind="click", selector={"role": "link", "name": "serde"}))
        assert r.ok, r.error
        snap = await d.snapshot()
        assert snap.window_title == "serde v1.0"
        assert any(e.name == "Dependencies" for e in snap.elements)
        waited = await d.settle()  # a calm page costs little
        assert waited < 1.0
    finally:
        await d.close()


CANVAS = """<!doctype html><title>Board</title><canvas id="board" aria-label="Drawing canvas" width="600" height="400"
  style="border:1px solid #ccc"></canvas>
<canvas width="600" height="400" style="position:absolute;left:8px;top:8px;pointer-events:none"></canvas>
<button style="position:absolute;left:280px;top:190px">Welcome! Start drawing</button>
<script>
  const c = document.getElementById('board'), g = c.getContext('2d'); let start = null;
  g.fillStyle = '#fff'; g.fillRect(0, 0, 600, 400);
  c.addEventListener('mousedown', e => { start = [e.offsetX, e.offsetY]; });
  c.addEventListener('mouseup', e => { if (!start) return; g.strokeStyle = '#000'; g.lineWidth = 4;
    g.strokeRect(start[0], start[1], e.offsetX - start[0], e.offsetY - start[1]); start = null; });
</script>"""


def test_drag_fractions() -> None:
    from nightskill.drivers.base import DRAG_DEFAULT, drag_fractions, drag_points

    assert drag_fractions("0.2,0.3 -> 0.6,0.7") == (0.2, 0.3, 0.6, 0.7)
    assert drag_fractions("from 0.1, 0.1 to 1.5, .5") == (0.1, 0.1, 1.0, 0.5)  # clamped to the box
    assert drag_fractions("") == drag_fractions("somewhere") == DRAG_DEFAULT
    assert drag_points((100, 50, 200, 100), "0,0 -> 1,1") == (100, 50, 300, 150)


async def test_drag_draws_on_a_canvas_and_the_snapshot_sees_it(driver: BrowserDriver) -> None:
    await driver.page.set_content(CANVAS)
    before = await driver.snapshot()
    assert any(t.startswith("canvas ") and t.endswith(": empty") for t in before.texts)
    # the overlay in its middle does not hide the canvas; the one that ignores the mouse is not a control
    assert [e.name for e in before.elements if e.role == "canvas"] == ["Drawing canvas"]
    canvas = next(e for e in before.elements if e.name == "Drawing canvas")
    r = await driver.act(Action(kind="drag", selector=canvas.selector(), text="0.2,0.2 -> 0.7,0.8"))
    assert r.ok, r.error
    after = await driver.snapshot()
    ink = next(t for t in after.texts if t.startswith("canvas "))
    assert "drawn in" in ink
    assert canvas.role == "canvas" and "drag" in canvas.actions
    assert Action(kind="drag", selector=canvas.selector(), text="0.2,0.2 -> 0.7,0.8").describe() == \
        "drag in canvas 'Drawing canvas' from 0.2,0.2 to 0.7,0.8"


async def test_alt_left_goes_back_a_page_also_from_a_text_field(driver: BrowserDriver) -> None:
    r = await driver.act(Action(kind="navigate", text="/settings"))
    assert r.ok and driver.page.url.endswith("/settings")
    r = await driver.act(Action(kind="key", keys="alt+Left"))
    assert r.ok, r.error
    assert driver.page.url == "http://app.test/"
    r = await driver.act(Action(kind="type", selector={"role": "textbox", "name": "What needs doing?"}, text="x"))
    assert r.ok, r.error
    r = await driver.act(Action(kind="key", keys="alt+Right"))
    assert r.ok and driver.page.url.endswith("/settings")


LATE = ("<title>Late</title><button>Versions list</button><script>setTimeout(() => {"
        "const b = document.createElement('button'); b.textContent = '42 Versions';"
        "b.onclick = () => document.title = 'Opened'; document.body.appendChild(b)}, 1200)</script>")


async def test_an_action_waits_for_a_control_that_renders_late(monkeypatch: pytest.MonkeyPatch) -> None:
    """A generated tool runs faster than the explorer: a list that renders after the page settles must
    still be clicked, and a missing control is named with the similar ones the page shows."""
    from urllib.parse import quote

    from playwright.async_api._generated import BrowserType

    real_launch = BrowserType.launch

    async def headless(self, **kwargs):  # noqa: ANN001, ANN003
        kwargs["headless"] = True
        return await real_launch(self, **kwargs)

    monkeypatch.setattr(BrowserType, "launch", headless)
    d = BrowserDriver()
    try:
        await d.launch({"name": "late", "url": "data:text/html," + quote(LATE)})
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"chromium not available: {exc}")
    try:
        r = await d.act(Action(kind="click", selector={"role": "button", "name": "42 Versions"}))
        assert r.ok, r.error
        assert (await d.snapshot()).window_title == "Opened"
        r = await d.act(Action(kind="click", selector={"role": "button", "name": "All Versions"}))
        assert not r.ok
        assert "button 'All Versions'" in r.error and "'42 Versions'" in r.error
    finally:
        await d.close()


@pytest.mark.asyncio
async def test_browser_shows_no_automation_traces(tmp_path) -> None:
    """A bot check reads the traces of an automated browser and then never lets the page through."""
    page = tmp_path / "p.html"
    page.write_text("<!doctype html><title>t</title><p>hi</p>")
    # Headless, like the driver fixture: a headed browser needs a display, and without one this test only skipped.
    d = BrowserDriver(headless=True, profile_dir="", cdp_url="")
    try:
        try:
            await d.launch({"url": page.as_uri()})
        except Exception as exc:  # noqa: BLE001 - no browser on this machine, as the driver fixture does
            pytest.skip(f"chromium not available: {exc}")
        seen = await d.page.evaluate(
            "() => ({wd: navigator.webdriver, plugins: navigator.plugins.length, chrome: !!window.chrome,"
            " langs: navigator.languages.length})")
    finally:
        await d.close()
    assert seen["wd"] is False
    assert seen["plugins"] > 0 and seen["chrome"] and seen["langs"] > 0


ADMIN_LIST = """<title>Orders</title><main><ul class="tools"><li><a href="/add">ADD ORDER</a></li></ul>
<table><thead><tr><th>ID</th><th>Customer</th><th>Status</th></tr></thead><tbody>
<tr><td>1</td><td>Ada Lovelace</td><td><select><option>New</option><option selected>Paid</option><option>Shipped</option></select></td></tr>
</tbody></table></main>
<nav><details><summary>By status</summary><ul><li><a href="#" id="paid" onclick="window.picked='Paid'">Paid</a></li></ul></details></nav>"""


async def test_an_admin_list_reads_as_its_rows(driver: BrowserDriver) -> None:
    # Django admin: a search can leave one row, a row's status is an editable dropdown, filters fold.
    await driver.page.set_content(ADMIN_LIST)
    snap = await driver.snapshot()
    rows = [e.name for e in snap.elements if e.role == "listitem" and "Ada" in e.name]
    assert rows == ["1 Ada Lovelace Paid"]  # one row is still a row; the dropdown reads as its chosen value
    r = await driver.act(Action(kind="click", selector={"role": "link", "name": "Paid", "css": "#paid"}))
    assert r.ok, r.error  # inside a folded <details>: unfolded first, as a person would
    assert await driver.page.evaluate("window.picked") == "Paid"


TABLE = """<title>Customers</title>
<ul class="messagelist"><li class="success">The customer was changed successfully.</li></ul>
<table><thead><tr><th><input type="checkbox" aria-label="Select all"></th><th>Name &#9650;</th><th>Status</th></tr></thead>
<tbody><tr><td><input type="checkbox"></td><td><a href="/c/1">Ada Lovelace</a></td>
<td><select name="status"><option value="lead">Lead</option><option value="active" selected>Active</option></select></td></tr>
<tr><td><input type="checkbox"></td><td><a href="/c/2">Alan Turing</a></td><td>Lead</td></tr></tbody></table>
<div style="height:2000px"></div><input type="submit" name="_save" value="Save" onclick="document.title='saved'">"""


async def test_snapshot_reads_tables_as_records_and_finds_controls_below_the_fold(driver: BrowserDriver) -> None:
    await driver.page.set_content(TABLE)
    snap = await driver.snapshot()
    table = snap.tables[0]
    assert table["columns"] == ["", "Name", "Status"]  # the sort arrow is not part of the column name
    assert table["rows"][0][1:] == ["Ada Lovelace", "Active"] and table["rows"][1][1:] == ["Alan Turing", "Lead"]
    assert snap.messages == ["The customer was changed successfully."]
    assert next(e for e in snap.elements if e.role == "combobox").value == "Active"  # the option shown, not "active"
    assert "_save" not in {e.name for e in snap.elements}  # out of view
    res = await driver.act(Action(kind="click", selector={"role": "button", "name": "_save"}))
    assert res.ok and await driver.page.title() == "saved"


async def test_a_window_that_closed_unseen_hands_back_to_the_one_under_it(driver: BrowserDriver) -> None:
    # A popup that closed before its close event reached the driver left self.page closed, and every later
    # step failed with "Target page, context or browser has been closed".
    popup = await driver._context.new_page()
    driver._openers, driver.page = [driver.page], popup
    await popup.close()
    snap = await driver.snapshot()
    assert not snap.error and snap.url == "http://app.test/" and not driver._openers


async def test_the_app_opens_again_when_its_only_window_closed(driver: BrowserDriver) -> None:
    await driver._context.route("http://app.test/**", lambda route: route.fulfill(
        content_type="text/html", body="<title>Tasks</title><h1>Tasks</h1>"))
    await driver.page.close()
    snap = await driver.snapshot()
    assert not snap.error and snap.url == "http://app.test/" and not driver.page.is_closed()


async def test_a_form_with_a_field_named_id_does_not_break_the_snapshot(driver: BrowserDriver) -> None:
    # osTicket's ticket page: <input name="id"> makes form.id that input, not a string.
    await driver.page.set_content('<title>Ticket</title><form><input type="hidden" name="id" value="1">'
                                  '<textarea aria-label="Reply"></textarea><button>Post Reply</button></form>')
    snap = await driver.snapshot()
    assert not snap.error and "Post Reply" in [e.name for e in snap.elements]


async def test_a_line_over_a_whole_table_sums_it_up_and_names_no_column(driver: BrowserDriver) -> None:
    """OpenStreetMap's directions: "Distance: 443km. Time: 4:38." stood in every row of the answer, as a column's name."""
    await driver.page.set_content("""<title>Map</title><table><thead><tr><td colspan="2">Distance: <output>443km</output>.
        Time: <output>4:38</output>.</td><td><button>Units</button></td></tr></thead>
        <tbody><tr><td></td><td>1. Start on Main Street</td><td>60m</td></tr><tr><td></td><td>2. Turn left</td><td>70m</td></tr></tbody></table>
        <table><thead><tr><th colspan="2">Name</th></tr></thead><tbody><tr><td>Ada</td><td>1</td></tr></tbody></table>""")
    snap = await driver.snapshot()
    assert "Distance: 443km. Time: 4:38." in snap.texts
    assert [t["columns"] for t in snap.tables] == [["Name"]]


async def test_a_page_that_says_it_is_loading_is_waited_for(driver: BrowserDriver, monkeypatch: pytest.MonkeyPatch) -> None:
    """OpenStreetMap shows "Loading..." while a route is computed, and nothing else moves: the route was read without it."""
    await driver.page.set_content("""<title>Map</title><button onclick="route()">Go</button><div id="out"></div><script>
        function route() { out.innerHTML = '<div role="status">Loading...</div>'; setTimeout(() => out.textContent = 'Distance: 443km', 1500) }
        </script>""")
    assert await driver.settle() < 1  # nothing says that it loads
    r = await driver.act(Action(kind="click", selector={"role": "button", "name": "Go"}))
    assert r.ok, r.error
    assert await driver.page.inner_text("#out") == "Distance: 443km"
    # one that never goes away (a widget that is blocked) costs its time once
    monkeypatch.setattr(browser_mod, "LOADING_MAX_S", 0.8)
    await driver.page.set_content('<title>Shop</title><div class="ad" aria-busy="true">Ad</div><div hidden role="status">Loading...</div>')
    assert await driver.settle() >= 0.8
    assert await driver.settle() < 0.8
