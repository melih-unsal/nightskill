"""What a page sends says whether a job changes something. The words of its buttons may not."""

from __future__ import annotations

import http.server
import re
import threading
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


FORM = """<!doctype html><title>x</title><label>Name<input id=n oninput="fetch('/api/check-name',{method:'POST',body:n.value})"></label><button>FIRST</button><p id=o></p><script>
fetch('/api/settings', {method: 'POST', body: ''});
document.querySelector('button').onclick = async () => { o.textContent = (await fetch('WHERE', {method: 'POST', body: BODY})).status; };</script>"""


@pytest.mark.usefixtures("chromium")
@pytest.mark.parametrize(("first", "where", "body", "status", "sent"), [
    ("Email the customer", "/mail", "n.value", 200, True), ("M\u00fc\u015fteriye g\u00f6nder", "/mail", "n.value", 200, True), ("Go", "/api/graphql", "'mutation { mail }'", 200, True),
    ("Go", "/api/graphql", "'query { mails }'", 200, False), ("Next", "/rpc/get_views", "''", 200, False), ("Next", "/rpc/web_read", "''", 200, False),
    ("Next", "/api/settings", "''", 200, False), ("Go", "/mail", "n.value", 422, False), ("Go", "/mail/read", "''", 200, True),
    ("Go", "/api/settings", "'save'", 200, True)])
async def test_what_went_out_is_not_sent_again_when_a_later_step_does_not_work(first, where, body, status, sent, tmp_path, monkeypatch):
    """An email cannot be taken back. Neither the words of the button nor the step that broke say that it went out."""
    from nightskill.studio import runs

    got = []

    class Here(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(FORM.replace("FIRST", first).replace("WHERE", where).replace("BODY", body).encode())

        def do_POST(self) -> None:
            said = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
            if self.path == where and (said or where != "/api/settings"):
                got.append(said)
            self.send_response(status if self.path == where else 200)
            self.end_headers()

        def log_message(self, *_: object) -> None:
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Here)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(web_job, "WAIT_S", 1.0)
    at = f"127.0.0.1:{server.server_port}"
    job = web_job.WebJob("mail", "", at, [
        f"await page.goto('http://{at}/');", "await page.getByLabel('Name').fill('<<name>>');", f"await page.getByRole('button', {{ name: '{first}' }}).click();",
        "await page.getByRole('button', { name: 'Archive' }).click();"], [], "", inputs={"name": {"example": "x"}}, acts=True)
    web_job.save(job)
    (tmp_path / "t.csv").write_text("name\nAda\n", encoding="utf-8")
    runner = runs.Runner()
    try:
        for _ in range(2):
            out = await runner.table(job, tmp_path / "t.csv", {"name": "name"}, {})
            assert out["rows"] == {"unsure" if sent else "failed": 1}
        if sent:
            assert len(got) == 1
            assert (await runner.once(job, {"name": "Bo"}))["status"] == "unsure"
    finally:
        await runner.close()
        server.shutdown()


WINDOW = """<!doctype html><title>x</title><button onclick="d.show()">Pay</button><p id=o></p><dialog id=d><label>Amount<input id=n></label><button id=b>Create payment</button><p id=e></p></dialog><script>
b.onclick = async () => { let ok = true; try { ok = (await fetch('/pay', {method: 'POST', body: n.value})).ok; } catch {}
  if (n.value === '0') e.textContent = 'The amount is not valid'; else if (OPTIMIST || ok) d.close(); };</script>"""


@pytest.mark.usefixtures("chromium")
@pytest.mark.parametrize(("optimist", "amount", "said"), [
    ("true", "5", ""), ("true", "13", "the connection broke while it was sent"), ("true", "14", r"did not take what was sent \(500\)"), ("false", "0", r"It says: The amount is not valid \(it is still open\)")])
async def test_a_payment_that_did_not_arrive_is_never_called_done(optimist, amount, said, tmp_path, monkeypatch):
    """No step fails and the site says nothing. The window of the site may even close."""
    from nightskill.studio import runs, shown

    class Bank(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(WINDOW.replace("OPTIMIST", optimist).encode())

        def do_POST(self) -> None:
            what = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
            if what == "13":
                return self.connection.shutdown(2)
            self.send_response(500 if what == "14" else 200)
            self.end_headers()

        def log_message(self, *_: object) -> None:
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Bank)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path / "data"))
    s = shown.Shower(f"http://127.0.0.1:{server.server_port}/", headless=True)
    runner = runs.Runner()
    try:
        await s.start()
        await s.page.get_by_role("button", name="Pay", exact=True).click()
        await s.page.get_by_label("Amount").click()
        await s.page.keyboard.type("5")
        await s.page.get_by_role("button", name="Create payment").click()
        await s.settle()
        job, _ = shown.job_from(s.events, "Pay", s.last_text, s.sent)
        assert job.acts and job.closes and not job.reads
        web_job.save(job)
        out = await runner.once(job, {"amount": amount})
        assert out["status"] == ("unsure" if said else "done")
        if said:
            assert re.search(said, out["detail"])
    finally:
        await s.stop()
        await runner.close()
        server.shutdown()


def test_a_job_without_a_description_is_read_again_and_a_damaged_file_stops_no_other(tmp_path, monkeypatch) -> None:
    from nightskill import jobs
    monkeypatch.setattr(jobs, "path", lambda name: tmp_path / f"{name}.yaml")
    monkeypatch.setattr(jobs, "names", lambda: sorted(f.stem for f in tmp_path.glob("*.yaml")))
    job = web_job.WebJob("mail", "", "a.test", ["await page.goto('http://a.test/');"])
    web_job.save(job)
    assert web_job.load("mail") == job
    (tmp_path / "broken.yaml").write_text("kind: web\nname: broken\n", encoding="utf-8")
    assert web_job.names() == ["mail"]
    with pytest.raises(web_job.WebJobError, match="is not a job"):
        web_job.load("broken")
