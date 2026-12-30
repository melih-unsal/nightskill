"""`nightskill run TOOL --from FILE`: every row once, never twice, and nothing guessed."""

from __future__ import annotations

import csv
import json
import os
import threading
from pathlib import Path

import pytest
from typer.testing import CliRunner

from nightskill import safety
from nightskill import table_run as T
from nightskill.assistant import Tool
from nightskill.generation import install

ROOT = Path(__file__).resolve().parent.parent
SPEC = {"name": "book_add", "description": "Adds an expense.", "steps": [{"op": "read", "source": "page"}], "params": [
    {"name": "date", "type": "string"}, {"name": "amount", "type": "number"}, {"name": "memo", "type": "string", "optional": True},
    {"name": "account", "type": "string", "optional": True, "options": ["Cash", "Bank"]}]}
# The app is played: what it was given is in entries.txt. A memo says what goes wrong.
RUNTIME = """
import json, os, pathlib
F = pathlib.Path(__file__).parent / "entries.txt"
def run_row(app, spec, params):
    memo = params.get("memo", "")
    if memo == "refuse": return {"status": "failed", "detail": "the app did not take it: no"}
    if memo == "gone": return {"status": "stop", "detail": "the app had closed"}
    with F.open("a") as f: f.write(json.dumps(params) + "\\n")
    if memo == "die": os._exit(3)
    if memo == "unsure": return {"status": "unsure", "detail": "not seen"}
    print("noise")
    return {"status": "done", "detail": "", "result": "=1+1"}
def call_tool(app, spec, params): return {"result": run_row(app, spec, params)["status"]}
"""


@pytest.fixture
def tool(tmp_path, monkeypatch) -> Tool:
    d = tmp_path / "outputs" / "book" / "mcp_server"
    d.mkdir(parents=True)
    app = {"name": "book", "title": "Book", "kind": "desktop"}
    (d / "ns_runtime.py").write_text(RUNTIME)
    (d / "server.py").write_text(f"APP = json.loads({json.dumps(json.dumps(app))})\n")
    (d / "tool_specs.json").write_text(json.dumps({"book_add": SPEC}))
    monkeypatch.setattr(install, "registered_servers", lambda: [])
    monkeypatch.setattr(safety, "server_dirs", lambda: [d])
    return Tool(app, SPEC, d)


def table(tmp_path: Path, *rows: str, head: str = "Date,Amount,Memo") -> Path:
    f = tmp_path / "t.csv"
    f.write_text("\n".join([head, *rows]) + "\n", encoding="utf-8")
    return f


def entries(tool: Tool) -> list[str]:
    f = tool.folder / "entries.txt"
    return [json.loads(x).get("memo", "") for x in f.read_text().splitlines()] if f.exists() else []


def run(*args: object):
    from nightskill import cli

    return CliRunner().invoke(cli.app, ["run", "book_add", *map(str, args)])


def results(f: Path) -> list[dict[str, str]]:
    with f.with_name("t.book_add.csv").open(encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def test_each_row_runs_once_and_a_second_run_does_nothing(tool, tmp_path) -> None:
    f = table(tmp_path, "2026-01-01,5,a", "2026-01-02,6,b", "2026-01-02,6,b")
    said = run("--from", f)
    assert said.exit_code == 0, said.output
    assert entries(tool) == ["a", "b", "b"]  # two rows alike are two expenses
    assert "save there now" in said.output
    assert [r["nightskill_status"] for r in results(f)] == ["done"] * 3 and results(f)[0]["nightskill_result"] == "'=1+1"
    assert "3 done, not run again" in run("--from", f).output.replace("\n", " ") and entries(tool) == ["a", "b", "b"]
    assert f.read_text().startswith("Date,Amount,Memo\n2026-01-01,5,a\n")  # the table itself stays as it is


def test_a_row_added_on_top_runs_alone(tool, tmp_path) -> None:
    run("--from", table(tmp_path, "2026-01-01,5,a", "2026-01-02,6,b"))
    run("--from", table(tmp_path, "2026-01-09,9,new", "2026-01-01,5,a", "2026-01-02,6,b"))
    assert entries(tool) == ["a", "b", "new"]


def test_a_changed_row_that_was_done_is_pointed_out(tool, tmp_path) -> None:
    run("--from", table(tmp_path, "2026-01-01,5,a"))
    said = run("--from", table(tmp_path, "2026-01-01,7,a"), "--dry-run")
    assert "1 rows that were done before are not in the table" in said.output.replace("\n", " ") and entries(tool) == ["a"]


def test_a_failed_row_runs_again_and_an_unsure_one_only_when_told(tool, tmp_path) -> None:
    f = table(tmp_path, "d,1,refuse", "d,2,unsure", "d,3,die", "d,4,ok")
    said = run("--from", f)
    assert said.exit_code == 1 and entries(tool) == ["unsure", "die", "ok"]  # the process that died was replaced
    assert [r["nightskill_status"] for r in results(f)] == ["failed", "unsure", "unsure", "done"]
    assert "exit code 3" in results(f)[2]["nightskill_detail"]
    run("--from", f)
    assert entries(tool) == ["unsure", "die", "ok"]
    run("--from", f, "--retry-unsure")
    assert entries(tool) == ["unsure", "die", "ok", "unsure", "die"]


def test_a_row_that_ran_when_the_computer_went_off_is_unsure(tool, tmp_path) -> None:
    f = table(tmp_path, "d,1,a", "d,2,b")
    names, source = T.read_table(f)
    rows = T.prepare(tool, source, T.match_columns(tool, names, {}, {}), {})
    j = T.Journal(f, "book_add")
    with j:
        j.note(rows[0], "started")
    with j.path.open("a") as fh:
        fh.write('{"key": "cut o')
    assert T.Journal(f, "book_add").status(rows[0]) == "unsure"
    run("--from", f)
    assert entries(tool) == ["b"]
    assert [r["nightskill_status"] for r in results(f)] == ["unsure", "done"]


def test_it_stops_when_the_app_is_gone_or_nothing_works(tool, tmp_path) -> None:
    said = run("--from", table(tmp_path, "d,1,a", "d,2,gone", "d,3,c"))
    assert said.exit_code == 1 and entries(tool) == ["a"] and "the app had closed" in said.output
    f = tmp_path / "u.csv"
    f.write_text("date,amount,memo\n" + "".join(f"d,{i},refuse\n" for i in range(9)) + "d,99,late\n")
    said = run("--from", f)
    assert "5 rows one after the other" in said.output.replace("\n", " ") and entries(tool) == ["a"]


def test_stop_ends_after_the_row_that_runs(tool, tmp_path) -> None:
    f = table(tmp_path, "d,1,a", "d,2,b", "d,3,c")
    names, source = T.read_table(f)
    rows, stop = T.prepare(tool, source, T.match_columns(tool, names, {}, {}), {}), threading.Event()
    with T.Journal(f, "book_add") as j:
        report = T.run_rows(tool, rows, j, lambda *_: stop.set(), stop)
    assert report.stopped == "stopped by you" and entries(tool) == ["a"] and j.status(rows[0]) == "done" and not j.status(rows[1])


def test_two_runs_of_one_table_do_not_meet(tool, tmp_path) -> None:
    f = table(tmp_path, "d,1,a")
    with T.Journal(f, "book_add"):
        said = run("--from", f)
        assert said.exit_code != 0 and "already" in said.output and entries(tool) == []
    T.Journal(f, "book_add").lock.write_text("999999999")  # of a process that is gone
    if os.name != "nt":
        assert run("--from", f).exit_code == 0 and entries(tool) == ["a"]


def test_nothing_runs_for_a_value_the_tool_does_not_take(tool, tmp_path) -> None:
    f = table(tmp_path, "d,abc,a,Cash", "d,,b,Cash", "d,3,c,Gold", "d,4,d,cash", head="Date,Amount,Memo,Account")
    said = run("--from", f)
    assert said.exit_code == 1 and entries(tool) == ["d"]
    assert [r["nightskill_status"] for r in results(f)] == ["not run"] * 3 + ["done"]
    assert "Amount is empty" in results(f)[1]["nightskill_detail"]


def test_columns_are_matched_by_name_or_as_told_never_by_a_guess(tool, tmp_path) -> None:
    f = table(tmp_path, '01.02.2026;"1.234,50";kira', "02.02.2026;12;su", head="Tarih;Tutar;Not")
    said = run("--from", f, "--dry-run")
    assert said.exit_code == 2 and "Tarih, Tutar, Not" in said.output.replace("\n", " ")
    said = run("--from", f, "--map", "Tarih=date", "--map", "Tutar=amount", "--map", "Not=memo", "account=Bank", "--dry-run")
    assert said.exit_code == 0 and entries(tool) == [] and "2 rows would run" in said.output
    assert 'amount=1234.5' in said.output and "amount=12.0" in said.output and 'account="Bank"' in said.output.replace("\n", "")


def test_limit_goes_on_with_the_next_rows(tool, tmp_path) -> None:
    f = table(tmp_path, "d,1,a", "d,2,b", "d,3,c")
    assert run("--from", f, "--limit", 1).exit_code == 0 and entries(tool) == ["a"]
    run("--from", f, "--limit", 1)
    assert entries(tool) == ["a", "b"]


def test_an_excel_file_gives_dates_and_numbers_as_written(tool, tmp_path) -> None:
    import datetime

    import openpyxl

    book = openpyxl.Workbook()
    for row in (["Date", "Amount", "Memo"], [datetime.date(2026, 3, 1), 12.5, "çay"], [datetime.datetime(2026, 3, 2), 7, None], [None] * 3):
        book.active.append(row)
    book.save(tmp_path / "t.xlsx")
    names, rows = T.read_table(tmp_path / "t.xlsx")
    assert names == ["Date", "Amount", "Memo"]
    assert rows == [{"Date": "2026-03-01", "Amount": "12.5", "Memo": "çay"}, {"Date": "2026-03-02", "Amount": "7", "Memo": ""}]


def test_a_table_in_another_encoding_is_not_read_wrong(tmp_path) -> None:
    f = tmp_path / "t.csv"
    f.write_bytes("Ad;Şehir\nAyşe;İzmir\n".encode("cp1254"))
    with pytest.raises(T.TableError, match="--encoding cp1254"):
        T.read_table(f)
    assert T.read_table(f, "cp1254")[1] == [{"Ad": "Ayşe", "Şehir": "İzmir"}]


def test_one_call_without_a_table(tool) -> None:
    assert "done" in run("date=d", "amount=3").output and len(entries(tool)) == 1
    assert run("date=d").exit_code == 2
    assert run("date=d", "amount=3", "--dry-run").exit_code == 0 and len(entries(tool)) == 1


# the runtime's side ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("fails_at, error, status", [
    (0, "element not found in the current page", "failed"), (2, "a popup is in the way: x", "failed"),
    (2, "TimeoutError: Timeout 4000ms exceeded", "unsure"), (3, "element not found in the current page", "unsure")])
def test_failed_is_said_only_when_nothing_can_have_been_entered(monkeypatch, fails_at: int, error: str, status: str) -> None:
    from nightskill.runtime import ns_runtime as rt

    steps = [{"op": "type", "role": "textbox", "name": "A", "text": "{a}"}, {"op": "type", "role": "textbox", "name": "B", "text": "x"},
             {"op": "click", "role": "button", "name": "Add"}, {"op": "click", "role": "button", "name": "Close"}]
    names, reloaded = [s["name"] for s in steps], []

    class Client:
        def __enter__(self): return self
        def __exit__(self, *_): return None

        def post(self, path, json):
            if path != "/act":
                reloaded.append(json["op"])
                return Said({"ok": True})
            bad = names.index(json["selector"]["name"]) == fails_at
            return Said({"ok": not bad, "error": error if bad else None, "waited": 0.0})

    class Said:
        status_code = 200
        def __init__(self, body): self.body = body
        def raise_for_status(self): return None
        def json(self): return self.body

    monkeypatch.setenv("NIGHTSKILL_FIND_WAIT", "0")
    monkeypatch.setattr(rt, "_client", Client)
    monkeypatch.setattr(rt, "launch", lambda app, force=False: False)
    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": [], "texts": [], "messages": []})
    monkeypatch.setattr(rt, "audit", lambda *a: None)
    monkeypatch.setattr(rt, "record_failure", lambda *a: None)
    said = rt.run_row({"name": "x", "kind": "web"}, {"name": "x_add", "steps": steps, "params": [{"name": "a", "type": "string"}]}, {"a": "abcd"})
    assert said["status"] == status, said
    assert error[:20] in said["detail"] and "nightskill repair" not in said["detail"]
    assert reloaded.count("reload") == 1  # the form does not keep what the failed row typed
    assert rt._row is None


def test_a_read_ends_early_only_when_the_entry_is_seen() -> None:
    from nightskill.runtime import ns_runtime as rt

    snap = {"elements": [{"role": "textbox", "name": "Memo", "value": "kahve"}], "texts": ["3 entries"], "tables": []}
    rt._row = {"kahve": 0}
    try:
        assert not rt._entry_shows(snap)  # it is only in its field
        assert rt._entry_shows({**snap, "texts": ["kahve", "4 entries"]})
        rt._row = {"kahve": 1}
        assert not rt._entry_shows({**snap, "texts": ["kahve"]})  # an older one
    finally:
        rt._row = None


def test_a_form_that_kept_its_row_was_not_sent() -> None:
    from nightskill.runtime import ns_runtime as rt

    spec = {"name": "bank_add_x", "steps": [{"op": "type", "text": "{payee}"}, {"op": "type", "text": "{amount}"}]}
    row, kept, empty = {"payee": "Food", "amount": "-22.47"}, {"Payee": "Food", "Amount": "-22.47"}, {"Payee": "", "Amount": "0.00"}
    rt._empties.discard("bank_add_x")
    assert not rt._still_filled(spec, row, kept)  # a form that edits something keeps it: says nothing by itself
    assert not rt._still_filled(spec, row, empty)
    assert rt._still_filled(spec, row, kept)  # it was empty after the row before
    assert not rt._still_filled(spec, row, "text") and not rt._still_filled(spec, {"payee": "Food"}, kept)


def test_a_window_that_was_only_read_is_closed_at_once_the_second_time(monkeypatch) -> None:
    from nightskill.runtime import ns_runtime as rt

    windows, keys = ["Main"], []

    def act(action, wait=None):  # noqa: ANN001, ANN202
        keys.append(action["keys"])
        rt._seen = None
        if action["keys"] == "alt+F4":
            windows[:] = ["Main"]

    monkeypatch.setattr(rt, "_act", act)
    monkeypatch.setattr(rt, "snapshot", lambda: {"windows": list(windows), "window_title": windows[-1], "elements": []})
    monkeypatch.setattr(rt, "_closed_by", {})
    monkeypatch.setattr(rt, "_seen", None)
    monkeypatch.setattr(rt, "WINDOW_WAIT", 0.2)
    spec = {"name": "bank_add", "steps": [{"op": "click", "name": "Add"}, {"op": "read", "source": "fields"}, {"op": "click", "name": "Close"}]}
    for tried in (["Escape", "Escape", "alt+F4"], ["alt+F4"]):
        windows[:], keys[:] = ["Main", "Cheque account"], []
        assert rt.check_done(spec, (["Main"], "Main"), {}) is False
        assert keys == tried and windows == ["Main"]
    windows[:], keys[:] = ["Main", "Really add?"], []
    monkeypatch.setattr(rt, "close_opened", lambda before: False)
    with pytest.raises(rt.ToolError, match="Really add"):  # another window is not closed unseen
        rt.check_done(spec, (["Main"], "Main"), {})


def test_a_new_document_is_what_the_tool_was_asked_for(monkeypatch) -> None:
    """New in Gnumeric and LibreOffice opens a second window: it has menus of its own, so it is no question that waits."""
    from nightskill.runtime import ns_runtime as rt

    menus = [{"role": "menu", "name": n, "window": "Book2"} for n in ("File", "Edit", "View")]
    look = {"windows": ["Book1", "Book2"], "window_title": "Book2", "elements": menus}
    monkeypatch.setattr(rt, "snapshot", lambda: look)
    monkeypatch.setattr(rt, "_seen", None)
    monkeypatch.setattr(rt, "WINDOW_WAIT", 0.1)
    spec = {"name": "sheet_new", "steps": [{"op": "click", "name": "New"}, {"op": "read", "source": "window"}]}
    assert rt.check_done(spec, (["Book1"], "Book1"), {}) is False
    look["elements"] = [{"role": "push button", "name": "OK", "window": "Book2"}]
    with pytest.raises(rt.ToolError, match="did not finish"):
        rt.check_done(spec, (["Book1"], "Book1"), {})
