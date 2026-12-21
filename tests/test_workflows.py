"""The skills say which verified tools a task strings together, from the tests that ran them in that order."""

from __future__ import annotations

from nightskill.generation import render as R
from nightskill.generation import specs as S
from nightskill.generation.workflows import for_tool, workflows

APP = {"name": "rocket", "title": "Rocket Simulator", "kind": "desktop", "launch": "rocketsim", "process": "rocketsim"}


def tool(name: str, description: str, params: list[str] = (), tests: list[S.TestCase] | None = None,
         returns: str = "the text shown") -> S.ToolSpec:
    return S.ToolSpec(name=name, description=description, returns=returns,
                      params=[S.Param(name=p, type="string", description=p) for p in params],
                      steps=[S.Step(op="click", role="push button", name="Go"), S.Step(op="read", source="text0")],
                      tests=tests or [], evidence=[1])


def arg(name: str, value: str) -> S.ArgValue:
    return S.ArgValue(name=name, value=value)


def rocket_tools() -> list[S.ToolSpec]:
    set_motor = tool("rocket_set_motor", "Choose the motor of the rocket. Any motor of the list.", ["motor"],
                     [S.TestCase(args=[arg("motor", "C6-5")], expect_contains="C6-5")])
    run = tool("rocket_run_simulations", "Run every simulation of the design.", [],
               [S.TestCase(args=[], setup=[S.SetupCall(tool="rocket_set_motor", args=[arg("motor", "C6-5")])],
                           expect_contains="Up to date")])
    apogee = tool("rocket_read_apogee", "Read the apogee of the first simulation.", [],
                  [S.TestCase(args=[], setup=[S.SetupCall(tool="rocket_set_motor", args=[arg("motor", "C6-5")]),
                                              S.SetupCall(tool="rocket_run_simulations")], expect_contains="m")],
                  returns="the apogee in meters.")
    return [set_motor, run, apogee]


def test_a_test_that_sets_up_with_other_tools_is_a_workflow_with_its_real_arguments() -> None:
    flows = workflows(rocket_tools(), {"rocket_set_motor": "verified", "rocket_run_simulations": "verified",
                                       "rocket_read_apogee": "verified"})
    # The two-step chain of run_simulations' test is part of the three-step one: only the longer is shown.
    assert [w["tools"] for w in flows] == [["rocket_set_motor", "rocket_run_simulations", "rocket_read_apogee"]]
    w = flows[0]
    assert w["example"] == ['rocket_set_motor(motor="C6-5")', "rocket_run_simulations()",
                            'rocket_read_apogee()  # shows "m"']
    assert [s["feeds"] for s in w["steps"]] == ["leaves the app ready for `rocket_run_simulations`.",
                                                "leaves the app ready for `rocket_read_apogee`.",
                                                "returns the apogee in meters."]
    assert w["steps"][0]["what"] == "Choose the motor of the rocket"


def test_a_chain_with_a_tool_that_was_not_verified_is_not_a_workflow() -> None:
    status = {"rocket_set_motor": "verified", "rocket_run_simulations": "failed", "rocket_read_apogee": "verified"}
    assert workflows(rocket_tools(), status) == []
    status = {"rocket_set_motor": "verified", "rocket_run_simulations": "verified", "rocket_read_apogee": "failed"}
    assert [w["tools"] for w in workflows(rocket_tools(), status)] == [["rocket_set_motor", "rocket_run_simulations"]]


def test_a_value_a_later_step_takes_again_is_said_to_feed_it() -> None:
    add = tool("todo_add", "Add a task.", ["title"], [S.TestCase(args=[arg("title", "Buy milk")])])
    done = tool("todo_mark_done", "Mark a task done.", ["task"],
                [S.TestCase(args=[arg("task", "Buy milk")],
                            setup=[S.SetupCall(tool="todo_add", args=[arg("title", "Other")]),
                                   S.SetupCall(tool="todo_add", args=[arg("title", "Buy milk")])],
                            expect_equals="1 left")])
    flows = workflows([add, done], {"todo_add": "verified", "todo_mark_done": "verified"})
    # The two adds are one step of the chain; the example keeps both calls, as the test made them.
    assert flows[0]["tools"] == ["todo_add", "todo_mark_done"] and len(flows[0]["example"]) == 3
    assert flows[0]["steps"][0]["feeds"] == "its `title` goes on to `todo_mark_done` as `task`."
    assert flows[0]["example"][-1] == 'todo_mark_done(task="Buy milk")  # returns "1 left"'


def test_a_test_that_sets_up_with_its_own_tool_is_no_workflow() -> None:
    add = tool("todo_add", "Add a task.", ["title"],
               [S.TestCase(args=[arg("title", "B")], setup=[S.SetupCall(tool="todo_add", args=[arg("title", "A")])])])
    assert workflows([add], {"todo_add": "verified"}) == []


def test_each_skill_in_a_workflow_shows_it_and_a_skill_in_none_shows_no_section() -> None:
    tools = rocket_tools() + [tool("rocket_read_title", "Read the window title.", [], [S.TestCase(args=[])])]
    status = {t.name: "verified" for t in tools}
    paths = R.render_skills(APP, tools, status, "run-wf", [])
    text = {p.name: (p / "SKILL.md").read_text() for p in paths}
    for name in ("rocket-set-motor", "rocket-run-simulations", "rocket-read-apogee"):
        assert "## Common workflows" in text[name]
        assert "### rocket_set_motor -> rocket_run_simulations -> rocket_read_apogee" in text[name]
        assert 'rocket_set_motor(motor="C6-5")\nrocket_run_simulations()\n' in text[name]
    assert "Common workflows" not in text["rocket-read-title"]
    assert all(c.isascii() for t in text.values() for c in t)
    assert len(for_tool(workflows(tools, status), "rocket_read_title")) == 0
