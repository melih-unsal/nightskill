"""A tool that marks something as done leaves it done, however often it is called."""

import pytest

from nightskill.runtime import ns_runtime as rt


@pytest.mark.parametrize("name,state", [
    ("todo_mark_done", "on"), ("tasks_complete_task", "on"), ("shop_enable_alerts", "on"), ("app_add_task_and_mark_as_done", "on"),
    ("todo_mark_undone", "off"), ("todo_mark_not_done", "off"), ("todo_uncheck_task", "off"), ("todo_reopen", "off"),
    ("todo_mark_incomplete", "off"), ("shop_disable_alerts", "off"),
    ("todo_toggle_done", None), ("todo_set_done", None), ("todo_open_task", None), ("todo_condone", None), ("shop_check_unit", "on"),
])
def test_the_name_says_how_the_box_is_left(name, state) -> None:
    assert rt.tick(name) == state


def _spec(name: str, **kw) -> dict:
    return {"name": name, "params": [{"name": "title"}], "steps": [
        {"op": "click", "role": "checkbox", "name": "Mark {title} as done", **kw}, {"op": "read", "source": "window"}]}


def test_a_second_call_does_not_untick(monkeypatch) -> None:
    """Also for a tool that was learned before: the rule is in the runtime, not in the saved steps."""
    done = {"on": False}
    box = {"id": "e1", "role": "checkbox", "name": "Mark Buy milk as done"}
    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": [{**box, "states": ["checked"] if done["on"] else []}], "window_title": "Tasks"})
    monkeypatch.setattr(rt, "_act", lambda a, wait=None: done.update(on=not done["on"]) or {"ok": True})
    for name, after in [("todo_mark_done", True), ("todo_mark_done", True), ("todo_mark_undone", False), ("todo_mark_undone", False)]:
        rt.run_steps(rt.prepared(_spec(name)), {"title": "Buy milk"})
        assert done["on"] is after, name


def test_what_the_steps_say_already_stands() -> None:
    assert rt.prepared(_spec("todo_mark_done", state="off"))[0]["state"] == "off"
    assert "state" not in rt.prepared(_spec("shop_checkout_done", when=["gift"]))[0]  # a field of a form
    two = _spec("todo_mark_done")
    two["steps"].insert(0, {"op": "click", "role": "checkbox", "name": "Show all"})
    assert all("state" not in st for st in rt.prepared(two))  # which of the two is not known
