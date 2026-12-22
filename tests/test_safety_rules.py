"""The user's own rules in an app's goal: the explorer sees them, and a control they name is never pressed."""

import asyncio

import pytest

from nightskill.agents.safety import (
    DEFAULT_RULE,
    OWN_ITEMS_RULE,
    SITE_RULE,
    app_rules,
    forbidden_by_rules,
    goal_rules,
    rules_for,
    typed_names,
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


def test_a_delete_you_ask_for_is_learned_by_doing_it_on_an_own_item(monkeypatch):
    from nightskill.agents.app_finder import DEFAULT_GOAL

    goal = {"goal": DEFAULT_GOAL.format(title="Tasks")}
    assert app_rules(goal) == [DEFAULT_RULE]
    for task in ("Delete a task", "bir görevi sil"):
        assert rules_for(goal, task, focused=True) == [OWN_ITEMS_RULE]
        assert rules_for(goal, task, focused=False) == [DEFAULT_RULE]  # nobody asked for it
    assert rules_for(goal, "Add a task", focused=True) == [DEFAULT_RULE]
    # Your own rule stands, and nothing is deleted in your own account.
    assert rules_for({"goal": "Learn it. Never delete a part."}, "Delete a part", focused=True) == ["Never delete a part"]
    monkeypatch.setenv("NIGHTSKILL_ACCOUNT_MODE", "1")
    assert rules_for(goal, "Delete a task", focused=True) == [DEFAULT_RULE]


def test_the_rule_holds_for_a_button_in_another_language():
    for name in ("Görevi sil", "Aufgabe löschen", "Supprimer"):
        assert forbidden_by_rules(name, [DEFAULT_RULE]), name
    assert not forbidden_by_rules("Silinen görevler", [DEFAULT_RULE])


def _button(name: str, context: str = "", id: str = "e1") -> Element:
    return Element(id=id, role="button", name=name, actions=["click"], attrs={"context": context} if context else {})


@pytest.mark.parametrize("el,others,title,asked,held,allowed", [
    (_button("Delete demo task 1"), [], "Tasks", None, [], True),
    (_button("Delete Buy milk"), [], "Tasks", None, [], False),
    (_button("Delete demo task 1"), [], "Tasks", None, ["demo task 1"], False),  # it was there before
    (_button("Delete demo task 12"), [], "Tasks", None, [], False),
    (_button("Delete", "demo task 1 open"), [_button("Delete", "Buy milk open", "e2")], "Tasks", None, [], True),
    (_button("Delete", "Buy milk open"), [_button("Delete", "demo task 1 open", "e2")], "Tasks", None, [], False),
    (_button("Delete"), [], "demo task 1 | Tasks", None, [], True),  # the page of the item
    (_button("Delete"), [], "Buy milk | Tasks", None, [], False),
    (_button("Delete"), [_button("Delete", id="e2")], "demo task 1 | Tasks", None, [], False),  # which one?
    (_button("Yes, delete"), [_button("Cancel", id="e2")], "Tasks", ["add", "delete demo task 1"], [], True),  # the question
    (_button("Delete"), [], "Tasks", ["cancel", "yes, delete"], [], False),  # the list is back: another item's button
    (_button("Delete Buy milk"), [], "Tasks", ["delete", "back"], [], False),  # its page closed, the list shows
    (_button("Delete Buy milk"), [], "Tasks", ["add", "delete buy milk"], [], False),
])
def test_only_what_the_group_added_is_deleted(monkeypatch, el, others, title, asked, held, allowed):
    from nightskill.agents import subagent
    from nightskill.generation import pipeline

    async def held_data(app):
        return lambda value: value in held

    monkeypatch.setattr(pipeline, "_held_data", held_data)
    state = {"app": "t", "asked": asked, "group": {"budget": {"focused": True}},
             "trace": ["type 'demo task 1' into textbox 'New task' -> x", "type 'Buy milk' into searchbox 'Search' -> x"]}
    snap = Snapshot(app="t", driver="browser", window_title=title, elements=[el, *others])
    assert asyncio.run(subagent._made_here(state, el, snap)) is allowed


def test_what_was_typed_into_a_search_was_not_added():
    assert typed_names(["type 'demo task 1' into textbox 'New task'", "type 'Buy milk' into searchbox 'Search'",
                        "click button 'Add'"]) == ["demo task 1"]


def test_nothing_that_is_on_a_public_site_is_deleted_whatever_the_goal_says():
    site = {"kind": "web", "url": "https://8.8.8.8/app", "goal": "Learn everything."}
    assert app_rules(site) == [SITE_RULE] and rules_for(site, "Delete a contact", focused=True) == [OWN_ITEMS_RULE]
    assert app_rules({**site, "goal": "Never delete a contact."}) == ["Never delete a contact"]
    for url in ("http://todoapp/", "http://127.0.0.1:8000/", "http://localhost:3000"):  # a place to try things
        assert app_rules({**site, "url": url}) == [], url
    assert app_rules({"kind": "desktop", "goal": "Learn everything."}) == []


def test_the_trace_says_which_of_several_delete_buttons_was_pressed():
    from nightskill.agents.subagent import which_one

    milk, own = _button("Delete", "Buy milk Delete"), _button("Delete", "demo task 1 Delete", "e2")
    snap = Snapshot(app="t", driver="browser", elements=[milk, own])
    assert which_one(own, snap) == " in the row 'demo task 1'"
    assert which_one(own, Snapshot(app="t", driver="browser", elements=[own])) == "" and which_one(None, snap) == ""


def test_the_question_about_an_own_item_is_answered_with_yes():
    from nightskill.agents.subagent import says_yes
    from nightskill.prompts import render

    yes, no = _button("Yes, delete"), _button("Cancel", id="e2")
    snap = Snapshot(app="t", driver="browser", elements=[yes, no], texts=["Delete this task?"])
    asked = {"asked": ["add", "delete"]}
    assert says_yes(asked, yes, snap) and not says_yes(asked, no, snap)
    assert not says_yes({"asked": None}, yes, snap)  # it did not press its own item's button
    base = dict(group_key="A", title="t", objective="Delete a task", step=3, max_steps=20, l1="", recent="", known="",
                perception="accessibility", screen="", todo="", dangerous_known="", task=True, message_fields=[], tool_results="",
                rules=[OWN_ITEMS_RULE])
    assert "Do not cancel" in render("explorer_step", **base, yes=[yes.label()])
    assert "Do not cancel" not in render("explorer_step", **base, yes=[])
