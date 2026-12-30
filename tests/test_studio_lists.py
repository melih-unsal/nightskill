"""Which row of one list belongs to which row of another, and that what is not sure is left to a person."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from nightskill import web_job as W
from nightskill.studio import lists as L
from nightskill.studio import match as M
from nightskill.studio import runs
from test_studio_engine import app, home, saved, site  # noqa: F401 - fixtures
from test_watch import chromium  # noqa: F401 - a fixture

ORDERS = "Order,Customer,Date,Total\n#1001,Ada Park,2026-12-01,20.00\n#1002,Bo Lee,2026-12-02,35.50\n#1003,Cem Kaya,2026-12-03,12.00\n#1004,Bo Lee,2026-12-04,80.00\n#1005,Dana Holm,2026-12-05,9.90\n#1006,Eva Moore,2026-12-06,14.00\n"
PRODUCTS = "SKU,Product name,Price\nCH-OAK-001,Oak chair L,40.00\nCH-OAK-002,Oak chair XL,45.00\nTB-PIN-003,Pine table,90.00\nLP-GLS-004,Glass lamp,25.00\nSH-STL-005,Steel shelf,60.00\n"


def files(home: Path, first: str, second: str) -> tuple[Path, Path]:  # noqa: F811
    a, b = home / "new.csv", home / "mine.csv"
    a.write_text(first, encoding="utf-8")
    b.write_text(second, encoding="utf-8")
    return a, b


def found(seen: dict) -> dict:
    """{row: what it went to, or why it is asked}"""
    return {p["row"]: seen["open"][int(p["pays"][0])]["says"][0] for p in seen["sure"]} | {p["row"]: p["why"] for p in seen["ask"]}


def test_a_number_or_a_whole_name_that_one_row_has_is_sure(home) -> None:  # noqa: F811
    a, b = files(home, "Tracking,Reference,Recipient\nT1,1001,ADA PARK\nT2,#1002,Bo Lee\nT3,,\"Kaya, Cem\"\nT4,,Dana Holm\nT5,1006,Eva Moore\nT6,1006,Eva Moore\n", ORDERS)
    seen = L.look(a, b)
    assert seen["kind"] == "lists" and seen["pairs"] == [["Reference", "Order"], ["Recipient", "Customer"]]
    assert found(seen) == {1: "#1001", 2: "#1002", 3: "#1003", 4: "#1005", 5: "#1006", 6: "#1006"}  # one order can have two parcels


def test_what_speaks_against_it_is_left_to_a_person(home) -> None:  # noqa: F811
    a, b = files(home, "Tracking,Reference,Recipient\nT1,1001,Ada Park\nT2,1002,Bo Lee\nT3,1003,Cem Kaya\nT4,1005,Dana Holm\nT5,1006,Ada Park\nT6,,Bo Lee\nT7,,Eva Moor\nT8,,Zoe Quist\nT9,7777,Eva Moore\nT1,1001,Ada Park\n", ORDERS)
    seen = L.look(a, b)
    assert found(seen) == {1: "#1001", 2: "#1002", 3: "#1003", 4: "#1005", 5: "differs", 6: "alike", 7: "near", 8: "nobody", 9: "differs", 10: "again"}
    ways = {p["row"]: [seen["open"][int(o[0])]["says"][0] for o in p["others"]] for p in seen["ask"]}
    assert ways[5][:2] == ["#1006", "#1001"] and ways[6] == ["#1002", "#1004"] and ways[7] == ["#1006"] and ways[8] == [] and ways[9] == ["#1006"]


def test_a_new_price_is_no_doubt_and_goes_beside_the_old_one(home) -> None:  # noqa: F811
    a, b = files(home, "Article,Description,Price\nCHOAK001,Oak chair L,41.00\n,chair oak XL,46.00\nTB-PIN-3,Pine table,91.00\nLP-GLS-004,Glass lamp,26.00\nLP-GLS-004,Steel shelf,61.00\n", PRODUCTS)
    seen = L.look(a, b)
    assert found(seen) == {1: "CH-OAK-001", 2: "CH-OAK-002", 3: "TB-PIN-003", 4: "LP-GLS-004", 5: "differs"}
    rows = list(csv.reader(Path(L.make(a, b, chosen={"5": ["4"]}, without=[4])["path"]).open(encoding="utf-8-sig")))
    assert rows[0] == ["SKU", "Product name", "Price (mine)", "Article", "Description", "Price"] and len(rows) == 5
    assert rows[1] == ["CH-OAK-001", "Oak chair L", "40.00", "CHOAK001", "Oak chair L", "41.00"] and rows[4] == ["SH-STL-005", "Steel shelf", "60.00", "LP-GLS-004", "Steel shelf", "61.00"]


def test_people_by_a_name_in_two_columns_an_email_or_a_phone(home) -> None:  # noqa: F811
    staff = "No,First name,Last name,E-mail,Phone\n7,Ay\u015fe,Y\u0131lmaz,ayse@x.com,+90 532 111 22 33\n8,Ali,Kaya,ali@x.com,+90 532 111 22 44\n9,Ali,Demir,demir@x.com,+90 532 111 22 55\n10,Mia,Weber,mia@x.com,+90 532 111 22 66\n"
    a, b = files(home, "Employee,Hours\n\"YILMAZ, Ay\u015fe\",160\nAli Kaya,120\nA. Demir,80\nMia Weber,100\nMia Weber,20\n", staff)
    assert found(L.look(a, b)) == {1: "Ay\u015fe", 2: "Ali", 3: "near", 4: "Mia", 5: "Mia"}
    a, b = files(home, "Name,Mail,Mobile\nA.,AYSE@X.COM,\nAli,,0532 1112244\nMia,mia@x.com,05321112255\n", staff)
    seen = L.look(a, b)
    assert [p["why"] for p in seen["ask"]] == ["differs"] and [p["row"] for p in seen["sure"]] == [1, 2]  # the third has the email of one and the phone of another


def test_a_number_inside_a_text(home) -> None:  # noqa: F811
    a, b = files(home, "Note,Hours\ndone T-2026-7 today,2\nT-2026-0008 and T-2026-0009,1\nlunch,1\n", "Ticket,Subject\nT-2026-0007,Lamp\nT-2026-0008,Desk\nT-2026-0009,Door\n")
    assert found(L.look(a, b)) == {1: "T-2026-0007", 2: "alike", 3: "nobody"}


def test_an_order_with_a_row_for_each_product_is_one_order(home) -> None:  # noqa: F811
    a, b = files(home, "Tracking,Order\nT1,1001\nT2,1002\n", "Order,Customer,Product\n1001,Ada Park,Lamp\n1001,Ada Park,Desk\n1002,Bo Lee,Door\n")
    assert found(L.look(a, b)) == {1: "1001", 2: "1002"}
    rows = list(csv.reader(Path(L.make(a, b)["path"]).open(encoding="utf-8-sig")))
    assert rows == [["Order", "Customer (mine)", "Product (mine)", "Tracking", "Order (new)"], ["1001", "Ada Park", "", "T1", "1001"], ["1002", "Bo Lee", "Door", "T2", "1002"]]


def test_two_firms_with_one_name_and_two_names_for_one(home) -> None:  # noqa: F811
    firms = "Id,Company\nC-1,Weber AG\nC-2,Weber KG\nC-3,Holm Dental Ltd\nC-4,Rossi Srl\n"
    a, b = files(home, "Company,Limit\nWeber KG,1\nWeber,2\nHolm Dental,3\nHolm Dental Ltd.,4\nRossi,5\n", firms)
    assert found(L.look(a, b)) == {1: "Weber KG", 2: "alike", 3: "Holm Dental Ltd", 4: "Holm Dental Ltd", 5: "Rossi Srl"}
    a, b = files(home, "Company,Limit\nWeber KG,1\nHolm Dental,3\nHolm Dentl,4\nRossi,5\n", firms)
    assert found(L.look(a, b))[3] == "near"
    L.make(a, b, chosen={"3": ["2"]})
    seen = L.look(a, b)
    assert found(seen)[3] == "twice"  # the name is known now, and another row says it in another way
    a.write_text("Company,Limit\nWeber KG,1\nHolm Dentl,4\n")
    seen = L.look(a, b)
    assert found(seen) == {1: "Weber KG", 2: "Holm Dental Ltd"} and seen["sure"][1]["why"] == "before"


def test_a_person_says_which_columns_say_the_same(home) -> None:  # noqa: F811
    a, b = files(home, "Colour,Who\nred,Ada\nblue,Bo\n", "Ticket,Contact\n1,Zoe\n2,Uma\n")
    assert L.look(a, b)["missing"] == ["pairs"]
    with pytest.raises(M.MatchError) as wrong:
        L.make(a, b)
    assert wrong.value.problem == "nopairs"
    b.write_text("Ticket,Contact\n1,Ada\n2,Uma\n")
    seen = L.look(a, b, {"pairs": [["Who", "Contact"]]})
    assert found(seen) == {1: "Ada", 2: "nobody"} and not L.look(a, b, {"pairs": []})["sure"]


def test_payments_are_known_by_their_columns_and_a_person_can_say_no(home) -> None:  # noqa: F811
    a, b = files(home, "Date,Payer,Text,Amount\n2026-12-21,Ada Park,INV-1,240\n", "Invoice,Customer,Amount Due\nINV-1,Ada Park,240\n")
    assert (L.look(a, b)["kind"], L.look(a, b, kind="lists")["kind"]) == ("payments", "lists")
    a, b = files(home, "Tracking,Reference,Recipient\nT1,1001,Ada Park\n", ORDERS)
    assert (L.look(a, b)["kind"], L.look(a, b)["can"]) == ("lists", False)
    a, b = files(home, "Article,Description,Price\nCH-OAK-001,Oak chair L,41.00\n", PRODUCTS)
    assert L.look(a, b)["kind"] == "lists"


def test_values_are_typed_as_they_are(home) -> None:  # noqa: F811
    a, b = files(home, "Name,Phone,Handle,Change,Bad\nAda Park,+90 532 111 22 33,@ada,-5,=HYPERLINK(1)\n", "Id,Name\n1,Ada Park\n2,Bo Lee\n")
    rows = list(csv.reader(Path(L.make(a, b)["path"]).open(encoding="utf-8-sig")))
    assert rows[1][-4:] == ["+90 532 111 22 33", "@ada", "-5", "'=HYPERLINK(1)"]


def test_no_field_takes_what_was_there_before_by_itself(home) -> None:  # noqa: F811
    def job(**inputs: str) -> W.WebJob:
        return W.WebJob("change", "", "https://shop.test/", ["await page.goto('https://shop.test/')"], inputs={n: {"label": n, "example": e} for n, e in inputs.items()}, acts=True)
    a, b = files(home, "Article,Description,New price\nCHOAK001,Oak chair L,41.00\nTB-PIN-3,Pine table,91.00\nLP-GLS-004,Glass lamp,26.00\n", PRODUCTS.replace("Price", "Sales Price"))
    table = Path(L.make(a, b)["path"])
    seen = runs.look(job(**{"Search": "SH-STL-005", "Sales Price": "61.00"}), table)
    assert seen["match"] == {} and seen["guess"] == {"Search": "SKU", "Sales Price": "New price"}
    a, b = files(home, "Description,Old,Price\nOak chair L,40.00,41.00\nGlass lamp,25.00,26.00\n", PRODUCTS)
    seen = runs.look(job(Search="Glass lamp", Price="91.00"), Path(L.make(a, b)["path"]))
    assert {**seen["guess"], **seen["match"]} == {"Search": "Product name", "Price": "Price"}
    a, b = files(home, "Employee,Hours\nAda Park,160\nBo Lee,120\n", "Id,Name,Email,Rate\n1,Ada Park,ada@x.com,20\n2,Bo Lee,bo@x.com,25\n")
    seen = runs.look(job(**{"No": "C-7", "Hours": "100"}), Path(L.make(a, files(home, a.read_text(), "Staff no,Name\nC-1,Ada Park\nC-2,Bo Lee\n")[1])["path"]))
    assert seen["guess"] | seen["match"] == {"No": "Staff no", "Hours": "Hours"}
    a, b = files(home, a.read_text(), "Id,Name,Email,Rate\n1,Ada Park,ada@x.com,20\n2,Bo Lee,bo@x.com,25\n")
    seen = runs.look(job(To="z@x.com", Hours="100", Rate="30"), Path(L.make(a, b)["path"]))
    assert {**seen["guess"], **seen["match"]} == {"Hours": "Hours", "To": "Email (mine)"}  # only the list of people has an email, and nobody asked for the old rate


@pytest.mark.usefixtures("chromium")
async def test_a_row_is_entered_once_by_each_flow(app, site, home) -> None:  # noqa: F811
    saved(site)
    a, b = files(home, "Employee,Hours\nAda Park,160\nBo Lee,120\n", "Id,Name\n1,Ada Park\n2,Bo Lee\n")
    q = {"first": str(a), "second": str(b), "flow": "add-a-customer"}
    made = await app.ask("match.make", **q, chosen={}, without=[2])
    ran = await app.ask("table.run", flow="add-a-customer", path=made["path"], columns={"name": "Name"}, fixed={"email": "a@example.com"})
    assert ran["status"] == "done", ran
    seen = await app.ask("match.look", **q)
    assert seen["before"] == 1 and [p["row"] for p in seen["sure"]] == [2]
    assert len((await app.ask("match.look", **q, again=True))["sure"]) == len((await app.ask("match.look", **{**q, "flow": "another"}))["sure"]) == 2
    assert (await app.ask("match.make", **q, again=True))["rows"] == 2


def test_a_row_that_may_have_arrived_is_asked_about(home) -> None:  # noqa: F811
    a, b = files(home, "Employee,Hours\nAda Park,160\nBo Lee,120\n", "Id,Name\n1,Ada Park\n2,Bo Lee\n")
    made = Path(L.make(a, b)["path"])
    _, rows, _ = runs.table_of(made)
    journal = runs.T.Journal(made, "hours")
    M.watch(made, rows, journal, "hours")
    with journal:
        journal.note(runs.T.Row(1, {}, key="1"), "started")  # and here the computer goes off
    seen = L.look(a, b, flow="hours")
    assert found(seen)[1] == "maybe" and [p["row"] for p in seen["sure"]] == [2]


def test_a_name_that_was_two_people_is_asked(home) -> None:  # noqa: F811
    people = "No,Name\n1,Maria Holm\n2,Martin Holm\n3,Ada Park\n"
    a, b = files(home, "Employee,Hours\nM. Holm,10\nAda Park,20\n", people)
    L.make(a, b, chosen={"1": ["0"]}, flow="x")
    a.write_text("Employee,Hours\nM. Holm,11\nAda Park,20\n")
    assert [p["row"] for p in L.look(a, b)["sure"]] == [1, 2]
    L.make(a, b, chosen={}, flow="x", without=[1])
    names = L.Names(a)
    names.learn("Employee", "holm m", "Martin Holm", [])
    names.keep()
    seen = L.look(a, b)
    assert [p["row"] for p in seen["sure"]] == [2] and sorted(seen["ask"][0]["others"]) == [["0"], ["1"]]


def test_what_a_row_changes_is_shown_for_every_choice(home) -> None:  # noqa: F811
    shop = PRODUCTS.replace("Price", "Cost price,Sales price,Weight").replace("40.00", "21.00,40.00,4").replace("45.00", "22.00,45.00,5").replace("90.00", "50.00,90.00,9").replace("25.00", "11.00,25.00,2").replace("60.00", "30.00,60.00,8")
    a, b = files(home, "Article,Description,Old price,New price\nCH-OAK-001,Oak chair L,\"40,00\",\"41,50\"\nTB-PIN-003,Pine table,\"90,00\",\"95,00\"\n,Glas lamp,\"25,00\",\"26,00\"\n", shop)
    seen = L.look(a, b)
    assert seen["changes"] == ["New price"], "not the old one, and not what it costs me"
    assert [list(p["news"]) for p in seen["sure"] + seen["ask"]] == [[("41,50", 41.5)], [("95,00", 95.0)], [("26,00", 26.0)]] and list(seen["open"][3]["was"]) == [("25.00", 25.0)]
    a, b = files(home, "Tracking,Order\nT1,1001\nT2,1002\n", ORDERS)
    seen = L.look(a, b)
    assert seen["changes"] == [] and list(seen["sure"][0]["news"]) == []


def test_a_price_that_jumps_is_asked_about(home) -> None:  # noqa: F811
    a, b = files(home, "Article,Price\nCH-OAK-001,410.00\nCH-OAK-002,46.00\nTB-PIN-003,54.00\nLP-GLS-004,34.99\n", PRODUCTS)
    seen = L.look(a, b)
    assert seen["jump"] == 40 and seen["watched"] == ["Price"] and found(seen) == {1: "jump", 2: "CH-OAK-002", 3: "jump", 4: "LP-GLS-004"}
    one = seen["ask"][0]
    assert one["differs"] == ["Price"] and one["others"] == [["0"]] and list(one["news"]) == [("410.00", 410.0)]
    pairs = {"pairs": seen["pairs"]}
    assert len(L.look(a, b, pairs | {"jump": 0})["ask"]) == 0 and found(L.look(a, b, pairs | {"jump": 2}))[2] == "jump"
    made = Path(L.make(a, b, pairs | {"jump": 20}, {"1": ["0"]}, flow="price")["path"])
    assert [r["Price"] for r in runs.table_of(made)[1]] == ["410.00", "46.00"] and M.origin(made)["used"]["jump"] == 20


def test_a_stock_goes_up_and_down(home) -> None:  # noqa: F811
    a, b = files(home, "SKU,Stock\nCH-OAK-001,100\nTB-PIN-003,2\n", "SKU,Product name,Stock\nCH-OAK-001,Oak chair L,4\nTB-PIN-003,Pine table,0\n")
    seen = L.look(a, b)
    assert (seen["jump"], seen["watched"], len(seen["sure"])) == (0, ["Stock"], 2)
    assert found(L.look(a, b, {"pairs": seen["pairs"], "jump": 100})) == {1: "jump", 2: "TB-PIN-003"}, "from nothing there is no per cent"


def test_a_name_counts_for_the_list_that_it_was_said_for(home) -> None:  # noqa: F811
    _, b = files(home, "", PRODUCTS)

    def of(name: str, column: str = "Description", price: str = "26.00") -> tuple[Path, dict]:
        a = home / name
        a.write_text(f"{column},Price\nLamp big,{price}\nPine table,91.00\n")
        return a, L.look(a, b)
    a, seen = of("Acme prices December 2026.csv")
    assert found(seen) == {1: "nobody", 2: "Pine table"}
    L.make(a, b, chosen={"1": ["3"]})
    _, seen = of("Acme prices January 2027 (1).csv", price="27.00")
    one = seen["sure"][0]
    assert one["row"] == 1 and one["why"] == "before" and one["pays"] == ["3"]
    assert one["learned"]["list"] == "Acme prices December 2026.csv" and one["learned"]["row"] == "Lamp big, 26.00" and one["learned"]["at"][:2] == "20"
    for other in (of("Globex prices January 2027.csv"), of("Acme prices December 2026.csv", "Packaging")):
        one = other[1]["ask"][0]
        assert one["row"] == 1 and one["why"] == "elsewhere" and one["others"][0] == ["3"] and one["learned"]["row"] == "Lamp big, 26.00", "told, and not done"
    a, seen = of("Globex prices January 2027.csv")
    L.make(a, b, chosen={"1": ["4"]})
    assert found(of("Globex prices.csv", price="61.00")[1])[1] == "Steel shelf" and found(of("Acme prices.csv")[1])[1] == "Glass lamp", "two suppliers, two meanings"
    L.forget(a, one["learned"]["name"], of("Acme prices.csv")[1]["sure"][0]["learned"]["of"])
    assert of("Acme prices.csv")[1]["ask"][0]["why"] == "elsewhere" and found(of("Globex prices.csv", price="61.00")[1])[1] == "Steel shelf"


def test_names_from_before_still_count_for_every_list(home) -> None:  # noqa: F811
    a, b = files(home, "Description,Price\nLamp big,26.00\nPine table,91.00\n", PRODUCTS)
    M.home.write(M._folder() / "names.json", M.json.dumps({"big lamp": ["Glass lamp"]}))
    one = L.look(a, b)["sure"][0]
    assert one["why"] == "before" and one["pays"] == ["3"] and one["learned"] == {"to": "Glass lamp", "of": "", "name": "big lamp"}
    L.forget(a, "big lamp", "")
    assert [p["row"] for p in L.look(a, b)["sure"]] == [2]
