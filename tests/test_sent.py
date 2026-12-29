"""What a page sends says whether a job changes something. The words of its buttons may not."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from nightskill import watch, web_job
from nightskill.sent import sends
from studio_site import Site
from test_watch import chromium, session  # noqa: F401 - a fixture


def request(method: str, kind: str, url: str, page: str = "https://www.shop.example/x") -> SimpleNamespace:
    return SimpleNamespace(method=method, resource_type=kind, url=url, headers={"referer": page})


@pytest.mark.parametrize(("asked", "reads", "said"), [
    (("POST", "document", "https://www.shop.example/return"), True, True),
    (("GET", "document", "https://www.shop.example/return"), False, False),
    (("POST", "document", "https://www.shop.example/search"), False, False),
    (("POST", "document", "https://www.shop.example/login"), False, False),
    (("DELETE", "fetch", "https://api.shop.example/items/4"), True, True),
    (("POST", "fetch", "https://api.shop.example/items"), False, True),
    (("POST", "fetch", "https://api.shop.example/items"), True, False),
    (("POST", "fetch", "https://counter.example/hit"), False, False),
    (("POST", "ping", "https://www.shop.example/hit"), False, False),
    (("QUERY", "fetch", "https://api.shop.example/products"), False, False),
    (("POST", "fetch", "https://www.shop.example/cdn-cgi/rum?"), False, False)])
def test_what_changes_something(asked, reads, said):
    assert sends(request(*asked), reads) is said


def test_without_words_it_is_the_last_click():
    steps = ["await page.goto('https://a.example');", "await page.getByRole('link', { name: 'Gifts' }).click();", "await page.getByRole('button', { name: 'Return gift' }).click();"]
    job = web_job.WebJob("j", "", "a.example", steps, [], "", "", {})
    assert web_job.sending(job) == [] and web_job.sending(web_job.replace(job, acts=True)) == [2]
    late = web_job.WebJobError("x")
    late.at = 2
    assert web_job.row_failed(web_job.replace(job, acts=True), late) == "unsure"


@pytest.mark.usefixtures("chromium")
async def test_a_job_that_turns_out_to_send_is_not_done_again(tmp_path):
    site = Site()
    site.form = site.form.replace("Save", "Return gift")
    done = "Customer Ada Park was added successfully."
    seen = watch.sessions(session(tmp_path, [
        ("navigate", f"await page.goto('{site.url}/add');", f"{site.url}/add", '- textbox "Name:"'),
        ("type", "await page.getByLabel('Name:').fill('Ada Park');", f"{site.url}/add", ""),
        ("click", "await page.getByRole('button', { name: 'Return gift' }).click();", f"{site.url}/save", f"- status: {done}")], "Return it for Ada Park", done))[-1]

    async def ask(system: str, text: str) -> watch.Reading:
        return watch.Reading(name="return", description="Returns it.", skip=[], done=True, changes=False, answer="Customer <<name>> was added.", line="<<name>>",
                             inputs=[watch.In(name="name", value="Ada Park", description="who", other="Bo Lee")],
                             lines=[watch.NewLine(step=1, line="await page.getByLabel('Name:').fill('<<name>>');")],
                             reads=[watch.Read(step=2, pattern="Customer <<name>> was added")])
    browser = web_job.Browser()
    try:
        job = await watch.learn(seen, ask, browser=browser)
        assert job.acts and not job.tried and site.posts == 0
        assert "Bo Lee" in await web_job.run(job, {"name": "Bo Lee"}, browser) and site.posts == 1
    finally:
        await browser.close()
        site.close()
