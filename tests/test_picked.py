"""The row that was clicked before a command belongs to what the command does."""
from __future__ import annotations

from typing import Any

from nightskill.agents.catalog import on_its_tab
from nightskill.agents.subagent import picked_after, works_on


def click(role: str, name: str, **more: Any) -> dict[str, Any]:
    return {"kind": "click", "selector": {"role": role, "name": name}, **more}


ANN = {"role": "table row", "name": "9 Ann Lee"}


def test_a_click_on_a_row_picks_it_until_something_else_is_picked() -> None:
    assert picked_after(None, click("table row", "9 Ann Lee")) == ANN
    assert picked_after(ANN, click("menu", "Player")) == ANN  # the command is in a menu
    assert picked_after(ANN, {"kind": "key", "keys": "Delete"}) == ANN
    assert picked_after(ANN, click("table row", "17 Bob Ray")) == {"role": "table row", "name": "17 Bob Ray"}
    assert picked_after(ANN, click("page tab", "Finances")) is None


def test_an_action_works_on_the_row_when_its_effect_names_it() -> None:
    swap = "in the table [Name | Pos] 'Ann Lee' (row 9) and 'Bob Ray' (row 17) changed places"
    assert works_on(ANN, click("table row", "17 Bob Ray"), swap)
    assert works_on(ANN, click("menu item", "Put on list"), "in the table [Name | St] 1 row changed, row 9 'Ann Lee': St '' -> 'T'")
    assert not works_on(ANN, click("menu item", "Next week"), "display/text: 'Week 1' -> 'Week 2'")
    assert not works_on(ANN, click("table row", "9 Ann Lee"), swap)  # the row itself
    assert not works_on(ANN, click("menu", "Player"), "showed 'Ann Lee'")


def screen(tab: str, *rows: str) -> dict[str, Any]:
    tabs = [f"e{i} page tab '{t}'" + (" [selected]" if t == tab else "") for i, t in enumerate(("Player list 1", "Player list 2"))]
    return {"elements": [tabs[0], *(f"e9 table row '{r}'" for r in rows if tab == "Player list 1"), tabs[1],
                         *(f"e9 table row '{r}'" for r in rows if tab == "Player list 2")]}


def test_the_route_to_a_row_opens_the_tab_the_row_was_on() -> None:
    first = {"op": "click", "role": "table row", "name": "9 Ann Lee"}
    second = {"op": "click", "role": "table row", "name": "17 Bob Ray"}
    route = on_its_tab([first, second], screen("Player list 1", "9 Ann Lee", "17 Bob Ray"))
    assert route == [{"op": "click", "role": "page tab", "name": "Player list 1"}, first, second]
    assert on_its_tab(route, screen("Player list 1", "9 Ann Lee")) == route  # it is there already
    menu = [{"op": "click", "role": "menu", "name": "Team"}]
    assert on_its_tab(menu, screen("Player list 1", "9 Ann Lee")) == menu  # no row in it
    alone = {"elements": ["e1 page tab 'Players' [selected]", "e2 table row '9 Ann Lee'"]}
    assert on_its_tab([first], alone) == [first]  # no other tab it could be on


def test_a_tool_that_left_the_tab_out_gets_it_back() -> None:
    from nightskill.generation.pipeline import open_its_tab
    from nightskill.generation.specs import Step, ToolSpec

    tool = ToolSpec(name="swap", description="d", params=[], returns="text", evidence=[1], capability=1, tests=[], steps=[
        Step(op="click", role="table row", name="{one}"), Step(op="click", role="table row", name="{two}")])
    caps = [{"id": 1, "path": [{"op": "click", "role": "page tab", "name": "Player list 1"}, {"op": "click", "role": "table row", "name": "9 Ann Lee"}]}]
    open_its_tab(tool, caps)
    open_its_tab(tool, caps)
    assert [(s.role, s.name) for s in tool.steps] == [("page tab", "Player list 1"), ("table row", "{one}"), ("table row", "{two}")]
