"""Which payment of a bank list is for which open invoice, and that what is not sure is left to a person."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from nightskill.studio import match as M
from nightskill.studio import runs
from test_studio_engine import app, home, saved, site  # noqa: F401 - fixtures
from test_watch import chromium  # noqa: F401 - a fixture

OPEN = [("INV/2026/00001", "Ada Park", 240), ("INV/2026/00002", "Ada Park", 600), ("INV/2026/00003", "Lee Travel Ltd", 450), ("INV/2026/00004", "Lee Foods Ltd", 450),
        ("INV/2026/00005", "Holm Dental", 890), ("INV/2026/00006", "Bo Rao", 120), ("INV/2026/00007", "Bo Rao", 120)]


def one(payer: str, text: str, amount: float, open_=OPEN, known=None) -> M.Line:
    line, = M.match([M.Line(1, amount, payer, text)], [M.Invoice(n, c, due, M.words(c)) for n, c, due in open_], known)
    return line


def pays(line: M.Line) -> list[int]:
    return [int(i.number[-2:]) for i in line.pays]


@pytest.mark.parametrize(("payer", "text", "amount", "invoices", "why"), [
    ("ADA PARK", "INV/2026/00001", 240, [1], "number"),
    ("Ada Park", "inv 2026-1 thanks", 240, [1], "number"),
    ("Ada Park", "invoice 2", 600, [2], "number"),
    ("", "INV/2026/00005", 890, [5], "number"),
    ("Park, Ada", "thank you", 600, [2], "amount"),
    ("LEE TRAVEL", "december", 450, [3], "amount"),
    ("Ada Park", "INV/2026/00001 INV/2026/00002", 840, [1, 2], "number"),
    ("Ada Park", "all of it", 840, [1, 2], "all"),
    ("Holm Dental", "INV/2026/00005 first part", 300, [5], "part"),
])
def test_two_things_that_agree_are_sure(payer, text, amount, invoices, why) -> None:
    line = one(payer, text, amount)
    assert (line.sure, pays(line), line.why) == (True, invoices, why)


@pytest.mark.parametrize(("payer", "text", "amount", "guess", "why"), [
    ("Ada Park", "INV/2026/00001", 600, [2], "other"),  # the number is of another invoice
    ("Ada Park", "INV/2026/00003", 240, [1], "other"),  # the number is of another customer
    ("Bo Rao", "thanks", 120, [], "alike"),
    ("Ada Park", "INV/2026/00002 part", 200, [2], "which"),
    ("Lee", "hello", 450, [], "nobody"),
    ("City Water", "refund 8812", 31.2, [], "nobody"),
    ("Holm Dental", "", 1000, [], "none"),
    ("Lee Foods Ltd", "INV/2026/00003", 450, [], "other"),  # the number says one, the name another, and the amount fits both
])
def test_what_speaks_against_it_is_left_to_a_person(payer, text, amount, guess, why) -> None:
    line = one(payer, text, amount)
    assert (line.sure, pays(line), line.why) == (False, guess, why)


def test_an_invoice_does_not_get_more_than_is_open_on_it() -> None:
    open_ = [M.Invoice(n, c, due, M.words(c)) for n, c, due in OPEN]
    first, again, other = M.match([M.Line(1, 890, "Holm Dental", "INV/2026/00005"), M.Line(2, 890, "Holm Dental", "INV/2026/00005"), M.Line(3, 240, "Ada Park", "INV/2026/00001")], open_)
    assert (first.sure, first.why, again.sure, again.why, other.sure) == (False, "twice", False, "twice", True)


def test_who_pays_for_whom_is_kept() -> None:
    assert not one("M. Holm", "thanks", 890).sure
    line = one("Maria Holm", "thanks", 890, known={"holm maria": "Holm Dental"})
    assert line.sure and pays(line) == [5]


@pytest.mark.parametrize(("texts", "numbers"), [
    (["1.200,50", "-31,20", "1.200"], [1200.5, -31.2, 1200]), (["1,200.50", "(31.20)", "1,200"], [1200.5, -31.2, 1200]), (["1.200", "450"], [1200, 450]), (["1,200", "450"], [1200, 450]),
    (["240,5", "450"], [240.5, 450]), (["$ 1,200.00", "USD 5.10", "31.20-"], [1200, 5.1, -31.2]), (["1200.5", "", "abc"], [1200.5, None, None])])
def test_one_way_to_write_amounts_for_a_whole_column(texts, numbers) -> None:
    assert M.amounts(texts) == numbers


def test_a_date_is_turned_only_when_day_and_month_are_clear() -> None:
    assert M.dates(["21.12.2026", "3.1.2027"]) == ["2026-12-21", "2027-01-03"]
    assert M.dates(["12/21/2026", "1/3/27"]) == ["2026-12-21", "2027-01-03"]
    assert M.dates(["03/04/2026"]) == ["03/04/2026"] and M.dates(["2026-12-21", ""]) == ["2026-12-21", ""]


@pytest.mark.parametrize(("bank", "invoices", "used"), [
    ("Date,Payer,Text,Amount\n2026-12-21,Ada Park,INV/2026/00001,240.00", "Number,Customer,Amount Due\nINV/2026/00001,Ada Park,240.00",
     ({"date": "Date", "amount": "Amount", "payer": "Payer", "text": "Text"}, {"number": "Number", "amount": "Amount Due", "customer": "Customer"})),
    ("Tarih;A\u00e7\u0131klama;G\u00f6nderen;Tutar;Bakiye\n21.12.2026;FTR-12;Ada Park;1.240,00;9.999,10\n22.12.2026;FTR-13;Bo Lee;50,00;10.049,10", "Fatura No;M\u00fc\u015fteri;Toplam;Kalan\nFTR-12;Ada Park;2.000,00;1.240,00\nFTR-13;Bo Lee;50,00;50,00",
     ({"date": "Tarih", "amount": "Tutar", "payer": "G\u00f6nderen", "text": "A\u00e7\u0131klama"}, {"number": "Fatura No", "amount": "Kalan", "customer": "M\u00fc\u015fteri"})),
    ("Buchungstag;Auftraggeber;Verwendungszweck;Betrag\n21.12.2026;Ada Park;RE-7;12,50", "Rechnung;Kunde;Offen\nRE-7;Ada Park;12,50",
     ({"date": "Buchungstag", "amount": "Betrag", "payer": "Auftraggeber", "text": "Verwendungszweck"}, {"number": "Rechnung", "amount": "Offen", "customer": "Kunde"}))])
def test_the_columns_are_found(home, bank, invoices, used) -> None:  # noqa: F811
    a, b = home / "bank.csv", home / "open.csv"
    a.write_text(bank, encoding="utf-8")
    b.write_text(invoices, encoding="utf-8")
    seen = M.look(a, b)
    assert (seen["bank"]["used"], seen["invoices"]["used"]) == used and not seen["ask"] and len(seen["sure"]) == len(bank.splitlines()) - 1


def files(home: Path, bank: str, due: str = "INV-1,Ada Park,240\nINV-2,Ada Park,600\nINV-3,Holm Dental,890\n") -> tuple[Path, Path]:  # noqa: F811
    a, b = home / "bank.csv", home / "open.csv"
    a.write_text("Date,Payer,Text,Amount\n" + bank)
    b.write_text("Invoice,Customer,Amount Due\n" + due)
    return a, b


def test_the_table_has_one_row_for_each_invoice(home) -> None:  # noqa: F811
    a, b = files(home, "2026-12-21,Ada Park,all,840\n2026-12-22,=cmd,hello,300\n2026-12-23,Bank,fee,-5\n")
    seen = M.look(a, b)
    assert [p["row"] for p in seen["sure"]] == [1] and [p["row"] for p in seen["ask"]] == [2] and seen["none"] == 1
    made = M.make(a, b, None, {"2": ["INV-3"]})
    rows = list(csv.reader(Path(made["path"]).open(encoding="utf-8-sig")))
    assert rows == [["Invoice", "Amount", "Date", "Customer", "Payer", "Text"], ["INV-1", "240.00", "2026-12-21", "Ada Park", "Ada Park", "all"], ["INV-2", "600.00", "2026-12-21", "Ada Park", "Ada Park", "all"],
                    ["INV-3", "300.00", "2026-12-22", "Holm Dental", "'=cmd", "hello"]]
    assert M.make(a, b, None, {"2": ["INV-3"]}, [1])["rows"] == 1
    for chosen, without, problem in (({}, [1], "matchnone"), ({"2": ["INV-1"]}, [], "matchmore"), ({"2": ["INV-1", "INV-2"]}, [1], "matchsum")):
        with pytest.raises(M.MatchError) as wrong:
            M.make(a, b, None, chosen, without)
        assert wrong.value.problem == problem


def test_lists_that_do_not_fit_say_why(home) -> None:  # noqa: F811
    for due, problem in (("INV-1,Ada Park,240\nINV-1,Ada Park,10\n", "invoicetwice"), ("INV-1,Ada Park,0\n", "noinvoices")):
        a, b = files(home, "2026-12-21,Ada Park,x,240\n", due)
        with pytest.raises(M.MatchError) as wrong:
            M.look(a, b, {"bank": {"amount": "Amount"}, "invoices": {"number": "Invoice", "amount": "Amount Due"}})
        assert wrong.value.problem == problem
    a, b = files(home, "2026-12-21,Ada Park,x,240\n")
    assert M.look(a, b, {"bank": {}, "invoices": {"number": "Invoice", "amount": "Amount Due"}})["missing"] == ["bank.amount"]


@pytest.mark.usefixtures("chromium")
async def test_a_payment_that_was_entered_is_not_offered_again(app, site, home) -> None:  # noqa: F811
    saved(site)
    a, b = files(home, "2026-12-21,Ada Park,INV-1,240\n2026-12-22,Holm Dental,INV-3,890\n")
    lists = {"first": str(a), "second": str(b)}
    made = await app.ask("match.make", **lists, chosen={}, without=[2])
    ran = await app.ask("table.run", flow="add-a-customer", path=made["path"], columns={"name": "Invoice"}, fixed={"email": "a@example.com"})
    assert ran["status"] == "done", ran
    a.write_text(a.read_text() + "2026-12-23,Ada Park,INV-2,600\n2026-12-21,Ada Park,INV-1,240\n")  # the list of the next week begins earlier, and one more of the same came
    seen = await app.ask("match.look", **lists)
    assert (seen["before"], seen["taken"]) == (1, 1) and [p["row"] for p in seen["sure"]] == [2, 3] and [p["row"] for p in seen["ask"]] == [4]
    b.write_text("Invoice,Customer,Amount Due\nINV-2,Ada Park,600\nINV-3,Holm Dental,890\n")
    seen = await app.ask("match.look", **lists)
    assert (seen["before"], seen["taken"]) == (1, 0) and [p["row"] for p in seen["sure"]] == [2, 3] and [p["row"] for p in seen["ask"]] == [4]


@pytest.mark.usefixtures("chromium")
async def test_a_row_that_was_not_run_is_offered_again(app, site, home) -> None:  # noqa: F811
    saved(site)
    a, b = files(home, "2026-12-21,,INV-1,240\n2026-12-22,Holm Dental,INV-3,890\n")
    made = await app.ask("match.make", first=str(a), second=str(b))
    ran = await app.ask("table.run", flow="add-a-customer", path=made["path"], columns={"name": "Payer"}, fixed={"email": "a@example.com"})
    assert ran["rows"] == {"not run": 1, "done": 1}
    assert [p["row"] for p in (await app.ask("match.look", first=str(a), second=str(b)))["sure"]] == [1]
    result = Path(ran["result"])
    result.write_text(result.read_text(encoding="utf-8-sig").replace("Ada Park,,INV-1", "Ada Park,Ada,INV-1"), encoding="utf-8-sig")
    ran = await app.ask("table.run", flow="add-a-customer", path=str(result), columns={"name": "Payer"}, fixed={"email": "a@example.com"})
    assert ran["status"] == "done" and (await app.ask("match.look", first=str(a), second=str(b)))["before"] == 2


def test_a_payment_that_may_have_arrived_is_asked_about(home) -> None:  # noqa: F811
    a, b = files(home, "2026-12-21,Ada Park,all,840\n2026-12-22,Holm Dental,INV-3,890\n")

    def begin(*notes: tuple[int, str]) -> dict:
        _, rows, _ = runs.table_of(made)
        journal = runs.T.Journal(made, "pay")
        M.watch(made, rows, journal)
        with journal:
            for n, status in notes:
                journal.note(runs.T.Row(n, {}, key=str(n)), status)
        return M.look(a, b)
    made = Path(M.make(a, b, None, {})["path"])
    seen = begin((1, "started"), (1, "done"), (2, "started"))  # and here the computer goes off
    assert [(p["row"], p["why"]) for p in seen["ask"]] == [(1, "maybe")] and [p["row"] for p in seen["sure"]] == [2] and (seen["before"], seen["taken"]) == (0, 1)
    assert [i["number"] for i in seen["open"]] == ["INV-2", "INV-3"]
    seen = begin((2, "done"), (3, "started"), (3, "failed"))
    assert not seen["ask"] and [p["row"] for p in seen["sure"]] == [2] and (seen["before"], seen["taken"]) == (1, 2)
    again = Path(M.make(a, b, None, {})["path"])
    assert (made.name, again.name) == ("bank - matched.csv", "bank - matched 2.csv") and M.make(a, b, None, {})["path"] == str(again)


BANK = "2026-12-21,Weber,rent,240\n2026-12-22,Weber KG,rent,300\n2026-12-23,Holm Motors,INV-9,890\n"


def test_a_payer_who_can_be_two_customers_is_remembered_and_one_who_pays_for_two_is_asked(home) -> None:  # noqa: F811
    a, b = home / "bank.csv", home / "open.csv"
    a.write_text("Date,Payer,Text,Amount\n" + BANK)
    b.write_text("Invoice,Customer,Amount Due\nINV-1,Weber AG,240\nINV-2,Weber KG,240\nINV-3,Weber AG,300\nINV-4,Weber KG,300\nINV-5,Holm Motors,890\nINV-6,Holm Dental,890\n")
    assert [p["row"] for p in M.look(a, b)["ask"]] == [1, 2, 3]
    M.make(a, b, None, {"1": ["INV-1"]})
    seen = M.look(a, b)
    assert [(p["row"], p["pays"]) for p in seen["sure"]] == [(1, ["INV-1"])] and [p["row"] for p in seen["ask"]] == [2, 3], "Weber is Weber AG, and Weber KG is still asked"
    a.write_text("Date,Payer,Text,Amount\n2026-12-24,Holm Motors,december,890\n")
    assert [p["pays"] for p in M.look(a, b)["sure"]] == [["INV-5"]]
    a.write_text("Date,Payer,Text,Amount\n" + BANK)
    M.make(a, b, None, {"3": ["INV-6"]})  # once they paid for the other company
    a.write_text("Date,Payer,Text,Amount\n2026-12-24,Holm Motors,december,890\n")
    seen = M.look(a, b)
    assert not seen["sure"] and sorted(seen["ask"][0]["others"]) == [["INV-5"], ["INV-6"]]
