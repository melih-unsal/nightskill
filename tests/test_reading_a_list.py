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


def test_a_list_that_opened_empty_is_empty_and_not_the_one_behind_it(read):
    """HomeBank's Japan account has no transactions: they were read from the main window's table."""
    snap = {"window_title": "Japan account", "elements": [item("Rent", "Household")],
            "tables": [MAIN, {"window": "Japan account", "columns": ["Date", "Payee"], "rows": []}]}
    assert read(snap) == []
    # an empty table next to a list that has entries does not hide them
    snap = {"window_title": "Home", "elements": [item("Bed", "Home", "list item")],
            "tables": [{"window": "Home", "columns": ["Name"], "rows": []}]}
    assert read(snap) == ["Bed"]


def test_a_message_box_at_the_end_is_the_apps_answer_and_not_a_success(monkeypatch):
    """HomeBank's "Error" box for a payee that is there already was closed, and the call reported success."""
    box = {"window_title": "Error", "windows": ["Bank", "Error"], "messages": ["The payee already exists"], "elements": []}
    monkeypatch.setattr(rt.time, "sleep", lambda s: None)
    monkeypatch.setattr(rt, "WINDOW_WAIT", 0)
    monkeypatch.setattr(rt, "snapshot", lambda: box)
    monkeypatch.setattr(rt, "_windows", lambda: (box["windows"], "Error"))
    monkeypatch.setattr(rt, "close_opened", lambda before: True)
    spec = {"name": "bank_add_payee", "read_only": False, "destructive": False,
            "steps": [{"op": "click", "name": "Add"}, {"op": "read", "source": "rows"}, {"op": "click", "name": "Close"}]}
    with pytest.raises(rt.ToolError, match="already exists") as err:
        rt.check_done(spec, (["Bank"], "Bank"), {})
    assert not rt.app_changed(str(err.value)) and rt.self_repair({"name": "bank"}, spec, str(err.value)) == ""
    # a lookup that ends at a message was made to read it
    assert rt.check_done({**spec, "read_only": True}, (["Bank"], "Bank"), {}) is False


def test_a_page_that_still_loads_is_told(read, monkeypatch):
    """OpenStreetMap's route server took more than 12 seconds: the answer was the page without a route, and nothing said so."""
    monkeypatch.setattr(rt, "_warning", "")
    snap = {"window_title": "Map", "platform": "web", "elements": [item("From", "Map")], "messages": ["Loading..."]}
    read(snap, "page")
    assert "still says 'Loading...'" in rt._warning
    rt._warning = ""
    read({**snap, "messages": ["Saved"]}, "page")
    assert rt._warning == ""
