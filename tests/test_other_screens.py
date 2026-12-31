"""A tool is tested on the screens the other tools leave, not only on a fresh start."""

import asyncio

from nightskill.generation import other_screens as O
from nightskill.generation.specs import ToolSpec


def _tool(name, steps, **more):
    return ToolSpec.model_validate({"name": name, "description": "Use to.", "returns": "text", "params": [], "steps": steps,
                                    "tests": [{"args": [], "expect_contains": "x"}], "evidence": [1], **more})


READ = {"op": "read", "source": "texts"}


def _button(name):
    return {"op": "click", "role": "push button", "name": name}


def _tools():
    return [_tool("g_read_market", [_button("Market"), READ]), _tool("g_read_table", [_button("Table"), READ]),
            _tool("g_swap", [{"op": "click", "role": "table row", "name": "Ann"}, {"op": "click", "role": "table row", "name": "Bo"}, READ]),
            _tool("g_save", [_button("Save"), READ])]


def _app(tools, works, windows=lambda tool, screen: ["Game"], says=lambda screen: "Ann and Bo changed places"):
    """A run of the tests on an app where a click on a row does what it should only on the screens in `works`."""
    asked = []

    async def run(names, after):
        steps = [*(after or {"steps": []})["steps"], *[s.model_dump() for s in next(t for t in tools if t.name == names[0]).steps]]
        screen = "start"
        for st in steps:
            if st["role"] == "push button":
                screen = st["name"]
            if st["role"] == "table row":
                break
        asked.append((tuple(names), screen))
        passed = {"passed": screen in works, "message": "" if screen in works else "put up for sale"}
        return ({f"test_{n}_1": passed for n in names},
                {f"test_{n}_1": [{"tool": n, "seen": [{"windows": windows(n, screen)}], "said": [["Money 500"], ["Money 500", says(screen)]]}]
                 for n in names})

    return run, asked


def _settle(tools, run):
    return asyncio.run(O.settle(tools, lambda n: "_read_" in n, run))


def test_a_tool_goes_back_to_a_screen_it_works_from():
    tools = _tools()
    run, asked = _app(tools, {"start", "Table"})
    assert _settle(tools, run) == {}
    assert [s.name for s in tools[2].steps] == ["Table", "Ann", "Bo", None]
    assert {n for names, _ in asked for n in names} == {"g_swap"}  # only tools that click rows are tested again


def test_a_tool_that_works_everywhere_keeps_its_steps():
    tools = _tools()
    run, asked = _app(tools, {"start", "Table", "Market"})
    assert _settle(tools, run) == {}
    assert len(tools[2].steps) == 3 and [s for _, s in asked] == ["start", "Market", "Table"]


def test_a_tool_that_no_way_mends_does_not_ship():
    tools = _tools()
    run, _ = _app(tools, {"start"})
    why = _settle(tools, run)
    assert "g_read_market leaves: put up for sale" in why["g_swap"] and len(tools[2].steps) == 3


def test_a_window_that_does_not_open_there_counts_as_a_failure():
    tools = _tools()
    run, _ = _app(tools, {"start", "Table", "Market"}, lambda tool, screen: ["Game"] + ["Offer"] * (screen != "Market"))
    assert _settle(tools, run) == {}
    assert tools[2].steps[0].name == "Table"


def test_the_test_starts_after_the_other_tool(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    done = []
    monkeypatch.setattr(rt, "launch", lambda app, force=False: done.append("launch"))
    monkeypatch.setattr(rt, "run_steps", lambda steps, params: done.append((steps[0]["name"], params)))
    monkeypatch.delenv("NIGHTSKILL_TEST_AFTER", raising=False)
    rt.reset_app({"name": "g"})
    import json
    monkeypatch.setenv("NIGHTSKILL_TEST_AFTER", json.dumps(O.after(_tools()[0])))
    rt.reset_app({"name": "g"})
    assert done == ["launch", "launch", ("Market", {})]


def test_a_test_that_proves_nothing_on_another_screen_is_no_failure():
    changed = f"AssertionError: {O.PICTURE_CHANGED} inconclusive: the tool read the same as before it acted"
    assert O.only_unproven(changed)
    assert not O.only_unproven("AssertionError: got 'nothing'")
    assert not O.only_unproven("inconclusive: the picture of the app is the same as before it acted")


def test_a_passed_test_is_not_enough_when_the_app_says_something_else():
    tools = _tools()
    everywhere = {"start", "Table", "Market"}
    run, _ = _app(tools, everywhere, says=lambda screen: "You have not selected a player" if screen == "Market" else "Ann and Bo changed places")
    assert _settle(tools, run) == {} and tools[2].steps[0].name == "Table"
    tools = _tools()  # it says so everywhere but at the start: no way mends it, and the tool stays as it was
    run, _ = _app(tools, everywhere, says=lambda screen: f"You see the {screen} now" if screen != "start" else "Ann and Bo changed places")
    assert _settle(tools, run) == {} and len(tools[2].steps) == 3


def test_a_tool_that_answers_with_other_columns_goes_to_its_own_table_first():
    rows = {"op": "read", "source": "rows"}
    tools = [_tool("g_read_market", [_button("Market"), READ]), _tool("g_read_table", [_button("Table"), READ]),
             _tool("g_arrange", [_button("Arrange"), rows])]

    async def run(names, after):
        steps = [*(after or {"steps": []})["steps"], *[s.model_dump() for s in next(t for t in tools if t.name == names[0]).steps]]
        screen = next((st["name"] for st in reversed(steps) if st["name"] in ("Market", "Table")), "Table")
        cols = ["name", "position"] if screen == "Table" else ["name", "wage"]
        return ({f"test_{n}_1": {"passed": True, "message": ""} for n in names},
                {f"test_{n}_1": [{"tool": n, "seen": [{"windows": ["Game"]}], "columns": cols}] for n in names})

    assert _settle(tools, run) == {}
    assert [s.name for s in tools[2].steps] == ["Table", "Arrange", None]


def test_rows_that_the_app_numbers_keep_their_number():
    from nightskill.runtime.ns_runtime import _records
    squad = {"columns": ["", "Name"], "rows": [["1", "Ann"], ["2", "Bo"], ["", ""], ["3", "Cy"]]}
    assert _records({"tables": [squad]}) == [{"#": "1", "name": "Ann"}, {"#": "2", "name": "Bo"}, {"#": "3", "name": "Cy"}]
    boxes = {"columns": ["", "Name"], "rows": [["", "Ann"], ["x", "Bo"]]}
    assert _records({"tables": [boxes]}) == [{"name": "Ann"}, {"name": "Bo"}]


def test_what_a_call_changed_comes_before_its_rows(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    def ran(app, spec, params):
        rt._explanation = rt.SAME
        return "[...]"

    monkeypatch.setattr(rt, "run_tool", ran)
    monkeypatch.setattr(rt, "_explanation", "")
    assert list(rt.call_tool({}, {}, {})) == ["explanation", "result"]


def test_the_other_screen_comes_after_a_setup_that_would_hide_it():
    rows = {"op": "read", "source": "rows"}
    tools = [_tool("g_read_market", [_button("Market"), READ]), _tool("g_read_table", [_button("Table"), READ]),
             _tool("g_arrange", [_button("Arrange"), rows],
                   tests=[{"args": [], "expect_contains": "x", "setup": [{"tool": "g_swap", "args": []}]}])]
    late = []

    async def run(names, after):
        after = after or {"steps": []}
        late.append(bool(after.get("late")))
        steps = [st.model_dump() for st in tools[2].steps]
        steps = [*after["steps"], *steps] if after.get("late") else steps  # else the setup shows the table again
        screen = next((st["name"] for st in reversed(steps) if st["name"] in ("Market", "Table")), "Table")
        cols = ["name", "position"] if screen == "Table" else ["name", "wage"]
        return ({"test_g_arrange_1": {"passed": True, "message": ""}},
                {"test_g_arrange_1": [{"tool": "g_arrange", "seen": [{"windows": ["Game"]}], "columns": cols}]})

    assert _settle(tools, run) == {}
    assert any(late) and [s.name for s in tools[2].steps] == ["Table", "Arrange", None]
