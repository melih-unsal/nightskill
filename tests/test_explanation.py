"""A tool that acts says what it did: {"result": ..., "explanation": "Length: 10 -> 5 cm; ..."}."""

import pytest

from nightskill.runtime import ns_runtime as rt


def _el(role, name, value=None, states=(), window="Rocket", **attrs):
    return {"role": role, "name": name, "value": value, "states": list(states), "window": window, "attrs": attrs}


def _snap(windows, elements=(), tables=()):
    return {"windows": windows, "window_title": windows[-1], "elements": list(elements), "tables": list(tables), "texts": ["ok"]}


SIMS = ["Name", "Motor", "Apogee"]


def test_the_screen_before_and_after_says_what_changed():
    before = _snap(["Rocket (a.ork)"], [_el("tree item", "Nose cone"), _el("tree item", "Fins"), _el("combo box", "Zoom", "50%"),
                                        _el("check box", "Show CG", states=["checked"])],
                   [{"columns": SIMS, "rows": [["Simulation 3", "C6-3", "279 m"], ["Simulation 4", "C6-5", "317 m"]]}])
    after = _snap(["*Rocket (a.ork)", "Notes"], [_el("tree item", "Nose cone"), _el("combo box", "Zoom", "75%"),
                                                 _el("check box", "Show CG")],
                  [{"columns": SIMS, "rows": [["Simulation 3", "C6-3", "279 m"], ["Simulation 4", "D12-7", "519 m"],
                                              ["Simulation 5", "C6-7", ""]]},
                   {"columns": ["Other"], "rows": [["was not on the screen before"]]}])
    assert rt.screen_changes(before, after) == [
        "window 'Notes' opened", "the document has unsaved changes now",
        "Simulation 4: Motor C6-5 -> D12-7, Apogee 317 m -> 519 m", "new row 'Simulation 5'",
        "Zoom: 50% -> 75%", "Show CG: on -> off", "'Fins' is not in the list any more"]
    assert rt.screen_changes(before, before) == []


@pytest.fixture
def call(monkeypatch):
    """rt.call_tool on a form with a Length field that is open during the call and closed after it."""
    state = {"snaps": 0, "length": "10"}

    def act(action, wait=None):
        name = (action.get("selector") or {}).get("name")
        if name == "Missing":
            raise rt.ToolError("element not found in the current screen")
        if action["kind"] == "type":
            old, state["length"] = state["length"], action["text"]
            return {"ok": True, "target": _el("spin button", "Length", old, unit="cm")}
        return {"ok": True, "target": _el("push button", name or "")}

    def snapshot():
        state["snaps"] += 1
        return _snap(["Rocket"])
    monkeypatch.setattr(rt, "_seen", None)  # the screen a test before this one looked at
    monkeypatch.setattr(rt, "_act", act)
    monkeypatch.setattr(rt, "snapshot", snapshot)
    monkeypatch.setattr(rt, "launch", lambda app: None)
    monkeypatch.setattr(rt, "gate", lambda *a: "allowed")
    monkeypatch.setattr(rt, "audit", lambda *a: None)
    monkeypatch.setattr(rt, "record_failure", lambda *a: None)
    monkeypatch.setattr(rt, "self_repair", lambda *a: "")
    monkeypatch.setattr(rt, "check_done", lambda *a: False)
    monkeypatch.setattr(rt.time, "sleep", lambda s: None)

    def run(field="Length", value="5", **extra):
        spec = {"name": "rocket_set_length", "params": [{"name": "length"}], "read_only": False, "destructive": False,
                "steps": [{"op": "type", "role": "spin button", "name": field, "text": "{length}"},
                          {"op": "click", "role": "push button", "name": "OK"}, {"op": "read", "source": "window"}], **extra}
        return rt.call_tool({"name": "rocket", "kind": "desktop"}, spec, {"length": value}), state
    return run


def test_a_set_field_is_told_with_its_value_before_although_its_form_is_closed(call):
    assert call()[0] == {"result": "Rocket", "explanation": "Length: 10 -> 5 cm"}
    assert call(value="5")[0]["explanation"] == "Length was 5 already"


def test_a_read_tool_and_a_switched_off_explanation_answer_the_result_alone(call, monkeypatch):
    assert call(read_only=True)[0] == {"result": "Rocket"}
    monkeypatch.setenv("NIGHTSKILL_EXPLAIN", "0")
    assert call(value="7")[0] == {"result": "Rocket"}


def test_a_failed_call_does_not_leave_its_explanation_to_the_next(call):
    call()
    with pytest.raises(rt.ToolError):
        call(field="Missing")
    assert call(read_only=True)[0] == {"result": "Rocket"}


def test_a_call_that_changed_nothing_on_the_screen_says_so():
    rt._changes.clear()
    assert rt.explain(_snap(["Rocket"]), _snap(["Rocket"])) == "no control, table or window the app shows is different after the call"
    rt._changes.append("x" * 2000)
    assert len(rt.explain(None, None)) <= rt.EXPLAIN_MAX + 5
    rt._changes.clear()


def test_calls_sent_at_once_run_one_after_the_other_in_their_order(monkeypatch):
    import threading
    import time

    log = []

    def run_tool(app, spec, params):
        log.append(("start", params["n"]))
        time.sleep(0.02)
        log.append(("end", params["n"]))
        return str(params["n"])
    monkeypatch.setattr(rt, "run_tool", run_tool)
    out = {}
    calls = [threading.Thread(target=lambda n=n: out.update({n: rt.call_tool({}, {}, {"n": n})})) for n in range(5)]
    for t in calls:
        t.start()
        time.sleep(0.002)  # the order they arrive in
    for t in calls:
        t.join(5)
    assert log == [(what, n) for n in range(5) for what in ("start", "end")]
    assert out == {n: {"result": str(n)} for n in range(5)}

    def fails(app, spec, params):
        raise rt.ToolError("no")
    monkeypatch.setattr(rt, "run_tool", fails)
    for _ in range(2):  # a call that failed gives its turn back
        with pytest.raises(rt.ToolError):
            rt.call_tool({}, {}, {})


def test_a_table_on_another_page_is_compared_with_how_the_last_call_left_it(monkeypatch):
    rt._changes.clear()
    monkeypatch.setattr(rt, "_tables_seen", {})

    def sims(apogee):
        return _snap(["Rocket"], tables=[{"columns": SIMS, "rows": [["Simulation 4", "C6-5", apogee]]}])
    design = _snap(["Rocket"])
    assert rt.explain(design, sims("317 m")) == ""  # the first time there is nothing to compare with
    assert rt.explain(design, sims("344 m")) == "Simulation 4: Apogee 317 m -> 344 m"
    assert "no control" in rt.explain(design, sims("344 m"))


def test_a_call_that_waited_too_long_is_not_run_behind_the_agent_s_back(monkeypatch):
    import threading

    started, go_on, ran = threading.Event(), threading.Event(), []

    def run_tool(app, spec, params):
        ran.append(params["n"])
        started.set()
        go_on.wait(5)
        return "ok"
    monkeypatch.setattr(rt, "run_tool", run_tool)
    monkeypatch.setattr(rt, "TURN_WAIT", 0.02)
    slow = threading.Thread(target=lambda: rt.call_tool({}, {}, {"n": 1}))
    slow.start()
    started.wait(5)
    with pytest.raises(rt.ToolError, match="nothing was done.*one at a time"):
        rt.call_tool({}, {}, {"n": 2})
    go_on.set()
    slow.join(5)
    assert rt.call_tool({}, {}, {"n": 3})["result"] == "ok" and ran == [1, 3]


def test_a_change_that_no_text_shows_is_told_by_the_picture(call, monkeypatch):
    """Inkscape's page was fit to the drawing, the answer said that nothing is different, and the agent gave up."""
    shots = [b"wide", b"fit"]
    monkeypatch.setattr(rt, "_shot", lambda: shots.pop(0) if len(shots) > 1 else shots[0])
    monkeypatch.setattr(rt, "drew", lambda one, two, least: one != two)
    monkeypatch.setattr(rt, "_note_change", lambda *a: None)
    assert call()[0]["explanation"] == "the picture in the window changed (compared by nightskill)"
    assert call()[0]["explanation"] == rt.SAME


def test_a_tool_whose_effect_is_only_drawn_says_whether_the_picture_changed(call, monkeypatch):
    """Audacity's Normalize changed the sound wave, and the answer was "nothing is different"."""
    shots = [b"flat", b"flat", b"wave"]
    monkeypatch.setattr(rt, "_shot", lambda: shots.pop(0) if len(shots) > 1 else shots[0])
    monkeypatch.setattr(rt, "drew", lambda one, two: one != two)
    drawn = {"tests": [{"drawn": True}]}
    assert call(**drawn)[0]["explanation"].endswith("-> 5 cm; the picture in the window changed (compared by nightskill)")
    monkeypatch.setattr(rt, "_note_change", lambda *a: None)
    shots[:] = [b"flat", b"wave"]
    assert call(**drawn)[0]["explanation"] == "the picture in the window changed (compared by nightskill)"
    assert rt.drawn_note(b"wave", wait=0) == "the picture in the window is the same as before the call"
    assert rt.drawn_note(None) == ""


def test_a_value_the_screen_shows_no_trace_of_is_told_as_that_before_the_rows(call, monkeypatch):
    """A dialog took the new formation and closed, the line-up stayed, and "343 -> 532" alone read as if it was done."""
    monkeypatch.setattr(rt, "_shot", lambda: b"same")
    monkeypatch.setattr(rt, "drew", lambda *a: False)
    answer = call()[0]
    assert answer["explanation"] == f"Length: 10 -> 5 cm; {rt.NOTHING_ELSE}" and list(answer) == ["explanation", "result"]
    monkeypatch.setattr(rt, "drew", lambda *a: True)
    assert call(value="7")[0]["explanation"] == "Length: 5 -> 7 cm"
    rt._changes[:] = ["Length: 10 -> 5 cm"]
    was = _snap(["Rocket"])
    assert rt.nothing_else(was, was)
    assert not rt.nothing_else(was, {**was, "texts": ["ok", "Your offer will be considered next week."]})
    assert not rt.nothing_else(was, _snap(["Rocket"], [_el("spin button", "Length", "5")]))
    rt._changes[:] = ["Structure: 442 -> 343"]
    other = {**was, "texts": ["Team structure", "343"]}  # the next opponent plays what was asked for
    assert rt.nothing_else(other, other)
    assert not rt.nothing_else(was, _snap(["Rocket"], [_el("table cell", "343")]))
    rt._changes.clear()


def test_a_table_that_stayed_is_told_when_other_rows_changed(monkeypatch):
    """The game refused the new formation because a banned player starts. A new week had begun on the same screen, so
    "Structure: 442 -> 433; new row 'Week 4'" was all the answer said."""
    def screen(week, cpos="M", columns=("Name", "CPos")):
        return _snap(["Game"], tables=[{"columns": ["", ""], "rows": [[week, "Away"]]},
                                       {"columns": list(columns), "rows": [["Ada", cpos], ["Ben", "D"]]}])

    spec = {"steps": [{"op": "type", "text": "{formation}"}, {"op": "read", "source": "rows"}]}
    monkeypatch.setattr(rt, "_changes", ["Structure: 442 -> 433"])
    assert rt.same_table(spec, screen("Week 3"), screen("Week 4"))
    assert not rt.same_table(spec, screen("Week 3"), screen("Week 4", "F"))
    assert not rt.same_table(spec, screen("Week 3", columns=("Name", "Age")), screen("Week 4"))
    assert not rt.same_table({"steps": [{"op": "read", "source": "window"}]}, screen("Week 3"), screen("Week 4"))
    monkeypatch.setattr(rt, "_changes", ["Structure was 442 already"])
    assert not rt.same_table(spec, screen("Week 3"), screen("Week 4"))


def test_what_the_app_said_is_not_hidden_behind_a_list_of_changes(monkeypatch):
    def ran(app, spec, params):
        rt._explanation = "4: Status OK -> BAN(1); 5: Contract 1.9 -> 1.8"
        return "The app said: your offer was rejected."

    monkeypatch.setattr(rt, "run_tool", ran)
    monkeypatch.setattr(rt, "_explanation", "")
    assert list(rt.call_tool({}, {}, {})) == ["result", "explanation"]
