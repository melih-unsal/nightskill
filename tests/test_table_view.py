"""Where a row of a desktop table is clicked: only on what can be seen of it (nightskill/drivers/atspi.py)."""

from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

from nightskill.drivers import atspi


class Node:
    def __init__(self, role: str, x: int, y: int, w: int, h: int, parent: Node | None = None, cells: list[Node] | None = None) -> None:
        self.role, self.box, self.parent, self.cells = role, SimpleNamespace(x=x, y=y, width=w, height=h), parent, cells or []
        self.nColumns = len(self.cells)

    def getRoleName(self) -> str:
        return self.role

    def queryComponent(self) -> Node:
        return self

    def queryTable(self) -> Node:
        return self

    def getExtents(self, _kind: int) -> SimpleNamespace:
        return self.box

    def getAccessibleAt(self, _row: int, col: int) -> Node:
        return self.cells[col]


@pytest.fixture(autouse=True)
def bus(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyatspi", SimpleNamespace(DESKTOP_COORDS=0))


def squad(row_y: int = 575) -> Node:
    """The table of a tab that is wider than the left half of its window (Bygfoot's squad)."""
    frame = Node("frame", 0, 0, 1280, 800)
    split = Node("split pane", 9, 118, 1262, 676, frame)
    scroll = Node("scroll pane", 11, 120, 466, 672, split)
    view = Node("viewport", 12, 121, 464, 670, scroll)
    tabs = Node("page tab list", 12, 121, 636, 670, view)
    tab = Node("page tab", 32, 124, 69, 30, tabs)
    cells = [Node("table cell", x, row_y, w, 21) for x, w in ((14, 25), (43, 155), (429, 26), (613, 33))]
    return Node("table", 12, 158, 636, 633, tab, cells)


def test_a_row_is_clicked_in_the_part_of_its_table_that_shows() -> None:
    table = squad()
    assert atspi._view(table) == (12, 121, 464, 670)
    assert atspi._RowRef(table, 0).box() == (429, 575, 26, 21)  # not at 613: that is the other half of the window


def test_a_row_below_the_view_has_no_place() -> None:
    assert atspi._RowRef(squad(row_y=900), 0).box() is None


def test_a_table_in_nothing_that_scrolls_shows_all_its_cells() -> None:
    table = squad()
    table.parent = Node("panel", 0, 0, 1280, 800, Node("frame", 0, 0, 1280, 800))
    assert atspi._view(table) == ()
    assert atspi._RowRef(table, 0).box() == (613, 575, 33, 21)
