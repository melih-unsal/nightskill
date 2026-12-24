"""A click that only brings the keyboard to a list works on a list with other rows than the lesson's."""

from typing import Any

import pytest

from nightskill.runtime import ns_runtime as rt

STEP = {"op": "click", "role": "table row", "name": "Simulation 1", "any_row": True}
ROWS = [{"id": 4, "role": "table row", "name": ""}, {"id": 5, "role": "table row", "name": "1 | Windy day"},
        {"id": 6, "role": "table row", "name": "2 | Calm day"}]


def run(monkeypatch: pytest.MonkeyPatch, there: bool, rows: list[dict[str, Any]], error: str = "element not found") -> list[Any]:
    done: list[Any] = []

    def act(action: dict[str, Any], wait: float | None = None) -> dict[str, Any]:
        if "selector" in action and not there:
            raise rt.ToolError(error)
        done.append(action.get("element_id") or action["selector"]["name"])
        return {}

    monkeypatch.setattr(rt, "_act", act)
    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": [{"id": 1, "role": "push button", "name": "Run"}, *rows]})
    rt._any_row(STEP, {})
    return done


def test_the_row_of_the_lesson_first_then_the_first_of_the_list(monkeypatch: pytest.MonkeyPatch) -> None:
    assert run(monkeypatch, True, ROWS) == ["Simulation 1"]
    assert run(monkeypatch, False, ROWS) == [5]


def test_an_empty_list_and_another_error_are_told(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(rt.ToolError, match="not found"):
        run(monkeypatch, False, [])
    with pytest.raises(rt.ToolError, match="covered"):
        run(monkeypatch, False, ROWS, "the row is covered by a dialog")
