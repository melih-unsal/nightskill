import asyncio

from nightskill.clicker.actions import Step
from nightskill.clicker.graph import build_graph, run_task
from nightskill.clicker.screen import FakeDriver


class ScriptedPlanner:
    """Returns the scripted steps in order and records what it was shown."""

    def __init__(self, steps):
        self.steps = list(steps)
        self.calls = []

    async def __call__(self, task, image, history, width, height):
        self.calls.append({"task": task, "history": list(history), "size": (width, height)})
        if not self.steps:
            raise AssertionError("planner called more times than scripted")
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


def run(steps, *, confirm=None, frames=None, **kwargs):
    driver = FakeDriver(width=200, height=100, frames=frames)
    planner = ScriptedPlanner(steps)
    graph = build_graph(driver, planner, confirm=confirm)
    final = asyncio.run(run_task(graph, "open the file menu", **kwargs))
    return final, driver, planner


def test_click_then_done():
    final, driver, planner = run([
        Step(kind="click", x=10, y=10, label="File menu"),
        Step(kind="done", reason="menu is open"),
    ])
    assert final["status"] == "done"
    assert final["step_count"] == 1
    assert [s.kind for s in driver.performed] == ["click"]
    assert planner.calls[1]["history"][0].startswith("click at (10, 10)")
    assert planner.calls[0]["size"] == (200, 100)


def test_human_check_stops_without_clicking():
    final, driver, _ = run([
        Step(kind="click", x=10, y=10, label="Verify you are human checkbox", reason="continue"),
    ])
    assert final["status"] == "needs_human"
    assert driver.performed == []


def test_model_can_ask_for_a_human_directly():
    final, driver, _ = run([Step(kind="needs_human", reason="login page needs a password")])
    assert final["status"] == "needs_human"
    assert driver.performed == []


def test_risky_step_declined_is_not_performed_and_planner_is_asked_again():
    asked = []

    def decline(step, reason):
        asked.append(step.describe())
        return False

    final, driver, planner = run(
        [
            Step(kind="click", x=10, y=10, label="Submit order", risky=True),
            Step(kind="done", reason="stopped without submitting"),
        ],
        confirm=decline,
    )
    assert final["status"] == "done"
    assert driver.performed == []
    assert len(asked) == 1
    assert any("declined by the person" in h for h in planner.calls[1]["history"])


def test_risky_step_accepted_is_performed():
    final, driver, _ = run(
        [
            Step(kind="click", x=10, y=10, label="Submit order", risky=True),
            Step(kind="done"),
        ],
        confirm=lambda step, reason: True,
    )
    assert final["status"] == "done"
    assert [s.kind for s in driver.performed] == ["click"]


def test_risky_step_without_confirm_callback_is_not_performed():
    final, driver, _ = run([
        Step(kind="click", x=10, y=10, label="Delete file", risky=True),
        Step(kind="done"),
    ])
    assert final["status"] == "done"
    assert driver.performed == []


def test_auto_confirm_runs_risky_steps():
    final, driver, _ = run(
        [Step(kind="click", x=10, y=10, label="Delete file", risky=True), Step(kind="done")],
        auto_confirm=True,
    )
    assert final["status"] == "done"
    assert len(driver.performed) == 1


def test_malformed_step_is_fed_back_and_not_performed():
    final, driver, planner = run([
        Step(kind="click", x=900, y=900, label="Next"),
        Step(kind="done"),
    ])
    assert final["status"] == "done"
    assert driver.performed == []
    assert any(h.startswith("rejected:") for h in planner.calls[1]["history"])


def test_max_steps_ends_the_run():
    final, driver, _ = run(
        [Step(kind="wait", seconds=0)] * 3,
        max_steps=3,
    )
    assert final["status"] == "max_steps"
    assert final["step_count"] == 3
    assert len(driver.performed) == 3


def test_dry_run_plans_but_does_not_act():
    final, driver, _ = run(
        [Step(kind="click", x=1, y=1, label="Next"), Step(kind="done")],
        dry_run=True,
    )
    assert final["status"] == "done"
    assert driver.performed == []
    assert final["history"][0].startswith("dry run, not performed")


def test_planner_error_ends_with_error_status():
    final, driver, _ = run([RuntimeError("network down")])
    assert final["status"] == "error"
    assert "network down" in final["error"]
    assert driver.performed == []


def test_stop_file_present_before_start(tmp_path):
    stop = tmp_path / "stop"
    stop.write_text("")
    final, driver, planner = run(
        [Step(kind="click", x=1, y=1, label="Next")],
        stop_file=str(stop),
    )
    assert final["status"] == "stopped"
    assert driver.performed == []
    assert planner.calls == []


def test_on_update_sees_each_node_result():
    seen = []
    driver = FakeDriver(width=200, height=100)
    graph = build_graph(driver, ScriptedPlanner([Step(kind="click", x=1, y=1, label="Next"), Step(kind="done")]))
    asyncio.run(run_task(graph, "task", on_update=seen.append))
    assert any("history" in update for update in seen)
    assert seen[-1].get("status") == "done"


def test_no_confirm_callback_refuses_risky_step_and_tells_the_model():
    final, driver, planner = run([
        Step(kind="click", x=10, y=10, label="Submit order", risky=True),
        Step(kind="done"),
    ])
    assert final["status"] == "done"
    assert driver.performed == []
    assert any("refused, needs a person" in h for h in planner.calls[1]["history"])


def test_unchanged_screen_for_five_observations_ends_the_run_as_stuck():
    steps = [Step(kind="wait", seconds=0)] * 20
    final, driver, _ = run(steps, frames=["same"], max_steps=50)
    assert final["status"] == "stuck"
    assert "did not change" in final["error"]


def test_changing_screen_is_not_stuck():
    steps = [Step(kind="wait", seconds=0)] * 3 + [Step(kind="done")]
    final, _, _ = run(steps, frames=["a", "b", "c", "d"], max_steps=50)
    assert final["status"] == "done"


def test_failed_step_is_reported_in_history():
    class FailingDriver(FakeDriver):
        async def perform(self, step):
            self.performed.append(step)
            return "element not found"

    driver = FailingDriver(width=200, height=100)
    graph = build_graph(driver, ScriptedPlanner([Step(kind="click", x=1, y=1, label="Next"), Step(kind="done")]))
    final = asyncio.run(run_task(graph, "task"))
    assert final["status"] == "done"
    assert any("FAILED: element not found" in h for h in final["history"])


def test_give_up_ends_the_run_with_the_reason():
    final, driver, _ = run([Step(kind="give_up", reason="page is unstyled, tabs not visible")])
    assert final["status"] == "gave_up"
    assert final["error"] == "page is unstyled, tabs not visible"
    assert driver.performed == []
