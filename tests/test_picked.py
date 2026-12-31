"""The row that was clicked before a command belongs to what the command does."""
from __future__ import annotations

from typing import Any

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
