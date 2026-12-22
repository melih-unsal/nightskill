"""What a tool reads from a screen with several windows, and from a list without headers."""

from __future__ import annotations

import json

import pytest

from nightskill.runtime import ns_runtime as rt

MAIN = {"window": "Household", "columns": ["Date", "Payee"], "rows": [["1", "Rent"], ["2", "Fuel"], ["3", "Food"]]}


def item(name: str, window: str, role: str = "table cell") -> dict:
    return {"role": role, "name": name, "window": window}


@pytest.fixture()
def read(monkeypatch):
    def _read(snap: dict, source: str = "rows") -> list:
        monkeypatch.setattr(rt.time, "sleep", lambda s: None)
        monkeypatch.setattr(rt, "snapshot", lambda: snap)
        return json.loads(rt._read({"op": "read", "source": source}, {}))

    return _read


def test_a_list_that_opened_is_read_and_not_the_longer_one_behind_it(read):
    snap = {"window_title": "Currencies", "elements": [item("Rent", "Household")],
            "tables": [MAIN, {"window": "Currencies", "columns": ["Name"], "rows": [["BTC"]]}]}
    assert read(snap) == [{"name": "BTC"}]


def test_a_list_without_a_table_is_read_by_its_entries_also_before_a_table_behind_it(read):
    snap = {"window_title": "Payees", "elements": [item("Rent", "Household"), item("Allianz", "Payees")], "tables": [MAIN]}
    assert read(snap, "items") == ["Allianz"]


def test_a_window_in_front_that_lists_nothing_does_not_hide_the_table(read):
    snap = {"window_title": "Toolbox", "elements": [item("Brush", "Toolbox", "push button")], "tables": [MAIN]}
    assert [r["payee"] for r in read(snap)] == ["Rent", "Fuel", "Food"]


def test_a_table_without_headers_is_read_by_its_entries(read):
    """GIMP's layers: a table of icons and names. It was read as no rows at all."""
    snap = {"window_title": "Photo", "tables": [{"window": "Photo", "columns": ["", ""], "rows": [["", "Background"]]}],
            "elements": [item("", "Photo"), item("Background", "Photo"), item("Layer Group", "Photo")]}
    assert read(snap, "items") == ["Background", "Layer Group"]


def test_a_row_gone_from_the_list_in_front_is_noticed(monkeypatch):
    snap = {"window_title": "Currencies", "elements": [], "tables": [MAIN, {
        "window": "Currencies", "columns": ["Name"], "rows": [["BTC"]]}]}
    monkeypatch.setattr(rt, "snapshot", lambda: snap)
    assert rt.rows_now() == ("Currencies", ['{"name": "BTC"}'])


def test_a_web_page_is_read_whole(read):
    snap = {"platform": "web", "window_title": "Shop", "elements": [], "tables": [{"columns": ["Name"], "rows": [["Tea"]]}]}
    assert read(snap) == [{"name": "Tea"}]
