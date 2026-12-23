"""The user's own rules in an app's goal: the explorer sees them, and a control they name is never pressed."""

import pytest

from nightskill.agents.safety import (
    DEFAULT_RULE,
    SITE_RULE,
    app_rules,
    forbidden_by_rules,
    goal_rules,
)
from nightskill.drivers.base import Element, Snapshot

GOAL = ('Learn the rocket simulator on the design it opens with. Never use the buttons under "Add new component" '
        '(they add parts), never delete a part, never rename the design, never quit the app and never close its '
        'window. Do not press "Parts Library".')


def test_the_sentences_that_forbid_something_are_the_rules():
    rules = goal_rules(GOAL)
    assert rules == ['Never use the buttons under "Add new component" (they add parts), never delete a part, never '
                     'rename the design, never quit the app and never close its window',
                     'Do not press "Parts Library"']
    assert goal_rules("Learn to crop and resize images.") == []


def test_a_control_named_in_a_rule_or_starting_with_a_verb_it_forbids_breaks_it():
    rules = goal_rules(GOAL)
    assert forbidden_by_rules("Delete", rules)
    assert forbidden_by_rules("Delete simulations", rules)
    assert forbidden_by_rules("Rename Configuration", rules)
    assert forbidden_by_rules("Parts Library", rules) == 'Do not press "Parts Library"'
    # "never close its window" names no control: a dialog's Close and Cancel stay, and so does all the rest.
    for ok in ("Close", "Cancel", "Edit", "Run simulations", "Duplicate", "Nose cone", ""):
        assert not forbidden_by_rules(ok, rules), ok
    assert not forbidden_by_rules("Delete", goal_rules("Learn the editor. Never quit it."))


def test_the_explorer_is_shown_the_rules_before_its_screen():
    from nightskill.prompts import render

    base = dict(group_key="A", title="Parts", objective="Delete the selected motor configuration", step=1,
                max_steps=20, l1="", recent="", known="", perception="accessibility", screen="", todo="",
                dangerous_known="", task=False, message_fields=[], tool_results="")
    shown = render("explorer_step", **base, rules=goal_rules(GOAL))
    assert "The user's rules for this app" in shown and "- Do not press \"Parts Library\"" in shown
    assert shown.index("never delete a part") < shown.index("Current screen")
    assert "rules for this app" not in render("explorer_step", **base, rules=[])


def test_a_delete_is_never_pressed_on_a_site():
    from nightskill.agents.app_finder import DEFAULT_GOAL

    assert app_rules({"goal": DEFAULT_GOAL.format(title="Tasks")}) == [DEFAULT_RULE]
    for url in ("http://todoapp/", "http://127.0.0.1:8000/", "https://8.8.8.8/app"):  # a test site as any other
        for more in ({}, {"focused": True}):
            assert app_rules({"kind": "web", "url": url, "goal": "Learn everything.", **more}) == [SITE_RULE], url
    assert app_rules({"kind": "desktop", "goal": "Learn everything."}) == []  # each test starts a fresh copy
    # Your own rule stands as you wrote it.
    assert app_rules({"kind": "web", "url": "http://todoapp/", "goal": "Never delete a part."}) == ["Never delete a part"]
    for name in ("Clear completed", "Remove", "Görevi sil"):
        assert forbidden_by_rules(name, [SITE_RULE]), name
    assert not forbidden_by_rules("Clear search", [SITE_RULE])


def test_the_rule_holds_for_a_button_in_another_language():
    for name in ("Görevi sil", "Aufgabe löschen", "Supprimer"):
        assert forbidden_by_rules(name, [DEFAULT_RULE]), name
    assert not forbidden_by_rules("Silinen görevler", [DEFAULT_RULE])


def _button(name: str, context: str = "", id: str = "e1") -> Element:
    return Element(id=id, role="button", name=name, actions=["click"], attrs={"context": context} if context else {})


def test_the_trace_says_which_of_several_delete_buttons_was_pressed():
    from nightskill.agents.subagent import which_one

    milk, own = _button("Delete", "Buy milk Delete"), _button("Delete", "demo task 1 Delete", "e2")
    snap = Snapshot(app="t", driver="browser", elements=[milk, own])
    assert which_one(own, snap) == " in the row 'demo task 1'"
    assert which_one(own, Snapshot(app="t", driver="browser", elements=[own])) == "" and which_one(None, snap) == ""


def test_a_delete_task_ends_with_its_button_on_the_screen():
    from nightskill.agents.subagent import last_controls
    from nightskill.prompts import render

    snap = Snapshot(app="t", driver="browser", elements=[_button("Add"), _button("Delete", "Buy milk Delete"),
                                                         _button("Delete", "Call the bank Delete", "e2")])
    app = {"kind": "web", "url": "http://127.0.0.1:8000/", "goal": ""}
    state = {"app_spec": app, "group": {"objective": "Delete a task", "title": "", "budget": {"focused": True}}}
    last = last_controls(state, snap)
    assert last == ["button 'Delete' in the row 'Buy milk'", "button 'Delete' in the row 'Call the bank'"]
    assert last_controls({**state, "group": {**state["group"], "objective": "Add a task"}}, snap) == []
    base = dict(group_key="A", title="t", objective="Delete a task", step=3, max_steps=20, l1="", recent="", known="",
                perception="accessibility", screen="", todo="", dangerous_known="", task=True, message_fields=[], tool_results="",
                rules=[SITE_RULE])
    assert "This is where the task ends" in render("explorer_step", **base, last=last)
    assert "This is where the task ends" not in render("explorer_step", **base, last=[])


def test_a_delete_task_adds_nothing_first():
    from nightskill.agents.subagent import adds_for_nothing
    from nightskill.drivers.base import Action

    def adds(wanted: list[str], kind: str, role: str, name: str, app: str = "web", box: bool = False) -> bool:
        state = {"app_spec": {"kind": app, "url": "http://127.0.0.1:8000/"}, "group": {
            "title": "Delete a task", "objective": "", "budget": {"focused": True, "wanted": wanted}}}
        snap = Snapshot(app="t", driver="browser", elements=[Element(id="c", role="checkbox", name="Done", actions=["click"])] if box else [])
        return adds_for_nothing(state, Action(kind=kind, text="x" if kind == "type" else None), Element(id="e1", role=role, name=name), snap)

    only = ["delete a task", "search tasks by title"]
    assert adds(only, "type", "textbox", "New task") and adds(only, "click", "button", "Add") and adds(["görevi sil"], "click", "button", "Yeni görev")
    assert not adds(only, "type", "searchbox", "Tasks") and not adds(only, "type", "textbox", "Search tasks") and not adds(only, "click", "link", "Buy milk")
    assert not adds(["delete a task", "add a task"], "click", "button", "Add")  # the other task adds
    assert not adds(only, "click", "button", "Add", app="desktop")  # a fresh copy
    for tick in ("mark a task as done", "görevi bitti olarak işaretle"):
        assert adds([tick], "type", "textbox", "New task", box=True)
        assert not adds([tick], "type", "textbox", "New task")  # nothing there to tick: an example is needed
    assert not adds(["add a task and mark it as done"], "click", "button", "Add", box=True)
    assert not adds(["mark a task as done", "change the due date"], "type", "textbox", "Due date", box=True)


def test_a_tool_that_deletes_says_which_one_and_is_not_tested_on_a_site():
    from nightskill.generation.specs import Step, ToolSpec, acts_for_real, no_item_named, validate_spec
    from nightskill.runtime.ns_runtime import reaches_others

    def tool(*steps: dict) -> ToolSpec:
        return ToolSpec.model_validate({"name": "todo_delete", "description": "d", "returns": "r", "tests": [], "steps": [
            *steps, {"op": "read", "source": "items"}], "params": [{"name": "title", "type": "string", "description": "t"}]})

    bare = {"op": "click", "role": "button", "name": "Delete"}
    why = acts_for_real(tool(bare), [SITE_RULE])
    assert why and "does not come back" in why and not reaches_others(why) and acts_for_real(tool(bare), []) is None
    assert "row" in (no_item_named(tool(bare)) or "")
    assert no_item_named(tool({"op": "click", "role": "listitem", "name": "{title} Delete"}, {"op": "key", "keys": "Tab"}, bare))
    named = tool({**bare, "row": "{title}", "css": "#del-1"})
    assert no_item_named(named) is None and named.steps[0].css is None  # that button is one item's
    named.evidence, named.tests = [1], []
    assert "never used" not in (validate_spec(named, {1}) or "")  # the row uses the argument
    plain = named.model_copy(update={"steps": [named.steps[0].model_copy(update={"row": None}), named.steps[1]]})
    assert "never used" in (validate_spec(plain, {1}) or "")
    assert no_item_named(tool({**bare, "name": "Delete {title}"})) is None
    assert no_item_named(tool({"op": "click", "role": "link", "name": "{title}"}, bare)) is None
    assert Step.model_validate(bare).row is None


def test_delete_all_ships_only_when_a_task_says_so():
    from nightskill.generation.specs import ToolSpec, bulk_nobody_asked

    def tool(name: str, row: str | None = None) -> ToolSpec:
        return ToolSpec.model_validate({"name": "t", "description": "d", "returns": "r", "tests": [], "params": [],
                                        "steps": [{"op": "click", "role": "button", "name": name, "row": row}]})

    for name in ("Delete all", "Clear completed", "Tümünü sil"):
        assert bulk_nobody_asked(tool(name), ["delete a task"]), name
    assert bulk_nobody_asked(tool("Delete all"), ["delete all tasks"]) is None
    assert bulk_nobody_asked(tool("Delete", "{title}"), ["delete a task"]) is None
    assert bulk_nobody_asked(tool("Delete {title}"), ["delete a task"]) is None


@pytest.mark.parametrize("names,name,row", [
    ({"Delete", "Delete all", "Add"}, "Delete", "{title}"),  # a plain Delete in every row
    ({"Delete Buy milk", "Delete all"}, "Delete {title}", None),
    ({"Delete Buy milk", "Delete"}, "Delete {title}", None),  # the plain one is on the item's own page
])
def test_a_plain_delete_is_found_by_its_row(names, name, row):
    from nightskill.generation.specs import ToolSpec, name_the_row

    t = ToolSpec.model_validate({"name": "todo_delete", "description": "d", "returns": "r", "tests": [], "steps": [
        {"op": "click", "role": "button", "name": "Delete {title}"}], "params": [{"name": "title", "type": "string", "description": "t"}]})
    name_the_row(t, {"button": names})
    assert (t.steps[0].name, t.steps[0].row) == (name, row)


@pytest.mark.parametrize("item,found", [("Buy milk", "e1"), ("buy MILK", "e1"), ("Buy milk and eggs", "e2"), ("bank", "e3"),
                                        ("milk", None), ("Pay rent", None), ("", None)])
def test_the_button_in_the_row_of_an_item(item, found):
    from nightskill.runtime.ns_runtime import in_row

    rows = [_button("Delete", "Buy milk Delete"), _button("Delete", "Buy milk and eggs Delete", "e2"),
            _button("Delete", "Call the bank tomorrow Delete", "e3")]
    el = in_row([e.model_dump() for e in rows], "button", "Delete", item)
    assert (el["id"] if el else None) == found
    assert in_row([rows[2].model_dump()], "button", "Delete", "Buy milk") is None  # the only one left is another item's


@pytest.mark.parametrize("no_delete", [True, False])
def test_nothing_is_added_to_be_deleted_on_a_site(no_delete):
    from nightskill.prompts import render

    shown = render("codegen_context", app="t", title="T", tool_hint="", knowledge="", skills="", screens="", edges="", app_prefix="t",
                   results="", outward=[], account=False, no_delete=no_delete, support=[], samples="", start="", lessons="",
                   first_screen="", forms="")
    assert ("nothing is added for it" in shown) is no_delete and ("adds two entries in setup" in shown) is not no_delete


def test_a_delete_whose_button_was_seen_ships_however_the_model_rates_it() -> None:
    from nightskill.generation.specs import ToolSpec, confidence_from_evidence, seen_controls

    seen = seen_controls(["e1 searchbox 'Search tasks'", "e2 textbox 'New task'", "e3 button 'Delete' in 'Buy milk Home'"])
    search = {"op": "type", "role": "searchbox", "name": "Search tasks", "text": "{title}"}
    enter, read = {"op": "key", "keys": "Return"}, {"op": "read", "source": "texts"}
    delete = {"op": "click", "role": "button", "name": "Delete", "row": "{title}"}

    def rated(*steps: dict) -> float:
        return confidence_from_evidence(ToolSpec.model_validate({
            "name": "tasks_delete", "description": "d", "returns": "r", "confidence": 0.7, "steps": list(steps), "tests": [],
            "params": [{"name": "title", "type": "string", "description": "t"}]}), seen, set()).confidence

    assert rated(delete, read) == rated(search, delete, read) == 0.85
    assert rated(search, enter, delete, read) == 0.85  # a search that filters on Return
    assert rated({"op": "navigate", "text": "/tasks"}, delete, read) == 0.85
    assert rated(search, enter, {**delete, "name": "Remove"}, read) == 0.7  # a button nobody saw
    assert rated({**search, "role": "textbox", "name": "New task"}, enter, delete, read) == 0.7  # Return adds something here
    assert rated(delete, search, enter, read) == 0.7
    assert rated({"op": "navigate", "text": "/tasks/{title}/delete"}, delete, read) == 0.7
