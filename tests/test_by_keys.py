"""A field that does not notice a text gets it key by key, and the job remembers it. No model."""

from __future__ import annotations

import pytest
from test_confirm import run, site  # noqa: F401 - a fixture
from test_watch import chromium  # noqa: F401 - a fixture

from nightskill import web_job

EDITOR = """<!doctype html><title>Post</title><div id=e role=textbox aria-label=Post contenteditable style="min-height:40px;white-space:pre-wrap"></div>
<label>Title<input id=t></label><button id=b DISABLED>Send</button><p id=o></p><script>let keys = 0, sent = 0;
e.onkeydown = x => { keys++; if (x.key === 'Enter' && !x.shiftKey) { x.preventDefault(); sent++; } }; SCRIPT
b.onclick = () => { o.textContent = 'Posted: ' + e.innerText.trim().replaceAll('\\n', ' / ') + ' as ' + t.value + ', ' + (keys ? 'typed' : 'filled') + ', sent early ' + sent; };</script>"""


def post(site: dict) -> web_job.WebJob:  # noqa: F811
    job = web_job.WebJob("write-post", "Writes a post", site["at"], [
        f"await page.goto('http://{site['at']}/');", "await page.getByRole('textbox', { name: 'Post' }).fill('<<text>>');",
        "await page.getByLabel('Title').fill('<<title>>');", "await page.getByRole('button', { name: 'Send' }).click();"],
        [{"step": 3, "pattern": r"(?P<said>Posted: [^\n]+)"}], "<<said>>", inputs={"text": {"example": "hi"}, "title": {"example": "T"}}, acts=True)
    web_job.save(job)
    return job


GREY = "e.onkeyup = () => { b.disabled = false; };"  # only real keys count
EMPTIED = "e.oninput = () => { if (!keys) e.textContent = ''; };"  # what was put in at once is thrown away


@pytest.mark.parametrize(("disabled", "script"), [("disabled", GREY), ("", EMPTIED)])
@pytest.mark.usefixtures("chromium")
async def test_an_editor_that_does_not_notice_gets_it_key_by_key(site, disabled, script, monkeypatch):  # noqa: F811
    monkeypatch.setattr("nightskill.by_keys.GREY_S", 0.3)
    site["html"] = EDITOR.replace("DISABLED", disabled).replace("SCRIPT", script)
    job = post(site)
    assert await run(job, {"text": "one\ntwo"}) == "Posted: one / two as T, typed, sent early 0"
    kept = web_job.load(job.name).fixes
    assert kept == [{"step": job.steps[1], "instead": job.steps[1].replace(".fill(", ".pressSequentially(")}]

    async def nothing(*_: object) -> list:  # it knows now, and does not have to look
        return []
    monkeypatch.setattr("nightskill.by_keys.noticed", nothing)
    assert await run(web_job.load(job.name), {"text": "three"}) == "Posted: three as T, typed, sent early 0"


@pytest.mark.usefixtures("chromium")
async def test_an_editor_that_notices_is_left_alone(site):  # noqa: F811
    site["html"] = EDITOR.replace("DISABLED", "disabled").replace("SCRIPT", "e.oninput = () => setTimeout(() => { b.disabled = false; }, 400);")
    job = post(site)
    assert await run(job, {"text": "one"}) == "Posted: one as T, filled, sent early 0"
    assert web_job.load(job.name).fixes == []


@pytest.mark.usefixtures("chromium")
async def test_a_button_that_stays_grey_stops_the_run(site, monkeypatch):  # noqa: F811
    monkeypatch.setattr("nightskill.by_keys.GREY_S", 0.2)
    site["html"] = EDITOR.replace("DISABLED", "disabled").replace("SCRIPT", "")
    job = post(site)
    with pytest.raises(web_job.WebJobError, match="step 4 did not work"):
        await run(job, {"text": "one"})
    assert web_job.load(job.name).fixes == []
