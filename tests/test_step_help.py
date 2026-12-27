"""A step of a web job that does not work: a model looks at the page once, what helped is kept, and nothing is sent by it."""

from __future__ import annotations

import http.server
import re
import threading
from types import SimpleNamespace

import pytest
from test_watch import chromium  # noqa: F401 - a fixture

from nightskill import jobs, step_help, web_job
from nightskill.step_help import Helper, Look

POPUP = """<div role=dialog aria-label="What's new" style="position:fixed;inset:0;background:#fffc">
<button onclick="this.parentNode.remove()">Buy the new plan</button><button aria-label=Close onclick="this.parentNode.remove()">x</button></div>"""
FORM = """<h1>New lead</h1><form action=/saved><label>{name}<input name=name></label><label>Notes<input name=notes></label>
<label>Email<input name=email></label><button {save}</button></form>{more}"""
STEPS = ["await page.goto('{site}/');", "await page.getByRole('link', {{ name: 'New lead' }}).click();",
         "await page.getByRole('textbox', {{ name: 'Name' }}).fill('<<name>>');",
         "await page.getByRole('textbox', {{ name: 'Email' }}).fill('<<email>>');",
         "await page.getByRole('button', {{ name: 'Save' }}).click();"]


class Model:
    """Says which controls of the page to use, by their names."""

    def __init__(self, first: tuple[str, ...] = (), instead: str = "") -> None:
        self.first, self.instead, self.texts, self.spent = first, instead, [], SimpleNamespace(usd=0.0)

    async def __call__(self, system: str, text: str, form: type) -> Look:
        self.texts.append(text)
        self.spent.usd += 0.0004

        def ref(name: str) -> str:
            m = re.search(rf'"{name}"[^\n]*?\[ref=(\w+)\]', text)
            return m.group(1) if m else ""
        return Look(first=[ref(n) for n in self.first], instead=ref(self.instead) if self.instead else "", why="something was different")


@pytest.fixture
def crm(tmp_path, monkeypatch):
    """A site with one form. `page` says how it is different from the day it was recorded."""
    page = {"home": "", "name": "Name", "save": ">Save", "more": "", "link": "New lead"}
    got: list[str] = []

    class Site(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path.startswith("/saved"):
                got.append(self.path)
            body = ("<h1>Lead saved</h1>" if self.path.startswith("/saved") else FORM.format(**{k: v for k, v in page.items() if k not in ("home", "link")})
                    if self.path.startswith("/new") else f"<h1>CRM</h1><a href=/new>{page['link']}</a>{page['home']}")
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *_: object) -> None:
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(jobs, "folder", lambda: tmp_path / "jobs")
    monkeypatch.setattr(jobs, "folders", lambda: [tmp_path / "jobs"])
    monkeypatch.setattr(web_job, "WAIT_S", 1.5)
    monkeypatch.setattr(web_job, "LEADS_S", 0.8)
    site = f"http://127.0.0.1:{srv.server_port}"
    web_job.save(web_job.WebJob("add-lead", "Adds a lead to the CRM.", f"127.0.0.1:{srv.server_port}", [s.format(site=site) for s in STEPS],
                                [{"step": 4, "pattern": "Lead saved"}], "Saved <<name>>", acts=True,
                                inputs={"name": {"example": "Ada Park"}, "email": {"example": "ada@park.example"}}))
    yield SimpleNamespace(page=page, got=got, site=site)
    srv.shutdown()


async def run(helper: Helper | None = None, **given: str) -> str:
    browser = web_job.Browser()
    try:
        return await web_job.run(web_job.load("add-lead"), given, browser, helper=helper)
    finally:
        await browser.close()


@pytest.mark.usefixtures("chromium")
async def test_a_window_in_the_way_is_closed_and_the_next_run_needs_no_model(crm):
    crm.page["home"] = POPUP
    with pytest.raises(web_job.WebJobError, match="step 2 did not work"):
        await run()
    helper = Helper(reader=(model := Model(first=("Close", "Buy the new plan"))))  # the second one is gone with the first
    assert await run(helper) == "Saved Ada Park"
    assert helper.kept and helper.asked == 1 and helper.usd == pytest.approx(0.0004) and "step 2" in helper.said[0]
    assert "In front of it: <div role=\"dialog\"" in model.texts[0]
    assert web_job.load("add-lead").fixes == [{"first": ['await page.getByRole("button", { name: "Close", exact: true }).click();']}]
    assert await run(Helper(reader=None, budget=0), name="Nora Lind") == "Saved Nora Lind"
    crm.page["home"] = ""  # and when it does not come any more
    assert await run() == "Saved Ada Park"
    assert len(crm.got) == 3


@pytest.mark.usefixtures("chromium")
async def test_a_field_with_another_name_is_found_and_kept(crm):
    crm.page["name"] = "Contact person"
    helper = Helper(reader=(model := Model(instead="Contact person")))
    assert await run(helper, name="Nora Lind") == "Saved Nora Lind" and "name=Nora+Lind&notes=&email=ada" in crm.got[0]
    assert web_job.load("add-lead").fixes[0]["instead"] == 'await page.getByRole("textbox", { name: "Contact person", exact: true }).fill(\'<<name>>\');'
    assert await run(helper, name="Ada Park") == "Saved Ada Park" and len(model.texts) == 1
    assert any("is now" in line and "Contact person" in line for line in web_job.told(web_job.load("add-lead")))
    crm.page["name"] = "Name"  # the old name is back
    assert await run() == "Saved Ada Park"


@pytest.mark.usefixtures("chromium")
@pytest.mark.parametrize(("page", "model"), [
    ({"save": ">Create lead"}, Model(instead="Create lead")),  # a button that sends
    ({"save": ">OK"}, Model(instead="OK")),  # a button of the form that does not say so
    ({"save": ">Go on", "name": "Who"}, Model(first=("Go on",))),
    ({"name": "Who"}, Model(instead="Email")),  # the field of another step
    ({"name": "Who"}, Model()),  # it is not sure
    ({"home": POPUP}, Model(first=("Buy the new plan",))),
    ({"link": "Leads", "home": "<button onclick=\"location='/new'\">Delete all leads</button>"}, Model(instead="Delete all leads")),
    ({"link": "Leads", "home": "<form action=/new><button>OK</button></form>"}, Model(instead="OK"))])
async def test_what_a_model_may_not_do(crm, page, model):
    crm.page.update(page)
    helper = Helper(reader=model)
    with pytest.raises(web_job.WebJobError, match="did not work"):
        await run(helper)
    assert not crm.got and not helper.said and not helper.kept and not web_job.load("add-lead").fixes
    with pytest.raises(web_job.WebJobError):  # the next row of a table: the same step is not asked about again
        await run(helper)
    assert helper.asked == 1


@pytest.mark.usefixtures("chromium")
async def test_what_was_typed_into_a_password_field_is_not_told(crm):
    crm.page |= {"name": "Who", "more": "<label>Pin<input type=password value=s3cret-pin></label>"}
    with pytest.raises(web_job.WebJobError, match="shows a login form"):
        await run(Helper(reader=(model := Model())))
    assert not model.texts
    crm.page |= {"name": "Name", "more": crm.page["more"] + POPUP}
    job = web_job.load("add-lead")
    job.steps[2] = "await page.getByRole('heading', { name: 'New lead' }).click();"
    web_job.save(job)
    await run(Helper(reader=(model := Model(first=("Close",)))))
    assert len(model.texts) == 1 and "s3cret-pin" not in model.texts[0] and "(hidden)" in model.texts[0]


@pytest.mark.usefixtures("chromium")
async def test_a_ref_that_is_not_on_the_page_is_asked_about_once_more(crm):
    crm.page["name"] = "Contact person"
    model = Model(instead="Contact person")

    async def reader(system: str, text: str, form: type) -> Look:
        look = await model(system, text, form)
        return look if len(model.texts) > 1 else Look(instead="e999")
    reader.spent = model.spent
    helper = Helper(reader=reader)
    assert await run(helper) == "Saved Ada Park" and helper.asked == 2 and "not on the page" in model.texts[1]


def order(*names: str, acts: bool = True) -> web_job.WebJob:
    return web_job.WebJob("j", "", "a.example", ["await page.goto('https://a.example/');", *(
        f"await page.getByRole('textbox', {{ name: '{n[1:]}' }}).fill('x');" if n[0] == "=" else
        f"await page.getByRole('button', {{ name: '{n}' }}).click();" for n in names)], acts=acts)


def test_nothing_is_helped_with_after_something_was_sent():
    never = web_job.WebJobError("x")
    job = order("Add to cart", "Checkout", "=Name", "Place order", "Continue")
    assert [step_help.allowed(job, n, never) for n in range(6)] == [False, True, True, True, True, False]
    job = order("Add customer", "=Name", "Add customer", "=Item", "Add order")
    assert [step_help.allowed(job, n, never) for n in range(1, 6)] == [True, True, True, False, False]
    assert step_help.allowed(order("Next", acts=False), 1, never)
    unsaid = order("=Gift", "Return gift", "Close")  # no word says which one sends: it is the last click
    assert [step_help.sends(unsaid, n) for n in range(4)] == [False, False, False, True]
    clicked = web_job.WebJobError("x")
    clicked.log = "- performing click action"
    assert not step_help.allowed(job, 1, clicked)


def test_a_step_about_one_thing_only_goes_to_that_thing():
    line = "await page.locator('[data-test=\"add-<<products.1|slug>>\"]').click();"
    values = {"products.1": "Red Bag"}
    assert step_help.means(line, "add-to-basket-red-bag", values) and not step_help.means(line, "add-blue-bag", values)
    kept = step_help.general(line)
    assert "<<products|slug>>" in kept and step_help.again(kept, line.replace(".1", ".2")) == line.replace(".1", ".2")


async def test_no_model_no_help(monkeypatch):
    from nightskill import watch

    def none(*_: object) -> None:
        raise web_job.WebJobError("no model is set up")
    monkeypatch.setattr(watch, "Reader", none)
    helper = Helper()
    assert await helper.look("x") is None and helper.asked == 0
    assert await Helper(reader=Model(), budget=0).look("x") is None


@pytest.mark.usefixtures("chromium")
async def test_a_sentence_has_the_same_help_and_tells_its_cost(crm, monkeypatch):
    from nightskill import ask

    monkeypatch.setattr(ask.A, "learned_tools", dict)
    crm.page["home"] = POPUP
    closes = Model(first=("Close",))

    async def model(system: str, text: str, form: type) -> object:
        if form is Look:
            return await closes(system, text, form)
        model.spent.usd += 0.001
        return ask.Move(tool="add-lead", args=[{"name": "name", "value": "Nora Lind"}, {"name": "email", "value": "n@x.example"}], last=True)
    model.spent = closes.spent
    got = await ask.ask("add Nora Lind", lambda _: None, model=model)
    assert (got.answer, got.model_calls, got.usd) == ("Saved Nora Lind", 2, pytest.approx(0.0014)), got
    assert ask.summary(got, 0)[1] == "Helped with step 2: something was different."


@pytest.mark.usefixtures("chromium")
def test_the_command_says_what_was_helped_and_what_it_cost(crm, monkeypatch):
    from typer.testing import CliRunner

    from nightskill import cli, watch

    crm.page["home"] = POPUP
    monkeypatch.setattr(watch, "Reader", lambda *_: Model(first=("Close",)))
    strict = CliRunner().invoke(cli.app, ["run", "add-lead", "--no-model"])
    assert strict.exit_code == 2 and "step 2 did not work" in strict.output and "model call" not in strict.output
    out = " ".join(CliRunner().invoke(cli.app, ["run", "add-lead"]).output.split())
    assert "Helped with step 2: something was different. 1 model call, $0.0004. It is kept in the job" in out
    out = CliRunner().invoke(cli.app, ["run", "add-lead"]).output
    assert "no model, $0." in out and "Helped" not in out
