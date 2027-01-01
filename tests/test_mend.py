"""Corrections of a failed tool made without a model."""

import pytest

from nightskill import samples
from nightskill.generation import mend as M
from nightskill.generation import specs as S


def tool(name: str, steps: list[dict], params: tuple[str, ...] = (), **case) -> S.ToolSpec:
    case = {"args": [], "expect_contains": "CherryTree", "fresh": True, **case}
    return S.ToolSpec(name=name, description="d", returns="r", steps=[S.Step(**st) for st in steps], tests=[S.TestCase(**case)],
                      params=[S.Param(name=p, type="string", description="d") for p in params])


PDF = [{"op": "click", "role": "push button", "name": "Export To PDF"}, {"op": "click", "role": "push button", "name": "OK"},
       {"op": "read", "source": "window"}]
OPEN = ("ToolError: every step ran, but the window 'Save File as' is still open, with the buttons 'Cancel', 'Save' and the fields "
        "'Name:' (Example one.pdf): the app did not finish.")


def test_an_export_that_stopped_at_the_file_window_gets_a_path_and_saves() -> None:
    spec = tool("notes_export_pdf", PDF)
    assert M.waits_for_a_file(OPEN) and M.correct(spec, OPEN)
    path = str(samples.samples_dir() / "result.pdf")
    assert [(st.op, st.name) for st in spec.steps] == [("click", "Export To PDF"), ("click", "OK"), ("type", "Name:"), ("click", "Save"), ("read", None)]
    assert spec.steps[2].text == "{file_path}" and spec.tests[0].args[0].value == path and spec.tests[0].expect_contains == f"Saved {path}"
    spec.evidence = [1]
    assert S.validate_spec(spec, {1}, []) is None
    assert not M.correct(spec, OPEN)  # it types a name already: something else is wrong
    assert not M.correct(tool("notes_open_file", PDF), OPEN)  # it writes nothing


def test_the_runtime_names_the_fields_the_correction_reads(monkeypatch) -> None:
    from nightskill.runtime import ns_runtime as rt

    def el(role: str, name: str, value: str = "") -> dict:
        return {"role": role, "name": name, "value": value, "window": "Save as", "states": ["editable"] if role == "text" else []}
    snap = {"elements": [*(el("push button", n) for n in ("Back", "Forward", "Up", "Home", "New Folder", "Cancel", "Save")),
                         el("text", "File name:", "Vault.kdbx"), {**el("text", "Search"), "window": "Main"}]}
    monkeypatch.setattr(rt, "snapshot", lambda: snap)
    said = rt._asks("Save as")
    assert said == ", with the buttons 'Cancel', 'Save' and the fields 'File name:' (Vault.kdbx)"
    assert M.waits_for_a_file(f"the window 'Save as' is still open{said}: the app did not finish")


def test_a_question_about_the_delete_is_answered_yes_and_no_other_one() -> None:
    steps = [{"op": "click", "role": "menu item", "name": "Delete Node"}]
    asks = ("the app answered with a message, 'Question': Are you sure to Delete the node 'A'?. The window it left open was cancelled. "
            "Settle what it asks about, then call the tool again, or answer it: notes_answer_question with one of its buttons, 'No' or 'Yes'.")
    spec = tool("notes_delete_node", steps)
    assert M.correct(spec, asks) and (spec.steps[-1].name, spec.steps[-1].optional) == ("Yes", True)
    assert not M.correct(tool("notes_close", steps), asks) and not M.correct(tool("notes_delete_node", steps), asks.replace("Delete", "Save"))


def test_a_deleted_row_that_is_gone_is_the_proof() -> None:
    spec = tool("notes_delete_node", [{"op": "click", "role": "table row", "name": "{node}"}], ("node",),
                args=[{"name": "node", "value": "Bo's"}])
    said = """AssertionError: got "ok\\n\\"Bo's\\" is gone (checked by nightskill)." """.replace('\\"', '"')
    assert M.correct(spec, said)
    assert spec.tests[0].expect_contains == "\"Bo's\" is gone (checked by nightskill)."
    assert not M.correct(spec, said)


def test_a_button_that_sets_and_unsets_acts_each_time() -> None:
    steps = [{"op": "click", "role": "push button", "name": "Set/Unset Numbered List"}, {"op": "read", "source": "texts"}]
    said = "not repeatable: called again right after the first call it returned 'one'."
    spec = tool("notes_numbered_list", steps)
    assert M.correct(spec, said) and spec.again and "a second call takes it back" in spec.description
    assert not M.correct(tool("notes_add_line", [{**steps[0], "name": "Add Line"}, steps[1]]), said)


def test_a_switch_that_is_on_at_the_start_is_turned_off_and_on() -> None:
    steps = [{"op": "click", "role": "menu", "name": "View"}, {"op": "click", "role": "menu item", "name": "Hide Passwords", "state": "on"},
             {"op": "read", "role": "menu item", "name": "Hide Passwords", "source": "state"}]
    said = "inconclusive: the tool read 'checked' and the picture of the app is the same as before it acted"
    spec = tool("vault_hide_passwords", steps, expect_contains=None, expect_equals="checked", drawn=True, fresh=False)
    assert M.correct(spec, said)
    case = spec.tests[0]
    assert (case.args[0].value, case.expect_equals, case.contrast[0].value) == ("off", "unchecked", "on")
    assert spec.steps[1].state_from == "state" and spec.params[0].options == ["on", "off"]
    assert not M.correct(tool("vault_hide_passwords", steps), said.replace("'checked'", "'unchecked'"))  # the click did nothing


def test_an_argument_no_step_uses_goes_and_its_sentence_with_it() -> None:
    spec = tool("notes_add_node", [{"op": "type", "role": "text", "name": "Node Name", "text": "{node_name}"}], ("node_name", "node_type"),
                args=[{"name": "node_name", "value": "A"}, {"name": "node_type", "value": "Rich"}])
    spec.description = "Adds a node named node_name. The node type is Rich or Plain."
    assert M.drop_unused(spec)
    assert [p.name for p in spec.params] == ["node_name"] == [a.name for a in spec.tests[0].args]
    assert spec.description == "Adds a node named node_name."
    alone = tool("calc_percent", [{"op": "click", "role": "push button", "name": "2"}], ("a",))
    assert not M.drop_unused(alone)  # nothing the caller says would reach the app


@pytest.mark.parametrize(("role", "op"), [("spin button", "type"), ("push button", "click")])
def test_a_value_is_typed_and_not_clicked(role: str, op: str) -> None:
    spec = tool("x_words", [{"op": "click", "role": role, "name": "Word Count", "text": "{n}"}], ("n",))
    M.type_what_is_given(spec)
    assert spec.steps[0].op == op


def test_what_is_typed_is_tested_by_another_picture_for_another_value() -> None:
    spec = tool("notes_insert_table", [{"op": "type", "role": "spin button", "name": "Columns", "text": "{columns}"}, {"op": "read", "source": "texts"}],
                ("columns",), args=[{"name": "columns", "value": "2"}])
    assert S.test_by_picture(spec)
    assert spec.tests[0].drawn and spec.tests[0].contrast[0].value == "4"
    assert S.another("0.5") == "1.0" and S.another("Bo") == "Other Bo"
