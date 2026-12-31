"""A job done once runs again as one command: every argument is made again from what the steps before it read."""

from __future__ import annotations

import asyncio
import json
import stat
import time

import pytest
from typer.testing import CliRunner

from nightskill import assistant as A
from nightskill import job_fill as F
from nightskill import jobs as J
from nightskill import safety
from nightskill.assistant import Tool
from nightskill.generation import install
from nightskill.runtime import ns_runtime as rt


def report(*rows: tuple[str, str]) -> str:
    return json.dumps([{"category": c, "expense": e, "income": "", "total": e} for c, e in rows], ensure_ascii=False)


OLD = report(("Bills", "-10\u00a0078,22 \u20ac"), ("Car", "-3\u00a0418,08 \u20ac"), ("Alimony", "-1\u00a0260,00 \u20ac"), ("Health", "-405,00 \u20ac"),
             ("Total", "-15\u00a0161,30 \u20ac"))
NEW = report(("Car", "-9\u00a0000,50 \u20ac"), ("Bills", "-78,20 \u20ac"), ("Total", "-9\u00a0078,70 \u20ac"))
HEAD = "Category\tSpent\n"
ROWS = "Bills\t10078.22\nCar\t3418.08\nAlimony\t1260.00\nHealth\t405.00"


def again(text: str, old: str = OLD, new: str = NEW, inputs: dict | None = None) -> tuple[str, list[str]]:
    """What an argument that was `text` after `old` is after `new`, and the notes."""
    links = F.Links(inputs=inputs or {})
    links.seen.append((1, *F.records(old)))
    links.typed.append(set())
    args, notes = F.link(2, {}, {"text": text}, links)
    assert F.fill(args["text"], {1: F.records(old)[0]}, {}, inputs or {}) == text
    return F.fill(args["text"], {1: F.records(new)[0]}, {}, inputs or {}), notes


@pytest.mark.parametrize("was, now", [
    (HEAD + ROWS + "\nTotal\t15161.30", HEAD + "Car\t9000.50\nBills\t78.20\nTotal\t9078.70"),
    (HEAD + ROWS, HEAD + "Car\t9000.50\nBills\t78.20"),
    (HEAD + ROWS + "\nTOGETHER\t15161.30", HEAD + "Car\t9000.50\nBills\t78.20\nTOGETHER\t9078.70"),
    (HEAD + ROWS.replace(".00", ""), HEAD + "Car\t9000.5\nBills\t78.2"),
    (HEAD + "Bills\t10,078.22\nCar\t3,418.08", HEAD + "Car\t9,000.50\nBills\t78.20"),
    (HEAD + "Alimony\t1260.00\nBills\t10078.22\nCar\t3418.08\nHealth\t405.00", HEAD + "Bills\t78.20\nCar\t9000.50"),
    ("| Bills | 10078 |\n| Car | 3418 |\n| Alimony | 1260 |\n| Health | 405 |", "| Car | 9001 |\n| Bills | 78 |"),
    ("Bills, Car, Alimony, Health", "Car, Bills"),
    ("Spent 15161.30 EUR, the most on Bills: 10078.22", "Spent 9078.70 EUR, the most on Car: 9000.50"),
], ids=["all", "without the total", "own total line", "short numbers", "the first two", "by name", "rounded", "a list", "a sentence"])
def test_text_the_agent_wrote_is_made_again(was, now):
    assert again(was) == (now, [])


def test_a_sum_that_the_agent_added_up_is_added_up_again():
    old = json.dumps([{"task": "Paint", "hours": "12.5"}, {"task": "Clean", "hours": "8"}, {"task": "Fix", "hours": "3.25"}])
    new = json.dumps([{"task": "Paint", "hours": "100"}, {"task": "Clean", "hours": "8"}])
    assert again("Paint\t12.5\nClean\t8\nFix\t3.25\nAll\t23.75", old, new) == ("Paint\t100\nClean\t8\nAll\t108", [])


def test_rows_that_were_picked_by_a_value():
    rows = [{"name": n, "state": s, "due": d} for n, s, d in
            (("Ada", "open", "May 2"), ("Bo", "paid", "May 3"), ("Cy", "open", "June 1"), ("Di", "paid", "June 9"), ("Ed", "open", "July 4"))]
    new = [{"name": "Flo", "state": "paid", "due": "May 1"}, {"name": "Gil", "state": "open", "due": "May 9"}]
    assert again("Ada: May 2\nCy: June 1\nEd: July 4", json.dumps(rows), json.dumps(new))[0] == "Gil: May 9"


def test_one_value_of_one_record():
    assert again("305.21", '{"Apogee": "305.21 m", "State": "done"}', '{"Apogee": "410.75 m", "State": "done"}')[0] == "410.75"
    assert again("INV-20", '{"number": "INV-20"}', '{"number": "INV-21"}')[0] == "INV-21"


ORDER = '{"Customer": "Ada Lovelace", "Product": "Punch cards", "Quantity": "10", "Total": "25.00", "Status": "New"}'
NEXT = '{"Customer": "Dennis Ritchie", "Product": "C book", "Quantity": "3", "Total": "45.00", "Status": "Paid"}'


@pytest.mark.parametrize("was, now", [
    ("Product: Punch cards\nQuantity: 10\nTotal: 25.00", "Product: C book\nQuantity: 3\nTotal: 45.00"),
    ("Punch cards for Ada Lovelace", "C book for Dennis Ritchie"),
    ("Ada Lovelace\tNew\t25", "Dennis Ritchie\tPaid\t45"),
    ("New order: status New", "New order: status Paid"),
], ids=["a line each", "a sentence", "a row", "a word that is also another"])
def test_the_texts_of_one_record_are_filled_inside_a_text(was, now):
    """The slide of order 5 said the product of order 8, and the run said that all was done."""
    assert again(was, ORDER, NEXT) == (now, [])


def test_a_list_of_one_is_that_one_and_has_to_stay_it():
    one, two = '[{"name": "Ada", "phone": "555-10"}]', '[{"name": "Bo", "phone": "555-20"}]'
    assert again("Ada", one, two) == ("Bo", []) and again("Call Ada: 555-10", one, two)[0].endswith("555-20")
    with pytest.raises(F.FillError, match="2 rows now, and not one"):
        again("555-10", one, two[:-1] + "," + one[1:])


def test_what_is_not_clear_stays_and_is_told():
    assert "'Alimony' was picked" in again("Ask the bank about Alimony\nand send it")[1][0]
    assert again("Car")[0] == "Car"  # why this one of them, only the model knew
    assert "picked" in again("Car")[1][0]
    text = "Bills\t10078.22\nAlimony\t1260.00\nCar\t3418.08"  # an order that follows from nothing
    now, notes = again(text, new=OLD.replace("260,00", "300,00"))
    assert now == text.replace("1260", "1300") and "none that is new" in notes[0]
    assert again("Version 2026 of 3 pages") == ("Version 2026 of 3 pages", [])


def test_an_input_is_filled_wherever_its_value_was():
    links = F.Links(inputs={"month": "May"})
    args, _ = F.link(1, {}, {"range": "May", "title": "Spending in May", "who": "Mayor"}, links)
    assert {k: F.fill(v, {}, {}, {"month": "June"}) for k, v in args.items()} == \
        {"range": "June", "title": "Spending in June", "who": "Mayor"}


def test_a_range_ends_where_the_table_ends():
    links = F.Links()
    links.seen.append((1, *F.records(OLD)))
    links.typed.append(set())
    table, _ = F.link(2, {}, {"start": "B3", "text": HEAD + ROWS + "\nTotal\t15161.30"}, links)
    links.seen.append((2, *F.records("[]")))
    args, _ = F.link(3, {}, {"a": "B3:C7", "b": "=SUM(C4:C8)", "c": "D3:E7", "d": "B10", "e": "B4"}, links)
    now = {k: F.fill(v, {1: F.records(NEW)[0]}, {}, {}) for k, v in table.items()}
    ends = {"2.text": F.table_end(now, "text")}
    assert ends == {"2.text": 6}
    assert {k: F.fill(v, {}, ends, {}) for k, v in args.items()} == \
        {"a": "B3:C5", "b": "=SUM(C4:C6)", "c": "D3:E7", "d": "B8", "e": "B4"}


def test_a_value_that_was_typed_before_does_not_come_from_the_result_that_shows_it():
    links = F.Links()
    F.link(1, {}, {"amount": "1234.50"}, links)
    links.seen.append((1, *F.records('{"Amount": "1234.50"}')))
    args, notes = F.link(2, {}, {"value": "1234.50"}, links)
    assert args == {"value": "1234.50"} and notes == []


def test_a_result_without_the_rows_stops_the_run():
    links = F.Links()
    links.seen.append((1, *F.records(OLD)))
    links.typed.append(set())
    args, _ = F.link(2, {}, {"text": HEAD + ROWS}, links)
    for new, why in (("[]", "no rows"), ('[{"name": "Car", "cost": "1"}]', "no longer has 'category'"),
                     (report(("Car", "n/a")), "not a number")):
        with pytest.raises(F.FillError, match=why):
            F.fill(args["text"], {1: F.records(new)[0]}, {}, {})


@pytest.mark.parametrize("value, mark, number", [("-10\u00a0078,22 \u20ac", ",", "-10078.22"), ("$1,260.00", ".", "1260.00"), ("(12.5)", ".", "-12.5"),
                                                 ("1.260", ",", "1260"), ("1.260", ".", "1.260"), ("12/05/26", ".", None), ("a1", ".", None),
                                                 ("10.078,22", ".", None)])
def test_reading_a_number(value, mark, number):
    n = F.read_number(value, mark)
    assert (None if n is None else str(n)) == number


# the calls that are kept -------------------------------------------------------------------------------------------


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setattr(rt, "HERE", tmp_path)
    monkeypatch.setattr(rt, "_off", lambda: False)
    monkeypatch.setattr(rt, "_run_tool", lambda app, spec, params: params.get("text", ""))
    return tmp_path


def test_calls_are_kept_whole_for_a_day(server, monkeypatch):
    long = "line\u2028\n" * 100
    rt.call_tool({"name": "book"}, {"name": "add"}, {"text": long})
    kept = [json.loads(x) for x in (server / "calls.jsonl").read_text().split("\n") if x]
    assert [(k["app"], k["tool"], k["params"], k["result"]) for k in kept] == [("book", "add", {"text": long}, long)]
    assert stat.S_IMODE((server / "calls.jsonl").stat().st_mode) == 0o600
    now = time.time()
    monkeypatch.setattr(rt.time, "time", lambda: now + rt.KEEP_CALLS_S + 60)
    rt.call_tool({"name": "book"}, {"name": "add"}, {"text": "new"})
    assert len((server / "calls.jsonl").read_text().splitlines()) == 1


def test_the_calls_of_a_server_from_an_older_nightskill_are_kept_too(server):
    """It calls run_tool itself: `job save` found nothing after the demo and with 12 apps of the hub."""
    assert rt.run_tool({"name": "book"}, {"name": "add"}, {"text": "x"}) == "x"
    rt.run_tool({"name": "book"}, {"name": "add"}, {"text": "of a test"}, keep=False)
    assert len((server / "calls.jsonl").read_text().splitlines()) == 1


def test_no_calls_are_kept_without_the_audit_log(server, monkeypatch):
    (server / "policy.json").write_text('{"audit": false}')
    rt.call_tool({"name": "book"}, {"name": "add"}, {})
    (server / "policy.json").unlink()
    monkeypatch.setenv("NIGHTSKILL_KEEP_CALLS", "0")
    rt.call_tool({"name": "book"}, {"name": "add"}, {})
    assert not (server / "calls.jsonl").exists()


def test_a_call_that_failed_is_not_kept(server, monkeypatch):
    def fails(*_):
        raise rt.ToolError("no")

    monkeypatch.setattr(rt, "_run_tool", fails)
    with pytest.raises(rt.ToolError):
        rt.call_tool({"name": "book"}, {"name": "add"}, {})
    assert not (server / "calls.jsonl").exists()


# saving and running ------------------------------------------------------------------------------------------------

# Two apps are played: a bank that reads what is in data.json, and a sheet that notes what it is given.
RUNTIME = """
import json, pathlib
D = pathlib.Path(__file__).parent
def unsaved(app): return ["*Untitled"] if (D / "unsaved").exists() else []
def close_app(app): (D / "log").open("a").write("close\\n"); return True
def call_tool(app, spec, params):
    (D / "log").open("a").write(json.dumps(params) + "\\n")
    if spec["name"] == "bank_report": return {"result": (D / "data.json").read_text()}
    if params.get("range") == "A1:B2": raise RuntimeError("nothing to draw")
    return {"result": "ok"}
"""


def spec(name: str, *params: str) -> dict:
    return {"name": name, "description": "", "steps": [], "params": [{"name": p, "type": "string"} for p in params]}


TOOLS = {"bank": [spec("bank_report", "range")], "sheet": [spec("sheet_write", "cell", "text"), spec("sheet_chart", "range", "title")]}


@pytest.fixture
def apps(tmp_path, monkeypatch):
    dirs = []
    for name, specs in TOOLS.items():
        d = tmp_path / "outputs" / name / "mcp_server"
        d.mkdir(parents=True)
        (d / "ns_runtime.py").write_text(RUNTIME)
        (d / "server.py").write_text(f"APP = json.loads({json.dumps(json.dumps({'name': name, 'title': name.title(), 'kind': 'desktop'}))})\n")
        (d / "tool_specs.json").write_text(json.dumps({s["name"]: s for s in specs}))
        dirs.append(d)
    monkeypatch.setattr(install, "registered_servers", lambda: [])
    monkeypatch.setattr(safety, "server_dirs", lambda: dirs)
    monkeypatch.setattr(J, "folder", lambda: tmp_path / "jobs")
    monkeypatch.setattr(J, "folders", lambda: [tmp_path / "jobs"])
    monkeypatch.setenv("NIGHTSKILL_DEMO_DIR", str(tmp_path / "demo"))
    bank, sheet = dirs
    now = time.time()
    made = [(bank, "bank_report", {"range": "May"}, OLD, 1000, True),  # another job, a while before
            (bank, "bank_report", {"range": "June"}, OLD, 60, False),
            (sheet, "sheet_write", {"cell": "A1", "text": HEAD + ROWS}, "ok", 50, True),
            (sheet, "sheet_chart", {"range": "A1:B5", "title": "June"}, "ok", 40, False)]
    for d, tool, params, result, ago, opened in made:
        with (d / "calls.jsonl").open("a") as f:
            f.write(json.dumps({"began": now - ago, "ended": now - ago + 5, "app": d.parent.name, "tool": tool, "params": params,
                                "result": result, "opened": opened}) + "\n")
    (bank / "data.json").write_text(NEW)
    return bank, sheet


def test_one_tool_can_open_its_app_anew(apps, tmp_path) -> None:
    """In a script that builds a new version of the app, the tool read the window of the old one, which was still open."""
    tool = A.learned_tools()["bank_report"]
    log = tool.folder / "log"
    (tool.folder / "data.json").write_text("{}")
    assert asyncio.run(A.call(tool, {}))["result"] == "{}" and "close" not in log.read_text()
    log.unlink()
    assert asyncio.run(A.call(tool, {}, fresh=True))["result"] == "{}"
    assert log.read_text().splitlines()[0] == "close"



def cli(*args: str):
    from nightskill.cli import app

    return CliRunner().invoke(app, list(args), env={"COLUMNS": "200"})


def log(folder) -> list:
    return [x if x == "close" else json.loads(x) for x in (folder / "log").read_text().splitlines()]


def test_the_last_job_runs_again_with_new_data(apps):
    bank, sheet = apps
    said = cli("job", "save", "month", "--input", "month=June")
    assert said.exit_code == 0, said.output
    assert "4." not in said.output and "goes on with what is" in said.output  # not the job before the break
    assert "month" in cli("job", "list").output and "every row that step 1 reads" in cli("job", "show", "month").output
    assert "Nothing was run" in cli("run", "month", "--dry-run").output and not (bank / "log").exists()
    said = cli("run", "month", "month=July")
    assert said.exit_code == 0, said.output
    assert "Done: 3 calls" in said.output and "No model was asked" in said.output
    assert log(bank) == [{"range": "July"}]  # it was open when the job began
    assert log(sheet) == ["close", {"cell": "A1", "text": HEAD + "Car\t9000.50\nBills\t78.20"}, {"range": "A1:B3", "title": "July"}]


def test_a_run_stops_at_the_step_that_fails(apps):
    bank, sheet = apps
    assert cli("job", "save", "month").exit_code == 0
    (bank / "data.json").write_text(report(("Car", "-1,00 \u20ac")))
    said = cli("run", "month")
    assert said.exit_code == 1 and "step 3" in said.output and "nothing to draw" in said.output and "2 of 3" in said.output
    (bank / "data.json").write_text("[]")
    (sheet / "log").unlink()
    said = cli("run", "month")
    assert said.exit_code == 1 and "step 2" in said.output and "no rows" in said.output and not (sheet / "log").exists()


def test_a_run_does_not_throw_away_what_others_did_not_save(apps):
    """An expense that was just added was gone, and the report without it said that all was done."""
    _, sheet = apps
    text = (sheet / "calls.jsonl").read_text()
    assert cli("job", "save", "month").exit_code == 0
    (sheet / "unsaved").touch()  # left there by the agent that did the job: its own work
    assert cli("run", "month").exit_code == 0 and log(sheet)[0] == "close"
    assert cli("run", "month").exit_code == 0  # left there by the run before
    (sheet / "log").unlink()
    now = time.time() + 1
    by_hand = {"began": now, "ended": now, "app": "sheet", "tool": "sheet_write", "params": {}, "result": "ok", "changed": True}
    (sheet / "calls.jsonl").write_text(text + json.dumps(by_hand) + "\n")
    said = cli("run", "month")
    assert said.exit_code == 1 and "not saved (sheet_write" in " ".join(said.output.split()) and "--keep-open" in said.output
    assert not (sheet / "log").exists()
    assert cli("run", "month", "--keep-open").exit_code == 0 and "close" not in log(sheet)
    (sheet / "log").unlink()
    (sheet / "calls.jsonl").write_text(text + json.dumps({**by_hand, "ended": now + 60}) + "\n")
    assert cli("run", "month", "--fresh").exit_code == 0 and log(sheet)[0] == "close"


def test_a_job_that_only_reads_in_an_app_goes_on_with_its_changes(apps):
    bank, _ = apps
    rows = [json.loads(x) for x in (bank / "calls.jsonl").read_text().splitlines()]
    (bank / "calls.jsonl").write_text("".join(json.dumps({**r, "opened": True, "changed": False}) + "\n" for r in rows))
    assert cli("job", "save", "month").exit_code == 0
    assert J.load("month").steps[0]["reads"] and "reads" not in J.load("month").steps[1]
    (bank / "unsaved").touch()
    assert cli("run", "month").exit_code == 0 and log(bank) == [{"range": "June"}]
    (bank / "unsaved").unlink()
    assert cli("run", "month").exit_code == 0 and "close" in log(bank)


def test_what_save_refuses(apps):
    assert cli("job", "save", "month").exit_code == 0
    assert "--force" in cli("job", "save", "month").output
    assert cli("job", "save", "month", "--force", "--skip", "3", "--fresh").exit_code == 0
    assert "sheet_chart" not in cli("job", "show", "month").output and [s.get("fresh") for s in J.load("month").steps] == [True, True]
    assert "name of a tool" in cli("job", "save", "bank_report").output
    assert "not a name" in cli("job", "save", "../x").output
    assert "no argument of these calls" in cli("job", "save", "other", "--input", "x=May").output
    assert "no input year" in cli("run", "month", "year=2026").output
    assert "not for a saved job" in " ".join(cli("run", "month", "--from", "x.csv").output.split())
    assert "Deleted" in cli("job", "delete", "month").output and "no learned tool" in cli("run", "month").output


def test_the_calls_of_a_run_are_not_the_next_job(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(J.Worker.__init__.__globals__["subprocess"], "Popen", lambda *a, **k: seen.update(k) or (_ for _ in ()).throw(OSError()))
    with pytest.raises(OSError):
        J.AppProcess(Tool({"name": "book"}, {"name": "add"}, tmp_path))
    assert seen["env"]["NIGHTSKILL_KEEP_CALLS"] == "0"


def test_a_job_that_only_looks_something_up_says_what_it_found(apps):
    bank, _ = apps
    specs = json.loads((bank / "tool_specs.json").read_text())
    specs["bank_report"]["read_only"] = True
    (bank / "tool_specs.json").write_text(json.dumps(specs))
    assert cli("job", "save", "look", "--last", "3", "--skip", "2", "--skip", "3").exit_code == 0
    said = cli("run", "look")
    assert said.exit_code == 0 and "9" in said.output and "000,50" in said.output, said.output
    assert cli("job", "save", "month").exit_code == 0
    assert "000,50" not in cli("run", "month").output  # a later step uses it


def test_installed_from_pypi_a_job_is_found_from_every_folder(tmp_path, monkeypatch):
    from nightskill import config

    monkeypatch.setattr(config, "INSTALLED", True)
    monkeypatch.setattr(config, "ROOT", tmp_path / "work")
    monkeypatch.setattr(config, "get_settings", lambda: type("S", (), {"data_dir": tmp_path / "work" / "data"}))
    monkeypatch.setattr(J.Path, "home", classmethod(lambda cls: tmp_path / "me"))
    assert J.save(J.Job("new", [])) == tmp_path / "me" / ".nightskill" / "jobs" / "new.yaml"
    old = tmp_path / "work" / "data" / "jobs" / "old.yaml"  # saved by 0.9.19
    old.parent.mkdir(parents=True)
    old.write_text("steps: []\n")
    assert J.names() == ["new", "old"] and J.load("old") is not None
    monkeypatch.setattr(config, "get_settings", lambda: type("S", (), {"data_dir": tmp_path / "own"}))
    assert J.folder() == tmp_path / "own" / "jobs"


@pytest.mark.parametrize("name, reads", [("admin_panel_filter_customers_by_status", True), ("admin_panel_list_orders_by_status", True),
                                         ("admin_panel_change_customer_status", False), ("admin_panel_delete_order", False)])
def test_a_lookup_of_an_older_nightskill_is_known_by_its_name(name, reads):
    assert J._looks_up(Tool({"name": "admin-panel"}, spec(name), None)) is reads
