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
    assert M.correct(spec, said) and not spec.tests[0].drawn and not spec.params  # its mark says it, not the picture
    assert M.correct(spec, "inconclusive: the tool read 'checked', the same as before it acted")
    case = spec.tests[0]
    assert (case.args[0].value, case.expect_equals, case.contrast[0].value) == ("off", "unchecked", "on")
    assert spec.steps[1].state_from == "state" and spec.params[0].options == ["on", "off"]
    assert not M.correct(tool("vault_hide_passwords", steps), "inconclusive: the tool read 'unchecked', the same as before it acted")  # the click did nothing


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


NODE = [{"op": "click", "role": "push button", "name": "Add Node..."}, {"op": "type", "role": "text", "name": "Node Name", "text": "{name}"},
        {"op": "click", "role": "push button", "name": "OK"}, {"op": "read", "source": "element", "role": "text", "name": ""}]


def test_a_tool_that_worked_reads_where_the_screen_shows_it() -> None:
    spec = tool("notes_add_node", NODE, ("name",), args=[{"name": "name", "value": 'Bo "1"'}], expect_contains='Bo "1"')
    said = 'AssertionError: It shows in rows: "Bo \\"1\\"". got \'\', the same as before it acted'
    assert M.correct(spec, said)
    assert (spec.steps[-1].source, spec.steps[-1].name, len(spec.steps)) == ("rows", None, 4)
    assert (spec.tests[0].expect_contains, spec.tests[0].fresh, spec.tests[0].check) == ('Bo "1"', True, None)
    assert not M.read_where_it_shows(spec, said)  # it reads there already: something else is wrong
    closes = tool("notes_add_node", [*NODE, {"op": "click", "role": "push button", "name": "Close"}], ("name",))
    assert M.correct(closes, said) and [st.op for st in closes.steps] == ["click", "type", "click", "read", "click"]
    assert not M.correct(tool("notes_add_node", NODE, ("name",)), "AssertionError: got ''")
    answers = tool("notes_find", NODE, expect_contains="Matches")
    told = 'AssertionError: It shows in answer: "sample". got "The pattern \'sample\' was not found"'
    assert M.correct(answers, told) and answers.tests[0].expect_contains == "sample" and answers.steps[-1].source == "element"


def test_the_runtime_says_where_a_value_of_the_call_came_up(monkeypatch) -> None:
    from nightskill.runtime import ns_runtime as rt

    def screen(*rows: str, text: str = "") -> dict:
        return {"elements": [{"role": "list item", "name": r} for r in rows], "texts": [text], "window_title": "Notes"}
    now = {"snap": screen("Old")}
    monkeypatch.setattr(rt, "snapshot", lambda: now["snap"])
    was = rt.everywhere()
    now["snap"] = screen("Old", "Shopping")
    assert rt.shown_note(was, {"name": "shopping", "kind": "Plain"}) == 'It shows in rows: "shopping". '
    assert rt.shown_note(was, {}) == 'It shows in rows: "Shopping". '  # a new row, and no value of the call
    assert rt.shown_note(was, {"count": "7"}) == 'It shows in rows: "Shopping". '  # a digit alone proves nothing
    now["snap"] = screen("Old", text="Saved as Shopping")
    assert rt.shown_note(was, {"name": "Shopping"}) == 'It shows in texts: "Shopping". '
    now["snap"] = screen("Old")
    assert rt.shown_note(was, {"name": "Old"}) == ""  # it was there before the call
    assert rt.shown_note(was, {"name": "sample"}, "The pattern 'sample' was not found") == 'It shows in answer: "sample". '
    monkeypatch.setattr(rt, "snapshot", lambda: 1 / 0)
    assert rt.everywhere() == {} and rt.shown_note(was, {"name": "Shopping"}) == ""


def test_a_tool_that_stopped_at_an_ok_presses_it_and_reads_what_a_message_says() -> None:
    stays = "ToolError: every step ran, but the window {!r} is still open, with the buttons {}: the app did not finish."
    spec = tool("notes_insert_image", NODE)
    assert M.correct(spec, stays.format("Image", "'Cancel', 'OK'"))
    assert [(st.op, st.name) for st in spec.steps[2:]] == [("click", "OK"), ("click", "OK"), ("read", "")]
    found = tool("notes_find", NODE)
    assert M.correct(found, stays.format("0 Matches", "'OK'"))
    assert [(st.op, st.source, st.optional) for st in found.steps[-2:]] == [("read", "texts", False), ("click", None, True)]
    assert not M.press_on(found, stays.format("0 Matches", "'OK'"))  # once
    assert not M.correct(tool("notes_x", NODE), stays.format("Choose", "'OK', 'Apply', 'Cancel'"))  # which one it is, is not known


def test_a_tool_that_reads_a_control_that_is_not_there_reads_the_screen() -> None:
    spec = tool("notes_replace", NODE)
    assert M.correct(spec, "ToolError: element {'role': 'text', 'name': ''} not found to read. If the app changed")
    assert spec.steps[-1].source == "texts"
    assert not M.correct(spec, "ToolError: element {'role': 'text', 'name': ''} not found to read. If the app changed")


def test_a_call_that_begins_with_a_field_takes_the_only_one_when_its_name_is_gone(monkeypatch) -> None:
    from nightskill.runtime import ns_runtime as rt

    field = {"id": "e6", "role": "text", "name": "", "states": ["focused", "editable"]}
    snap = {"elements": [field], "windows": ["Calc"], "window_title": "Calc"}
    monkeypatch.setattr(rt, "snapshot", lambda: snap)
    monkeypatch.setattr(rt, "_acted", False)
    rt._first_field.clear()
    want = {"role": "text", "name": "Type an expression here"}
    assert rt._only_field({**want, "name": ""}) is None and rt._only_field({"role": "push button", "name": "OK"}) is None
    assert rt._only_field(want) == "e6"
    monkeypatch.setattr(rt, "_acted", True)
    assert rt._only_field(want) == "e6"  # the next step of the same call
    assert rt._only_field({"role": "text", "name": "File name:"}) is None  # a window that did not open
    monkeypatch.setattr(rt, "_acted", False)
    snap["elements"] = [field, {**field, "id": "e7"}]
    assert rt._only_field(want) is None
    snap["elements"] = [{**field, "name": "Search"}]
    assert rt._only_field(want) is None
    rt._first_field.clear()


def test_a_choice_in_a_menu_is_proved_by_its_mark() -> None:
    steps = [{"op": "click", "role": "menu", "name": "Settings"}, {"op": "click", "role": "menu item", "name": "{unit}"}]
    spec = tool("calc_set_unit", steps, ("unit",), args=[{"name": "unit", "value": "Degree"}])
    assert M.correct(spec, "AssertionError: got 'ok'")
    assert (spec.steps[-1].source, spec.steps[-1].name, spec.tests[0].expect_equals) == ("state", "{unit}", "checked")
    drawn = tool("calc_engineering", [*steps, {"op": "read", "source": "texts"}], drawn=True)
    same = "inconclusive: the tool read 'Calc' and the picture of the app is the same as before it acted"
    assert M.correct(drawn, same) and drawn.steps[-1].source == "state" and not drawn.tests[0].drawn
    assert not M.read_the_mark(tool("calc_engineering", [*steps, {"op": "read", "source": "texts"}]), "The picture of the app did change. got 'x', the same as before it acted")
    nothing = tool("calc_select", [{"op": "key", "keys": "ctrl+a"}])
    assert M.correct(nothing, "AssertionError: got 'ok'") and nothing.steps[-1].source == "texts"


def test_a_tool_that_saves_gets_the_full_path_of_the_file() -> None:
    steps = [{"op": "click", "role": "menu item", "name": "Save..."}, {"op": "type", "role": "text", "name": "File name:", "text": "{file_name}"},
             {"op": "key", "keys": "Return"}, {"op": "read", "source": "window"}]
    spec = tool("calc_save_session", steps, ("file_name",), args=[{"name": "file_name", "value": "one.json"}])
    path = str(samples.samples_dir() / "one.json")
    said = "inconclusive: the tool read 'Calc', the same as before it acted"
    assert M.correct(spec, said)
    assert spec.tests[0].args[0].value == path and spec.tests[0].expect_contains == f"Saved {path}" and "full path" in spec.params[0].description
    assert not M.give_the_full_path(spec, said)
    assert not M.correct(tool("calc_open_session", steps, ("file_name",), args=[{"name": "file_name", "value": "one.json"}]), said)


def test_a_button_of_another_name_is_taken_when_it_is_the_only_one() -> None:
    steps = [{"op": "click", "role": "push button", "name": "Open"}, {"op": "read", "source": "window"}]
    said = "ToolError: click failed: element not found in the current screen: push button 'Open'. There are: 'Save', 'Cancel'. The window"
    spec = tool("calc_export", steps)
    assert M.correct(spec, said) and spec.steps[0].name == "Save"
    assert not M.correct(tool("calc_export", steps), said.replace("'Save'", "'Save', 'Apply'"))
    asked = tool("calc_add", [{"op": "click", "role": "push button", "name": "Add Row"}])
    assert not M.correct(asked, said.replace("'Open'", "'Add Row'"))


def test_the_runtime_calls_of_the_templates_are_all_allowed() -> None:
    import re
    from pathlib import Path

    from nightskill.generation import plain

    for f in Path(plain.__file__).parent.glob("templates/*.py.j2"):
        assert set(re.findall(r"\brt\.(\w+)", f.read_text())) <= plain.RUNTIME, f.name


def test_a_test_takes_a_row_that_is_there() -> None:
    steps = [{"op": "click", "role": "table cell", "name": "{title}"}, {"op": "key", "keys": "ctrl+d"}, {"op": "read", "source": "items"}]
    spec = tool("vault_clone", steps, ("title",), args=[{"name": "title", "value": "test entry"}], expect_contains="test entry - Clone")
    said = ("ToolError: click failed: element not found in the current screen: table cell 'test entry'. There are: 'Root', 'Example one', "
            "'https://example.com'. If the app changed")
    assert M.correct(spec, said)
    assert (spec.tests[0].args[0].value, spec.tests[0].expect_contains) == ("Example one", "Example one - Clone")
    assert not M.correct(spec, said)  # the name is no value of the call any more
    fixed = tool("vault_open", [{"op": "click", "role": "list item", "name": "Advanced"}])
    assert not M.correct(fixed, said.replace("table cell 'test entry'", "list item 'Advanced'"))


def test_a_call_leaves_the_page_the_last_one_opened(monkeypatch) -> None:
    from nightskill.runtime import ns_runtime as rt

    def screen(*names: str) -> dict:
        return {"window_title": "Vault", "elements": [{"role": "push button", "name": n, "window": "Vault"} for n in names]}
    sent = []

    class Client:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def post(self, path, json):
            sent.append(json["selector"]["name"])
            return self

        def json(self): return {"ok": True}
    monkeypatch.setattr(rt, "_client", Client)
    monkeypatch.setattr(rt, "snapshot", lambda: screen("Close", "OK", "Cancel"))
    monkeypatch.setattr(rt, "_acted", False)
    monkeypatch.setattr(rt, "_warning", "")
    monkeypatch.setattr(rt, "_page_left", "")
    assert not rt._leave_page()  # nobody left one open: it may be the person's own
    monkeypatch.setattr(rt, "_page_left", "Cancel")
    assert rt._leave_page() and sent == ["Cancel"] and "left open was closed with 'Cancel'" in rt._warning
    assert not rt._leave_page()
    monkeypatch.setattr(rt, "_page_left", "Cancel")
    monkeypatch.setattr(rt, "_acted", True)
    assert not rt._leave_page() and sent == ["Cancel"]


def test_a_refusal_of_the_app_proves_nothing() -> None:
    def problem(expects: str, **more):  # noqa: ANN003, ANN202
        spec = tool("notes_widen_box", [{"op": "click", "role": "menu item", "name": "Increase Box Width"}, {"op": "read", "source": "texts"}],
                    expect_contains=expects, **more)
        return S.validate_spec(spec, {1}, seen={"menu item": {"Increase Box Width"}}) or ""
    for said in ("No CodeBox is Selected.", "Unable to fetch favicon", "Error: no such file", "The pattern 'zzzz' was not found"):
        assert "when it did not do it" in problem(said), said
    for said in ("No exposed passwords in the database", "Notes of Monday", "3 matches found", "The box is not selected by this"):
        assert "when it did not do it" not in problem(said), said


def test_a_call_goes_back_to_the_view_it_needs(monkeypatch) -> None:
    from nightskill.runtime import ns_runtime as rt

    view = ["tasks"]

    def screen() -> dict:
        return {"elements": [{"id": n, "role": "toggle button", "path": f"0.1.{i}.0", "states": ["checked"] if view[0] == n else []}
                             for i, n in enumerate(("gantt", "tasks", "people"))]}
    before = screen()
    view[0] = "people"
    assert rt._switched(before, screen()) == [("toggle button", "0.1.1.0")]
    assert rt._switched(before, {"elements": []}) == [] == rt._switched(before, before)

    class Client:
        def __enter__(self):  # noqa: ANN204
            return self

        def __exit__(self, *a):  # noqa: ANN002, ANN204
            return False

        def post(self, path, json):  # noqa: ANN001, ANN202
            view[0] = json["element_id"]

    def add_task() -> str:
        if view[0] != "tasks":
            raise rt.ToolError("click failed: element not found in the current screen: menu item 'Insert Task'")
        return "added"
    for name, value in {"_client": Client, "snapshot": screen, "_acted": False, "_began": False, "_warning": "", "_views": []}.items():
        monkeypatch.setattr(rt, name, value)
    with pytest.raises(rt.ToolError):
        rt._in_the_right_view(add_task)  # no call of ours changed the view
    monkeypatch.setattr(rt, "_views", [("toggle button", "0.1.0.0"), ("toggle button", "0.1.1.0")])
    assert rt._in_the_right_view(add_task) == "added" and view == ["tasks"] and "another view" in rt._warning
    view[0] = "people"
    monkeypatch.setattr(rt, "_began", True)  # half of its work is done: no second start
    with pytest.raises(rt.ToolError):
        rt._in_the_right_view(add_task)
    assert view == ["people"]


def _graph() -> tuple[list[dict], list[dict]]:
    def edge(a: str, b: str, role: str, name: str, **more) -> dict:  # noqa: ANN003
        return {"from_hash": a, "to_hash": b, "action": {"kind": "click", "selector": {"role": role, "name": name}}, **more}
    states = [{"hash": "home", "elements": ["e1 menu 'View'", "e2 menu 'Actions'", "e3 toggle button 'People'"]},
              {"hash": "view", "elements": ["e1 check menu item 'Usage'"]},
              {"hash": "people", "elements": ["e1 menu 'Actions'", "e9 push button 'Edit Groups' (toolbar)"]},
              {"hash": "actions", "elements": ["e4 menu item 'Insert Person...'"]},
              {"hash": "usage", "elements": ["e7 push button 'Zoom'"]}, {"hash": "about", "elements": ["e8 push button 'Close'"]}]
    edges = [edge("home", "people", "toggle button", "People"), edge("people", "actions", "menu", "Actions"),
             edge("home", "view", "menu", "View"), edge("view", "usage", "check menu item", "Usage"),
             edge("home", "about", "push button", "About"), edge("home", "?", "push button", "Zoom")]
    return states, edges


def test_a_tool_goes_to_the_view_its_control_lives_in() -> None:
    from nightskill.generation.mend import correct, way_from

    way = way_from(*_graph())
    t = tool("app_add_person", [dict(op="click", role="menu", name="Actions"), dict(op="click", role="menu item", name="Insert Person...")])
    why = "click failed: element not found in the current screen: menu item 'Insert Person...'. The app may have changed"
    assert correct(t, why, way) and [s.name for s in t.steps] == ["People", "Actions", "Insert Person..."]
    assert not correct(t, why, way)  # it goes there already: the cause is another one
    u = tool("app_zoom", [dict(op="click", role="push button", name="Zoom")])
    assert correct(u, "click failed: element not found in the current screen: push button 'Zoom'", way)
    assert [s.name for s in u.steps] == ["View", "Usage", "Zoom"]
    about = tool("app_close", [dict(op="click", role="push button", name="Close")])  # a button opened it, no view
    assert not correct(about, "click failed: element not found in the current screen: push button 'Close'", way)
    assert way_from([], [])("push button", "Zoom") == []


def test_a_window_is_closed_by_the_button_it_has() -> None:
    from nightskill.generation.mend import correct

    t = tool("app_add_task", [dict(op="click", role="push button", name="Insert"), dict(op="click", role="push button", name="Close"),
                              dict(op="read", source="window")])
    why = "click failed: element not found in the current screen: push button 'Close'. There are: 'Cancel', 'Insert'. The window"
    assert correct(t, why) and [s.name for s in t.steps][:2] == ["Insert", "Cancel"]
    u = tool("app_add_task", [dict(op="click", role="push button", name="Insert"), dict(op="click", role="push button", name="Close")])
    assert correct(u, "every step ran, but the window 'Insert Task' is still open, with the buttons 'Cancel', 'Insert' and the fields 'Work'")
    assert u.steps[1].name == "Cancel"


SAME = "AssertionError: inconclusive: the tool read 'plan - Planner', the same as before it acted, so the test cannot tell"


def test_a_setting_is_proven_by_opening_its_window_again() -> None:
    t = tool("app_set_owner", [dict(op="click", role="menu", name="Project"), dict(op="click", role="menu item", name="Properties"),
                               dict(op="type", role="text", name="Owner", text="{owner}"), dict(op="click", role="push button", name="Close"),
                               dict(op="read", source="window")], ("owner",), args=[S.ArgValue(name="owner", value="Nora")], expect_contains="Planner")
    assert M.correct(t, SAME)
    assert [(s.op, s.name) for s in t.steps[3:]] == [("click", "Close"), ("click", "Project"), ("click", "Properties"), ("read", "Owner"), ("key", None)]
    assert t.tests[0].expect_contains == "Nora" and not M.open_it_again(t, SAME)
    fixed = tool("app_zoom", [dict(op="type", role="text", name="Zoom", text="50"), dict(op="click", role="push button", name="OK")])
    assert not M.open_it_again(fixed, SAME)  # no argument and no window: nothing to compare


def test_a_removed_row_is_proven_by_its_absence() -> None:
    t = tool("app_remove_task", [dict(op="click", role="table cell", name="{task}"), dict(op="click", role="push button", name="Remove")],
             ("task",), args=[S.ArgValue(name="task", value="Example three")], expect_contains="Example one")
    why = "inconclusive: app_read_tasks already returned 'Example one' before the tool acted"
    assert M.correct(t, why) and t.tests[0].expect_contains == "'Example three' is gone (checked by nightskill)."
    assert not M.prove_it_is_gone(t, why)


def test_a_window_for_the_next_entry_is_closed() -> None:
    t = tool("app_add_task", [dict(op="type", role="text", name="Name", text="x"), dict(op="click", role="push button", name="Insert"), dict(op="read", source="rows")])
    why = "every step ran, but the window 'Insert Task' is still open, with the buttons 'Cancel', 'Insert' and the fields 'Name'"
    assert M.correct(t, why) and [s.name for s in t.steps] == ["Name", "Insert", "Cancel", None]


def test_the_entry_is_read_and_not_its_menu() -> None:
    t = tool("app_show_lines", [dict(op="click", role="menu", name="View"), dict(op="click", role="check menu item", name="Lines"),
                                dict(op="read", source="state", role="menu", name="View")], expect_equals="checked", expect_contains=None)
    assert M.correct(t, "got 'unchecked', the same as before it acted") and (t.steps[-1].role, t.steps[-1].name) == ("check menu item", "Lines")


def test_a_command_of_a_menu_has_no_mark() -> None:
    t = tool("app_statistics", [dict(op="click", role="menu", name="Tools"), dict(op="click", role="menu item", name="Map statistics"), dict(op="read", source="window")])
    assert M.correct(t, SAME) and (t.steps[-1].source, t.tests[0].expect_equals) == ("state", "checked")
    why = "got 'unchecked', the same as before it acted"
    assert M.correct(t, why) and (t.steps[-1].source, t.tests[0].expect_equals, t.tests[0].drawn) == ("texts", None, True)
    assert not M.read_the_mark(t, SAME)  # not back and forth


def test_a_read_that_names_its_field_reads_that_field() -> None:
    t = tool("app_owner", [dict(op="read", role="text", name="Owner"), dict(op="read", source="window", role="text", name="Owner"), dict(op="read"),
                           dict(op="read", role="push button", name="Find")])
    M.type_what_is_given(t)
    assert [s.source for s in t.steps] == ["element", "window", None, None]


def test_an_assistant_that_counts_its_pages_is_gone_through() -> None:
    t = tool("app_new_file", [dict(op="click", role="push button", name="New"), dict(op="read", source="window")])
    why = "every step ran, but the window 'New file (1 of 4)' is still open, with the buttons 'Cancel', 'Previous', 'Following': the app did not finish"
    assert M.correct(t, why) and [s.name for s in t.steps] == ["New", "Following", "Following", "Following", None]
    why = "every step ran, but the window 'New file (4 of 4)' is still open, with the buttons 'Cancel', 'Previous', 'Close': the app did not finish"
    assert M.correct(t, why) and [s.name for s in t.steps][-2:] == ["Close", None]


def test_a_path_that_is_typed_is_confirmed_with_return() -> None:
    t = tool("app_open_folder", [dict(op="type", role="text", name="Directory:", text="{folder}"), dict(op="click", role="push button", name="Choose"),
                                 dict(op="read", source="window")], ("folder",), args=[S.ArgValue(name="folder", value="/tmp/samples")])
    why = ("every step ran, but the window 'Find Directory' is still open, with the buttons 'Create New Folder', 'Cancel' and the fields "
           "'Directory:' (/tmp/samples): the app did not finish")
    assert M.correct(t, why) and [(s.op, s.keys) for s in t.steps][2] == ("key", "Return")
    assert not M.confirm_the_path(t, why)


def test_a_panel_is_shown_by_the_menu_entry_that_brought_it_up() -> None:
    from nightskill.generation.mend import way_from

    def go(a: str, b: str, role: str, name: str) -> dict:
        return {"from_hash": a, "to_hash": b, "action": {"kind": "click", "selector": {"role": role, "name": name}}, "dangerous": False}
    states = [{"hash": "main", "window": "Calc", "elements": ["e1 menu 'View'"]},
              {"hash": "menu", "window": "Calc", "elements": ["e1 menu 'View'", "e2 menu item 'Keypad' [checked]", "e3 menu item 'Font...'"]},
              {"hash": "keys", "window": "Calc", "elements": ["e1 menu 'View'", "e2 push button 'sin'"]},
              {"hash": "font", "window": "Font", "elements": ["e1 push button 'Bold'"]}]
    way = way_from(states, [go("main", "menu", "menu", "View"), go("menu", "keys", "menu item", "Keypad"), go("menu", "font", "menu item", "Font...")])
    assert [(s.role, s.name) for s in way("push button", "sin")] == [("menu", "View"), ("menu item", "Keypad")]
    assert way("push button", "sin")[1].state == "on"  # choosing it again would hide the panel
    assert way("push button", "Bold") == []  # a window of its own, no view
    t = tool("calc_sin", [dict(op="type", role="text", name="Input", text="30"), dict(op="click", role="push button", name="sin")])
    assert M.correct(t, "click failed: element not found in the current screen: push button 'sin'. If the app changed", way)
    assert [s.name for s in t.steps] == ["View", "Keypad", "Input", "sin"]


def test_a_test_opens_a_sample_first_when_its_control_is_not_there() -> None:
    from nightskill import samples

    folder = str(samples.samples_dir())
    opener = tool("tags_open_file", [dict(op="type", role="text", name="File name:", text="{path}")], ("path",),
                  args=[S.ArgValue(name="path", value=f"{folder}/photo.png")])
    t = tool("tags_set_title", [dict(op="click", role="table cell", name="sound.wav"), dict(op="read", source="window")])
    why = "click failed: element not found in the current screen: table cell 'sound.wav'. If the app changed"
    assert not M.correct(t, why) and M.correct(t, why, None, [opener])
    assert [(c.tool, c.args[0].value) for c in t.tests[0].setup] == [("tags_open_file", f"{folder}/sound.wav")]
    assert not M.open_something_first(t, why, [opener])  # once


def test_a_find_and_replace_window_is_closed_after_its_work() -> None:
    def replace() -> S.ToolSpec:
        return tool("app_replace", [dict(op="type", role="text", name="Find what", text="{find}"), dict(op="click", role="push button", name="Replace All"),
                                    dict(op="read", source="window")], ("find",), args=[S.ArgValue(name="find", value="a")])
    why = "every step ran, but the window 'Find and Replace' is still open, with the buttons 'Next', 'Replace', 'Replace All', '{}' and the fields 'Find what'"
    t = replace()
    assert M.correct(t, why.format("Close")) and [s.name for s in t.steps] == ["Find what", "Replace All", "Close", None]
    assert not M.close_after_adding(replace(), why.format("Cancel"))  # Cancel may take it back
