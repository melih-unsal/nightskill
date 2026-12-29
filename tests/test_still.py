"""What is not on a page that came to rest is not waited for, and what a page still loads is."""

from __future__ import annotations

import http.server
import threading
import time

import pytest

from nightskill import still
from nightskill import web_job as W
from test_watch import chromium  # noqa: F401 - a fixture

PAGES = {
    "/rest": "<p>Nothing here</p>",
    "/late": "<p>One moment</p><script>fetch('/slow').then(r => r.text()).then(t => { document.body.innerHTML = '<button>Go</button><p>Total: ' + t + '</p>'; });</script>",
    "/bar": "<p role=progressbar>Loading</p><script>setTimeout(() => { document.body.innerHTML = '<button>Go</button><p>Total: 7</p>'; }, 3000);</script>",
    "/shop": """<label>Search <input id=q></label><button onclick="fetch('/slow').then(r => r.text()).then(() => { list.innerHTML = '<p>Price: 4</p>'; })">Go</button><div id=list><p>Price: 9</p></div>""",
    "/first": """<button onclick="fetch('/slow').then(() => { list.innerHTML = '<p>Price: 4</p>'; })">Go</button><div id=list></div><script>
                 fetch('/soon').then(() => { list.innerHTML = '<p>Price: 9</p>'; });</script>""",
    "/late-list": """<button onclick="fetch('/x').then(() => { list.innerHTML = '<p>Price: 4</p>'; })">Go</button><div id=list></div><script>
                 fetch('/soon').then(() => { list.innerHTML = '<p>Price: 9</p>'; });</script>""",
    "/same": "<button onclick=\"document.title = 'done'\">Go</button><p>Price: 9</p>",
}


@pytest.fixture
def site():
    class Pages(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            time.sleep({"/slow": 3, "/soon": 1.5}.get(self.path, 0))
            body = "7" if self.path == "/slow" else f"<title>x</title>{PAGES.get(self.path, '')}"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args: object) -> None:
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pages)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


async def _run(url: str, click: bool) -> tuple[str, float]:
    steps = [f'await page.goto("{url}");', *(['await page.getByRole("button", { name: "Go", exact: true }).click();'] if click else [])]
    job = W.WebJob(name="x", title="x", description="x", site=url.split("//")[1].split("/")[0], steps=steps, reads=[] if click else [{"step": 0, "pattern": r"Total: (?P<total>\d+)"}],
                   answer="" if click else "<<total>>")
    browser, began = W.Browser(), time.monotonic()
    try:
        return await W.run(job, {}, browser), time.monotonic() - began
    except W.WebJobError as exc:
        return f"stopped: {exc}", time.monotonic() - began
    finally:
        await browser.close()


@pytest.mark.usefixtures("chromium")
@pytest.mark.parametrize("click", [True, False])
async def test_a_page_at_rest_is_not_waited_for_and_one_that_loads_is(site, monkeypatch, click):
    monkeypatch.setattr(still, "QUIET_S", 1.5)
    said, took = await _run(f"{site}/rest", click)
    assert said.startswith("stopped: ") and took < W.WAIT_S - 3
    for page in "/late", "/bar":  # longer than a page at rest gets
        said, _ = await _run(f"{site}{page}", click)
        assert said == ("" if click else "7"), page


@pytest.mark.usefixtures("chromium")
async def test_what_stood_there_before_the_click_is_not_the_answer(site):
    """A shop shows its first products until the search is done. The price of one of them is no answer."""
    for path, price in ("/shop", "4"), ("/first", "4"), ("/late-list", "4"), ("/same", "9"):
        job = W.WebJob(name="x", title="x", description="x", site=site.split("//")[1], steps=[f'await page.goto("{site}{path}");', 'await page.getByRole("button", { name: "Go", exact: true }).click();'],
                       reads=[{"step": 1, "pattern": r"^Price: (?P<price>\d+)$"}], answer="<<price>>")
        browser = W.Browser()
        try:
            assert await W.run(job, {}, browser) == price
        finally:
            await browser.close()
