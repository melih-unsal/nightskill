"""After a job saved a record it opens it again and compares it. The sites here say that they saved something, and some of them lie."""

from __future__ import annotations

import html
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from nightskill import reopen as O
from nightskill import web_job as W
from nightskill.studio import flow as F
from nightskill.studio import runs as R
from test_watch import chromium  # noqa: F401 - a fixture

FIELDS = """<label>Name <input name=name value="{name}"></label><label>Email <input name=email value="{email}"></label>
<label>Due <input name=due value="{due}"></label><label>Budget <input name=budget value="{budget}"></label>
<label>Stage <select name=stage>{stages}</select></label><label><input type=checkbox name=vip {vip}> VIP</label><label>Note <textarea name=note>{note}</textarea></label>"""
STAGES = ("New", "Won", "Lost")
SCRIPT = """<div role=status></div><script>document.querySelector('form').onsubmit = async e => { e.preventDefault();
await fetch('/new', { method: 'POST', body: new URLSearchParams(new FormData(e.target)) }); document.querySelector('[role=status]').textContent = 'Saved'; }</script>"""


def form(r: dict[str, str]) -> str:
    v = {k: html.escape(r.get(k, "")) for k in ("name", "email", "due", "budget", "note")}
    return "<form method=post action=/new>" + FIELDS.format(**v, vip="checked" if r.get("vip") else "", stages="".join(f"<option {'selected' if r.get('stage') == s else ''}>{s}</option>" for s in STAGES)) + "<button>Save</button></form>"


class Crm:
    """`after`: where a save leads to: the page of the "record", its "text", the "list", or a "toast" on the same page. `keeps` is what the site does with it."""

    def __init__(self) -> None:
        self.after, self.keeps, self.records, self.gets = "record", lambda r: r, [], []
        self.row = lambda n, r: f"<td><a href=/customers/{n}>{html.escape(r['name'])}</a><td>{html.escape(r.get('email', ''))}"
        self.top = lambda r: ""
        crm = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_: object) -> None:
                pass

            def page(self, body: str, status: int = 200, to: str = "") -> None:
                raw = f"<!doctype html><meta charset=utf-8><body>{body}".encode()
                self.send_response(status)
                self.send_header("content-type", "text/html; charset=utf-8")
                self.send_header("content-length", str(len(raw)))
                if to:
                    self.send_header("location", to)
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:
                path = urlparse(self.path).path
                if path != "/favicon.ico":
                    crm.gets.append(self.path)
                if path == "/new":
                    return self.page("<h1>New customer</h1>" + form({}) + (SCRIPT if crm.after == "toast" else ""))
                if path == "/customers":
                    return self.page("<h1>Customers</h1><a href=/new>New</a><table>" + "".join(f"<tr>{crm.row(n, r)}" for n, r in enumerate(crm.records)) + "</table>")
                n = path.rpartition("/")[2]
                if not n.isdigit() or int(n) >= len(crm.records):
                    return self.page("nothing here", 404)
                r = crm.records[int(n)]
                self.page(f"<h1>Customer {n}</h1>" + crm.top(r) + (form(r) if crm.after != "text" else "".join(f"<p>{k}: {html.escape(v)}</p>" for k, v in r.items())))

            def do_POST(self) -> None:
                r = {k: v[0] for k, v in parse_qs(self.rfile.read(int(self.headers["content-length"])).decode()).items()}
                kept = crm.keeps(dict(r))
                if kept is not None:
                    crm.records.append(kept)
                self.page("ok", 200 if crm.after == "toast" else 303, "" if crm.after == "toast" else "/customers" if crm.after == "list" else f"/customers/{len(crm.records) - (kept is not None)}")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


@pytest.fixture
def crm():
    c = Crm()
    yield c
    c.server.shutdown()


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    from nightskill.config import _base_settings

    monkeypatch.setattr(_base_settings(), "data_dir", tmp_path / "data")
    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path / "data"))


INPUTS = {"name": "Name", "email": "Email", "due": "Due", "budget": "Budget", "note": "Note"}


def job(crm: Crm, start: str = "/new", **more) -> W.WebJob:
    steps = [f'await page.goto("{crm.url}{start}");', *(['await page.getByRole("link", { name: "New", exact: true }).click();'] if start != "/new" else []),
             *(f'await page.getByLabel("{label}").fill("<<{n}>>");' for n, label in INPUTS.items()),
             'await page.getByLabel("Stage").selectOption("Won");', 'await page.getByLabel("VIP").check();', 'await page.getByRole("button", { name: "Save" }).click();']
    made = W.WebJob(name="add", description="Add a customer", site=urlparse(crm.url).netloc, steps=steps, inputs={n: {"label": x} for n, x in INPUTS.items()}, acts=True, **more)
    W.save(made)
    return made


def person(n: int, **more: str) -> dict[str, str]:
    names = ["Bo Lee", "Cy Roe", "Di Fox", "Ed Moss", "Flo Hart", "Gus Dahl"]
    return {"name": names[n], "email": f"{names[n].split()[0].lower()}@example.com", "due": f"2027-01-{20 + n}", "budget": str(1200 + n), "note": f"Call {names[n]} on Monday", **more}


async def go(given: dict[str, str]) -> dict:
    """What the look at the record said. A run that ends with an error gives it as "error"."""
    said, browser = {}, W.Browser()
    try:
        await W.run(W.load("add"), given, browser, reopened=said)
    except W.WebJobError as exc:
        said |= {"error": str(exc), "status": W.row_failed(W.load("add"), exc)}
    finally:
        await browser.close()
    return said


ALL = ["Name", "Email", "Due", "Budget", "Note", "Stage", "VIP"]
pytestmark = pytest.mark.usefixtures("chromium")


async def test_all_of_a_record_is_read_back_from_its_own_page(crm):
    job(crm)
    said = await go(person(0))
    assert (said["same"], said["wrong"], said["unseen"], said["way"]) == (ALL, [], [], "here")
    assert W.load("add").reopen["by"] == dict.fromkeys(["name", "email", "due", "budget", "note", "choose Stage", "tick VIP"], "field")
    assert len(crm.records) == 1 and crm.gets == ["/new", "/customers/0", "/customers/0"]  # nothing was sent twice, and one page more was opened


async def test_a_field_that_the_site_drops_is_told_in_the_first_run(crm):
    crm.keeps = lambda r: {**r, "note": ""}
    job(crm)
    said = await go(person(0))
    assert said["status"] == "unsure" and "opened again the site has something else: Note is empty, not 'Call Bo Lee on Monday'" in said["error"]
    assert said["wrong"] == [{"key": "note", "label": "Note", "typed": "Call Bo Lee on Monday", "is": ""}] and "Email" in said["same"]


async def test_another_way_to_write_it_is_no_mistake_and_another_value_is_one(crm):
    crm.keeps = lambda r: {**r, "name": r["name"].upper(), "due": "Jan 20, 2027" if r["due"].endswith("20") else "01/21/2027", "budget": "1,200.00" if r["budget"] == "1200" else "$1,201", "email": f" {r['email']} "}
    job(crm)
    assert (await go(person(0)))["same"] == ALL and (await go(person(1)))["same"] == ALL
    crm.keeps = lambda r: {**r, "email": "office@example.com", "stage": "New", "vip": ""}
    said = await go(person(2))
    assert [(w["label"], w["is"]) for w in said["wrong"]] == [("Email", "office@example.com"), ("Stage", "New"), ("VIP", "off")] and said["status"] == "unsure"


async def test_a_text_that_a_site_always_changes_is_not_called_wrong_before_it_was_right_once(crm):
    crm.keeps = lambda r: {**r, "note": "see the file"}
    job(crm)
    for n in range(3):
        said = await go(person(n))
        assert said["wrong"] == [] and said["unseen"] == ["Note"] and "error" not in said


async def test_what_the_person_calls_right_is_not_compared_any_more(crm):
    crm.keeps = lambda r: {**r, "note": ""}
    job(crm)
    assert (await go(person(0)))["wrong"]
    W.save(F.change(W.load("add"), [{"do": "fine", "fields": ["note"]}]))
    said = await go(person(1))
    assert said["wrong"] == [] and "Note" not in said["same"] + said["unseen"]


async def test_a_record_is_found_through_the_list_it_is_in(crm):
    crm.after = "list"
    job(crm)
    crm.records = [person(3), person(4)]
    said = await go(person(0))
    assert said["same"] == ALL and said["way"] in ("link", "here>link")
    crm.keeps = lambda r: {**r, "email": ""}
    assert [w["label"] for w in (await go(person(1)))["wrong"]] == ["Email"]


async def test_a_toast_that_lies_is_found_out(crm):
    crm.after = "toast"
    job(crm, start="/customers")
    for n in range(2):
        said = await go(person(n))
        assert (said["same"], said["way"]) == (ALL, "first>link")
    crm.keeps = lambda r: {**r, "budget": ""}
    assert [w["label"] for w in (await go(person(2)))["wrong"]] == ["Budget"]
    crm.keeps = lambda r: None  # it may be on the next page of the list, so this is only told
    said = await go(person(3))
    assert said["wrong"] == [] and said["same"] == [] and said["unseen"] == ALL


async def test_a_page_that_names_its_record_twice_is_still_that_record(crm):
    crm.top = lambda r: "".join(f"<ul><li>{html.escape(r.get('title', r['name']))}</li></ul>" for _ in range(2))
    job(crm)
    assert [(await go(person(n)))["same"] for n in range(2)] == [ALL, ALL]
    crm.keeps = lambda r: {**r, "title": r["name"], "name": "Somebody", "email": "office@example.com", "stage": "New", "note": ""}
    said = await go(person(2))
    assert [(w["label"], w["is"]) for w in said["wrong"]] == [("Name", "Somebody"), ("Email", "office@example.com"), ("Note", ""), ("Stage", "New")]


async def test_a_record_whose_page_is_not_there_is_not_done(crm):
    job(crm)
    assert [(await go(person(n)))["same"] for n in range(2)] == [ALL, ALL]
    crm.keeps = lambda r: None
    said = await go(person(2))
    assert said["status"] == "unsure" and "opened again the record is not there" in said["error"]


async def test_a_page_of_text_and_a_row_without_a_link(crm):
    crm.after = "text"
    job(crm)
    for n in range(2):
        assert set((await go(person(n)))["same"]) >= {"Name", "Email", "Due", "Note"}
    short = await go(person(3, note="Ask"))  # too short to look for in a text, and so nothing is said about it
    assert not short["wrong"] and "Note" in short["unseen"]
    crm.keeps = lambda r: {**r, "note": "-"}
    assert [(w["label"], w["is"]) for w in (await go(person(2)))["wrong"]] == [("Note", None)]
    crm.records, crm.after, crm.keeps = [], "list", lambda r: r
    crm.row = lambda n, r: f"<td>{html.escape(r['name'])}<td>{html.escape(r['email'])}"
    job(crm)
    for n in range(2):
        said = await go(person(n))
        assert said["same"] == ["Name", "Email"] and said["way"] == "here"
    crm.keeps = lambda r: {**r, "email": "bo@example.com"}  # it is on the page, but in the row of somebody else
    assert [w["label"] for w in (await go(person(2)))["wrong"]] == ["Email"]


@pytest.mark.parametrize("head", ["", "<thead><tr><th>Name<th>Email<th>Stage</thead>"])
async def test_a_record_that_is_not_kept_is_not_taken_for_one_with_the_same_stage(crm, head):
    crm.after, crm.keeps = "list", lambda r: None
    crm.records = [{"name": "Ed Moss", "email": "ed@example.com", "stage": "Won"}]
    crm.row = lambda n, r: (head if not n else "") + "".join(f"<td>{html.escape(r[k])}" for k in ("name", "email", "stage"))
    job(crm)
    said = await go(person(0))
    assert (said["same"], said["wrong"]) == ([], []) and "not found again" in O.line(said)


def test_whose_row_it_is():
    items = [{"key": k, "label": k, "want": v} for k, v in {"First": "Omar", "Mail": "omar@example.com", "Town": "Rome", "Group": "Legal"}.items()]
    assert O._is_it(items, items, "Omar Legal") and O._is_it(items, items, "omar@example.com") and O._is_it(items, items, "Omar")
    assert not O._is_it(items, items, "Kierra kierra@example.com Oslo Legal")
    assert not O._is_it(items, items, "Omar Roe", [["First", "Omar"], ["Mail", "roe@example.com"], ["Group:", "Sales"]])


async def test_two_records_of_one_name_are_left_alone(crm):
    crm.after = "list"
    crm.row = lambda n, r: f"<td>{html.escape(r['name'])}"
    crm.records = [{"name": "Bo Lee"}]
    job(crm)
    said = await go(person(0))
    assert said["same"] == [] and said["wrong"] == []


async def test_nothing_is_opened_when_it_is_off_or_there_is_no_place_to_look(crm):
    job(crm, reopen={"off": True})
    assert await go(person(0)) == {} and crm.gets == ["/new", "/customers/0"]
    crm.after = "toast"
    job(crm)
    for n in range(2):
        assert (await go(person(n)))["same"] == []
    crm.gets.clear()
    assert await go(person(3)) == {} and crm.gets == ["/new"]
    assert W.load("add").reopen == {"tries": 2}


async def test_an_address_that_does_something_is_not_opened(crm):
    safe = lambda url: O._safe(url, "a.test", ["Bo Lee", "bo@example.com"])  # noqa: E731
    assert safe("https://a.test/customers/7") and safe("https://a.test/orders/7?tab=notes")
    for url in ("https://a.test/save?name=Bo+Lee", "https://a.test/add?mail=bo%40example.com", "https://a.test/customers/7/delete", "https://b.test/customers/7", "https://a.test/?do=sign-out", "javascript:void(0)"):
        assert not safe(url)


@pytest.mark.parametrize("want, text, same", [
    ("Bo Lee", "Customer: BO  LEE, Rome", True), ("Bo Lee", "Bo Leeds", False), ("2027-01-05", "Due Jan 5, 2027", True), ("01/05/2027", "2027-05-01", True), ("2027-01-05", "2027-01-06", False),
    ("1200", "Total $1,200.00", True), ("1200", "12000", False), ("1.200,50", "1200.5", True), ("12", "12 pieces", True), ("+90 532 111 22 33", "0532 111 22 33", True), ("+90 532 111 22 33", "0532 111 22 34", False), ("0532 111 22 33", "+90 (532) 111-22-33", True),
    ("Send the new price list to the office", "Send the new pric...", True), ("Send the new price list to the office", "Send the old pric...", False), ("example.com", "https://example.com/", True), ("\u0130zmir", "izmir", True)])
def test_what_counts_as_the_same(want, text, same) -> None:
    assert O.within(want, text) is same


async def test_the_app_tells_what_the_site_kept(crm, tmp_path):
    crm.keeps = lambda r: {**r, "email": "" if r["name"] == "Di Fox" else r["email"]}
    job(crm)
    told: list[dict] = []
    runner = R.Runner(told.append)
    try:
        ran = await runner.once(W.load("add"), person(0))
        assert ran["status"] == "done" and ran["reopened"] == {"same": ALL, "wrong": [], "unseen": []}
        table = tmp_path / "t.csv"
        table.write_text("Name,Email,Due,Budget,Note\n" + "".join(",".join(person(n)[k] for k in INPUTS) + "\n" for n in (1, 2, 3)))
        ran = await runner.table(W.load("add"), table, {}, {})
        assert ran["rows"] == {"done": 2, "unsure": 1} and ran["reopened"] == {"same": 2, "unseen": 0, "wrong": 1, "fields": {"email": "Email"},
                                                                             "rows": [{"row": 2, "name": "Di Fox", "wrong": [{"key": "email", "label": "Email", "typed": "di@example.com", "is": ""}]}]}
        lines = Path(ran["result"]).read_text(encoding="utf-8-sig").splitlines()
        assert "done,\"Opened again on the site, as typed: Name, Email" in lines[1] and "unsure,\"it was saved, but opened again the site has something else: Email is empty, not 'di@example.com'\"" in lines[2]
        assert len(crm.records) == 4
        W.save(F.change(W.load("add"), [{"do": "reopen", "on": False}]))
        ran = await runner.once(W.load("add"), person(2))
        assert ran["status"] == "done" and "reopened" not in ran and F.shown(W.load("add"))["reopens"] is False
    finally:
        await runner.close()
    ran = [e for e in told if e.get("ended")]
    assert ran[0]["reopened"]["same"] == ALL and ran[1]["reopened"]["wrong"] == 1


async def test_one_that_differs_is_named_as_that(crm):
    crm.keeps = lambda r: {**r, "note": ""}
    job(crm)
    runner = R.Runner()
    try:
        ran = await runner.once(W.load("add"), person(0))
    finally:
        await runner.close()
    assert (ran["status"], ran["problem"]) == ("unsure", "differs") and ran["reopened"]["wrong"][0]["label"] == "Note"


def test_the_command_compares_too(crm):
    from typer.testing import CliRunner

    from nightskill.cli import app

    job(crm)
    given = [f"{k}={v}" for k, v in person(0).items()]
    out = CliRunner().invoke(app, ["run", "add", *given]).output
    assert "Opened again on the site, as typed: Name, Email, Due, Budget, Note, Stage, VIP." in " ".join(out.split())
    crm.gets.clear()
    out = CliRunner().invoke(app, ["run", "add", *given, "--no-compare"]).output
    assert "Opened again" not in out and crm.gets == ["/new", "/customers/1"]
    crm.keeps = lambda r: {**r, "note": ""}
    ran = CliRunner().invoke(app, ["run", "add", *given])
    assert ran.exit_code == 2 and "Note is empty" in " ".join(ran.output.split())


def test_a_link_does_not_say_where_your_records_are(crm):
    from nightskill import share

    made = job(crm, reopen={"way": "here", "by": {"name": "field"}, "runs": 2, "fine": ["note"]})
    assert "reopen" not in share.ready(made)[0].as_dict()
    changed = F.change(made, [{"do": "remove", "steps": [5]}])
    assert changed.reopen == {"fine": ["note"]}  # other steps, so the place is looked for anew


@pytest.mark.parametrize("head", ["<thead><tr><th>Name<th>Email<th>Stage</thead>", "<th>Name<th>Email<th>Stage<tr>"])
async def test_a_short_word_counts_under_its_own_heading(crm, head):
    """"Won" can stand anywhere on a page, but not under "Stage" of the row."""
    crm.after = "list"
    crm.row = lambda n, r: (head if not n else "") + "".join(f"<td>{html.escape(r[k])}" for k in ("name", "email", "stage"))
    job(crm)
    assert "Stage" in (await go(person(0)))["same"]
