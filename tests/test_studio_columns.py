"""Which column of a table goes to which input, as the app suggests it."""

from __future__ import annotations

import pytest

from nightskill import web_job as W
from nightskill.studio import columns as C
from nightskill.studio import runs as R


def _match(tmp_path, monkeypatch, head: str, *labels: str) -> dict[str, str]:
    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path / "data"))
    table = tmp_path / "t.csv"
    table.write_text(head + "\n" + ",".join("x" for _ in head.split(",")) + "\n")
    names = [f"in{n}" for n in range(len(labels))]
    job = W.WebJob(name="t", site="a.test", steps=['await page.goto("http://a.test");'], inputs={n: {"label": text} for n, text in zip(names, labels)}, reads=[], answer="", description="")
    return {job.inputs[n]["label"]: c for n, c in R.look(job, table)["match"].items()}


def test_a_unit_or_a_format_in_brackets_does_not_hide_the_column(tmp_path, monkeypatch) -> None:
    assert _match(tmp_path, monkeypatch, "Date,Amount,Note", "Date (YYYY-MM-DD)", "Amount (USD)", "Note") == {
        "Date (YYYY-MM-DD)": "Date", "Amount (USD)": "Amount", "Note": "Note"}
    assert _match(tmp_path, monkeypatch, "Weight (kg),Name", "Weight", "Name") == {"Weight": "Weight (kg)", "Name": "Name"}


def test_two_that_could_be_meant_are_left_to_the_person(tmp_path, monkeypatch) -> None:
    assert _match(tmp_path, monkeypatch, "Price (EUR),Price (USD)", "Price") == {}
    assert _match(tmp_path, monkeypatch, "Price", "Price (EUR)", "Price (USD)") == {}
    assert _match(tmp_path, monkeypatch, "Price,Price (USD)", "Price", "Price (USD)") == {"Price": "Price", "Price (USD)": "Price (USD)"}


HANDOVER = {"search": ("Search", "Blue Mesa Foods: Cold storage shelving"), "who": ("Salesperson", "Priya Nair"), "day": ("Due Date", "01/05/2027"), "what": ("Summary", "Go through the open questions")}


def _job(inputs: dict[str, tuple[str, str]]) -> W.WebJob:
    return W.WebJob(name="t", site="a.test", steps=['await page.goto("http://a.test");'], inputs={n: {"label": a, "example": e} for n, (a, e) in inputs.items()}, reads=[], answer="", description="")


@pytest.fixture
def look(tmp_path, monkeypatch):
    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path / "data"))

    def look(text: str, inputs: dict[str, tuple[str, str]] = HANDOVER) -> tuple[dict[str, str], dict[str, str]]:
        table = tmp_path / "t.csv"
        table.write_text(text, encoding="utf-8")
        seen = R.look(_job(inputs), table)
        return seen["match"], seen["guess"]
    return look


def test_a_guess_comes_from_the_values_that_were_typed(look) -> None:
    rows = "Harbor Logistics,Marcus Webb,08.01.2027,Send the price list\nAlder Clinics,Priya Nair,21.01.2027,Call again\n"
    assert look("Kunde,Zust\u00e4ndig,F\u00e4llig,Aufgabe\n" + rows) == ({}, {"who": "Zust\u00e4ndig", "day": "F\u00e4llig"})  # two texts are left, so nobody can tell
    assert look("Deal,Salesperson,Due date,Summary\n" + rows) == ({"who": "Salesperson", "day": "Due date", "what": "Summary"}, {"search": "Deal"})


def test_a_guess_is_not_made_when_two_could_be_meant(look) -> None:
    assert look("Start,End\n2027-01-04,2027-01-05\n", {"day": ("Due", "2027-01-08")}) == ({}, {})
    assert look("Owner,Helper\nPriya Nair,Priya Nair\n", {"who": ("Salesperson", "Priya Nair")}) == ({}, {})
    assert look("Amount\n12\n", {"who": ("Salesperson", "Priya Nair")}) == ({}, {})  # the last one left, but it holds something else
    assert look("Nr\n12\n", {"n": ("Amount", "12"), "m": ("Pieces", "3")}) == ({}, {})


def test_what_you_chose_is_kept_for_the_next_table_until_the_flow_is_gone(look) -> None:
    text = "Deal,Old deal,Salesperson,Due date,Summary\nA,B,C,2027-01-04,D\n"
    assert "search" not in look(text)[0] and "search" not in look(text)[1]
    C.remember(_job(HANDOVER), {"search": "Deal", "who": "Old deal", "gone": "Summary"})
    assert look(text)[0] == {"search": "Deal", "who": "Old deal", "day": "Due date", "what": "Summary"}
    assert look(text.replace("Deal,Old deal", "Name,Old name"))[0]["who"] == "Salesperson"  # a table without that column
    C.gone("t")
    assert "search" not in look(text)[0]


@pytest.mark.parametrize("text, what", [("ada@example.com", "email"), ("https://a.test/x", "link"), ("2027-01-05", "date"), ("5.1.27", "date"), ("5 Jan 2027", "date"), ("Jan 5, 2027", "date"),
                                        ("+90 532 000 00 00", "phone"), ("$ 41,200.00", "number"), ("12", "number"), ("12 %", "number"), ("40 units", "text"), ("Ada", "text"), (" ", "")])
def test_what_a_value_is(text, what) -> None:
    assert C.kind(text) == what


ORDERS = [["Müşteri Adı", "Telefon", "Boyut", "Mantar", "Saat", "Not", "Not"], ["Şükrü Öz", "0532 000 00 01", "large", "evet", "18:30", "Kapıyı çalma; bekle", ""],
          ["Işıl Çağ", "0532 000 00 02", "Small", "", "19:00", "", ""]]


@pytest.mark.parametrize("encoding", ["cp1254", "utf-8", "utf-8-sig", "utf-16"])
def test_a_csv_from_excel_is_read_without_asking_how_it_was_saved(tmp_path, encoding) -> None:
    import csv
    import io

    text = io.StringIO()
    csv.writer(text, delimiter=";", lineterminator="\r\n").writerows([["Haftanın siparişleri"], [], *ORDERS])
    (table := tmp_path / "t.csv").write_bytes(text.getvalue().encode(encoding))
    names, rows = R.T.read_table(table, guess=True)
    assert names == [*ORDERS[0][:-1], "Not (2)"] and [list(r.values()) for r in rows] == ORDERS[1:]


def test_an_excel_file_with_a_title_over_the_table(tmp_path) -> None:
    import datetime

    import openpyxl

    book = openpyxl.Workbook()
    for row in (["Orders of this week"], [], ["Name", "Box", "Time"], ["Bo", True, datetime.time(18, 45)], ["Cy", False, datetime.time(9, 5, 10)]):
        book.active.append(row)
    book.save(tmp_path / "t.xlsx")
    assert R.T.read_table(tmp_path / "t.xlsx", guess=True) == (["Name", "Box", "Time"], [{"Name": "Bo", "Box": "True", "Time": "18:45"}, {"Name": "Cy", "Box": "False", "Time": "09:05:10"}])
    (tmp_path / "old.xls").write_bytes(b"x")
    (tmp_path / "bad.xlsx").write_bytes(b"x")
    for name, problem in (("old.xls", "oldexcel"), ("bad.xlsx", "unreadable"), ("gone.csv", "nofile")):
        with pytest.raises(R.T.TableError) as said:
            R.T.read_table(tmp_path / name, guess=True)
        assert said.value.problem == problem


def test_choices_boxes_and_times_find_their_column_in_another_language() -> None:
    job = _job({"who": ("Customer name", "Ada Park"), "size": ("Pizza Size", "Medium"), "onion": ("Onion", "yes"), "at": ("Preferred delivery time", "12:30")})
    job.inputs["size"]["options"] = ["Small", "Medium", "Large"]
    rows = [dict(zip(ORDERS[0], r)) for r in ORDERS[1:]]
    assert C.guess(job, ORDERS[0], rows, {}) == {"who": "Müşteri Adı", "size": "Boyut", "onion": "Mantar", "at": "Saat"}
    job.steps.append('await page.getByRole("checkbox", { name: "Onion" }).setChecked("<<onion>>");')
    ready = R.T.prepare(R.T_tool(job, False), rows, {"who": "Müşteri Adı", "size": "Boyut", "onion": "Mantar", "at": "Saat"}, {})
    assert [r.problem for r in ready] == ["", ""], "an empty cell is a box without a tick"


def test_a_column_is_found_by_what_its_name_says_in_two_languages() -> None:
    job = _job({"who": ("Customer name", "Ada Park"), "phone": ("Telephone", "555 0101"), "mail": ("E-mail address", "ada@example.com"), "note": ("Delivery instructions", "Ring twice")})
    names = ["Not", "E-posta", "Telefon No", "Müşteri Adı"]
    assert C.guess(job, names, [{"Not": "", "E-posta": "", "Telefon No": "0532 000 00 01", "Müşteri Adı": "Şükrü Öz"}], {}) == {"who": "Müşteri Adı", "phone": "Telefon No", "mail": "E-posta", "note": "Not"}
    person = _job({"first": ("First Name", "Nina"), "last": ("Last Name", "Berg"), "zip": ("Zip/Postal Code", "10115")})
    assert C.guess(person, ["Ad", "Soyad", "Posta Kodu"], [{"Ad": "Ay\u015fe", "Soyad": "\u00c7a\u011f", "Posta Kodu": "34710"}], {}) == {"first": "Ad", "last": "Soyad", "zip": "Posta Kodu"}
    assert C.guess(person, ["Nachname", "Vorname"], [{"Nachname": "Muster", "Vorname": "Max"}], {}) == {"first": "Vorname", "last": "Nachname"}
    assert C.guess(person, ["Ad Soyad"], [{"Ad Soyad": "Ay\u015fe \u00c7a\u011f"}], {}) == {}, "one column with both"
    two = _job({"phone": ("Telephone", "555 0101")})
    assert C.guess(two, ["Home phone", "Work phone"], [{"Home phone": "555 0102", "Work phone": "555 0103"}], {}) == {}, "two that could be meant"


def test_empty_cells_are_counted_before_anything_runs(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path / "data"))
    (tmp_path / "t.csv").write_text("Name,Note,Mail\nAda,,a@x.test\nBo,,\n")
    assert R.look(_job({"name": ("Name", "Cy")}), tmp_path / "t.csv")["empty"] == {"Note": 2, "Mail": 1}


@pytest.mark.parametrize("end", ["\r\n", "\n", "\r", "\r \n"])
def test_a_csv_with_any_line_ends(tmp_path, end) -> None:
    path = tmp_path / "people.csv"
    path.write_bytes(end.join(["Name;Note", 'Ada;"two\nlines"', "Bo;x"]).encode())
    assert R.T.read_table(path, guess=True) == (["Name", "Note"], [{"Name": "Ada", "Note": "two\nlines"}, {"Name": "Bo", "Note": "x"}])
    path.write_bytes(b"Name;Note\r\n" + b"a" * 200_000 + b";x\r\n")
    with pytest.raises(R.T.TableError) as refused:
        R.T.read_table(path, guess=True)
    assert refused.value.problem == "notable"


def test_a_name_in_two_columns_goes_into_one_field(look, tmp_path) -> None:
    """A table from Excel has a column for each, and the site one field for both."""
    rows = "Ay\u015fe,Y\u0131lmaz,ayse@example.com\nCan,,can@example.com\n"
    person = {"name": ("Ad soyad", "Zeynep Kaya"), "mail": ("E-posta", "zeynep@example.com")}
    assert look("Ad,Soyad,E-posta\n" + rows, person) == ({"mail": "E-posta"}, {"name": "Ad + Soyad"})
    assert R.look(_job(person), tmp_path / "t.csv")["joined"] == ["Ad + Soyad"]
    assert [r.params["name"] for r in R.plan(_job(person), tmp_path / "t.csv", {"name": "Ad + Soyad", "mail": "E-posta"}, {})[2]] == ["Ay\u015fe Y\u0131lmaz", "Can"]
    english = {"name": ("Name", "Ada Park"), "mail": ("Email", "ada@example.com")}
    assert look("Name,Surname,Email\n" + rows, english) == ({"mail": "Email"}, {"name": "Name + Surname"}), "the first name alone would be wrong"
    C.remember(_job(english), {"name": "Name", "mail": "Email"})
    assert look("Name,Surname,Email\n" + rows, english) == ({"name": "Name", "mail": "Email"}, {}), "what you chose is kept"
    C.remember(_job(english), {"name": "Name + Surname", "mail": "Email"})
    assert look("Name,Surname,Email\n" + rows, english) == ({"name": "Name + Surname", "mail": "Email"}, {})
    C.gone("t")
    assert look("Name,Surname,Email\n" + rows, {"name": ("Name", "Ada"), "last": ("Surname", "Park")}) == ({"name": "Name", "last": "Surname"}, {}), "two fields take two columns"


def test_a_code_goes_to_the_field_that_was_taught_with_one_of_the_same_form() -> None:
    names, rows = ["Invoice", "Customer", "Order"], [{"Invoice": "INV/2026/00032", "Customer": "Ada Park", "Order": "SO-12"}, {"Invoice": "INV/2026/00033", "Customer": "Bo Lee", "Order": "SO-13"}]
    assert C.guess(_job({"search": ("Search", "INV/2026/00007"), "note": ("Memo", "Thank you")}), names, rows, {}) == {"search": "Invoice"}
