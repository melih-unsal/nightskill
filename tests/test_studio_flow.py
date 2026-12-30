"""Studio: a task that was shown once becomes a flow of cards, which runs again without a model."""

from __future__ import annotations

import json

import pytest

from nightskill import credentials, jobs, sessions
from nightskill import web_job as W
from nightskill.studio import flow as F
from nightskill.studio import reading as R
from nightskill.studio import shown as S
from studio_site import Site
from test_watch import chromium  # noqa: F401 - a fixture

PAGE = 'heading "Weather in Rome" [level=1]\nHigh: 21 C\ncell "Euro"\ncell "0.89"\nOrder total\ncell "x"\ncell "$ 41.20"\nstatus: Customer Ada Park was added successfully.'


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    from nightskill.config import _base_settings

    monkeypatch.setattr(_base_settings(), "data_dir", tmp_path / "data")
    return tmp_path


@pytest.fixture
def site():
    s = Site()
    yield s
    s.close()


@pytest.fixture
async def show():
    """Shows a task in a window: gives the page to work in, and the job made of it afterwards."""
    windows = []

    async def start(url: str) -> S.Shower:
        window = S.Shower(url, headless=True)
        windows.append(window)
        await window.start()
        await window.page.wait_for_load_state("load")
        return window
    yield start
    for w in windows:
        await w.stop()


async def ended(window: S.Shower, title: str = "Add a customer") -> tuple[W.WebJob, dict]:
    await window.page.wait_for_timeout(250)
    await window.stop()
    return S.job_from(window.events, title, window.last_text, window.sent)


def kinds(job: W.WebJob) -> list[str]:
    return [c["kind"] for c in F.cards(job)]


@pytest.mark.parametrize("value, name, other, there", [
    ("21", "high", PAGE.replace("21", "7"), "7"),
    ("0.89", "rate", PAGE.replace("0.89", "1.02"), "1.02"),
    ("$ 41.20", "total", PAGE.replace("41.20", "9.00"), "$ 9.00"),
])
def test_a_value_is_found_by_its_label_on_another_page(value, name, other, there):
    pattern = R.pattern_for(PAGE, value, name)
    assert W.find(other, {"pattern": pattern}, {}) == [{name: there}]


def test_what_is_not_there_or_has_no_label_is_said():
    with pytest.raises(R.NotFound, match="does not say"):
        R.pattern_for(PAGE, "99", "x")
    with pytest.raises(R.NotFound, match="no label"):
        R.pattern_for("12\n13", "13", "x")


def test_a_number_is_found_by_the_word_after_it_and_not_by_a_marked_word():
    page = 'Why\nPython\nlink\nlink "2214 points"\nMore\nlink "10 points"'
    way = R.pattern_for(page, "2214 points", "points", {"word": "Python"})
    other = 'Go to\nRust\nnow\nlink\nlink "1,582 points"\nRust\nlink\nlink "1323 points"'
    assert W.find(page, {"pattern": way}, {"word": "Python"}) == [{"points": "2214 points"}]
    assert W.find(other, {"pattern": way}, {"word": "Rust"}) == [{"points": "1,582 points"}]


def test_the_site_says_that_it_is_done():
    pattern = R.proof(PAGE, {"name": "Ada Park"})
    assert W.find("status: Customer Bo Lee was added successfully.", {"pattern": pattern}, {"name": "Bo Lee"})
    assert not W.find("status: Name is required", {"pattern": pattern}, {"name": "Bo Lee"})
    assert R.proof('button "Saved searches"\nlink "Thank you page"', {}) == ""


@pytest.mark.usefixtures("chromium")
async def test_a_form_that_was_filled_in_once_is_filled_in_again(site, show):
    window = await show(site.url)
    page = window.page
    await page.get_by_role("link", name="Add customer").click()
    await page.get_by_label("Name:").type("Ada Prk")
    await page.get_by_label("Name:").fill("")
    await page.get_by_label("Name:").type("Ada Park")
    await page.get_by_label("Email:").type("ada@example.com")
    await page.get_by_placeholder("City").type("Denver")
    await page.get_by_label("Status:").select_option("Lead")
    await page.get_by_label("VIP").check()
    await page.get_by_role("button", name="Save").click()
    job, login = await ended(window)
    assert job.name == "add-a-customer" and job.by == "you" and job.acts and login == {"notes": []}
    assert {n: v["example"] for n, v in job.inputs.items()} == {"name": "Ada Park", "email": "ada@example.com", "city": "Denver"}
    assert kinds(job) == ["open", "click", "fill", "click", "check"]
    fields = F.cards(job)[2]["items"]
    assert [(i["kind"], i["label"], i.get("value", i.get("on"))) for i in fields] == [
        ("type", "Name", "<<name>>"), ("type", "Email", "<<email>>"), ("type", "City", "<<city>>"), ("choose", "Status", "Lead"), ("tick", "VIP", True)]
    S.keep(job, login, window.state)
    browser = W.Browser()
    try:
        again = W.load("add-a-customer")
        await W.run(again, {"name": "Bo Lee", "email": "bo@example.com", "city": "Oslo"}, browser)
        assert site.saved[-1] == {"name": "Bo Lee", "email": "bo@example.com", "city": "Oslo", "status": "Lead", "vip": "on"}
        with pytest.raises(W.WebJobError, match="Name is required"):
            await W.run(again, {"name": "", "email": "", "city": ""}, browser)
    finally:
        await browser.close()
    assert len(site.saved) == 2


@pytest.mark.usefixtures("chromium")
async def test_a_value_that_was_there_already_and_is_typed_again_is_one_of_the_row(site, show):
    """An amount that the site filled in is right for this row. Left out of the flow, each row would get the one that its site fills in."""
    s = await show(site.url)
    await s.page.evaluate("document.body.innerHTML = '<label>Amount <input value=240></label><label>Memo <input value=INV7></label><button>Create payment</button>'")
    p, k = s.page, s.page.keyboard
    await p.get_by_label("Amount").click()
    await k.press("Control+a")
    await k.type("240")
    await p.get_by_label("Memo").click()
    await p.get_by_role("button").click()
    await s.settle()
    assert [(e["op"], e.get("value")) for e in s.events if e["op"] in ("type", "click")] == [("type", "240"), ("click", None)]


@pytest.mark.usefixtures("chromium")
async def test_a_button_that_does_not_say_so_sends_too(site, show):
    site.form = site.form.replace("Save", "Return gift")
    window = await show(f"{site.url}/add")
    await window.page.get_by_label("Name:").type("Ada Park")
    await window.page.get_by_role("button", name="Return gift").click()
    job, _ = await ended(window)
    assert job.acts and kinds(job) == ["open", "fill", "click", "check"] and F.cards(job)[2]["sends"]


@pytest.mark.usefixtures("chromium")
async def test_a_value_that_was_pointed_at_is_read_from_the_page_of_that_day(site, show):
    window = await show(site.url)
    async with window.context.expect_page() as opened:
        await window.page.get_by_role("link", name="Rates").click()
    page = await opened.value
    await page.wait_for_load_state("load")
    await page.evaluate("window.__nsEvent({ op: 'read', value: '0.89' })")
    job, _ = await ended(window, "Rate of the euro")
    assert job.steps == [f'await page.goto("{site.url}/");', f'await page.goto("{site.url}/rates");']
    assert not job.acts and kinds(job)[-1] == "read"
    site.rate = "1.07"
    browser = W.Browser()
    try:
        assert await W.run(job, {}, browser) == "1.07"
    finally:
        await browser.close()


@pytest.mark.usefixtures("chromium")
async def test_a_password_goes_to_the_logins_and_never_into_the_flow(show):
    site = Site(login=True)
    try:
        window = await show(site.url)
        page = window.page
        await page.get_by_label("User").type("ada")
        await page.get_by_label("Password").type("open sesame")
        await page.get_by_role("button", name="Sign in").click()
        await page.get_by_role("link", name="Add customer").click()
        await page.get_by_label("Name:").type("Ada Park")
        await page.get_by_role("button", name="Save").click()
        job, login = await ended(window)
        S.keep(job, login, window.state)
        assert login["how"] == "password" and "sesame" not in json.dumps(job.as_dict()) and "sesame" not in jobs.path(job.name).read_text()
        assert kinds(job) == ["open", "login", "click", "fill", "click", "check"] and len(F.cards(job)[1]["items"]) == 3
        assert credentials.lookup(site.url)["password"] == "open sesame" and sessions.lookup(site.url) is None
        browser = W.Browser()
        try:
            await W.run(job, {"name": "Bo Lee"}, browser)
        finally:
            await browser.close()
        assert [c["name"] for c in site.saved] == ["Ada Park", "Bo Lee"]
    finally:
        site.close()


def typed(name: str, value: str, url: str, **more) -> dict:
    return {"op": "type", "role": "textbox", "name": name, "css": "", "value": value, "url": url, **more}


def test_a_sign_in_with_a_code_is_left_out_and_its_session_kept(home):
    at = "https://crm.example"
    events = [{"op": "open", "url": at}, typed("Email", "ada@x.test", at), typed("Password", "geheim-1", at, secret=True),
              {"op": "click", "role": "button", "name": "Next", "url": at}, typed("Verification code", "123456", f"{at}/code"),
              {"op": "click", "role": "button", "name": "Verify", "url": f"{at}/code"},
              {"op": "click", "role": "link", "name": "Report", "url": f"{at}/home"}]
    job, login = S.job_from(events, "Open the report")
    assert job.steps == [f'await page.goto("{at}/home");', 'await page.getByRole("link", { name: "Report", exact: true }).click();']
    assert login["how"] == "session" and "123456" not in json.dumps(job.as_dict()) and "geheim" not in json.dumps(job.as_dict())
    state = {"cookies": [{"name": "s", "value": "1", "domain": "crm.example"}, {"name": "t", "value": "2", "domain": "other.example"}], "origins": []}
    S.keep(job, login, state)
    assert [c["domain"] for c in sessions.lookup(at)["cookies"]] == ["crm.example"]


def example() -> W.WebJob:
    at = "https://crm.example"
    return S.job_from([{"op": "open", "url": at}, typed("Name", "Ada Park", at), typed("Note", "from the fair", at),
                       {"op": "click", "role": "button", "name": "Delete Ada Park", "url": at}], "Add")[0]


def test_a_control_named_after_what_was_typed_follows_it():
    assert example().steps[-1] == 'await page.getByRole("button", { name: "Delete <<name>>", exact: true }).click();'


def test_a_person_changes_a_flow():
    job = F.change(example(), [{"do": "title", "title": "New lead"}, {"do": "value", "step": 2, "value": 'he said "hi"'}, {"do": "label", "input": "name", "label": "Who"}])
    assert job.title == "New lead" and list(job.inputs) == ["name"] and job.inputs["name"]["label"] == "Who"
    assert F.fact(job, 2)["value"] == 'he said "hi"'
    job = F.change(job, [{"do": "input", "step": 2, "label": "Remark"}])
    assert job.inputs["remark"]["example"] == 'he said "hi"' and F.fact(job, 2)["input"] == "remark"
    job = F.change(job, [{"do": "check", "text": "Saved 3 leads"}, {"do": "url", "step": 0, "url": "https://crm.example/new"}])
    assert W.find("Saved 12 leads", job.reads[-1], {}) and F.cards(job)[-1]["kind"] == "check"
    job = F.change(job, [{"do": "remove", "steps": [2]}, {"do": "remove", "read": 0}])
    assert len(job.steps) == 3 and list(job.inputs) == ["name"] and not job.reads
    assert all(W.understood(s) for s in job.steps)


@pytest.mark.parametrize("wrong, why", [
    ({"do": "remove", "steps": [0]}, "first step"), ({"do": "remove", "step": 0}, "first step"), ({"do": "remove"}, "no such step"), ({"do": "url", "step": 0, "url": "javascript:alert(1)"}, "https://"), ({"do": "title", "title": " "}, "needs a name"),
    ({"do": "value", "step": 3, "value": "x"}, "no text"), ({"do": "value", "step": 1, "value": "<<login.password>>"}, "<<"), ({"do": "nonsense"}, "unknown"),
    ({"do": "value", "step": 99, "value": "x"}, "no such step")])
def test_a_change_that_cannot_be_is_refused(wrong, why):
    with pytest.raises(F.FlowError, match=why):
        F.change(example(), [wrong])


def test_the_steps_of_a_list_belong_to_the_same_card():
    job = W.WebJob("order", "Order", "x.example", ["await page.goto('https://x.example/');", "await page.getByRole('button', { name: 'Add <<items>>' }).click();",
                                                   "await page.getByRole('button', { name: 'Checkout' }).click();"],
                   inputs={"items": {"list": True, "example": ["a", "b"]}}, repeat=[{"input": "items", "first": 1, "last": 1}])
    assert [c["loop"] for c in F.cards(job)] == ["", "items", ""]
    assert F.card_of(job, {"items": "a, b, c"}) == ["c0", "c1", "c1", "c1", "c2"]


def test_titles_become_names():
    assert F.slug("M\u00fc\u015fteri ekle: \u0130stanbul!") == "musteri-ekle-istanbul" and F.slug("???") == "flow"


def test_a_field_that_stays_the_same_is_not_asked_for_anywhere():
    job = W.WebJob(name="t", title="T", description="", site="x.test", acts=True, answer="<<who>> is in", inputs={"who": {"label": "Name", "example": "Ada Park"}, "mail": {"label": "Mail", "example": "a@x.test"}},
                   steps=['await page.goto("https://x.test/new?of=<<who>>");', 'await page.getByLabel("Name").fill("<<who>>");', 'await page.getByLabel("Mail").fill("<<mail>>");'],
                   reads=[{"step": 2, "pattern": "Customer <<who>> was added"}])
    same = F.change(job, [{"do": "value", "step": 1, "value": "Ada Park"}])
    assert list(same.inputs) == ["mail"] and same.answer == "Ada Park is in" and "of=Ada%20Park" in same.steps[0]
    assert W.find('text\nCustomer Ada Park was added', same.reads[0], {}) != []
    back = F.change(same, [{"do": "input", "step": 1, "label": "Name"}])
    assert list(back.inputs) == ["name", "mail"] and W.find("Customer Bo Lind was added", back.reads[0], {"name": "Bo Lind"}) != []
