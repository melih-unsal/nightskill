"""What a job saves is what this run typed, by the site's own words. No model."""

from __future__ import annotations

import http.server
import threading

import pytest
from test_watch import chromium  # noqa: F401 - a fixture

from nightskill import jobs, web_job
from nightskill.confirm import tied, told
from nightskill.studio.runs import kind_of

LINK = r'The customer\nlink "(?P<saved>[^"\n]+)"\nurl: [^\n]+\nwas added'
PAGE = """<!doctype html><title>CRM</title><label>Name<input id=n></label><label>City<input id=c></label><button id=b>Save</button><p id=o></p><script>
b.onclick = () => { count = 1; o.innerHTML = 'The customer <a href=/x></a> was added'; o.firstElementChild.textContent = SAYS; };</script>"""


@pytest.fixture
def site(tmp_path, monkeypatch):
    """One page, as the test wants it."""
    page = {"html": ""}

    class Site(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(page["html"].encode())

        def log_message(self, *_: object) -> None:
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(web_job, "WAIT_S", 2.0)
    page["at"] = f"127.0.0.1:{server.server_port}"
    yield page
    server.shutdown()


async def run(job: web_job.WebJob, given: dict[str, str]) -> str:
    browser = web_job.Browser()
    try:
        return await web_job.run(job, given, browser)
    finally:
        await browser.close()


def add(site: dict, pattern: str = LINK) -> web_job.WebJob:
    job = web_job.WebJob("add-customer", "Adds a customer", site["at"], [
        f"await page.goto('http://{site['at']}/');", "await page.getByLabel('Name').fill('<<name>>');", "await page.getByLabel('City').fill('<<city>>');",
        "await page.getByRole('button', { name: 'Save' }).click();"], [{"step": 3, "pattern": pattern}], "<<saved>> was added",
        inputs={"name": {"example": "Owen Weber"}, "city": {"example": "Dallas"}}, acts=True)
    web_job.save(job)
    return job


def test_a_group_that_found_an_input_asks_for_the_input():
    values = {"name": "Owen Weber", "copy": "x", "number": "3", "login.user": "Demo User"}
    assert tied(r'link "(?P<a>[^"\n(\]]+(?:x|\))?)" (?P<b>\d+)', {"a": "OWEN  weber", "b": "3"}, values) == r'link "(?P<a><<name>>)" (?P<b>\d+)'
    assert tied("(?P<a>.+)", {"a": "Demo User"}, values) == "(?P<a>.+)", "never a login"
    assert tied("(?P<a>.+)", {"a": "Owen Weber"}, {**values, "copy": "Owen Weber"}) == "(?P<a>.+)", "which of the two is not known"
    assert tied("(?P<a><<name>>)", {"a": "Owen Weber"}, values) == "(?P<a><<name>>)"


@pytest.mark.parametrize(("value", "on_page", "is_it"), [
    ("Owen Weber", "owen  weber", True), (" Owen Weber ", "Owen Weber", True), ("Owen Weber", "Owen Webers", False), ("a.b", "axb", False),
    ('The "Big" Shop', 'The \\"Big\\" Shop', True), ("A very long name of a company in Dallas", "A very long name of a comp...", True),
    ("A very long name of a company in Dallas", "A very long street in a town...", False), ("<<city>>", "<<city>>", True)])
def test_a_site_says_a_value_again_in_its_own_way(value, on_page, is_it):
    found = web_job.find(f'link "{on_page}"', {"pattern": 'link "(?P<a><<name>>)"$'}, {"name": value, "city": "Dallas"})
    assert bool(found) is is_it


def test_an_empty_input_asks_for_nothing():
    assert told("  ") == r'[^"\n]*'


@pytest.mark.usefixtures("chromium")
async def test_another_record_is_not_done(site):  # noqa: F811
    job = add(site, LINK.replace(r'[^"\n]+', "<<name>>"))
    site["html"] = PAGE.replace("SAYS", "n.value.toUpperCase()")
    assert await run(job, {"name": "Mei Tanaka"}) == "MEI TANAKA was added"
    site["html"] = PAGE.replace("SAYS", "'Somebody Else'")
    with pytest.raises(web_job.WebJobError, match="done for 'Somebody Else', not 'Mei Tanaka'") as stopped:
        await run(job, {"name": "Mei Tanaka"})
    assert web_job.row_failed(job, stopped.value) == "unsure" and kind_of(stopped.value) == "another"


@pytest.mark.usefixtures("chromium")
async def test_a_job_from_before_learns_it_from_its_next_run(site):  # noqa: F811
    site["html"] = PAGE.replace("SAYS", "n.value")
    job = add(site)
    await run(job, {})
    assert jobs.path(job.name).read_text().count("<<name>>") == 1, "the example says nothing: it may be the same by accident"
    await run(web_job.load(job.name), {"name": "Mei Tanaka"})
    assert web_job.load(job.name).reads[0]["pattern"] == LINK.replace(r'[^"\n]+', "<<name>>")
    site["html"] = PAGE.replace("SAYS", "'Mei Tanaka'")
    with pytest.raises(web_job.WebJobError, match="not 'Jon Reed'"):
        await run(web_job.load(job.name), {"name": "Jon Reed"})


@pytest.mark.usefixtures("chromium")
async def test_a_job_that_somebody_shared_stays_as_it_was(site):  # noqa: F811
    site["html"] = PAGE.replace("SAYS", "n.value")
    job = add(site)
    job.shared = "a link"
    web_job.save(job)
    await run(job, {"name": "Mei Tanaka"})
    assert web_job.load(job.name).reads == [{"step": 3, "pattern": LINK}]
