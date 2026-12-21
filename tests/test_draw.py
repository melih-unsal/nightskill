"""Drawing on an image editor's canvas at points in the image's own pixels (GIMP: paint, select a shape)."""

from __future__ import annotations

import pytest

from nightskill.agents.catalog import step_of
from nightskill.agents.subagent import _to_action
from nightskill.agents.tools import DEFAULT_TOOLS, TOOLS
from nightskill.drivers.base import Action, Snapshot, draw_strokes
from nightskill.generation.render import step_text
from nightskill.generation.specs import Step, ToolSpec, changes_state
from nightskill.runtime import ns_runtime as rt


def test_strokes_are_points_split_by_semicolons_or_lines():
    assert draw_strokes("10,20 30,40; 50,60") == [[(10, 20), (30, 40)], [(50, 60)]]
    assert draw_strokes("1.5,2\n3,4 5,6") == [[(1.5, 2)], [(3, 4), (5, 6)]]
    assert draw_strokes("") == []


def test_an_agent_may_send_points_as_json_or_with_other_marks():
    assert rt._points("[[10,20],[30,40]]") == "10,20 30,40"
    assert rt._points("[[[1,2],[3,4]],[[5,6.5]]]") == "1,2 3,4; 5,6.5"
    assert rt._points("(10, 20) (30, 40) | (50, 60)") == "10,20 30,40; 50,60"
    with pytest.raises(rt.ToolError, match="no points"):
        rt._points("the middle")


def test_the_explorer_can_draw_and_its_step_keeps_the_mode():
    assert "draw" in DEFAULT_TOOLS and "image's own pixels" in TOOLS["draw"].description
    snap = Snapshot(app="gimp", driver="atspi")
    action, _, err = _to_action({"tool": "draw", "text": "100,80 300,120", "keys": "clicks"}, snap)
    assert err is None and action.kind == "draw" and action.mode == "clicks" and action.text == "100,80 300,120"
    action, _, _ = _to_action({"tool": "draw", "text": "1,2 3,4"}, snap)
    assert action.mode == "drag"
    assert _to_action({"tool": "draw", "text": " "}, snap)[2]
    step = step_of({"action": action.model_dump()})
    assert step == {"op": "draw", "text": "1,2 3,4", "mode": "drag"}
    assert Action(kind="draw", text="1,2 3,4; 5,6", mode="drag").describe() == \
        "drag through 3 points of the image in 2 strokes"


def test_a_painting_tool_runs_its_points_through_the_driver(monkeypatch):
    sent = []
    monkeypatch.setattr(rt, "_act", lambda action, wait=None: sent.append(action) or {"ok": True})
    monkeypatch.setenv("NIGHTSKILL_STEP_DELAY", "0")
    steps = [{"op": "draw", "text": "{points}", "mode": "clicks"}, {"op": "draw", "text": "{left},{top} {right},{bottom}"}]
    rt.run_steps(steps, {"points": "[[1,2],[3,4]]", "left": 5, "top": 6.0, "right": 7, "bottom": 8})
    assert sent == [{"kind": "draw", "text": "1,2 3,4", "mode": "clicks"},
                    {"kind": "draw", "text": "5,6 7,8", "mode": "drag"}]


def test_a_draw_step_is_a_change_and_reads_well_in_a_skill():
    spec = ToolSpec(name="paint", description="Paint strokes.", params=[], evidence=[], returns="the window title",
                    steps=[Step(op="draw", text="{points}", mode="drag")])
    assert changes_state(spec)
    assert step_text({"op": "draw", "text": "{points}", "mode": "clicks"}) == \
        "Click each point `{points}` on the canvas (image pixels)"


def test_a_painting_tool_returns_how_much_of_the_canvas_changed(monkeypatch):
    monkeypatch.setattr(rt, "_act", lambda action, wait=None: {"ok": True, "note": "the canvas changed: 7.9% of it"})
    monkeypatch.setenv("NIGHTSKILL_STEP_DELAY", "0")
    out = rt.run_steps([{"op": "draw", "text": "{points}"}], {"points": "1,2 3,4"})
    assert "the canvas changed: 7.9% of it" in str(out)


def test_a_tool_that_fills_the_shape_it_drew_says_how_much_the_fill_changed(monkeypatch):
    """Free Select clicks show only the outline: the fill after them is what changes the canvas."""
    sent = []

    def act(action, wait=None):
        sent.append(action["kind"])
        if action["kind"] == "draw":
            return {"ok": True, "note": "the canvas changed: 0.9% of it"}
        if action["kind"] == "canvas_change":
            return {"ok": True, "note": "the canvas changed: 98.0% of it"}
        return {"ok": True}

    monkeypatch.setattr(rt, "_act", act)
    monkeypatch.setattr(rt, "_read", lambda step, params: "[Untitled]-1.0 960x760")
    monkeypatch.setenv("NIGHTSKILL_STEP_DELAY", "0")
    steps = [{"op": "draw", "text": "{points}", "mode": "clicks"}, {"op": "key", "keys": "Return"},
             {"op": "click", "role": "menu item", "name": "Fill with FG Color"}]
    assert rt.run_steps(steps, {"points": "0,0 9,0 9,9"}) == "the canvas changed: 98.0% of it"
    assert sent[-1] == "canvas_change"
    sent.clear()
    rt.run_steps([*steps, {"op": "read", "source": "window"}], {"points": "0,0 9,0 9,9"})
    assert "canvas_change" not in sent  # a read says what the tool returns


def test_the_changed_share_counts_pixels_that_differ_beyond_noise():
    from PIL import Image

    from nightskill.drivers.atspi import changed_share

    before = Image.new("RGB", (10, 10), (255, 255, 255))
    after = before.copy()
    assert changed_share(before, after) == 0
    for x in range(5):
        for y in range(10):
            after.putpixel((x, y), (0, 0, 0))
    after.putpixel((9, 9), (250, 250, 250))  # noise, below the threshold
    assert changed_share(before, after) == 0.5


def _menu_tool(item: str, then: dict) -> list[dict]:
    return [{"op": "key", "keys": "Escape"}, {"op": "click", "role": "menu", "name": "Tools"},
            {"op": "click", "role": "menu", "name": "Paint Tools"},
            {"op": "click", "role": "menu item", "name": item}, then]


def test_a_menu_path_runs_once_while_what_it_opens_stays_on_the_screen(monkeypatch):
    clicks: list[str] = []
    shown = {"Brush Size"}

    def act(action, wait=None):
        if action["kind"] == "click":
            clicks.append(action["selector"]["name"])
        return {"ok": True}

    monkeypatch.setattr(rt, "_act", act)
    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": [{"role": "spin button", "name": n} for n in shown]})
    monkeypatch.setattr(rt, "_menu_paths", {})
    monkeypatch.setenv("NIGHTSKILL_STEP_DELAY", "0")
    brush = _menu_tool("Paintbrush", {"op": "type", "role": "spin button", "name": "Brush Size", "text": "{size}"})
    rt.run_steps(brush, {"size": 9})
    assert clicks == ["Tools", "Paint Tools", "Paintbrush"]
    rt.run_steps(brush, {"size": 12})  # the paintbrush is still the tool: its size field shows
    assert clicks == ["Tools", "Paint Tools", "Paintbrush"]
    rt.run_steps(_menu_tool("Smudge", {"op": "type", "role": "spin button", "name": "Brush Size", "text": "4"}), {})
    rt.run_steps(brush, {"size": 12})  # another tool was chosen through the same menu
    assert clicks.count("Paintbrush") == 2
    rt.run_steps([{"op": "key", "keys": "e"}], {})  # a shortcut may choose another tool
    rt.run_steps(brush, {"size": 12})
    assert clicks.count("Paintbrush") == 3
    shown.clear()  # the field is gone (a dialog covers it, the app started again)
    rt.run_steps(brush, {"size": 12})
    assert clicks.count("Paintbrush") == 4


def test_a_tool_that_failed_half_way_runs_its_menu_path_again(monkeypatch):
    clicks: list[str] = []
    fail = {"on": False}

    def act(action, wait=None):
        if action["kind"] == "click":
            clicks.append(action["selector"]["name"])
        if action["kind"] == "type" and fail["on"]:
            raise rt.ToolError("type failed")
        return {"ok": True}

    monkeypatch.setattr(rt, "_act", act)
    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": [{"role": "text", "name": "Hex"}]})
    monkeypatch.setattr(rt, "_menu_paths", {})
    monkeypatch.setenv("NIGHTSKILL_STEP_DELAY", "0")
    color = _menu_tool("Colors", {"op": "type", "role": "text", "name": "Hex", "text": "ff0000"})
    rt.run_steps(color, {})
    fail["on"] = True
    with pytest.raises(rt.ToolError):
        rt.run_steps(color, {})  # skipped the path, then failed
    fail["on"] = False
    rt.run_steps(color, {})
    assert clicks.count("Colors") == 2


def test_a_draw_says_in_words_where_it_changed_the_canvas_and_what_it_looks_like():
    from PIL import Image, ImageDraw

    from nightskill.drivers.atspi import canvas_words, color_words

    before = Image.new("RGB", (300, 300), (27, 58, 122))
    after = before.copy()
    ImageDraw.Draw(after).ellipse((200, 0, 299, 99), fill=(244, 224, 77))
    words = canvas_words(before, after, (100, 50, 300, 300), lambda p: (100 + p[0] / 2, 50 + p[1] / 2))
    assert "from 400,0 to 600,200 (image pixels)" in words  # the screen shows the image at half its size
    assert "top right (400,0 to 600,200): yellow" in words
    assert "bottom left (0,400 to 200,600): blue #" in words
    assert color_words(250, 250, 250) == "white" and color_words(10, 20, 80) == "dark blue"


def test_a_menu_left_open_is_closed_and_no_path_is_skipped_while_one_is_open(monkeypatch):
    """GIMP's Select > None is disabled when nothing is selected: the click does nothing and the menu stays open.
    The next tool's color code would go to that menu, and its digits reach the canvas as zoom shortcuts."""
    keys: list[str] = []
    screen = {"open": False}

    def act(action, wait=None):
        if action["kind"] == "key":
            keys.append(action["keys"])
            if action["keys"] == "Escape":
                screen["open"] = False
        if action["kind"] == "click" and action["selector"]["name"] == "None":
            screen["open"] = True  # disabled: the menu stays open
        return {"ok": True}

    def snap():
        items = [{"role": "menu item", "name": "None"}] if screen["open"] else []
        return {"elements": [{"role": "text", "name": "Hex"}, *items]}

    monkeypatch.setattr(rt, "_act", act)
    monkeypatch.setattr(rt, "snapshot", snap)
    monkeypatch.setattr(rt, "_menu_paths", {})
    monkeypatch.setenv("NIGHTSKILL_STEP_DELAY", "0")
    rt.run_steps([{"op": "click", "role": "menu", "name": "Select"}, {"op": "click", "role": "menu item", "name": "None"}],
                 {})
    assert keys == ["Escape"] and not screen["open"]
    color = _menu_tool("Colors", {"op": "type", "role": "text", "name": "Hex", "text": "4f86c6"})
    rt.run_steps(color, {})
    screen["open"] = True
    assert rt._skips_menu(color, 1, {}) is None  # a menu is open: the path runs, which also closes it
