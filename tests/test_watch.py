"""What an agent did in its browser becomes a job: the steps are read as data, checked, and run without a model."""

from __future__ import annotations

import http.server
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from nightskill import watch, web_job
from nightskill.js_steps import NotUnderstood, Regex, parse, statements

SHOP = """<html><body><form action="/result"><label>City <input name="city" aria-label="City"></label>
<label>Password <input type="password" name="pw" aria-label="Password"></label><button>Search</button></form></body></html>"""
TEMPS = {"Rome": 21, "Oslo": 3}


# Playwright code as data


def test_a_step_is_read_without_running_it():
    line = "await page.getByRole('textbox', { name: 'It\\'s \"here\"', exact: true }).nth(2).fill('a (b) \\u0041');"
    assert parse(line) == [("getByRole", ["textbox", {"name": 'It\'s "here"', "exact": True}]), ("nth", [2]), ("fill", ["a (b) A"])]
    assert parse("await page.getByText(/total: \\d+/i).click();")[0] == ("getByText", [Regex("total: \\d+", "i")])


@pytest.mark.parametrize("line", ["await page.click(process.env.HOME);", "await other.goto('x');", "await page.goto(`${x}`);",
                                  "await page.goto('x'); evil()", "for (;;) {}"])
def test_what_is_more_than_a_step_is_refused(line):
    with pytest.raises(NotUnderstood):
        parse(line)


def test_several_steps_in_one_block():
    assert len(statements("await page.goto('a');\nawait page.evaluate('() => {\\n return 1 }');\nawait page.goto('b');")) == 3


# inputs in steps


def test_an_input_goes_into_the_text_and_never_into_the_code():
    calls = web_job.filled("await page.getByLabel('City').fill('<<city>>');", {"city": "x'); evil('"})
    assert calls == [("getByLabel", ["City"]), ("fill", ["x'); evil('"])]
    assert web_job.filled("await page.goto('https://a.example/?q=<<q>>&n=1');", {"q": "a&b c"})[0][1] == ["https://a.example/?q=a%26b%20c&n=1"]


def test_filters_and_unknown_names():
    assert web_job.fill("<<p|slug>> <<n|first>> <<n|rest>>", {"p": "Blue Desk (Oak)", "n": "Ada B Park"}) == "blue-desk-oak Ada B Park"
    with pytest.raises(web_job.WebJobError, match="no input x"):
        web_job.fill("<<x>>", {})


def test_a_click_that_changes_something_is_known_by_its_words():
    assert web_job.acts("await page.locator('[data-test=\"add-to-cart-x\"]').click();")
    assert web_job.acts("await page.getByRole('button', { name: 'Save' }).click();")
    assert not web_job.acts("await page.getByText('Rome').click();")


def test_other_sites_run_at_the_same_time_but_not_when_something_is_changed():
    job = web_job.WebJob("j", "", "a.example", ["await page.goto('https://a.example/');", "await page.getByText('x').click();",
                                                "await page.goto('https://a.example/2');", "await page.goto('https://b.example/');"], [], "")
    assert web_job.branches(job) == [[0, 1, 2], [3]]
    job.acts = True
    assert web_job.branches(job) == [[0, 1, 2, 3]]


def test_the_page_as_text():
    snapshot = "- generic [ref=e1]:\n  - cell \"Euro\" [ref=e2]\n  - link \"0.89\" [ref=e3] [cursor=pointer]:\n    - /url: /graph\n  - text: Done"
    assert web_job.plain(snapshot) == 'cell "Euro"\nlink "0.89"\nurl: /graph\nDone'


# a session of an agent


def session(tmp_path: Path, steps: list[tuple[str, str, str, str]], asked: str, answer: str | None) -> Path:
    """A session file as Claude Code writes it. A step: the tool, its code, the page's address, its snapshot."""
    at = iter(range(100))

    def entry(kind: str, content: object, **more: object) -> str:
        return json.dumps({"type": kind, "timestamp": f"2026-12-24T10:00:{next(at):02d}Z", "cwd": str(tmp_path),
                           "message": {"content": content, **more}})
    lines = [entry("user", asked)]
    for n, (tool, code, url, page) in enumerate(steps):
        lines.append(entry("assistant", [{"type": "tool_use", "id": f"t{n}", "name": f"mcp__playwright__browser_{tool}", "input": {}}],
                           stop_reason="tool_use"))
        result = f"### Ran Playwright code\n```js\n{code}\n```\n### Page\n- Page URL: {url}\n"
        lines.append(entry("user", [{"type": "tool_result", "tool_use_id": f"t{n}", "content": [
            {"type": "text", "text": result + (f"### Snapshot\n```yaml\n{page}\n```\n" if page else "")}]}]))
    if answer is not None:
        lines.append(entry("assistant", [{"type": "text", "text": answer}], stop_reason="end_turn"))
    file = tmp_path / "s1.jsonl"
    file.write_text("\n".join(lines))
    return file


@pytest.fixture(scope="session")
def chromium():
    def path() -> str:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            return pw.chromium.executable_path
    pytest.importorskip("playwright.sync_api")
    with ThreadPoolExecutor(1) as apart:  # not in the thread of a running loop
        if not Path(apart.submit(path).result()).exists():
            pytest.skip("no Chromium binary")


@pytest.fixture
def site():
    class Site(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            from urllib.parse import parse_qs, urlparse

            q = parse_qs(urlparse(self.path).query)
            city = (q.get("city") or ["?"])[0]
            body = f"<h1>Weather in {city}</h1><p>High: {TEMPS.get(city, 0)} C</p>" if self.path.startswith("/result") else SHOP
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *_: object) -> None:
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


@pytest.fixture
def weather(tmp_path, site):
    return session(tmp_path, [
        ("navigate", f"await page.goto('{site}/');", f"{site}/", '- textbox "City"'),
        ("type", "await page.getByLabel('City').fill('Rome');", f"{site}/", ""),
        ("click", "await page.getByRole('button', { name: 'Search' }).click();", f"{site}/result?city=Rome",
         '- heading "Weather in Rome" [level=1]\n- paragraph: "High: 21 C"')], "What is the high in Rome?", "The high in Rome is 21 C.")


def reading(**more: object) -> watch.Reading:
    base = dict(name="high-of-city", description="The high of a city.", skip=[], done=True, changes=False, answer="The high in <<city>> is <<high>> C.",
                inputs=[watch.In(name="city", value="Rome", description="a city", other="Oslo")],
                lines=[watch.NewLine(step=1, line="await page.getByLabel('City').fill('<<city>>');")],
                reads=[watch.Read(step=2, pattern=r"High: (?P<high>\d+) C")])
    return watch.Reading(**{**base, **more})


def test_a_session_is_read(weather):
    seen, = watch.sessions(weather)
    assert [s.line.split("(")[0] for s in seen.steps] == ["await page.goto", "await page.getByLabel", "await page.getByRole"]
    assert seen.done and seen.answer.endswith("21 C.") and "High: 21 C" in seen.steps[2].text


def test_an_agent_that_still_works_is_left_alone(tmp_path):
    seen, = watch.sessions(session(tmp_path, [("navigate", "await page.goto('https://a.example/');", "https://a.example/", "- text: x")], "Look", None))
    assert not seen.done


@pytest.mark.usefixtures("chromium")
async def test_the_job_is_tried_with_other_inputs_and_then_runs_without_a_model(weather):
    asked = []

    async def ask(system: str, text: str) -> watch.Reading:
        asked.append(text)
        return reading()
    browser = web_job.Browser()
    try:
        job = await watch.learn(watch.sessions(weather)[-1], ask, browser=browser)
        assert job.tried and not job.acts and len(asked) == 1
        assert await web_job.run(job, {"city": "Oslo"}, browser) == "The high in Oslo is 3 C."
        with pytest.raises(web_job.WebJobError, match="no input town"):
            await web_job.run(job, {"town": "Oslo"}, browser)
    finally:
        await browser.close()


@pytest.mark.usefixtures("chromium")
async def test_a_pattern_that_only_fits_this_time_is_refused(weather, monkeypatch):
    monkeypatch.setattr(web_job, "WAIT_S", 0.5)
    answers = [reading(reads=[watch.Read(step=2, pattern=r"High: (?P<high>21) C")]), reading()]
    told = []

    async def ask(system: str, text: str) -> watch.Reading:
        return answers.pop(0)
    browser = web_job.Browser()
    try:
        job = await watch.learn(watch.sessions(weather)[-1], ask, told.append, browser)
    finally:
        await browser.close()
    assert not answers and r"\d+" in job.reads[0]["pattern"]
    assert any("it works for this time only" in t for t in told)


@pytest.mark.parametrize("change, why", [
    ({"lines": [watch.NewLine(step=1, line="await page.getByLabel('Town').fill('<<city>>');")]}, "but it was"),
    ({"reads": [watch.Read(step=2, pattern=r"Low: (?P<high>\d+)")]}, "finds nothing"),
    ({"reads": [watch.Read(step=2, pattern=r"(?:.*\n)*?a(?:.*\n)*?b(?:.*\n)*?(?P<high>\d+)")]}, "more than two places"),
    ({"reads": []}, "nothing is read"),
    ({"answer": "<<other>>"}, "there is no input other"),
    ({"reads": [watch.Read(step=2, pattern=r"Weather in (?P<high>Ro)(?P<b>me)")]}, "The agent also gave 21"),
])
def test_what_the_model_says_is_checked_against_the_session(weather, change, why):
    _, wrong = watch.assemble(watch.sessions(weather)[-1], reading(**change))
    assert any(why in w for w in wrong), wrong


def test_a_job_that_saves_wants_its_own_input_in_the_words_of_the_site(tmp_path):
    save = "await page.getByRole('button', { name: 'Save' }).click();"
    file = session(tmp_path, [("navigate", "await page.goto('https://a.example/new');", "https://a.example/new", "- textbox"),
                              ("type", "await page.getByLabel('Name').fill('Owen Weber');", "https://a.example/new", "- textbox: Owen Weber"),
                              ("click", save, "https://a.example/", "- text: The lead Owen Weber was saved as number 4711")], "Add Owen Weber", "Owen Weber is saved.")
    job, wrong = watch.assemble(watch.sessions(file)[-1], reading(
        inputs=[watch.In(name="name", description="a name", value="Owen Weber", other="Ada Park")], changes=True, answer="<<saved>> is saved.",
        lines=[watch.NewLine(step=1, line="await page.getByLabel('Name').fill('<<name>>');")],
        reads=[watch.Read(step=2, pattern=r"The lead (?P<saved>.+) was saved as number (?P<number>\d+)")]))
    assert not wrong and job.acts
    assert job.reads[0]["pattern"] == r"The lead (?P<saved><<name>>) was saved as number (?P<number>\d+)"


async def test_a_job_that_changes_something_is_never_tried(weather, monkeypatch):
    async def ran(*_: object, **__: object) -> str:
        raise AssertionError("it was run")
    monkeypatch.setattr(web_job, "run", ran)

    async def ask(system: str, text: str) -> watch.Reading:
        return reading(changes=True)
    job = await watch.learn(watch.sessions(weather)[-1], ask, browser=web_job.Browser())
    assert job.acts and not job.tried


def test_every_site_the_agent_read_has_to_be_in_the_job(tmp_path):
    file = session(tmp_path, [("navigate", "await page.goto('https://a.example/');", "https://a.example/", "- text: A 11"),
                              ("navigate", "await page.goto('https://b.example/');", "https://b.example/", "- text: B 22")], "Both", "11 and 22")
    _, wrong = watch.assemble(watch.sessions(file)[-1], reading(inputs=[], lines=[], answer="<<a>>",
                                                               reads=[watch.Read(step=0, pattern=r"A (?P<a>\d+)")]))
    assert any("nothing is read from b.example" in w for w in wrong)


def test_what_a_script_of_the_agent_read_belongs_to_the_page_it_ran_on(tmp_path):
    file = session(tmp_path, [("navigate", "await page.goto('https://a.example/');", "https://a.example/", "")], "Look", "11")
    lines = file.read_text().replace('"done"', "").splitlines()
    result = "### Result\n\"A 11\"\n### Ran Playwright code\n```js\nawait page.evaluate('() => document.title');\n```\n"
    lines[-1:-1] = [json.dumps({"type": "assistant", "timestamp": "", "message": {"content": [
        {"type": "tool_use", "id": "e", "name": "mcp__playwright__browser_evaluate", "input": {}}]}}),
        json.dumps({"type": "user", "timestamp": "", "message": {"content": [{"type": "tool_result", "tool_use_id": "e", "content": result}]}})]
    file.write_text("\n".join(lines))
    last = watch.sessions(file)[-1].steps[-1]
    assert (last.url, last.text) == ("https://a.example/", "A 11")


def test_a_page_that_is_needed_later_is_no_detour():
    a, b, look = "await page.goto('https://a.example/');", "await page.goto('https://b.example/');", "await page.evaluate('() => 1');"
    seen = watch.Seen("s", "", [watch.Step(a, "https://a.example/"), watch.Step(b, "https://b.example/"),
                                watch.Step(a, "https://a.example/"), watch.Step(look, "https://a.example/")])
    assert watch._kept(seen, {2}) == [0, 1, 2, 3]
    assert watch._kept(seen, {1, 2}) == [0, 3]


async def test_a_password_stays_out_of_the_model_the_job_and_the_log(tmp_path, monkeypatch):
    from nightskill import credentials

    monkeypatch.setattr(credentials, "credentials_dir", lambda: tmp_path / "credentials")
    file = session(tmp_path, [
        ("navigate", "await page.goto('https://a.example/');", "https://a.example/", "- text: Hello"),
        ("fill_form", "await page.getByLabel('User').fill('ada');\nawait page.getByLabel('Password').fill('tops3cret');", "https://a.example/", ""),
        ("click", "await page.getByRole('button', { name: 'Go' }).click();", "https://a.example/in", "- text: Balance 17 tops3cret")],
        "Sign in as ada with tops3cret. What is my balance?", "17")
    texts = []

    async def ask(system: str, text: str) -> watch.Reading:
        texts.append(text)
        return reading(inputs=[], lines=[], answer="<<b>>", changes=True, reads=[watch.Read(step=3, pattern=r"Balance (?P<b>\d+)")])
    job = await watch.learn(watch.sessions(file)[-1], ask)
    assert "tops3cret" not in texts[0] + json.dumps(job.as_dict())
    assert "fill('<<login.password>>')" in job.steps[2] and credentials.lookup("https://a.example/") == {"username": "ada", "password": "tops3cret"}


@pytest.mark.usefixtures("chromium")
async def test_a_session_is_looked_at_once(weather, tmp_path, monkeypatch):
    from nightskill import jobs

    monkeypatch.setattr(jobs, "folder", lambda: tmp_path / "jobs")
    monkeypatch.setattr(jobs, "folders", lambda: [tmp_path / "jobs"])
    monkeypatch.setattr(watch, "files", lambda since: [weather])

    class Reader:
        def __init__(self) -> None:
            self.spent = type("S", (), {"usd": 0.002})()

        async def __call__(self, system: str, text: str) -> watch.Reading:
            return reading()
    monkeypatch.setattr(watch, "Reader", Reader)
    assert [j.name for j in await watch.look(0, 1.0)] == ["high-of-city"]
    assert await watch.look(0, 1.0) == [] and web_job.names() == ["high-of-city"]
    assert watch.spent_today() == pytest.approx(0.002)
    assert "The high of a city." in watch.known(watch.sessions(weather)[-1])


async def test_no_more_is_spent_than_the_budget_of_the_day(weather, tmp_path, monkeypatch):
    from nightskill import jobs

    monkeypatch.setattr(jobs, "folder", lambda: tmp_path / "jobs")
    monkeypatch.setattr(watch, "files", lambda since: [weather])
    (tmp_path / "jobs" / ".watched").mkdir(parents=True)
    (tmp_path / "jobs" / ".watched" / "old-0.json").write_text('{"usd": 0.3}')
    said = []
    assert await watch.look(0, 0.25, said.append) == [] and "$0.25 was spent" in said[0]


@pytest.mark.usefixtures("chromium")
async def test_the_server_offers_the_jobs(tmp_path, monkeypatch, site):
    from fastmcp import Client

    from nightskill import jobs

    monkeypatch.setattr(jobs, "folder", lambda: tmp_path / "jobs")
    monkeypatch.setattr(jobs, "folders", lambda: [tmp_path / "jobs"])
    closed = []
    monkeypatch.setattr(watch, "learn_apart", lambda: type("P", (), {"stdin": type("I", (), {"close": lambda self: closed.append(1)})()})())
    job = web_job.WebJob("high-of-city", "The high of a city.", "a.example", [f"await page.goto('{site}/result?city=<<city>>');"],
                         [{"step": 0, "pattern": r"High: (?P<high>\d+) C"}], "<<high>> C", inputs={"city": {"description": "a city", "example": "Rome"}})
    async with Client(watch.server()) as client:
        assert await client.list_tools() == []
        web_job.save(job)
        until = time.time() + 10
        while not (tools := await client.list_tools()) and time.time() < until:
            await __import__("asyncio").sleep(0.2)
        assert [t.name for t in tools] == ["high-of-city"]
        said = await client.call_tool("high-of-city", {"city": "Oslo"})
        assert said.content[0].text.startswith("3 C") and "no model" in said.content[0].text
    assert closed


@pytest.mark.usefixtures("chromium")
def test_run_list_show_and_delete_know_a_job_of_a_website(tmp_path, monkeypatch, site):
    from typer.testing import CliRunner

    from nightskill import cli, jobs

    monkeypatch.setattr(jobs, "folder", lambda: tmp_path / "jobs")
    monkeypatch.setattr(jobs, "folders", lambda: [tmp_path / "jobs"])
    file = web_job.save(web_job.WebJob("high-of-city", "The high of a city.", "a.example", [f"await page.goto('{site}/result?city=<<city>>');"],
                                       [{"step": 0, "pattern": r"High: (?P<high>\d+) C"}], "<<high>> C",
                                       inputs={"city": {"description": "a city", "example": "Rome"}}, was={"seconds": 9.3}))
    assert file.stat().st_mode & 0o077 == 0
    ns = CliRunner()
    ran = ns.invoke(cli.app, ["run", "high-of-city", "city=Oslo"])
    assert ran.exit_code == 0 and "3 C" in ran.output and "Your agent took 9.3 s" in ran.output
    assert "Nothing was run" in ns.invoke(cli.app, ["run", "high-of-city", "--dry-run"]).output
    assert "by watching" in ns.invoke(cli.app, ["job", "list"]).output
    assert "city: a city" in ns.invoke(cli.app, ["job", "show", "high-of-city"]).output
    assert ns.invoke(cli.app, ["job", "delete", "high-of-city"]).exit_code == 0 and not file.exists()


def test_a_look_that_nothing_is_read_from_is_left_out():
    goto = "await page.goto('https://a.example/{}');"
    look = "await page.evaluate('() => 1');"
    job = web_job.WebJob("j", "", "a.example", [goto.format(1), look, goto.format(2), look, look], [{"step": 3, "pattern": "x"}], "")
    tidy = watch._tidy(job)
    assert tidy.steps == [goto.format(2), look] and tidy.reads[0]["step"] == 1


def test_a_row_that_may_be_on_the_site_already_is_unsure():
    save = ["await page.goto('https://a.example/');", "await page.getByLabel('Name').fill('<<n>>');",
            "await page.getByRole('button', { name: 'Save' }).click();"]
    job, exc = web_job.WebJob("j", "", "a.example", save, [], "", acts=True), web_job.WebJobError("x")
    exc.at = 1
    assert web_job.row_failed(job, exc) == "failed"
    exc.at = 2
    assert web_job.row_failed(job, exc) == "unsure"


@pytest.mark.usefixtures("chromium")
def test_a_job_runs_for_each_row_of_a_table(tmp_path, monkeypatch, site):
    from typer.testing import CliRunner

    from nightskill import cli
    from nightskill.config import _base_settings

    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path))
    _base_settings.cache_clear()
    try:
        web_job.save(web_job.WebJob("high-of-city", "The high of a city.", "a.example", [f"await page.goto('{site}/result?city=<<city>>');"],
                                    [{"step": 0, "pattern": r"High: (?P<high>\d+) C"}], "<<high>> C",
                                    inputs={"city": {"description": "a city", "example": "Rome"}}))
        table = tmp_path / "cities.csv"
        table.write_text("City,Note\nRome,a\nOslo,b\n")
        with monkeypatch.context() as m:
            m.setattr(cli.importlib.util, "find_spec", lambda name: None)
            ran = CliRunner().invoke(cli.app, ["run", "high-of-city", "--from", str(table)])
        assert ran.exit_code and "needs playwright" in ran.output and not list(tmp_path.glob("*high-of-city*")), "said before a row begins, and nothing is kept"
        ran = CliRunner().invoke(cli.app, ["run", "high-of-city", "--from", str(table)])
        assert ran.exit_code == 0 and "2 done" in ran.output, ran.output
        assert "3 C" in (tmp_path / "cities.high-of-city.csv").read_text()
        assert "From before: 2 done" in CliRunner().invoke(cli.app, ["run", "high-of-city", "--from", str(table)]).output.replace("\n", " ")
    finally:
        _base_settings.cache_clear()


@pytest.mark.usefixtures("chromium")
async def test_one_window_for_all_rows_keeps_nothing_of_the_row_before(monkeypatch):
    class Site(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"""<p id=p></p><script>
              const n = k => +(document.cookie.match(k + '=(\\d+)') || [0, 0])[1];
              const was = [n('c'), +(localStorage.n || 0), +(sessionStorage.n || 0)];
              document.cookie = 'c=' + (was[0] + 1); localStorage.n = was[1] + 1; sessionStorage.n = was[2] + 1;
              document.getElementById('p').textContent = 'Seen ' + was.join(' ') + ' times';</script>""")

        def log_message(self, *_: object) -> None:
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    job = web_job.WebJob("seen", "", f"127.0.0.1:{srv.server_port}", [f"await page.goto('http://127.0.0.1:{srv.server_port}/');"],
                         [{"step": 0, "pattern": r"Seen (?P<n>[\d ]+) times"}], "<<n>>")
    browser = web_job.Browser(one_window=True)
    try:
        assert await web_job.run(job, {}, browser) == "0 0 0"
        window = browser._kept
        assert await web_job.run(job, {}, browser) == "0 0 0"
        assert browser._kept is window and len(window.pages) == 1
        monkeypatch.setattr(web_job, "WAIT_S", 0.2)
        with pytest.raises(web_job.WebJobError):
            await web_job.run(web_job.replace(job, reads=[{"step": 0, "pattern": "(?P<n>nothing)"}]), {}, browser)
        assert browser._kept is None  # what went wrong in a window is not looked into: the next run takes a new one
        assert await web_job.run(job, {}, browser) == "0 0 0"
    finally:
        await browser.close()
        srv.shutdown()


def test_the_login_of_a_job_is_found_from_any_folder(tmp_path, monkeypatch):
    from nightskill import credentials, jobs

    monkeypatch.setattr(credentials, "credentials_dir", lambda: tmp_path / "project" / "credentials")
    monkeypatch.setattr(jobs, "home", lambda: tmp_path / "home")
    seen = watch.Seen("s", "", [watch.Step("await page.goto('https://shop.example/');", "https://shop.example/"),
                                watch.Step("await page.getByLabel('Password').fill('<<login.password>>');", "https://shop.example/")],
                      login=("ada", "s3cret"))
    watch._keep_login(seen, web_job.WebJob("order", "", "shop.example", [], [], ""))
    assert [p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*.json")] == ["home/credentials/shop.example.json"]
    assert credentials.lookup("https://shop.example/") == {"username": "ada", "password": "s3cret"}
    credentials.save("shop.example", "own", "one")  # the folder's own login comes first
    assert credentials.lookup("shop.example")["username"] == "own" and len(credentials.saved()) == 1
    assert credentials.delete("shop.example") and credentials.lookup("shop.example") is None


# Whether it was done, and the shortest way


async def test_nothing_is_learned_when_the_agent_did_not_get_it_done(weather):
    asked, why = [], "the shop does not have it"

    async def ask(system: str, text: str) -> watch.Reading:
        asked.append(text)
        return reading(done=False, why=why)
    with pytest.raises(watch.NotDone, match=why):
        await watch.learn(watch.sessions(weather)[-1], ask)
    assert len(asked) == 1  # it is not asked again and again


def order(tmp_path: Path, after: str) -> watch.Seen:
    shop = "https://shop.example"
    return watch.sessions(session(tmp_path, [
        ("navigate", f"await page.goto('{shop}/');", f"{shop}/", '- text: "Total: 32"'),
        ("click", "await page.getByRole('button', { name: 'Finish' }).click();", f"{shop}/", after)], "Order it", "Ordered, 32 in all"))[-1]


@pytest.mark.parametrize("after, pattern, well", [
    ('- text: "Total: 32"', r"Total: (?P<sum>\d+)", False),  # the button did nothing
    ('- text: "Total: 32"\n- heading "Thank you"', r"Total: (?P<sum>\d+)", False),  # it did, and the job would not notice when not
    ('- text: "Total: 32"\n- heading "Thank you"', r"Total: (?P<sum>\d+)\nheading \"Thank you\"", True),
])
def test_a_job_that_changes_something_has_to_see_that_it_was_done(tmp_path, after, pattern, well):
    _, wrong = watch.assemble(order(tmp_path, after), reading(inputs=[], lines=[], answer="Ordered, <<sum>> in all",
                                                             reads=[watch.Read(step=1, pattern=pattern)]))
    assert (wrong == []) is well, wrong
    assert well or "nothing that is read says that it was done" in wrong[0]


def test_a_site_that_was_only_on_the_way_is_no_part_of_an_order(tmp_path):
    a, b = "https://a.example/", "https://b.example/"
    seen = watch.sessions(session(tmp_path, [
        ("navigate", f"await page.goto('{b}');", b, "- text: About us 77"), ("navigate", f"await page.goto('{a}');", a, "- text: Cart"),
        ("click", "await page.getByRole('button', { name: 'Finish' }).click();", a, "- text: Done 32")], "Order it", "Done, 32"))[-1]
    said = dict(inputs=[], lines=[], skip=[0], answer="Done, <<sum>>", reads=[watch.Read(step=2, pattern=r"Done (?P<sum>\d+)")])
    job, wrong = watch.assemble(seen, reading(**said))
    assert wrong == [] and len(job.steps) == 2
    seen.answer = "Done, 32, and the other site says 77"
    assert "b.example" in watch.assemble(seen, reading(**said))[1][0]


def test_a_key_pressed_on_the_page_goes_to_the_field_it_was_typed_in(tmp_path):
    seen, = watch.sessions(session(tmp_path, [
        ("navigate", "await page.goto('https://a.example/');", "https://a.example/", "- text: x"),
        ("press_key", "// Press Enter\nawait page.keyboard.press('Enter');", "https://a.example/", "- text: y")], "Look", "y"))
    assert seen.steps[1].line == "await page.locator('*:focus').press('Enter');" and not seen.unknown


def test_an_answer_in_the_agents_own_words_is_the_same_answer(weather):
    seen = watch.sessions(weather)[-1]
    job = web_job.WebJob("x", "x", "x", [], [{"step": 0, "pattern": "x"}], "<<day>>")
    long = "Partly sunny, with a high near 54. South wind 5 to 9 mph becoming light."
    seen.answer = "Friday: partly sunny, high near 54, south wind 5 to 9 mph."
    assert watch._against(seen, [{"day": long}], job, [[{"day": long}]], {}, True) == []
    seen.answer = "Friday: rain all day, high 40, no wind."
    assert "not what the agent answered" in watch._against(seen, [{"day": long}], job, [[{"day": long}]], {}, True)[0]


async def test_what_went_on_from_an_open_page_is_no_job(tmp_path):
    seen, = watch.sessions(session(tmp_path, [("click", "await page.getByText('Next').click();", "https://a.example/", "- text: x")], "Next", "x"))
    with pytest.raises(web_job.WebJobError, match="open already"):
        await watch.learn(seen, None)


def replied(file: Path, text: str) -> None:
    with file.open("a") as f:
        f.write("\n" + json.dumps({"type": "user", "timestamp": "2026-12-24T10:01:30Z", "message": {"content": text}}))


@pytest.mark.parametrize("late", [True, False])
@pytest.mark.parametrize("older", [True, False])
async def test_a_job_is_taken_back_when_you_say_that_it_was_wrong(weather, tmp_path, monkeypatch, late, older):
    from nightskill import jobs

    monkeypatch.setattr(jobs, "folder", lambda: tmp_path / "jobs")
    monkeypatch.setattr(jobs, "folders", lambda: [tmp_path / "jobs"])
    monkeypatch.setattr(watch, "files", lambda since: [weather])

    class Reader:
        def __init__(self) -> None:
            self.spent = type("S", (), {"usd": 0.001})()

        async def __call__(self, system: str, text: str, form: type = watch.Reading) -> object:
            # a job that changes something is not tried, so no browser is needed
            return reading(changes=True) if form is watch.Reading else watch.Verdict(wrong="wrong" in text.rpartition("\n")[2])
    monkeypatch.setattr(watch, "Reader", Reader)
    host = watch.sessions(weather)[-1].steps[0].url.split("/")[2]
    if older:
        web_job.save(web_job.WebJob("high-of-city", "older", host, ["await page.goto('https://a.example/');"],
                                       [{"step": 0, "pattern": "x"}], "x"))
    if late:
        assert len(await watch.look(0, 1.0)) == 1 and web_job.load("high-of-city").description == "The high of a city."
    replied(weather, "that is wrong")
    told = []
    assert await watch.look(0, 1.0, told.append) == [] and any("you said" in t and "wrong" in t for t in told)
    job = web_job.load("high-of-city")
    assert job.description == "older" if older else job is None
    assert watch.replies(0) == [] and await watch.look(0, 1.0) == []


async def test_a_job_stays_when_the_next_thing_you_write_is_something_else(weather, tmp_path, monkeypatch):
    replied(weather, "<command-name>/clear</command-name>")
    assert watch.sessions(weather)[-1].reply == ""
    replied(weather, "thanks")
    assert watch.sessions(weather)[-1].reply == "thanks"
    assert not await watch.refused(watch.Seen("s", "x"), None)  # nothing was written: nobody is asked


@pytest.mark.usefixtures("chromium")
async def test_a_run_never_asks_a_model(weather, monkeypatch):
    from nightskill.models import router

    def no(*_: object, **__: object) -> None:
        raise AssertionError("a model was asked")
    job, wrong = watch.assemble(watch.sessions(weather)[-1], reading())
    assert not wrong
    monkeypatch.setattr(router, "get_router", no)
    monkeypatch.setattr(watch, "Reader", no)
    browser = web_job.Browser()
    try:
        assert await web_job.run(job, {"city": "Oslo"}, browser) == "The high in Oslo is 3 C."
    finally:
        await browser.close()


@pytest.mark.usefixtures("chromium")
async def test_a_job_that_was_refused_says_what_the_site_says(tmp_path, monkeypatch):
    monkeypatch.setattr(web_job, "WAIT_S", 0.5)
    page = tmp_path / "x.html"
    page.write_text("<button onclick=\"document.getElementById('a').textContent='This email already exists.'\">Save</button><p id=a></p>")
    job = web_job.WebJob("x", "x", "", [f"await page.goto('{page.as_uri()}');", "await page.getByRole('button', { name: 'Save' }).click();"],
                         [{"step": 1, "pattern": "was added"}], "Added", acts=True)
    browser = web_job.Browser()
    try:
        with pytest.raises(web_job.WebJobError, match=r"does not say that it was done, after step 2\. It says: This email already exists\.") as e:
            await web_job.run(job, {}, browser)
        assert web_job.row_failed(job, e.value) == "unsure"
    finally:
        await browser.close()


SHOPPING = [("navigate", "goto('https://s.example/')", "/", "- text: Sign in"), ("type", "getByLabel('User').fill('ada')", "/", ""),
            ("click", "getByRole('button', { name: 'Login' }).click()", "/items", "- text: Cart 0"),
            ("click", "getByRole('button', { name: 'Add lamp' }).click()", "/items", "- text: Cart 1"),
            ("click", "getByRole('button', { name: 'Remove lamp' }).click()", "/items", "- text: Cart 0"),
            ("navigate", "goto('https://s.example/items')", "/items", "- text: Cart 0"),
            ("click", "getByRole('button', { name: 'Add chair' }).click()", "/items", "- text: Cart 1"),
            ("click", "getByRole('link', { name: 'Checkout' }).click()", "/pay", "- text: Your name"),
            ("type", "getByLabel('Name').fill('Ada')", "/pay", ""),
            ("click", "getByRole('button', { name: 'Finish' }).click()", "/done", "- text: Thank you")]


@pytest.mark.parametrize("skip, needs", [
    ([], None), ([3, 4], None), ([3, 4, 5], None),  # put in and taken out again
    ([3], 3), ([4], 4), ([6], 6), ([8], 8), ([9], 9), ([2], 2),
    ([0, 1, 2, 3, 4], 2),  # what comes after the login opens by its address, but only for one who is logged in
])
def test_a_step_that_an_order_needs_is_not_left_out(tmp_path, skip, needs):
    seen = watch.sessions(session(tmp_path, [(tool, f"await page.{line};", "https://s.example" + url, page) for tool, line, url, page in SHOPPING],
                                  "Order the chair", "Thank you"))[-1]
    wrong = watch._needed(seen, watch._kept(seen, set(skip)))
    assert not wrong if needs is None else any(f"leaves out step {needs} " in w for w in wrong), wrong


STORIES = "".join(f"article\nlink\nurl: https://n.example/{n}\n{title}\n{by}link \"{points} points\"\n" for n, title, by, points in (
    (1, "One", "", 118), (2, "Show: two", "(two.example)\n", 114), (3, "Three", "", 90), (4, "Four", "(four.example)\n", 80)))
STRICT = r'article\nlink\nurl: [^\n]+\n(?P<title>[^\n]+)\nlink "(?P<points>\d+) points"'


@pytest.mark.parametrize("text, read, left", [
    (STORIES, {"pattern": STRICT, "many": True}, 2),
    (STORIES, {"pattern": STRICT, "many": True, "limit": "2"}, 1),
    (STORIES, {"pattern": STRICT, "many": True, "limit": "1"}, 0),
    (STORIES, {"pattern": STRICT}, 0),
    (STORIES * 2 + "list\n" + STORIES, {"pattern": STRICT, "many": True, "limit": "5", "until": "list"}, 8),  # cut off too early: 4 of 12 are read
    (STORIES, {"pattern": STRICT.replace(r'\nlink "', r'\n(?:\([^\n]*\n)?link "'), "many": True}, 0),
    ("Mon\nHigh 3\nTue\nLow 1\nWed\nRising to 5\nThu\nHigh 4\nFri\nLow 2", {"pattern": r"(?P<day>\w+)\n(?P<t>(?:High|Low) \d)", "many": True}, 1),
    ("Mon\nHigh 3\nTue\nLow 1\nmore\nto\nread\nThu\nHigh 4\nFri\nLow 2", {"pattern": r"(?P<day>\w+)\n(?P<t>(?:High|Low) \d)", "many": True}, 0),
])
def test_an_entry_of_a_list_that_is_not_read_is_noticed(text, read, left):
    assert len(web_job.left_out(text, read, {})) == left


def test_a_list_has_as_many_entries_as_the_agent_gave(weather):
    assert watch._entries("| Day | High |\n|---|:--|\n| Mon | 3 |\n| Tue | 4 |\n\n- a note") == 2
    assert watch._entries("1. One\n   - by Ann\n2. Two") == 2 and watch._entries("- a\n- b\n- c") == 3 and watch._entries("21 C") == 0
    seen = watch.sessions(weather)[-1]
    seen.answer += "\n1. a\n2. b"
    many = [watch.Read(step=2, pattern=r"High: (?P<high>\d+) C", many=True)]
    assert "has 2 entries, and the patterns find 1" in watch.assemble(seen, reading(reads=many, answer="", line="<<high>>"))[1][0]


@pytest.mark.usefixtures("chromium")
async def test_an_answer_says_that_its_list_is_not_complete(tmp_path, monkeypatch):
    monkeypatch.setattr(web_job, "READY_S", 0.5)
    page = tmp_path / "x.html"
    page.write_text("<ul><li><a href=/1>One</a> 5<li><a href=/2>Two</a> none<li><a href=/3>Three</a> 7</ul>")
    job = web_job.WebJob("x", "x", "", [f"await page.goto('{page.as_uri()}');"],
                         [{"step": 0, "pattern": r'listitem\nlink "(?P<name>\w+)"\nurl: [^\n]+\n(?P<v>\d+)', "many": True}], "All:", "<<name>> <<v>>")
    browser, missed = web_job.Browser(), []
    try:
        said = await web_job.run(job, {}, browser)
        assert said.startswith("All:\nOne 5\nThree 7\nNot complete: 1 more in this list could not be read: ") and "Two" in said
        assert await web_job.run(job, {}, browser, missed=missed) == "All:\nOne 5\nThree 7" and len(missed) == 1
    finally:
        await browser.close()


def test_a_list_is_read_between_its_heading_and_the_next(weather):
    page = "Mon\nicon\nheading \"All days\"\nMon\nHigh 3\nTue\nRising to 5\nheading \"More\"\nLinks\nMaps"
    read = {"pattern": r"(?P<day>[^\n]+)\n(?P<t>[^\n]+)", "many": True, "after": "All days", "until": 'heading "More"'}
    assert web_job.find(page, read, {}) == [{"day": "Mon", "t": "High 3"}, {"day": "Tue", "t": "Rising to 5"}]
    assert web_job.find(page, {**read, "after": "<<what>> days"}, {"what": "All"})[1]["day"] == "Tue"
    assert web_job.find("still loading", read, {}) == []


@pytest.mark.parametrize("pattern, days, why", [
    (r"\n(?P<day>[^\n]+)\n(?P<t>[^\n]*(?:high near|low around) \d+[^\n]*)", "Mon Tue", "says high or near or low or around"),
    (r"\n(?P<day>[^\n]+)\n(?P<t>[^\n]+)", "Mon Tue Mon Tue", "the same entries twice, such as 'Mon'"),
    (r"\n(?P<day>[^\n]+)\n(?P<t>[^\n]+)", "Mon Tue Wed Thu Mon", ""),  # two stories may have one title
    (r"high near (?P<t>\d+)\n(?P<link>https://[^\n]+)", "Mon Tue", ""),
    (r"article\n(?P<title>(?:(?!link)[^\n]+\n)*?)link \"(?P<points>\d+) points", "Mon Tue", ""),
])
def test_a_list_is_not_matched_by_the_words_of_its_values(pattern, days, why):
    said = watch._loose(pattern, [{"day": d} for d in days.split()])
    assert why in said if why else said == ""


def test_what_is_wrong_with_a_list_says_where_the_rest_of_it_is(weather):
    seen = watch.sessions(weather)[-1]
    seen.answer = "\n".join(f"{n}. {day} {t}" for n, (day, t) in enumerate((("Mon", 31), ("Tue", 32), ("Wed", 33)), 1))
    seen.steps[2].text = 'Rome\nMon: 31\nheading "All days"\nMon\n31 C\nTue\n32 C\nWed\n33 C\nheading "More"'
    many = {"step": 2, "many": True}

    def wrong(**read: str) -> str:
        return " ".join(watch.assemble(seen, reading(reads=[watch.Read(**many, **read)], answer="", line="<<day>> <<t>>"))[1])
    assert "'heading \"All days\"'" in wrong(pattern=r"(?P<day>\w+): (?P<t>\d+)") and "33 C" in wrong(pattern=r"(?P<day>\w+): (?P<t>\d+)")
    whole = r"(?P<day>[^\n]+)\n(?P<t>\d+) C"
    assert "is on 2 lines" in wrong(pattern=whole, after="heading")
    assert "day is no input" in wrong(pattern=whole, after="<<day>>") and "not on the page" in wrong(pattern=whole, until="Less")
    assert wrong(pattern=whole, after="All days", until='heading "More"') == ""


def test_a_job_that_answers_with_a_list_alone_is_kept(tmp_path, monkeypatch):
    from nightskill import jobs

    monkeypatch.setattr(jobs, "folder", lambda: tmp_path)
    monkeypatch.setattr(jobs, "folders", lambda: [tmp_path])
    job = web_job.WebJob("x", "x", "x", ["await page.goto('https://a.example/');"], [{"step": 0, "pattern": "(?P<a>x)", "many": True}], "", "<<a>>")
    web_job.save(job)
    assert web_job.load("x") == job


# lists


def order_of_three(**more: object) -> web_job.WebJob:
    steps = ["await page.goto('https://shop.example/');", *(f"await page.locator('#add-<<{n}|slug>>').click();" for n in ("product_one", "product_two", "product_three")),
             "await page.getByLabel('Name').fill('<<name>>');", "await page.getByRole('button', { name: 'Finish' }).click();"]
    base = dict(name="order-items", description="Adds three products to the cart and orders them.", site="shop.example", steps=steps,
                reads=[{"step": 3, "pattern": r"(?P<count>\d+) in the cart"}, {"step": 5, "pattern": r"Total (?P<total>\S+)"}], acts=True,
                answer="<<count>> ordered: <<product_one>>, <<product_two>> and <<product_three>>. Total <<total>>",
                inputs={n: {"description": f"{n}, as the shop writes it", "example": v} for n, v in (
                    ("product_one", "Desk"), ("product_two", "Blue Lamp"), ("product_three", "Chair"), ("name", "Ada"))})
    return web_job.WebJob(**{**base, **more})


def test_steps_for_one_thing_after_the_other_become_steps_for_a_list():
    job = watch._lists(order_of_three())
    assert list(job.inputs) == ["products", "name"] and job.inputs["products"]["example"] == ["Desk", "Blue Lamp", "Chair"]
    assert job.description == "Adds any number of products to the cart and orders them."
    assert len(job.steps) == 4 and job.repeat == [{"input": "products", "first": 1, "last": 1}] and [r["step"] for r in job.reads] == [1, 3]
    assert job.answer == "<<count>> ordered: <<products>>. Total <<total>>"
    same, given = web_job.spread(job, {})
    assert [web_job.fill(s, given | {"name": "Ada"}) for s in same.steps] == [web_job.fill(s, web_job.values_of(order_of_three(), {})) for s in order_of_three().steps]
    more, _ = web_job.spread(job, {"products": ["A", "B", "C", "D", "E"]})
    assert len(more.steps) == 8 and [r["step"] for r in more.reads] == [5, 7]
    assert web_job.from_dict(job.as_dict()) == job


def test_a_list_can_take_several_steps_for_each_entry():
    steps = ["await page.goto('https://shop.example/');"]
    for n in ("item_1", "item_2"):
        steps += [f"await page.getByLabel('Search').fill('<<{n}>>');", "await page.getByRole('button', { name: 'Add' }).click();"]
    job = watch._lists(order_of_three(steps=steps, reads=[{"step": 4, "pattern": "x"}], answer="ok",
                             inputs={n: {"description": "", "example": n} for n in ("item_1", "item_2")}))
    assert job.repeat == [{"input": "items", "first": 1, "last": 2}] and len(job.steps) == 3 and job.reads[0]["step"] == 2


@pytest.mark.parametrize("change", [
    {"reads": [{"step": 2, "pattern": "x"}]},  # something is read between them
    {"reads": [{"step": 5, "pattern": "<<product_two>> is on its way"}]},  # one of them is needed by itself
    {"answer": "The first one was <<product_one>>"},
    {"steps": ["await page.getByLabel('First').fill('<<product_one>>');", "await page.getByLabel('Last').fill('<<product_two>>');"]},
    {"steps": ["await page.getByLabel('City').fill('<<product_one>>');", "await page.getByLabel('City').fill('<<product_one>>');"]},
])
def test_what_is_no_list_stays_as_it_is(change):
    job = order_of_three(**({"reads": [], "answer": "ok"} | change))
    assert watch._lists(job) is job


def test_the_entries_of_a_list_can_be_written_in_many_ways(tmp_path):
    for value in (["A b", "C"], '["A b", "C"]', "A b\nC\n", "A b; C", "A b, C"):
        assert web_job.items(value) == ["A b", "C"]
    (tmp_path / "in.csv").write_text("Item,Asked by\n\"Desk, oak\",Ada\nLamp,Bo\n,Cy\n")
    (tmp_path / "one.csv").write_text("whatever\nDesk\n")
    assert web_job.items(f"@{tmp_path}/in.csv", "items") == ["Desk, oak", "Lamp"]  # the column of that name
    assert web_job.items(f"@{tmp_path}/in.csv:Asked by", "products") == ["Ada", "Bo", "Cy"]
    assert web_job.items(f"@{tmp_path}/one.csv", "products") == ["Desk"]
    for value, why in ((f"@{tmp_path}/in.csv", "no column products"), (f"@{tmp_path}/no.csv", "no file"), ("", "is empty")):
        with pytest.raises(web_job.WebJobError, match=why):
            web_job.items(value, "products")


def test_the_command_of_a_job_can_be_typed_again():
    import shlex

    from nightskill.cli import _pairs

    job = watch._lists(order_of_three())
    words = shlex.split(web_job.command(job, {"products": ["Desk, oak", "It's"], "name": "Ada Park"}))
    assert words[:3] == ["nightskill", "run", "order-items"]
    assert _pairs(words[3:], "NAME=VALUE", {"products"}) == {"products": ["Desk, oak", "It's"], "name": "Ada Park"}
    assert "products=@in.csv:Item" in web_job.command(job, {"products": "@in.csv:Item", "name": "x"})


@pytest.mark.usefixtures("chromium")
async def test_a_list_job_runs_with_more_and_with_fewer_entries(site):
    job = watch._lists(web_job.WebJob("j", "", "a.example", [f"await page.goto('{site}/');", *(f"await page.getByLabel('City').pressSequentially('<<{n}>>');" for n in ("c_1", "c_2")),
                                      "await page.getByRole('button', { name: 'Search' }).click();"], [{"step": 3, "pattern": r"Weather in (?P<all>\w+)"}], "<<all>> from <<cs>>",
                                      inputs={n: {"description": "", "example": v} for n, v in (("c_1", "Ro"), ("c_2", "me"))}))
    browser = web_job.Browser()
    try:
        assert await web_job.run(job, {}, browser) == "Rome from Ro, me"
        assert await web_job.run(job, {"cs": ["O", "s", "l", "o"]}, browser) == "Oslo from O, s, l, o"
        with pytest.raises(web_job.WebJobError, match="no input city"):
            await web_job.run(job, {"city": "x"}, browser)
    finally:
        await browser.close()


@pytest.mark.skipif(os.name == "nt", reason="the stand-in for claude is a shell script")
@pytest.mark.parametrize("verbose", [False, True])
async def test_claude_reads_a_session_also_with_verbose_on(tmp_path, monkeypatch, verbose):
    said = {"type": "result", "total_cost_usd": 0.002, "structured_output": {"wrong": True}}
    (tmp_path / "answer.json").write_text(json.dumps([{"type": "system"}, said] if verbose else said))
    program = tmp_path / "claude"
    program.write_text(f"#!/bin/sh\ncat > /dev/null\ncat {tmp_path}/answer.json\n")
    program.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    reader = watch.Reader()
    reader.own = False
    assert (await reader("system", "text", watch.Verdict)).wrong
    assert reader.spent.usd == 0.002


def test_only_the_end_of_a_very_long_session_is_read(tmp_path, monkeypatch):
    def line(kind: str, text: str) -> str:
        return json.dumps({"type": kind, "timestamp": "2027-01-01T10:00:00Z", "message": {"content": text}}) + "\n"

    file = tmp_path / "s.jsonl"
    file.write_text(line("system", "x") + "no json\n" + "".join(line("user", f"request {n}") for n in range(100)))
    assert [e["message"]["content"] for e in watch.entries(file)] == [f"request {n}" for n in range(100)]
    monkeypatch.setattr(watch, "SESSION", 1000)
    last = [e["message"]["content"] for e in watch.entries(file)]
    assert 5 < len(last) < 12 and last[-1] == "request 99"
    seen = watch.Seen("s", "x", began=5.0)
    assert watch._note(file, seen, 3).name == "s-t5.json"
    monkeypatch.setattr(watch, "SESSION", 10**6)
    assert watch._note(file, seen, 3).name == "s-3.json"


def test_a_project_cannot_put_its_own_files_in_the_place_of_nightskills(tmp_path, monkeypatch):
    """The server and what it starts run in the folder of a project, and Python would look there first."""
    import subprocess
    import sys

    started = []
    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path / "data"))
    with monkeypatch.context() as m:
        m.setattr(watch.subprocess, "Popen", lambda args, **_: started.append(args))
        watch.learn_apart()
    (tmp_path / "json.py").write_text("raise SystemExit('the json.py of the project')\n")
    ran = subprocess.run([*started[0][:started[0].index("watch")], "--version"], cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert started[0][0] == sys.executable and ran.returncode == 0, ran.stderr
