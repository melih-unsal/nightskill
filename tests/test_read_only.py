"""Which tools only read: the mark behind read-only mode and readOnlyHint."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from nightskill.drivers import words
from nightskill.generation import specs as S
from nightskill.runtime import ns_runtime as rt

ROOT = Path(__file__).resolve().parent.parent
READ = {"op": "read", "source": "window"}


def click(role: str, name: str) -> dict:
    return {"op": "click", "role": role, "name": name}


def key(keys: str) -> dict:
    return {"op": "key", "keys": keys}


def typed(role: str, name: str, text: str = "{text}") -> dict:
    return {"op": "type", "role": role, "name": name, "text": text}


@pytest.mark.parametrize("name,steps", [
    ("bank_list_payees", [key("Escape"), click("push button", "Payee"), READ, key("Escape")]),
    ("admin_panel_search_customers", [click("link", "Customers"), typed("textbox", ""), key("Return"), READ]),
    ("admin_panel_read_order", [click("link", "Orders"), click("link", "{order_id}"), READ]),
    ("crm_list_new_orders", [click("link", "Orders"), READ]),
    ("bank_spending_per_category", [click("menu item", "Statistics..."), {"op": "select", "role": "combo box", "name": "Range",
                                    "text": "{range}"}, click("check box", "Sort by amount"), READ, key("alt+F4")]),
    ("writer_word_count", [click("menu", "Tools"), click("menu item", "Word Count..."), READ, click("push button", "Close")]),
    ("todo_show_done", [click("checkbox", "Show completed"), READ]),
    ("crm_order_list", [click("link", "Orders"), READ]),
    ("shop_overview", [click("link", "Dashboard"), READ]),
])
def test_a_lookup_only_reads(name, steps) -> None:
    assert rt.only_reads({"name": name, "steps": steps})


@pytest.mark.parametrize("name,steps", [
    ("paint_convert_grayscale", [click("menu", "Image"), click("check menu item", "Grayscale"), READ]),
    ("paint_undo", [key("ctrl+z"), READ]),
    ("writer_insert_page_break", [click("push button", "Page Break"), READ]),
    ("writer_page_break", [click("push button", "Page Break"), READ]),
    ("writer_bold", [key("ctrl+a"), key("ctrl+b"), READ]),
    ("rocket_set_motor", [{"op": "select", "role": "combo box", "name": "Configuration", "text": "{motor}"}, READ]),
    ("rocket_motor", [{"op": "select", "role": "combo box", "name": "Configuration", "text": "{motor}"}, READ]),
    ("edit_find_replace", [typed("combo box", "Find"), typed("combo box", "Replace with"), click("push button", "Replace All"), READ]),
    ("task_list_add", [click("link", "Inbox"), READ]),
    ("mail_search_and_archive", [typed("searchbox", "Search"), READ]),
    # The name says lookup, and a step says something else.
    ("todo_check_item", [click("checkbox", "{title}"), READ]),
    ("crm_view_customer", [click("link", "{name}"), typed("textbox", "City"), click("button", "Save"), READ]),
    ("crm_view_note", [typed("textbox", "Note"), READ]),
    ("crm_open_case", [click("link", "{case}"), click("button", "Archive {case}"), READ]),
    ("calc_sort_table", [click("menu item", "Sort..."), click("push button", "OK"), READ]),
    ("crm_list_leads", [{"op": "navigate", "path": "/leads/delete/3"}, READ]),
    ("football_swap_players", [click("table row", "{first_player}"), click("table row", "{second_player}"), READ]),
    ("football_players", [click("table row", "{first_player}"), click("table row", "{second_player}"), READ]),
    ("crm_read_lead", [READ, key("alt+F4")]),  # it opened no window, so this closes the app
])
def test_a_tool_that_may_change_something_does_not(name, steps) -> None:
    assert not rt.only_reads({"name": name, "steps": steps})


def test_the_runtime_knows_the_same_words_for_searching() -> None:
    for word in ("Aratın", "Suche", "Rechercher", "搜索", "find"):
        assert bool(rt._SEARCHES.search(word)) == bool(words.SEARCH_RX.search(word))
    assert rt._SEARCHES.pattern == words.SEARCH_RX.pattern


def test_closing_the_window_it_opened_does_not_make_a_tool_destructive() -> None:
    spec = {"name": "bank_report", "description": "d", "returns": "r", "params": []}
    steps = [click("menu item", "Statistics..."), READ, key("alt+F4")]
    assert not S.annotate(S.ToolSpec.model_validate({**spec, "steps": steps})).destructive
    assert S.annotate(S.ToolSpec.model_validate({**spec, "steps": steps[1:]})).destructive


def test_an_app_learned_before_gets_the_marks_worked_out_again(tmp_path) -> None:
    app = tmp_path / "bank"
    shutil.copytree(ROOT / "outputs" / "homebank", app)
    d = app / "mcp_server"
    specs = json.loads((d / "tool_specs.json").read_text())
    for name in ("homebank_list_payees", "homebank_add_transaction"):  # both marks wrong
        specs[name]["read_only"] = not specs[name]["read_only"]
    sends = specs["homebank_list_tags"]
    sends.update(untested="reaches other people", destructive=True, destructive_why="acts for real", read_only=False)
    (d / "tool_specs.json").write_text(json.dumps(specs))
    (d / "ns_runtime.py").write_text('VERSION = "0.9.3"\n')
    assert rt.renew(d / "ns_runtime.py", Path(rt.__file__))
    after = json.loads((d / "tool_specs.json").read_text())
    assert after["homebank_list_payees"]["read_only"] and not after["homebank_add_transaction"]["read_only"]
    assert not after["homebank_list_tags"]["read_only"] and after["homebank_list_tags"]["destructive"]
    code = (d / "server.py").read_text()
    assert "@mcp.tool(annotations={'readOnlyHint': True, 'openWorldHint': False})\ndef homebank_list_payees(" in code
    assert "'destructiveHint': False})\ndef homebank_add_transaction(" in code


@pytest.mark.parametrize("app", sorted(p.parent.parent.name for p in (ROOT / "outputs").glob("*/mcp_server/tool_specs.json")))
def test_the_marks_of_the_hub_are_up_to_date(app, tmp_path) -> None:
    d = shutil.copytree(ROOT / "outputs" / app / "mcp_server", tmp_path / "s", ignore=shutil.ignore_patterns("__pycache__"))
    assert rt.mark_again(d) == []
    assert (d / "server.py").read_text() == (ROOT / "outputs" / app / "mcp_server" / "server.py").read_text()
