"""The user's own rules in an app's goal: the explorer sees them, and a control they name is never pressed."""

from nightskill.agents.safety import forbidden_by_rules, goal_rules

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
