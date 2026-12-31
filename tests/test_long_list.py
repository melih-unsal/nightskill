"""A list with hundreds of rows, and a table where a click chooses a cell (nightskill/drivers/atspi.py)."""

from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

from nightskill.drivers import atspi
from nightskill.drivers.base import Element, resolve_selector

HEADERS = ["Maker", "Part number", "Power"]
VIEW = (20, 200, 300, 60)  # three rows of 20 pixels


class Table:
    """A Java table: it tells the place of every cell, also of one far out of view, and which cell is at a point."""

    childCount = 0

    def __init__(self, rows: list[list[str]], headers: list[str], top: int = 0, chosen: tuple[int, int] | None = None, whole: bool = False) -> None:
        self.rows, self.headers, self.top, self.chosen, self.whole = rows, headers, top, chosen, whole
        self.nRows, self.nColumns = len(rows), len(headers)
        self.parent = SimpleNamespace(getRoleName=lambda: "viewport", queryComponent=lambda: self.component(VIEW), parent=None)

    def component(self, box: tuple[int, int, int, int]) -> SimpleNamespace:
        return SimpleNamespace(getExtents=lambda _k: SimpleNamespace(x=box[0], y=box[1], width=box[2], height=box[3]), getAccessibleAtPoint=self.at)

    def at(self, x: int, y: int, _kind: int) -> SimpleNamespace:
        row = self.top + (y - VIEW[1]) // 20
        return SimpleNamespace(getIndexInParent=lambda: row * self.nColumns + (x - VIEW[0]) // 100)

    def queryComponent(self) -> SimpleNamespace:
        return self.component(VIEW)

    def queryTable(self) -> Table:
        return self

    def querySelection(self) -> Table:
        return self

    def getColumnHeader(self, c: int) -> SimpleNamespace:
        return SimpleNamespace(name=self.headers[c])

    def getAccessibleAt(self, r: int, c: int) -> SimpleNamespace:
        box = (VIEW[0] + 100 * c, VIEW[1] + 20 * (r - self.top), 100, 20)
        return SimpleNamespace(name=self.rows[r][c], queryComponent=lambda: self.component(box))

    def isRowSelected(self, r: int) -> bool:
        return self.chosen is not None and self.chosen[0] == r

    def isSelected(self, r: int, c: int) -> bool:
        return self.isRowSelected(r) and (self.whole or self.chosen[1] == c)


PARTS = [["Acme" if n % 2 else "Bolt", f"P-{n}", str(n)] for n in range(806)]


@pytest.fixture(autouse=True)
def bus(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyatspi", SimpleNamespace(DESKTOP_COORDS=0))


def test_the_rows_of_a_long_list_that_show_are_read():
    grid = atspi._table_grid_at(Table(PARTS, HEADERS, top=249))
    assert grid["rows"] == PARTS[249:252]
    assert (grid["_at"], grid["first"], grid["of"]) == ([249, 250, 251], 250, 806)


def test_a_big_sheet_is_still_no_list():
    assert atspi._table_grid_at(Table(PARTS, ["A", "B", "C"])) is None
    assert atspi._table_grid_at(Table(PARTS, ["", "", ""])) is None


def test_a_row_out_of_view_is_found_by_the_cell_only_it_has():
    drv = atspi.LinuxAtspiDriver()
    drv._long = [(Table(PARTS, HEADERS), "0.1", "Choose a part", (0, 0))]
    el, ref = drv._row_out_of_view("P-700")
    assert (el.name, ref.row) == ("Bolt P-700", 700)
    assert drv._row_out_of_view("acme p-701")[1].row == 701
    assert drv._row_out_of_view("Acme") == (None, None)  # 403 rows have it: none of them is guessed
    assert drv._row_out_of_view("P-9000") == (None, None)


ORDERS = [["Order 7", "Paid", "Open"], ["Order 8", "Open", "Open"]]


def cells(table: Table):
    grid = atspi._table_grid_at(table)
    return atspi._cell_elements(table, grid, grid["_at"], "Orders", (0, 0), (1280, 800), "0.1", VIEW)


def test_the_cells_are_controls_where_a_click_chooses_a_cell():
    table = Table(ORDERS, ["Order", "Invoice", "Delivery"], chosen=(1, 2))
    els = [e for e, _ in cells(table)]
    assert [(e.name, e.states, e.bbox) for e in els] == [
        ("Order 7, Invoice", [], (120, 200, 100, 20)), ("Order 7, Delivery", [], (220, 200, 100, 20)),
        ("Order 8, Invoice", [], (120, 220, 100, 20)), ("Order 8, Delivery", ["selected"], (220, 220, 100, 20))]
    assert resolve_selector(els, {"role": "table row", "name": "Order 7, Delivery"}) is els[1]


def test_a_table_that_chooses_whole_rows_offers_no_cells():
    assert cells(Table(ORDERS, ["Order", "Invoice", "Delivery"], chosen=(0, 0), whole=True)) == []
    assert cells(Table(ORDERS, ["Order", "Invoice", "Delivery"])) == []  # nothing is chosen yet: it does not tell


def test_a_row_is_found_by_any_cell_that_only_it_has():
    table = Table(PARTS[:4], HEADERS)
    grid = atspi._table_grid_at(table)
    els = [e for e, _ in atspi._row_elements(table, grid["rows"], grid["_at"], "Parts", (0, 0), (1280, 800), "0.1", VIEW)]
    assert resolve_selector(els, {"role": "table row", "name": "P-2"}) is els[2]
    assert resolve_selector(els, {"role": "table row", "name": "2"}) is els[2]


def test_a_cell_is_found_after_its_only_row_got_another_name():
    table = Table([["Order 7 (paid)", "Paid", "Open"]], ["Order", "Invoice", "Delivery"], chosen=(0, 1))
    els = [e for e, _ in cells(table)]
    assert resolve_selector(els, {"role": "table row", "name": "Order 7, Delivery"}) is els[1]
    two = [e for e, _ in cells(Table(ORDERS, ["Order", "Invoice", "Delivery"], chosen=(1, 2)))]
    assert resolve_selector(two, {"role": "table row", "name": "Order 9, Delivery"}) is None  # one of two is not guessed


def test_an_app_that_is_busy_is_looked_at_again(monkeypatch):
    from nightskill.drivers.base import Snapshot

    drv = atspi.LinuxAtspiDriver()
    drv.proc = SimpleNamespace(poll=lambda: None)
    looks = [Snapshot(app="x", driver="atspi"), Snapshot(app="x", driver="atspi"), Snapshot(app="x", driver="atspi", windows=["Parts"])]
    monkeypatch.setattr(drv, "_rest", lambda: None)
    monkeypatch.setattr(drv, "_snapshot_sync", lambda: looks.pop(0))
    monkeypatch.setattr(atspi.time, "sleep", lambda _: None)
    assert drv._look_sync().windows == ["Parts"]
    drv.proc = SimpleNamespace(poll=lambda: 0)  # it ended, or its launcher handed off: no second look
    looks[:] = [Snapshot(app="x", driver="atspi"), Snapshot(app="x", driver="atspi", windows=["Parts"])]
    assert drv._look_sync().windows == []


def test_a_cell_is_found_while_nothing_is_chosen_in_its_table():
    def unseen(rows, name):
        table = Table(rows, ["Order", "Invoice", "Delivery"])
        grid = atspi._table_grid_at(table)
        drv = atspi.LinuxAtspiDriver()
        drv._small = [(table, grid, grid["_at"], "0.1", "Orders", (0, 0))]
        _, ref = drv._unseen_cell(name)
        return ref and (ref.row, ref.col)

    assert unseen(ORDERS, "Order 8, Invoice") == (1, 1)
    assert unseen(ORDERS, "Order 9, Invoice") is None
    assert unseen(ORDERS[:1], "Order 9, Delivery") == (0, 2)  # the only row, under another name
    assert unseen(ORDERS, "Order 8, Price") is None and unseen(ORDERS, "Order 8") is None


def test_a_tool_says_that_it_read_a_part_of_the_list(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    monkeypatch.setattr(rt, "_warning", "")
    grid = {"columns": ["Maker", "Power"], "rows": [["A", "1"], ["B", "2"]], "first": 4, "of": 800}
    assert rt._records({"tables": [grid]}) == [{"maker": "A", "power": "1"}, {"maker": "B", "power": "2"}]
    assert "rows 4 to 5 of a list of 800" in rt._warning
    monkeypatch.setattr(rt, "_warning", "")
    rt._records({"tables": [{**grid, "of": 2}]})
    assert rt._warning == ""


def test_a_row_is_found_by_a_part_of_its_name_when_only_one_row_has_it():
    def row(name: str) -> Element:
        return Element(id=name, role="table row", name=name, attrs={"cells": f"{name}\nmaker"})

    rows = [row("40960O8000-P")]
    assert resolve_selector(rows, {"role": "table row", "name": "O8000"}) is rows[0]
    rows.append(row("20146O8000-P"))
    assert resolve_selector(rows, {"role": "table row", "name": "O8000"}) is None


def test_a_row_that_is_not_there_is_told_with_the_rows_that_are(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    tree = [{"role": "tree item", "name": n} for n in ("Pump", "Valve", "Pump")] + [{"role": "push button", "name": "Edit"}]
    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": tree})
    assert rt._others_there({"role": "tree item", "name": "Motor"}) == ". There are: 'Pump', 'Valve'"
    assert rt._others_there({"role": "push button", "name": "Motor"}) == ""
    tree += [{"role": "tree item", "name": f"Part {i}"} for i in range(30)]
    assert rt._others_there({"role": "tree item", "name": "Motor"}).endswith("and 12 more")
