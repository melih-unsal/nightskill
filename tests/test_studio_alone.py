"""Two lists that a schedule matches when nobody looks: what is sure and new goes in once, and the rest waits for a person."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from nightskill.studio import lists as L
from nightskill.studio import match as M
from nightskill.studio import runs, schedule
from test_studio_engine import app, home, saved, site  # noqa: F401 - fixtures
from test_studio_lists import files
from test_watch import chromium  # noqa: F401 - a fixture

MINE = "SKU,Product name,Price\nCH-OAK-001,Oak chair L,40.00\nTB-PIN-003,Pine table,90.00\nLP-GLS-004,Glass lamp,25.00\nSH-STL-005,Steel shelf,60.00\n"
NEW = "Article,Description,New price,Status\nCH-OAK-001,Oak chair L,41.00,open\nTB-PIN-003,Pine table,91.00,open\n,Glas lamp,26.00,open\n"
COLUMNS = {"name": "SKU", "email": "New price"}


def goes(a: Path, b: Path, made: dict, into: list, status: str = "done", columns: dict = COLUMNS, kept: list | None = None) -> dict:  # noqa: B006
    """What a schedule would enter now, written down as entered."""
    out = L.alone({"lists": made, "columns": columns}, "price")
    if out["path"]:
        path = Path(out["path"])
        _, rows, _ = runs.table_of(path)
        journal = runs.T.Journal(path, "price")
        M.watch(path, rows, journal, "price", columns)
        with journal:
            for n, r in enumerate(rows, 1):
                into.append(tuple(r[c] for c in columns.values()))
                journal.note(runs.T.Row(n, {}, key=str(n)), "started")
                journal.note(runs.T.Row(n, {}, key=str(n)), status)
    return out


def first(a: Path, b: Path, **more) -> dict:
    return M.origin(Path(L.make(a, b, flow="price", **more)["path"]))


def test_what_is_sure_goes_in_once_and_the_rest_waits(home) -> None:  # noqa: F811
    a, b = files(home, NEW, MINE)
    made, into = first(a, b, chosen={"3": ["2"]}), []
    assert made["kind"] == "lists" and made["used"] == {"pairs": [["Article", "SKU"], ["Description", "Product name"]]}
    a.write_text(NEW + "SH-STL-005,Glass lamp,61.00,open\n")
    out = goes(a, b, made, into)
    assert into == [("CH-OAK-001", "41.00"), ("TB-PIN-003", "91.00"), ("LP-GLS-004", "26.00")], "the name that the person chose once is known"
    assert len(out["wait"]) == 1 and Path(out["path"]).parent != a.parent
    assert goes(a, b, made, into)["path"] == "" and len(into) == 3
    a.write_text(a.read_text().replace("41.00", "42.00"))
    goes(a, b, made, into)
    assert into[3:] == [("CH-OAK-001", "42.00")]


def test_a_column_that_is_not_typed_makes_no_new_row(home) -> None:  # noqa: F811
    a, b = files(home, NEW, MINE)
    made, into = first(a, b), []
    goes(a, b, made, into)
    a.write_text(a.read_text().replace("open", "sent"))
    assert goes(a, b, made, into)["path"] == "" and len(into) == 2
    a.write_text(a.read_text() + "TB-PIN-003,Pine table,91.00,sent\n")  # and one more of the same is a second one, which a person has to say
    assert goes(a, b, made, into)["path"] == "" and len(into) == 2


def test_a_price_that_goes_back_is_entered_again(home) -> None:  # noqa: F811
    a, b = files(home, NEW, MINE)
    made, into = first(a, b), []
    for price in ("41.00", "43.00", "41.00", "41.00"):
        a.write_text(NEW.replace("41.00", price))
        goes(a, b, made, into)
    assert [p for sku, p in into if sku == "CH-OAK-001"] == ["41.00", "43.00", "41.00"]
    a.write_text(NEW + "CH-OAK-001,Oak chair L,44.00,open\n")  # a list that only grows has both, and the first one is not entered once more
    goes(a, b, made, into)
    a.write_text(a.read_text().replace("open", "sent"))
    goes(a, b, made, into)
    assert [p for sku, p in into if sku == "CH-OAK-001"] == ["41.00", "43.00", "41.00", "44.00"]


def test_what_a_person_left_out_stays_out(home) -> None:  # noqa: F811
    a, b = files(home, NEW, MINE)
    made, into = first(a, b, without=[2]), []
    out = goes(a, b, made, into)
    assert into == [("CH-OAK-001", "41.00")] and out["wait"] == []
    a.write_text(NEW + ",Zinc door,5.00,open\n")
    out = L.alone({"lists": made, "columns": COLUMNS}, "price")
    assert len(out["wait"]) == 1 and M.wait("price", out["wait"]) == 1 and M.wait("price", out["wait"]) == 0 and M.waiting("price")["waiting"] == 1
    M.leave("price")
    assert M.waiting("price")["waiting"] == 0 and L.alone({"lists": made, "columns": COLUMNS}, "price")["wait"] == []


def test_the_person_sees_only_what_is_new_for_the_schedule(home) -> None:  # noqa: F811
    a, b = files(home, NEW, MINE)
    made, into = first(a, b, without=[2]), []
    goes(a, b, made, into)
    a.write_text(NEW.replace("41.00,open", "41.00,sent") + ",Zinc door,5.00,open\n")
    plan = {"lists": made, "columns": COLUMNS}
    seen = L.look(a, b, made["used"], "lists", "price", False, plan)
    assert [p["row"] for p in seen["sure"]] == [] and [p["row"] for p in seen["ask"]] == [4] and seen["before"] == 0
    table = Path(L.make(a, b, made["used"], {"4": ["3"]}, [], "lists", "price", False, plan)["path"])
    assert [r["New price"] for r in runs.table_of(table)[1]] == ["5.00"] and M.origin(table)["heads"] == made["heads"]
    a.write_text(NEW.replace("41.00", "43.00"))
    goes(a, b, made, into)
    a.write_text(NEW)
    goes(a, b, made, into)
    assert [p for sku, p in into if sku == "CH-OAK-001"] == ["41.00", "43.00", "41.00"], "what went in is not the same as what was left out"


def test_what_a_person_answered_is_not_asked_again(home) -> None:  # noqa: F811
    text = NEW + "SH-STL-005,Glass lamp,61.00,open\n"
    a, b = files(home, text, MINE)
    table = Path(L.make(a, b, chosen={"4": ["3"]}, flow="price")["path"])
    made, (_, rows, _) = M.origin(table), runs.table_of(table)
    journal = runs.T.Journal(table, "price")
    M.watch(table, rows, journal, "price", COLUMNS)
    with journal:
        for n in range(1, len(rows) + 1):
            journal.note(runs.T.Row(n, {}, key=str(n)), "done")
    plan = {"lists": made, "columns": COLUMNS}
    a.write_text(text.replace("open", "sent"))
    out = L.alone(plan, "price")
    assert out["path"] == "" and len(out["wait"]) == 1, "only the third row, which nobody answered"
    M.wait("price", out["wait"])
    a.write_text(text.replace("open", "paid"))  # another file by the time that the person looks
    L.make(a, b, made["used"], {"3": ["2"]}, [], "lists", "price", False, plan)
    assert M.waiting("price")["waiting"] == 0
    a.write_text(text.replace("61.00,open", "62.00,sent"))
    assert [p["row"] for p in L.look(a, b, made["used"], "lists", "price", False, plan)["ask"]] == [4], "another price for it is new"


def test_payments_that_were_left_out_are_not_shown_again(home) -> None:  # noqa: F811
    a, b = home / "bank.csv", home / "open.csv"
    a.write_text("Date,Payer,Text,Amount\n2026-12-21,Ada Park,INV-1,240\n2026-12-22,Bo Lee,INV-2,300\n")
    b.write_text("Invoice,Customer,Amount Due\nINV-1,Ada Park,240\nINV-2,Bo Lee,300\nINV-3,Cem Kaya,55\n")
    made = M.origin(Path(M.make(a, b, None, {}, [1], "pay")["path"]))
    a.write_text(a.read_text() + "2026-12-23,Nobody Known,thanks,55\n")
    plan = {"lists": made, "columns": {}}
    out = L.alone(plan, "pay")
    assert out["rows"] == 1 and len(out["wait"]) == 1
    seen = L.look(a, b, made["used"], "payments", "pay", False, plan)
    assert [p["row"] for p in seen["sure"]] == [2] and [p["row"] for p in seen["ask"]] == [3]


def test_a_big_jump_waits_and_one_that_a_person_took_is_not_asked_again(home) -> None:  # noqa: F811
    a, b = files(home, NEW, MINE)
    made, into = first(a, b, without=[]), []
    a.write_text(NEW.replace("41.00", "410.00"))
    out = goes(a, b, made, into)
    assert into == [("TB-PIN-003", "91.00")] and len(out["wait"]) == 1
    M.wait("price", out["wait"])
    plan = {"lists": made, "columns": COLUMNS}
    assert {p["row"]: p["why"] for p in L.look(a, b, made["used"], "lists", "price", False, plan)["ask"]} == {1: "jump"}
    table = Path(L.make(a, b, made["used"], {"1": ["0"]}, [], "lists", "price", False, plan)["path"])
    _, rows, _ = runs.table_of(table)
    journal = runs.T.Journal(table, "price")
    M.watch(table, rows, journal, "price", COLUMNS)
    with journal:
        journal.note(runs.T.Row(1, {}, key="1"), "done")
    assert M.waiting("price")["waiting"] == 0
    a.write_text(a.read_text().replace("open", "sent"))
    out = goes(a, b, made, into)
    assert out["path"] == "" and [p["row"] for p in L.look(a, b, made["used"], "lists", "price", False, plan)["ask"]] == [3], "row 1 is in, also when the list of the program is still the old one"


def test_one_that_may_be_in_waits(home) -> None:  # noqa: F811
    a, b = files(home, NEW, MINE)
    made, into = first(a, b, without=[]), []
    goes(a, b, made, into, "unsure")
    a.write_text(a.read_text().replace("CH-OAK-001,Oak chair L,41.00,open", "CH-OAK-001,Oak chair L,41.00,sent"))
    out = goes(a, b, made, into)
    assert out["path"] == "" and len(out["wait"]) == 2 and len(into) == 2


def test_the_columns_keep_their_names(home) -> None:  # noqa: F811
    """A code that is missing once in the second list, or a column more, does not change where a column goes."""
    a, b = files(home, "Name,New price\nOak chair L,41.00\nPine table,91.00\n", MINE.replace("Product name", "Name"))
    made, into = first(a, b), []
    assert "SKU" in [h for _, _, h in made["heads"]]
    b.write_text(b.read_text() + ",Zinc door,5.00\n")
    a.write_text("Name,New price,SKU\nOak chair L,41.00,x\nPine table,91.00,y\n")
    goes(a, b, made, into)
    assert into == [("CH-OAK-001", "41.00"), ("TB-PIN-003", "91.00")]


SHOP = "SKU,Product name,Price\n" + "".join(f"AB-{n:03},Thing {chr(65 + n)}{chr(65 + n)}{chr(65 + n)},{n}0.00\n" for n in range(1, 21))


def supplier(odd: int = 0, more: str = "", up: float = 1.05, of: int = 20, pack: float = 0) -> str:
    """A price list: the first `odd` rows have the price of a whole pack, or prices that are wrong each in another way."""
    return "Article,New price,Status\n" + "".join(f"AB-{n:03},{n * 10 * ((pack or 1.5 ** n * 2) if n <= odd else up):.2f},open\n" for n in range(1, of + 1)) + more


def plan_of(home: Path) -> tuple[Path, Path, dict]:  # noqa: F811
    a, b = files(home, supplier(of=1), SHOP)
    return a, b, first(a, b)


def run(a: Path, b: Path, made: dict, into: list) -> dict:
    out = goes(a, b, made, into)
    M.wait("price", out["wait"], out["held"], out["strange"])
    return out


def test_nothing_of_a_strange_list_goes_in(home) -> None:  # noqa: F811
    a, b, made = plan_of(home)
    into: list = []
    a.write_text(supplier(odd=4))
    out = run(a, b, made, into)
    assert len(into) == 16 and len(out["wait"]) == 4 and out["strange"] is None, "four of twenty can be chance"
    a.write_text(supplier(odd=4, up=1.06, more="ZZ-1,9.00,open\nZZ-2,9.00,open\nZZ-3,9.00,open\n"))
    out = run(a, b, made, into)
    assert len(into) == 32 and len(out["wait"]) == 7 and out["strange"] is None, "what waited before is not counted again, and what the shop does not have is nothing strange"
    a.write_text(supplier(odd=6, up=1.07))
    out = run(a, b, made, into)
    assert len(into) == 46, "two more are not many"
    a.write_text(supplier(odd=6, up=1.09).replace("open", "new"))
    out = run(a, b, made, into)
    assert len(into) == 46 and out["path"] == "" and out["strange"] == [6, 20] and len(out["wait"]) == 20 and len(out["held"]["sure"]) == 14
    assert M.waiting("price")["strange"] == [6, 20]
    out = run(a, b, made, into)
    assert len(into) == 46 and out["strange"] is None and len(out["held"]["sure"]) == 14 and M.waiting("price")["strange"] == [6, 20], "and not the next day either"
    seen = L.look(a, b, made["used"], "lists", "price", False, {"lists": made, "columns": COLUMNS})
    assert seen["strange"] == [6, 20] and len(seen["sure"]) == 14 and len(seen["ask"]) == 6
    table = L.make(a, b, made["used"], {}, [], "lists", "price", False, {"lists": made, "columns": COLUMNS})
    assert table["rows"] == 14 and M.waiting("price") == {"waiting": 0, "since": "", "strange": None}, "a person looked, and it is as they say"


def test_a_better_list_after_a_strange_one(home) -> None:  # noqa: F811
    a, b, made = plan_of(home)
    into: list = []
    a.write_text(supplier(odd=8))
    assert run(a, b, made, into)["strange"] == [8, 20]
    M.leave("price")
    assert M.waiting("price")["waiting"] == 0 and run(a, b, made, into)["wait"] == [] and into == [], "the strange one stays out"
    a.write_text(supplier())
    out = run(a, b, made, into)
    assert len(into) == 20 and out["wait"] == [], "also the rows that were the same in both"
    a.write_text(supplier(odd=8, up=1.1, pack=6))
    assert run(a, b, made, into)["strange"] == [8, 20, 8, 6.0]
    a.write_text(supplier(up=1.1))
    run(a, b, made, into)
    assert len(into) == 40 and M.waiting("price")["strange"] is None, "nobody has to say anything when the better one just comes"


def test_a_few_rows_with_the_same_factor_are_enough(home) -> None:  # noqa: F811
    a, b, made = plan_of(home)
    into: list = []
    a.write_text(supplier(odd=2, of=10, pack=12))
    out = run(a, b, made, into)
    assert len(into) == 8 and out["strange"] is None, "two can be chance"
    a.write_text(supplier(odd=3, of=10, up=1.06))
    out = run(a, b, made, into)
    assert len(into) == 15 and out["strange"] is None, "three that are wrong each in another way"
    a.write_text(supplier(odd=3, of=10, up=1.07, pack=6).replace("120.00", "138.00"))  # one of them also went up by 15%
    out = run(a, b, made, into)
    assert len(into) == 15 and out["strange"] == [3, 10, 3, 6.0] and len(out["held"]["sure"]) == 7
    run(a, b, made, into)
    assert len(into) == 15 and M.waiting("price")["strange"] == [3, 10, 3, 6.0], "and not the next day either"
    seen = L.look(a, b, made["used"], "lists", "price", False, {"lists": made, "columns": COLUMNS})
    assert seen["strange"] == [3, 10, 3, 6.0]
    M.leave("price")
    assert run(a, b, made, into)["wait"] == [] and len(into) == 15, "the strange one stays out"
    a.write_text(supplier(of=10, up=1.07))
    out = run(a, b, made, into)
    assert len(into) == 25 and out["wait"] == [], "and the right one goes in"


def test_what_is_no_common_factor(home) -> None:  # noqa: F811
    a, b, made = plan_of(home)
    into: list = []
    a.write_text(supplier(odd=3, of=10, pack=0.5))
    assert run(a, b, made, into)["strange"] == [3, 10, 3, 0.5] and into == [], "half as much is one, too"
    a.write_text(supplier(of=10, up=0.95).replace("AB-001,9.50", "AB-001,0.00").replace("AB-002,19.00", "AB-002,0.00").replace("AB-003,28.50", "AB-003,0.00"))
    out = run(a, b, made, into)
    assert out["strange"] is None and len(out["wait"]) == 3 and len(into) == 7, "nothing is no factor"
    a.write_text(supplier(odd=4, of=20, pack=1.15, up=1.02))
    made["used"]["jump"] = 10
    out = run(a, b, made, into)
    assert out["strange"] is None and len(out["wait"]) == 4 and len(into) == 23, "a normal rise, also when a person wants to be asked about it"


def test_rows_that_nobody_looks_at_are_said_again(home) -> None:  # noqa: F811
    def ago(hours: int, told: int | None = None) -> None:
        at = lambda h: (datetime.now() - timedelta(hours=h)).isoformat(timespec="seconds")  # noqa: E731
        all_ = json.loads(M._waits().read_text())
        all_["price"]["since"]["a"] = at(hours)
        all_["price"]["told"] = at(told) if told is not None else all_["price"]["told"]
        M._waits().write_text(json.dumps(all_))
    assert M.wait("price", ["a", "b"]) == 2 and M.late("price") == 0
    ago(48)
    assert M.wait("price", ["a", "b"]) == 0 and M.late("price") == 1 and M.late("price") == 0, "once, and not each day"
    ago(96, told=48)
    assert M.late("price") == 1 and M.waiting("price")["waiting"] == 2 and M.waiting("price")["since"] < datetime.now().isoformat()[:10]
    M.looked("price", ["a"], ["a"])
    assert M.waiting("price")["waiting"] == 1 and M.waiting("price")["since"] > (datetime.now() - timedelta(hours=1)).isoformat(), "the other one came later"
    M.leave("price")
    assert M.waiting("price") == {"waiting": 0, "since": "", "strange": None} and M.late("price") == 0
    M._waits().write_text(json.dumps({"price": {"wait": ["a"], "left": []}}))  # written before rows had an age
    assert M.late("price") == 0 and M.wait("price", ["a"]) == 0 and M.waiting("price")["since"]


async def comes(app) -> dict:  # noqa: F811
    before = len(runs.history())
    schedule._keep([{**e, "at": datetime.now().strftime("%H:%M"), "last": "2020-01-01T00:00:00"} for e in schedule.every()])
    await app.engine.tick()
    for _ in range(200):
        if len(runs.history()) > before:
            break
        await asyncio.sleep(0.1)
    return runs.history()[0]


@pytest.mark.usefixtures("chromium")
async def test_a_schedule_matches_the_two_lists_again(app, site, home) -> None:  # noqa: F811
    job = saved(site)
    a, b = files(home, "Employee,Hours\nAda Park,16\nBo Lee,12\n", "Id,Name,Mail\n1,Ada Park,ada@example.com\n2,Bo Lee,bo@example.com\n3,Cy Roe,cy@example.com\n")
    made = await app.ask("match.make", first=str(a), second=str(b), flow=job.name)
    columns = {"name": "Name", "email": "Mail (mine)"}
    assert (await app.ask("table.look", flow=job.name, path=made["path"]))["lists"] == ["new.csv", "mine.csv"]
    ran = await app.ask("table.run", flow=job.name, path=made["path"], columns=columns, limit=1)
    assert ran["rows"]["done"] == 1
    entry, = await app.ask("schedule.put", flow=job.name, at="08:30", table=made["path"], columns=columns)
    assert entry["table"] == str(a) and entry["lists"]["second"] == str(b) and entry["waiting"] == 0
    a.write_text("Employee,Hours\nAda Park,16\nBo Lee,12\nCy Roe,8\nC. Row,9\n")
    ran = await comes(app)
    assert (ran["status"], ran["now"], ran["waiting"], ran["fresh"], ran["by"]) == ("done", 2, 1, 1, "schedule") and [c["name"] for c in site.saved] == ["Ada Park", "Bo Lee", "Cy Roe"]
    assert app.events("table")[-1]["fresh"] == 1 and app.events("table")[-1]["late"] == 0
    ran = await comes(app)
    assert (ran["status"], ran["rows"], ran["waiting"], ran["fresh"]) == ("done", {}, 1, 0) and len(site.saved) == 3
    ran = await app.ask("table.run", flow=job.name, path=made["path"], columns=columns)  # the table of the first day still has Bo Lee
    assert ran["rows"] == {"done": 2} and len(site.saved) == 3, "nobody goes in twice"
    (entry,) = await app.ask("schedule")
    assert entry["waiting"] == 1
    (entry,) = await app.ask("schedule.put", **{**entry, "schedule": entry["id"], "on": False})
    assert entry["lists"]["first"] == str(a) and entry["on"] is False
    assert [e["waiting"] for e in await app.ask("match.leave", flow=job.name)] == [0]
    await app.ask("schedule.put", **{**entry, "schedule": entry["id"], "on": True})
    b.unlink()
    assert (await comes(app))["problem"] == "nofile"
