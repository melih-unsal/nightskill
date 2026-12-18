"""New tools get short names and plain descriptions; shipped tools keep theirs."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from nightskill.generation.specs import (ToolSpec, simple_description, simple_name, simplify_batch,
                                         split_sentences)

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize(("raw", "short"), [
    ("libreoffice_writer_open_word_count_dialog", "libreoffice_writer_open_word_count"),
    ("todo_add_the_task", "todo_add_task"),
    ("todo_click_add_button", "todo_click_add"),
    ("calc_calc_add", "calc_add"),
    ("todo_list_list", "todo_list"),
    ("Todo Add Task", "todo_add_task"),
    ("todo_button", "todo_button"),  # nothing else to keep: the word stays
    ("app_" + "_".join(["word"] * 3 + [f"w{i}" for i in range(20)]), None),
])
def test_names_lose_filler_and_stay_short(raw: str, short: str | None) -> None:
    prefix = raw.split("_")[0].lower() if "_" in raw else "todo"
    name = simple_name(raw, prefix)
    if short:
        assert name == short
    assert len(name) <= 48 and not name.endswith("_") and simple_name(name, prefix) == name


def test_descriptions_keep_what_it_does_what_to_call_first_and_what_it_returns() -> None:
    d = ("Use to count regex matches in a test string on the main regex101 editor. Type the pattern and the test "
         "string, then read the match count shown in the results button. Returns the match count text (e.g. "
         "'2 matches').")
    assert simple_description(d, "regex101") == ("Count regex matches in a test string on the main regex101 editor. "
                                                 "Returns the match count text (e.g. '2 matches').")
    d = ("Set the value of the selected cell. Use after navigating to it. The cell must be selected first via "
         "calc_navigate_to_cell. Returns the content of the cell.")
    out = simple_description(d, "calc")
    assert "calc_navigate_to_cell" in out and "Use after navigating" not in out and out.endswith("content of the cell.")
    assert simple_description("this tool lists tasks", "todo") == "Lists tasks."
    assert split_sentences("Pick a flavor (e.g. Python. Or Go). Returns it.") == ["Pick a flavor (e.g. Python. Or Go).",
                                                                                   "Returns it."]


def test_the_first_sentence_always_stays_whole() -> None:
    first = "Open the report " + "and read every figure " * 15 + "."
    out = simple_description(first + " Returns the figures.", "x")
    assert out.startswith(first.strip()) and len(out) > 240  # never cut in the middle of what the tool does


def test_every_hub_description_simplifies_to_itself_again() -> None:
    index = json.loads((ROOT / "outputs" / "hub.json").read_text())
    for e in index["apps"]:
        prefix = e["name"].replace("-", "_")
        for t in e["tools"]:
            once = simple_description(t["description"], prefix)
            assert simple_description(once, prefix) == once and once
            assert simple_name(simple_name(t["name"], prefix), prefix) == simple_name(t["name"], prefix)


def _tool(name: str, setup: str | None = None, description: str = "Does it. Returns it.") -> ToolSpec:
    tests = [{"args": [], "setup": [{"tool": setup, "args": []}] if setup else []}]
    return ToolSpec.model_validate({"name": name, "description": description, "steps": [{"op": "read"}],
                                    "returns": "text", "tests": tests})


def test_a_batch_is_renamed_together_with_its_test_setups() -> None:
    tools = [_tool("todo_add_the_task"), _tool("todo_delete_task_button", setup="todo_add_the_task",
                                                  description="Delete a task. Call todo_add_the_task first. Returns the list.")]
    renames = simplify_batch(tools, "todo", taken=set())
    assert renames == {"todo_add_the_task": "todo_add_task", "todo_delete_task_button": "todo_delete_task"}
    assert tools[1].tests[0].setup[0].tool == "todo_add_task"
    assert "todo_add_task first" in tools[1].description


def test_a_short_name_that_is_taken_keeps_the_long_one() -> None:
    tools = [_tool("todo_add_task_dialog")]
    assert simplify_batch(tools, "todo", taken={"todo_add_task"}) == {}
    assert tools[0].name == "todo_add_task_dialog"
