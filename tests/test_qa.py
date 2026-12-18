"""QA mode: walk a web app, click what is safe, and report its bugs instead of learning tools."""

from __future__ import annotations

import json
import threading
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from typer.testing import CliRunner

from nightskill import qa as Q
from nightskill.cli import app as cli

PAGES = {
    "/": """<!doctype html><html lang="en"><head><title>Shop</title></head><body>
<h1>Shop</h1>
<a href="/about">About us</a> <a href="/broken">Old offers</a> <a href="/logout">Log out</a>
<a href="https://elsewhere.example/">Partner</a> <a href="/catalog.pdf">Catalog</a>
<img src="/logo.png">
<button onclick="null.details()">Show details</button>
<button onclick="fetch('/deleted')">Delete all</button>
<button></button>
<input type="text" placeholder="Search">
<script>console.error("cart failed to load")</script>
</body></html>""",
    "/about": """<!doctype html><html lang="en"><head><title>About</title></head><body>
<p>Total: NaN items</p><p>Oops, [object Object]</p><a href="/">Home</a>
<pre><code>raise ValueError  # Internal Server Error</code></pre><p hidden>Something went wrong</p>
<script>fetch('/api/missing')</script>
</body></html>""",
}


class Shop(BaseHTTPRequestHandler):
    hits: list[str] = []

    def do_GET(self) -> None:  # noqa: N802
        Shop.hits.append(self.path)
        if self.path in PAGES:
            body, status, kind = PAGES[self.path].encode(), 200, "text/html"
        elif self.path == "/logo.png":
            body, status, kind = b"", 200, "image/png"
        elif self.path == "/api/missing":
            body, status, kind = b"boom", 500, "text/plain"
        else:
            body, status, kind = b"not here", 404, "text/plain"
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a) -> None:
        pass


@pytest.fixture
def shop():
    Shop.hits = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), Shop)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/"
    server.shutdown()


def _crawl(url: str, **kw) -> Q.QAResult:
    try:
        return Q.run(url, **kw)
    except Exception as exc:  # noqa: BLE001
        if "Executable doesn't exist" in str(exc) or "playwright install" in str(exc):
            pytest.skip(f"chromium not available: {exc}")
        raise


# the pure parts --------------------------------------------------------------------------------------------------


def test_which_links_are_followed() -> None:
    start = "http://shop.test/"
    assert Q.visit_ok("http://shop.test/about", "About", start)
    assert not Q.visit_ok("https://elsewhere.example/", "Partner", start)
    assert not Q.visit_ok("http://shop.test/logout", "Log out", start)
    assert not Q.visit_ok("http://shop.test/items/7/delete", "x", start)
    assert not Q.visit_ok("http://shop.test/catalog.pdf", "Catalog", start)
    assert not Q.visit_ok("mailto:a@b.c", "Mail", start)


def test_which_buttons_are_clicked() -> None:
    for ok in ("Show details", "Next page", "Open filters", "Add to list"):
        assert Q.click_ok(ok), ok
    for no in ("Delete all", "Log out", "Pay now", "Send", "Remove", "Save", "Submit", "", "x" * 70):
        assert not Q.click_ok(no), no


def test_error_texts() -> None:
    assert Q.error_texts("Total: NaN items") == ["Total: NaN items"]
    assert Q.error_texts("Traceback (most recent call last): File x")[0].startswith("Traceback")
    assert Q.error_texts("Bananas and NaNcy") == [] and Q.error_texts("version 1.NaN") == []
    long = "Our products today: Desk lamp $24.00, Office chair: $NaN, Standing desk $310.00 and more in store soon, with free delivery on every order over fifty dollars"
    (err, context), = Q.error_hits(long)
    assert err == "NaN" and context.startswith("...") and context.endswith("...")
    words = long.split()
    assert all(w in words for w in context.strip(".").split())  # whole words only, no "oducts"


def test_reports_and_ci_exit() -> None:
    res = Q.QAResult(start="http://shop.test/", pages=[{"url": "http://shop.test/", "seconds": 0.2, "status": 200,
                                                         "clicked": ["Show details"]}])
    res.add(Q.Finding("js-exception", "TypeError: x is null", "http://shop.test/", "TypeError: x is null",
                      ["open http://shop.test/", "click the button 'Show details'"]))
    res.add(Q.Finding("js-exception", "TypeError: x is null", "http://shop.test/", "TypeError: x is null"))  # same
    res.add(Q.Finding("a11y", "an image has no alt text", "http://shop.test/", "img /logo.png"))
    assert len(res.findings) == 2 and res.counts() == {"high": 1, "medium": 0, "low": 1}
    md = Q.to_markdown(res, "shop")
    assert "**1 high**" in md and "2. click the button 'Show details'" in md and "| 1 | high | js-exception" in md
    suite = ET.fromstring(Q.to_junit(res, "shop").split("?>", 1)[1])
    assert suite.get("failures") == "2" and int(suite.get("tests")) == 7
    assert Q.fails(res, "high") and Q.fails(res, "low") and not Q.fails(res, "never")
    res.findings = [f for f in res.findings if f.severity == "low"]
    assert not Q.fails(res, "high") and not Q.fails(res, "medium") and Q.fails(res, "low")


def test_gaps_of_a_learned_app(tmp_path) -> None:
    app = tmp_path / "crm"
    (app / "mcp_server").mkdir(parents=True)
    (app / "report.md").write_text("# crm\n\n## Verified tools\n- crm_add\n\n## Skipped or failed\n\n"
                                   "- crm_export: the Export button opens a download\n\n## Cost breakdown\n")
    (app / "mcp_server" / "health.json").write_text(json.dumps({"failing": {"crm_add": "click failed"}}))
    found = Q.gaps(app)
    assert [f.what for f in found] == ["crm_export: the Export button opens a download", "the tool crm_add fails on the app now"]
    assert all(f.kind == "gap" for f in found)


# a real crawl -----------------------------------------------------------------------------------------------------


def test_a_crawl_finds_the_bugs_and_never_clicks_danger(shop) -> None:
    res = _crawl(shop, max_pages=10)
    kinds = {f.kind for f in res.findings}
    assert {"js-exception", "console-error", "http-error", "error-text", "a11y"} <= kinds, res.findings
    whats = " | ".join(f.what for f in res.findings)
    assert "404 /broken" in whats and "500 /api/missing" in whats and "NaN" in whats
    [shown] = [f for f in res.findings if f.kind == "error-text"]  # one per page, code and hidden text left out
    assert shown.page.endswith("/about") and "NaN" in shown.detail and "[object Object]" in shown.detail
    assert "Internal Server Error" not in shown.detail and "went wrong" not in shown.detail
    assert "an image has no alt text" in whats and "a button has no name" in whats and "field has no label" in whats
    crash = next(f for f in res.findings if f.kind == "js-exception")
    assert crash.steps[-1] == "click the button 'Show details'"
    # never followed or clicked
    assert "/logout" not in Shop.hits and "/deleted" not in Shop.hits and "/catalog.pdf" not in Shop.hits
    assert "Delete all" in res.skipped
    assert {urlparse_path(p["url"]) for p in res.pages} == {"/", "/about", "/broken"}


def urlparse_path(url: str) -> str:
    from urllib.parse import urlparse

    return urlparse(url).path


def test_the_qa_command_writes_the_reports(shop, tmp_path) -> None:
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            if not Path(p.chromium.executable_path).exists():
                pytest.skip("chromium not available")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"chromium not available: {exc}")
    res = CliRunner().invoke(cli, ["qa", shop, "--out", str(tmp_path), "--pages", "5"])
    assert res.exit_code == 1, res.output  # high findings
    assert (tmp_path / "qa_report.md").exists() and (tmp_path / "qa_junit.xml").exists()
    data = json.loads((tmp_path / "qa_findings.json").read_text())
    assert data["counts"]["high"] >= 1 and data["pages"]
    res = CliRunner().invoke(cli, ["qa", shop, "--out", str(tmp_path), "--pages", "1", "--no-click", "--fail-on",
                                   "never"])
    assert res.exit_code == 0, res.output


def test_the_qa_command_refuses_what_it_cannot_test() -> None:
    res = CliRunner().invoke(cli, ["qa", "calculator"])
    assert res.exit_code == 2 and "desktop app" in res.output
    res = CliRunner().invoke(cli, ["qa", "photoshopp"])
    assert res.exit_code == 2 and "unknown app" in res.output
    res = CliRunner().invoke(cli, ["qa", "http://x.test/", "--fail-on", "sometimes"])
    assert res.exit_code == 2
