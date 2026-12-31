"""What an app only draws is told after a call that changed the picture: no control and no table says it."""

from __future__ import annotations

import pytest

from nightskill.runtime import ns_runtime as rt

SEEN = {"texts": ["View Type:", "Zoom:"], "elements": [{"role": "push button", "name": "Run simulations", "value": None}],
        "tables": [{"columns": ["Name", "Max. acceleration"], "rows": []}]}
PICTURE = "View Type: Zoom:\nMax. accelerat...\n20_=\nApogee: 3184 m\nSimulation Aborted: Stage began to tumble under thrust."


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(rt, "_shot", lambda: b"after")
    monkeypatch.setattr(rt, "drew", lambda one, two, least=0: one != two)
    monkeypatch.setattr(rt, "_act", lambda act, wait=0: {"note": PICTURE})


def test_a_message_on_the_drawing_comes_first_and_captions_that_are_known_are_left_out(app):
    assert rt.drawn_lines(b"before", SEEN) == ["Simulation Aborted: Stage began to tumble under thrust.", "Apogee: 3184 m"]


def test_nothing_is_read_when_the_picture_is_the_same(app, monkeypatch):
    monkeypatch.setattr(rt, "_act", lambda *a, **k: pytest.fail("the picture was read"))
    assert rt.drawn_lines(b"after", SEEN) == [] and rt.drawn_lines(None, SEEN) == []


def test_a_driver_that_cannot_read_a_picture_is_no_error(app, monkeypatch):
    def refused(*a, **k):
        raise rt.ToolError("the screen could not be read")
    monkeypatch.setattr(rt, "_act", refused)
    assert rt.drawn_lines(b"before", SEEN) == []


def test_a_long_page_is_cut_and_its_message_is_kept(app, monkeypatch):
    rows = [f"Figure {i} of the long page" for i in range(60)]
    monkeypatch.setattr(rt, "_act", lambda *a, **k: {"note": "\n".join([*rows, "Aborted by the user"])})
    lines = rt.drawn_lines(b"before", {})
    assert lines[0] == "Aborted by the user" and len(" | ".join(lines)) <= rt.DRAWN_MAX
