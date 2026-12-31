"""An app that shows several tables at once: a tool reads the one it is about."""

from __future__ import annotations

import pytest

from nightskill.generation.pipeline import describe_tables
from nightskill.generation.specs import ArgValue, Step, TestCase, ToolSpec, fix_roles, fix_table_reads, grounding_problem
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
