"""BrowserDriver against a real (headless) Chromium: what the DOM adds beyond an accessibility tree."""

from __future__ import annotations

import pytest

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
        body = "<title>Settings</title><h1>Settings</h1>" if route.request.url.endswith("/settings") else PAGE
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
    assert not r.ok and "intercepts pointer events" in r.error  # the reason survives, so the explorer can react
