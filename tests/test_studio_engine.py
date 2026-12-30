"""Studio's engine: what the desktop app asks it over stdin, and what it does by itself."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import pytest

from nightskill import sessions
from nightskill import web_job as W
from nightskill.studio import runs, schedule
from nightskill.studio import shown as S
from nightskill.studio.engine import Engine
from studio_site import Site
from test_watch import chromium  # noqa: F401 - a fixture


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    from nightskill.config import _base_settings

    monkeypatch.setattr(_base_settings(), "data_dir", tmp_path / "data")
    monkeypatch.setenv("NIGHTSKILL_STUDIO_HEADLESS", "1")
    monkeypatch.setattr(W, "WAIT_S", 2.0)
    return tmp_path


@pytest.fixture
def site():
    s = Site()
    yield s
    s.close()


class App:
    """The other side of the pipe."""

    def __init__(self) -> None:
        self.said: list[dict] = []
        self.engine = Engine(self.said.append)

    async def ask(self, do: str, **more):
        await self.engine.answer({"id": 1, "do": do, **more})
        last = next(s for s in reversed(self.said) if "id" in s and "ok" in s)
        if not last["ok"]:
            raise AssertionError(f"{last['problem']}: {last['error']}")
        return last["data"]

    def events(self, name: str) -> list[dict]:
        return [s for s in self.said if s.get("event") == name]


@pytest.fixture
async def app():
    a = App()
    yield a
    await a.engine.close()


def saved(site: Site) -> W.WebJob:
    field = {"op": "type", "role": "textbox", "css": ""}
    job, _ = S.job_from([{"op": "open", "url": f"{site.url}/add"}, {**field, "name": "Name:", "value": "Ada Park"}, {**field, "name": "Email:", "value": "ada@example.com"},
                         {"op": "click", "role": "button", "name": "Save"}], "Add a customer", "status: Customer Ada Park was added successfully.")
    W.save(job)
    return job


async def test_a_command_that_is_not_there_is_an_answer(app):
    await app.engine.answer({"id": 7, "do": "nonsense"})
    assert app.said[-1]["id"] == 7 and not app.said[-1]["ok"] and "nonsense" in app.said[-1]["error"]
    await app.engine.answer({"id": 8, "do": "flow", "flow": "gone"})
    assert "no such flow" in app.said[-1]["error"] and app.said[-1]["expected"]


async def test_flows_are_listed_changed_copied_and_removed(app, site):
    saved(site)
    flow, = await app.ask("flows")
    assert flow["name"] == "add-a-customer" and flow["title"] == "Add a customer" and flow["acts"] and flow["last"] is None
    assert (await app.ask("change", flow="add-a-customer", changes=[{"do": "title", "title": "New lead"}]))["title"] == "New lead"
    copy = await app.ask("copy", flow="add-a-customer")
    assert copy["name"] == "new-lead-2" and copy["title"] == "New lead 2" and len(await app.ask("flows")) == 2
    await app.ask("schedule.put", flow="new-lead-2", at="08:30")
    first, = await app.ask("schedule.put", flow="new-lead-2", at="08:30", schedule=(await app.ask("schedule"))[0]["id"], on=False)
    assert first["on"] is False and len(await app.ask("schedule.put", flow="new-lead-2", at="09:30")) == 2  # turned off, not added once more
    await app.ask("remove", flow="new-lead-2")
    assert [f["name"] for f in await app.ask("flows")] == ["add-a-customer"] and await app.ask("schedule") == []


@pytest.mark.usefixtures("chromium")
async def test_a_task_is_shown_and_run(app, site):
    await app.ask("record.start", url=site.url)
    page = app.engine.shower.page
    await page.wait_for_load_state("load")
    await page.get_by_role("link", name="Add customer").click()
    await page.get_by_label("Name:").type("Ada Park")
    await page.get_by_role("button", name="Save").click()
    await page.wait_for_load_state("load")
    await page.evaluate("window.__nsEvent({ op: 'done' })")
    await asyncio.wait_for(app.engine.shower.done.wait(), 10)
    await asyncio.sleep(0.05)
    assert [e["status"] for e in app.events("record")][-1] == "done"
    made = await app.ask("record.stop", title="Add a customer")
    assert made["checked"] and made["flow"]["by"] == "you" and [c["kind"] for c in made["flow"]["cards"]][-1] == "check"
    ran = await app.ask("run", flow="add-a-customer", given={"name": "Bo Lee"})
    assert ran["status"] == "done" and [c["name"] for c in site.saved] == ["Ada Park", "Bo Lee"]
    lit = [e["card"] for e in app.events("run") if e["status"] == "running"]
    assert lit == ["c0", "c1", "c2", "c3"]
    assert (await app.ask("flows"))[0]["last"]["status"] == "done"


@pytest.mark.usefixtures("chromium")
async def test_what_goes_wrong_has_a_name(app, site):
    saved(site)
    ran = await app.ask("run", flow="add-a-customer", given={"name": "", "email": ""})
    assert (ran["status"], ran["problem"]) == ("unsure", "refused") and "Name is required" in ran["detail"]
    ran = await app.ask("run", flow="add-a-customer", given={"name": "Bo"})
    assert (ran["status"], ran["problem"]) == ("failed", "values")  # never the e-mail address of the first time
    job = W.load("add-a-customer")
    job.steps[0] = 'await page.goto("http://127.0.0.1:1099/");'  # nothing listens there
    W.save(job)
    ran = await app.ask("run", flow="add-a-customer", given={"name": "Bo", "email": "b@example.com"})
    assert (ran["status"], ran["problem"]) == ("failed", "offline")
    assert site.saved == [] and len(await app.ask("history", flow="add-a-customer")) == 3


@pytest.mark.usefixtures("chromium")
async def test_a_table_runs_each_row_once(app, site, home):
    saved(site)
    table = home / "leads.csv"
    table.write_text("Name,E-mail\nBo Lee,bo@example.com\nCy Roe,cy@example.com\nDi Fox,\n")
    looked = await app.ask("table.look", flow="add-a-customer", path=str(table))
    assert looked["match"] == {"name": "Name", "email": "E-mail"} and looked["count"] == 3
    ran = await app.ask("table.run", flow="add-a-customer", path=str(table), columns=looked["match"])
    assert ran["status"] == "partly" and ran["rows"] == {"done": 2, "not run": 1}
    assert ran["missed"] == [{"row": 3, "name": "Di Fox", "detail": "E-mail is empty", "empty": "E-mail"}]
    assert [c["name"] for c in site.saved] == ["Bo Lee", "Cy Roe"] and [e["at"] for e in app.events("table") if e["status"] == "done" and "at" in e and "row" in e] == [1, 2]
    lines = Path(ran["result"]).read_text(encoding="utf-8-sig").splitlines()
    assert lines[1].startswith("Bo Lee,bo@example.com,done") and "is empty" in lines[3]
    assert (await app.ask("table.look", flow="add-a-customer", path=str(table)))["done"] == 2
    ran = await app.ask("table.run", flow="add-a-customer", path=str(table), columns=looked["match"], blanks=True)
    assert ran["now"] == 1 and [c["name"] for c in site.saved] == ["Bo Lee", "Cy Roe", "Di Fox"]
    assert sorted(p.name for p in home.iterdir()) == ["data", "leads - add-a-customer.csv", "leads.csv"]


@pytest.mark.usefixtures("chromium")
async def test_the_first_row_alone_is_one_row(app, site, home):
    saved(site)
    table = home / "leads.csv"
    table.write_text("Name,E-mail\nBo Lee,bo@example.com\nCy Roe,cy@example.com\nDi Fox,di@example.com\n")
    how = {"flow": "add-a-customer", "path": str(table), "columns": {"name": "Name", "email": "E-mail"}}
    ran = await app.ask("table.run", **how, limit=1)
    assert ran["now"] == 1 and [c["name"] for c in site.saved] == ["Bo Lee"]
    ran = await app.ask("table.run", **how)
    assert ran["now"] == 2 and [c["name"] for c in site.saved] == ["Bo Lee", "Cy Roe", "Di Fox"]


@pytest.mark.usefixtures("chromium")
async def test_the_columns_of_the_last_table_are_the_ones_of_the_next(app, site, home, monkeypatch):
    saved(site)
    first, second = home / "a.csv", home / "b.csv"
    first.write_text("Kunde,Kontakt,Ort\nBo Lee,bo@example.com,Rome\n")
    second.write_text("Kunde,Kontakt,Ort\nCy Roe,cy@example.com,Oslo\n")
    looked = await app.ask("table.look", flow="add-a-customer", path=str(first))
    assert looked["match"] == {} and looked["guess"] == {"email": "Kontakt"}
    from nightskill.studio import ask

    async def columns(job, names, holds, used, key, provider, model):
        return {"name": "Kunde", "with": [names, holds["Kontakt"], used, key, provider]}
    monkeypatch.setattr(ask, "columns", columns)
    said = await app.ask("table.guess", flow="add-a-customer", path=str(first), columns=looked["guess"], key="k", provider="openai")
    assert said == {"name": "Kunde", "with": [["Kunde", "Kontakt", "Ort"], "email", {"email": "Kontakt"}, "k", "openai"]}
    await app.ask("table.run", flow="add-a-customer", path=str(first), columns={"name": "Kunde", "email": "Kontakt"})
    looked = await app.ask("table.look", flow="add-a-customer", path=str(second))
    assert looked["match"] == {"name": "Kunde", "email": "Kontakt"} and looked["guess"] == {}
    ran = await app.engine.runner.table(W.load("add-a-customer"), second, {}, {}, by="schedule")
    assert ran["status"] == "done" and [c["name"] for c in site.saved] == ["Bo Lee", "Cy Roe"]
    await app.ask("remove", flow="add-a-customer")
    saved(site)
    assert (await app.ask("table.look", flow="add-a-customer", path=str(second)))["match"] == {}


@pytest.mark.usefixtures("chromium")
async def test_a_run_is_stopped(app, site):
    saved(site)
    job = W.load("add-a-customer")
    job.steps.insert(1, 'await page.getByLabel("Never there").click();')
    W.save(job)
    run = asyncio.ensure_future(app.ask("run", flow="add-a-customer", given={"name": "Bo", "email": "b@example.com"}, run="r1"))
    while not [e for e in app.events("run") if e["status"] == "running"]:
        await asyncio.sleep(0.05)
    assert await app.ask("busy")
    assert app.engine.runner.stop("r1") and (await run)["status"] == "stopped" and site.saved == []
    assert not await app.ask("busy")


@pytest.mark.usefixtures("chromium")
async def test_signing_in_keeps_the_session(app):
    site = Site(login=True)
    try:
        await app.ask("record.start", url=site.url, signin=True)
        page = app.engine.shower.page
        await page.get_by_label("User").fill("ada")
        await page.get_by_label("Password").fill("open sesame")
        await page.get_by_role("button", name="Sign in").click()
        await page.wait_for_load_state("load")
        assert (await app.ask("record.stop"))["signed_in"] and sessions.lookup(site.url)["cookies"][0]["name"] == "in"
        assert [(x["how"], x["user"]) for x in await app.ask("logins")] == [("session", "")]
        assert "sesame" not in json.dumps(app.said)
    finally:
        site.close()


@pytest.mark.usefixtures("chromium")
async def test_a_login_that_is_not_taken_can_be_typed_again_and_is_tried_once(app, home):
    site = Site(login=True)
    try:
        at = site.url.split("//")[1]
        W.save(W.WebJob(name="add", description="Add", site=at, steps=[f'await page.goto("{site.url}/login");', 'await page.getByLabel("User").fill("<<login.user>>");', 'await page.getByLabel("Password").fill("<<login.password>>");',
                        'await page.getByRole("button", { name: "Sign in" }).click();', 'await page.getByRole("link", { name: "Add customer" }).click();', 'await page.getByLabel("Name").fill("<<name>>");',
                        'await page.getByRole("button", { name: "Save" }).click();'], inputs={"name": {"label": "Name"}}, acts=True))
        ran = await app.ask("run", flow="add", given={"name": "Bo"})
        assert (ran["status"], ran["problem"], ran["card"]) == ("failed", "nologin", "c1") and site.tries == 0
        await app.ask("login.save", site=at, user="ada", password="old")
        ran = await app.ask("run", flow="add", given={"name": "Bo"})
        assert (ran["status"], ran["problem"], ran["card"]) == ("failed", "wronglogin", "c1"), "nothing was sent, and the sign-in is what did not work"
        table = home / "people.csv"
        table.write_text("Name\nBo\nCy\nDi\n")
        site.tries = 0
        ran = await app.ask("table.run", flow="add", path=str(table), columns={"name": "Name"})
        assert (ran["status"], ran["problem"], ran["rows"]) == ("failed", "wronglogin", {"failed": 1, "not run": 2}) and site.tries == 1, "a site locks an account after a few tries"
        await app.ask("login.save", site=at, user="ada", password="open sesame")
        ran = await app.ask("table.run", flow="add", path=str(table), columns={"name": "Name"})
        assert ran["status"] == "done" and [c["name"] for c in site.saved] == ["Bo", "Cy", "Di"]
        assert "sesame" not in json.dumps(app.said)
    finally:
        site.close()


def test_a_schedule_runs_when_it_is_time_and_when_the_computer_is_back(home):
    monday = datetime(2026, 12, 21, 8, 0)
    schedule.put({"flow": "x", "at": "08:30", "days": [0, 2]}, monday)
    assert schedule.due(monday.replace(minute=29)) == [] and schedule.shown(monday)[0]["next"] == "2026-12-21T08:30"
    assert [e["flow"] for e in schedule.due(monday.replace(minute=30))] == ["x"] and schedule.due(monday.replace(minute=31)) == []
    assert schedule.due(datetime(2026, 12, 22, 9, 0)) == [] and schedule.shown(datetime(2026, 12, 22, 9, 0))[0]["next"] == "2026-12-23T08:30"
    assert len(schedule.due(datetime(2026, 12, 23, 14, 0))) == 1  # it was off in the morning
    assert schedule.due(datetime(2026, 12, 29, 9, 0)) == [] and schedule.shown()[0]["missed"] == "2026-12-28T08:30"
    for wrong in {"at": "8:30"}, {"at": "25:00"}, {"at": "08:30", "days": []}, {"at": "08:30", "days": [7]}:
        with pytest.raises(schedule.ScheduleError):
            schedule.put({"flow": "x", **wrong})


@pytest.mark.usefixtures("chromium")
async def test_what_is_due_runs(app, site, home):
    job = saved(site)
    schedule.put({"flow": job.name, "at": "08:30", "given": {"name": "Bo", "email": "b@example.com"}}, datetime(2020, 1, 1))
    entries = schedule.every()
    entries[0]["at"] = datetime.now().strftime("%H:%M")
    schedule._keep(entries)
    await app.engine.tick()
    for _ in range(100):
        if runs.history():
            break
        await asyncio.sleep(0.1)
    assert runs.history()[0]["by"] == "schedule" and [c["name"] for c in site.saved] == ["Bo"]


async def test_a_flow_goes_out_as_a_link_and_comes_in(app, site):
    saved(site)
    link = await app.ask("share", flow="add-a-customer")
    assert "ada" not in json.dumps(link).lower().replace("add-a", "") and link["code"].startswith("1.")
    seen = await app.ask("import.look", source=link["link"])
    assert seen["title"] == "Add a customer" and seen["acts"] and seen["private"] and len(await app.ask("flows")) == 1
    kept = await app.ask("import.keep", source=link["link"])
    assert kept["name"] == "add-a-customer-2" and kept["title"] == "Add a customer 2" and kept["shared"] == "a link" and kept["inputs"][0]["example"] == ""


async def test_the_real_process_speaks_json_and_nothing_else(home):
    proc = await asyncio.create_subprocess_exec(sys.executable, "-m", "nightskill.studio", "serve", stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.DEVNULL, env={**os.environ, "NIGHTSKILL_DATA_DIR": str(home / "own")})
    assert json.loads(await asyncio.wait_for(proc.stdout.readline(), 30)) == {"event": "ready"}
    proc.stdin.write(b'not json\n{"id": 1, "do": "hello"}\n')
    said = json.loads(await asyncio.wait_for(proc.stdout.readline(), 30))
    assert said["ok"] and said["data"]["platform"] == sys.platform
    proc.stdin.close()
    assert await asyncio.wait_for(proc.wait(), 20) == 0


async def test_practice_page_is_shown_and_run(app, monkeypatch):  # noqa: F811
    from nightskill.studio import practice

    got = await app.ask("record.start", url="practice", language="tr")
    assert got["url"] == f"{practice.URL}tr/customers"
    page = app.engine.shower.page
    await page.click("a.b")
    await page.fill("[name=name]", "Cem <b>")
    await page.fill("[name=email]", "cem@example.com")
    await page.click("button")
    await page.wait_for_selector(".ok")
    assert "<b>" in await page.inner_text(".ok")  # what is typed there is text, never markup
    made = await app.ask("record.stop", title="M\u00fc\u015fteri ekle")
    assert made["checked"] and [c["kind"] for c in made["flow"]["cards"]] == ["open", "click", "fill", "click", "check"]
    run = await app.ask("run", flow=made["flow"]["name"], given={"ad_soyad": "Deniz Ak", "e_posta": "deniz@example.com"})
    assert run["status"] == "done" and ["Deniz Ak", "deniz@example.com"] == practice._server.people[-1][:2]


def test_the_practice_page_only_answers_its_own_name():
    import urllib.error
    import urllib.request

    from nightskill.studio import practice

    assert practice.ensure()

    def ask(host: str, origin: str = "", data: bytes | None = None) -> int:
        request = urllib.request.Request(f"http://127.0.0.1:{practice.PORT}/en/customers", data=data, headers={"Host": host, **({"Origin": origin} if origin else {})})
        try:
            return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=5).status
        except urllib.error.HTTPError as exc:
            return exc.code
    assert ask(practice.HOST) == 200 and ask("evil.example.com") == 404
    before = len(practice._server.people)
    assert ask(practice.HOST, "https://evil.example.com", b"name=x") == 403 and len(practice._server.people) == before


@pytest.mark.usefixtures("chromium")
async def test_a_table_that_runs_by_itself_takes_the_new_rows_and_says_when_it_could_not(app, site, home):
    job, table = saved(site), home / "leads.csv"
    table.write_text("Kunde,Post\nBo Lee,bo@example.com\n")

    async def comes() -> dict:
        before = len(runs.history())
        schedule._keep([{**e, "at": datetime.now().strftime("%H:%M"), "last": "2020-01-01T00:00:00"} for e in schedule.every()])
        await app.engine.tick()
        for _ in range(100):
            if len(runs.history()) > before:
                break
            await asyncio.sleep(0.1)
        return runs.history()[0]
    await app.ask("schedule.put", flow=job.name, at="08:30", table=str(table), columns={"name": "Kunde", "email": "Post"})
    assert (await comes())["rows"] == {"done": 1}
    table.write_text("Kunde,Post\nBo Lee,bo@example.com\nCy Roe,cy@example.com\n")
    assert (await comes())["now"] == 1 and [c["name"] for c in site.saved] == ["Bo Lee", "Cy Roe"]
    table.write_text("Name\nBo Lee\n")
    assert (await comes())["problem"] == "columns"
    table.unlink()
    ran = await comes()
    assert (ran["status"], ran["problem"], ran["by"]) == ("failed", "nofile", "schedule")
    assert app.events("table")[-1]["ended"] and app.events("table")[-1]["status"] == "failed", "the app hears of it"


@pytest.mark.usefixtures("chromium")
async def test_the_result_file_can_be_filled_in_and_given_again(app, site, home, monkeypatch):
    saved(site)
    table = home / "leads.csv"
    table.write_text("Name,E-mail\nBo Lee,bo@example.com\nDi Fox,\n")
    result = Path((await app.ask("table.run", flow="add-a-customer", path=str(table), columns={"name": "Name", "email": "E-mail"}))["result"])
    text = result.read_text(encoding="utf-8-sig")
    result.write_text(text.replace("Di Fox,,", "Di Fox,di@example.com,"), encoding="utf-8-sig")
    looked = await app.ask("table.look", flow="add-a-customer", path=str(result))
    assert looked["columns"] == ["Name", "E-mail"] and (looked["count"], looked["done"]) == (2, 1)
    write = runs.T.write_result

    def held(path, *more):
        if path == result:
            raise PermissionError("open in Excel")
        write(path, *more)
    monkeypatch.setattr(runs.T, "write_result", held)
    ran = await app.ask("table.run", flow="add-a-customer", path=str(result), columns=looked["match"])
    assert ran["now"] == 1 and [c["name"] for c in site.saved] == ["Bo Lee", "Di Fox"], "nobody is entered twice"
    assert Path(ran["result"]).name == "leads - add-a-customer (2).csv" and Path(ran["result"]).read_text(encoding="utf-8-sig").count(",done,") == 2


@pytest.mark.usefixtures("chromium")
async def test_of_the_rows_nobody_was_sure_about_only_those_that_a_person_missed_run_again(app, site, home):
    saved(site)
    table = home / "leads.csv"
    table.write_text("Name,E-mail\nBo Lee,bo@example.com\nCy Roe,cy@example.com\nDi Fox,di@example.com\nEd Poe,ed@example.com\n")
    how = {"flow": "add-a-customer", "path": str(table), "columns": {"name": "Name", "email": "E-mail"}}
    _, _, ready, journal = runs.plan(W.load("add-a-customer"), table, how["columns"], {})
    with journal:
        for row in ready[:3]:
            journal.note(row, "unsure", "it broke off")
    ran = await app.ask("table.run", **how)
    assert [c["name"] for c in site.saved] == ["Ed Poe"] and ran["rows"] == {"unsure": 3, "done": 1} and [m["row"] for m in ran["missed"] if m["unsure"]] == [1, 2, 3]
    ran = await app.ask("table.run", **how, only=[2], there=[1])
    assert [c["name"] for c in site.saved] == ["Ed Poe", "Cy Roe"] and ran["rows"] == {"done": 3, "unsure": 1}
    ran = await app.ask("table.run", **how, only=[], there=[3])
    assert len(site.saved) == 2 and ran["rows"] == {"done": 4} and ran["status"] == "done"
