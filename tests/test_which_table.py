"""An app that shows several tables at once: a tool reads the one it is about."""

from __future__ import annotations

import pytest

from nightskill.agents.graph_store import kept_controls
from nightskill.drivers.base import Element
from nightskill.generation.pipeline import describe_tables, diagnose, steady_text
from nightskill.generation.specs import ArgValue, Step, TestCase, ToolSpec, fix_roles, fix_row_names, fix_table_reads, grounding_problem
from nightskill.runtime import ns_runtime as rt

SQUAD = {"columns": ["", "Name", "Pos", "Status"], "rows": [["1", "Ada Lopez", "G", "OK"], ["2", "Bo Chen", "D", "OK"],
                                                          ["3", "Cy Dahl", "M", "OK"]]}
MARKET = {"columns": ["", "Name", "Pos", "Team"], "rows": [["1", "Dee Eks", "F", "Rovers"]]}


def spec(steps: list[Step], expect: str = "Dee Eks") -> ToolSpec:
    return ToolSpec(name="t", description="d", returns="r", steps=steps, evidence=[1], confidence=0.9,
                    tests=[TestCase(args=[], expect_contains=expect)])


def test_rows_are_read_from_the_table_that_has_the_column():
    snap = {"platform": "linux", "tables": [SQUAD, MARKET]}
    assert [r["name"] for r in rt._records(snap)] == ["Ada Lopez", "Bo Chen", "Cy Dahl"]
    assert rt._records(snap, "team") == [{"name": "Dee Eks", "pos": "F", "team": "Rovers"}]
    with pytest.raises(Exception, match="no table with a column 'Wage'"):
        rt._records(snap, "Wage")


def test_the_test_of_a_tool_says_which_table_it_reads():
    screens = [[SQUAD, MARKET], [SQUAD]]
    market = spec([Step(op="read", source="rows")])
    fix_table_reads(market, screens)
    assert market.steps[-1].name == "Team"
    squad = spec([Step(op="read", source="rows")], "Bo Chen")
    fix_table_reads(squad, screens)
    assert squad.steps[-1].name is None
    invented = spec([Step(op="read", source="rows", name="Transfer list")], "Bo Chen")
    fix_table_reads(invented, screens)
    assert invented.steps[-1].name is None


def test_codegen_is_told_the_tables_of_a_screen_with_several():
    assert describe_tables([SQUAD]) == ""
    text = describe_tables([MARKET, SQUAD])
    assert text.index("Status") < text.index("Team") and "3 rows" in text


def test_ok_is_the_button_and_not_a_cell_that_says_ok():
    seen = {"push button": {"OK"}, "table cell": {"OK", "Open item"}}
    t = spec([Step(op="click", role="table cell", name="OK"), Step(op="click", role="table cell", name="Open item")])
    fix_roles(t, seen)
    assert [s.role for s in t.steps] == ["push button", "table cell"]
    t = spec([Step(op="click", role="button", name="OK")])
    fix_roles(t, seen)
    assert t.steps[0].role == "push button"


def test_a_row_may_be_named_by_any_of_its_cells():
    t = spec([Step(op="click", role="table row", name="{player}")])
    t.tests[0].args = [ArgValue(name="player", value="Bo Chen")]
    assert grounding_problem(t, {"table row": {"2 Bo Chen D"}}) is None
    t.tests[0].args = [ArgValue(name="player", value="Chen B")]
    assert "no table row with that name" in grounding_problem(t, {"table row": {"2 Bo Chen D"}})


def test_a_test_names_a_row_by_its_name_and_not_by_its_place():
    def swap(value: str) -> ToolSpec:
        t = spec([Step(op="click", role="table row", name="{player}")])
        t.tests[0].args = [ArgValue(name="player", value=value)]
        return t

    t = swap("2 Bo Chen")
    fix_row_names(t, [[SQUAD]])
    assert t.tests[0].args[0].value == "Bo Chen"
    orders = {"columns": ["No", "Customer"], "rows": [["2", "Bo Chen"]]}  # a number with a name is not a place
    t = swap("2 Bo Chen")
    fix_row_names(t, [[orders]])
    assert t.tests[0].args[0].value == "2 Bo Chen"


def test_the_buttons_of_a_dialog_are_kept_when_a_long_table_is_behind_it():
    els = [Element(id=f"e{n}", role="table cell", name=f"cell {n}") for n in range(200)]
    els += [Element(id="e200", role="spin button", name=""), Element(id="e201", role="push button", name="OK")]
    kept = kept_controls(els)
    assert len(kept) == 150 and "'OK'" in kept[-1] and "spin button" in kept[-2]
    assert len(kept_controls(els[195:])) == 7


def test_a_field_without_a_name_is_not_given_one():
    t = spec([Step(op="type", role="spin button", name="Structure", text="433")])
    assert grounding_problem(t, {"spin button": {""}}) is None and t.steps[0].name == ""
    t = spec([Step(op="type", role="spin button", name="Structure", text="433")])
    assert "never saw" in str(grounding_problem(t, {"spin button": {"", "Width"}}))
    assert "leave the name empty" in str(grounding_problem(t, {"spin button": {"", "Width"}}))


def test_what_two_different_answers_have_in_common():
    one = 'AssertionError: got "Season | 1 | Week | 10 | Cup\\nYour next opponent | Rovers"\nassert False'
    two = 'AssertionError: got "Season | 1 | Week | 11 | League\\nYour next opponent | United"\nassert False'
    assert steady_text(one, two) == "'Season', 'Week', 'Your next opponent'"
    assert steady_text(one, two, ["Begin a new week (Space)"]) == "'Season', 'Your next opponent'"
    assert steady_text(one, one) == "" and steady_text("", two) == "" and steady_text(one, "ToolError: no") == ""


def test_a_tool_closes_the_menu_it_only_read():
    path = [{"op": "click", "role": "menu", "name": "Team"}, {"op": "click", "role": "menu", "name": "Boost"}]
    assert rt._leaves_menu([*path, {"op": "read", "role": "radio menu item", "name": "On", "source": "state"}])
    assert not rt._leaves_menu([*path, {"op": "key", "keys": "Escape"}, {"op": "read", "source": "texts"}])
    assert not rt._leaves_menu([{"op": "click", "role": "push button", "name": "OK"}])


def test_a_fix_is_told_where_the_effect_showed():
    ran = {"steps": [{"n": 1, "step": "click OK", "ran": True}], "seen": [], "error": "", "changed": "9: CPos M -> F"}
    assert "9: CPos M -> F" in diagnose([ran]) and "Read the place" in diagnose([ran])
    assert "screen changed" not in diagnose([{**ran, "changed": "nothing on the screen is different"}])
    assert "screen changed" not in diagnose([{**ran, "error": "click failed"}])
