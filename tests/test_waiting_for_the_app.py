"""A step goes on when the app is done with it, not after a fixed pause (drivers/still.py)."""

from __future__ import annotations

import sys
import types

import pytest

from nightskill.drivers.still import IDLE_S, REST_S, Still


class Clock:
    """Time that passes only when something waits, and a screen that changes at given times."""

    def __init__(self, *changes: float, blind: bool = False) -> None:
        self.now, self.changes, self.blind = 0.0, changes, blind

    def picture(self) -> bytes | None:
        return None if self.blind else str(sum(self.now >= c for c in self.changes)).encode()

    def sleep(self, s: float) -> None:
        self.now += s

    def still(self) -> Still:
        return Still(self.picture, self.sleep, lambda: self.now)


def test_a_step_goes_on_once_the_screen_changed_and_stands_still():
    c = Clock(0.03, 0.06)
    s = c.still()
    s.before()
    s.acted(0.45)
    assert s.wait(idle=IDLE_S) and 0.12 <= c.now < 0.2


def test_an_action_that_changes_nothing_costs_the_idle_time_not_the_whole_pause():
    c = Clock()
    s = c.still()
    s.before()
    s.acted(0.45)
    assert s.wait(idle=IDLE_S) and IDLE_S <= c.now < IDLE_S + 0.05


@pytest.mark.parametrize("clock", [Clock(*(i / 50 for i in range(1, 200))), Clock(blind=True)])
def test_a_screen_that_never_stands_still_or_cannot_be_seen_gets_the_old_pause(clock):
    s = clock.still()
    s.before()
    s.acted(0.45)
    assert not s.wait(idle=IDLE_S) and clock.now == pytest.approx(0.45)


def test_what_the_app_draws_while_it_answers_is_waited_for():
    c = Clock(0.03)
    s = c.still()
    s.before()
    s.acted(1.0)

    def answers() -> None:  # busy until 0.4, then it draws its window
        c.now, c.changes = 0.4, (0.03, 0.4)

    assert s.wait(idle=IDLE_S, answers=answers) and 0.45 <= c.now < 0.55


def test_rows_are_read_only_after_a_longer_rest():
    """A search box filters its list a moment after the last key."""
    c = Clock(0.02, 0.2)
    s = c.still()
    s.before()
    s.acted(0.45)
    s.wait(idle=IDLE_S)
    assert c.now < 0.2  # the typed text is there, the list is not filtered yet
    s.wait(quiet=REST_S)
    assert c.now >= 0.4


@pytest.fixture()
def form(monkeypatch):
    """A driver whose last snapshot saw a dialog with one field, and that dialog as the app reports it now."""
    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(
        STATE_SHOWING="showing", STATE_FOCUSED="focused", STATE_CHECKED="checked", STATE_SELECTED="selected",
        STATE_EXPANDED="expanded", STATE_EDITABLE="editable", STATE_SENSITIVE="sensitive", DESKTOP_COORDS=0,
        STATE_ACTIVE="active"))
    from nightskill.drivers import atspi
    from nightskill.drivers.base import Element

    now = types.SimpleNamespace(box=[10, 20, 80, 20], name="X:", windows=[("dialog", True)], reads=[])
    class Field:
        name = property(lambda self: now.name)

        def getRoleName(self):  # noqa: ANN202, N802
            return "spin button"

        def getState(self):  # noqa: ANN202, N802
            return types.SimpleNamespace(contains=lambda s: s in ("showing", "editable", "sensitive"))

    acc = Field()
    el = Element(id="e1", role="spin button", name="X:", bbox=(10, 20, 80, 20), path="0.1", window="Modify")
    drv = atspi.LinuxAtspiDriver.__new__(atspi.LinuxAtspiDriver)
    drv._last, drv._front, drv._acted = [(el, acc)], "Modify", True
    drv._last_ts = atspi.time.time()
    drv._reported, drv._windows_seen = {"0.1": ("X:", (10, 20, 80, 20))}, [("dialog", True)]
    monkeypatch.setattr(atspi, "_screen_size", lambda: (1280, 800))
    monkeypatch.setattr(drv, "_frames", lambda: [])
    monkeypatch.setattr(drv, "_windows_now", lambda frames: list(now.windows))
    monkeypatch.setattr(drv, "_element", lambda a, role, name, states, path, window, sw, sh, moved: el.model_copy(
        update={"bbox": tuple(now.box), "value": "7"}))
    monkeypatch.setattr(drv, "_refresh", lambda role: now.reads.append(role))
    return drv, now


def test_the_next_field_of_a_form_is_found_without_reading_the_window_again(form):
    drv, now = form
    el, _ = drv._in_place({"role": "spin button", "name": "X:"})
    assert el.value == "7" and el.id == "e1"  # its value is read now, not remembered


@pytest.mark.parametrize("change", [
    lambda now: now.windows.append(("a question", True)),
    lambda now: now.box.__setitem__(1, 60),
    lambda now: setattr(now, "name", "Y:"),
])
def test_a_window_that_opened_or_a_field_that_moved_is_read_again(form, change):
    drv, now = form
    change(now)
    assert drv._in_place({"role": "spin button", "name": "X:"}) == (None, None)


def test_rows_and_menus_are_never_taken_from_the_last_look(form):
    drv, _ = form
    assert drv._in_place({"role": "list item", "name": "X:"}) == (None, None)


@pytest.mark.parametrize("waited, own_delay, pauses", [(0.1, None, 0), (None, None, 1), (0.1, "0.15", 1)])
def test_a_tool_pauses_between_steps_only_when_the_driver_did_not_wait(monkeypatch, waited, own_delay, pauses):
    from nightskill.runtime import ns_runtime as rt

    slept: list[float] = []
    answer = types.SimpleNamespace(status_code=200, raise_for_status=lambda: None,
                                   json=lambda: {"ok": True, "waited": waited})

    class Client:
        def __enter__(self):  # noqa: ANN204
            return self

        def __exit__(self, *a):  # noqa: ANN002, ANN204
            return None

        def post(self, *a, **k):  # noqa: ANN002, ANN003, ANN202
            return answer

    monkeypatch.setattr(rt, "_client", Client)
    monkeypatch.setattr(rt.time, "sleep", slept.append)
    monkeypatch.delenv("NIGHTSKILL_STEP_DELAY", raising=False)
    if own_delay:
        monkeypatch.setenv("NIGHTSKILL_STEP_DELAY", own_delay)
    rt.run_steps([{"op": "key", "keys": "Escape"}], {})
    assert len(slept) == pauses


@pytest.mark.parametrize("ago, pause", [(0.1, 0.75), (0.45, 0.4), (30, 0.4)])
def test_a_read_comes_no_sooner_after_the_last_action_than_it_always_did(monkeypatch, ago, pause):
    """A total or a new window may come after the app looked done, and nothing tells that it will."""
    from nightskill.runtime import ns_runtime as rt

    slept: list[float] = []
    monkeypatch.setattr(rt, "snapshot", lambda: {"texts": ["7"], "elements": []})
    monkeypatch.setattr(rt.time, "sleep", slept.append)
    monkeypatch.setattr(rt.time, "monotonic", lambda: 100.0)
    monkeypatch.setattr(rt, "_done_at", 100.0 - ago)
    assert rt._read({"op": "read", "source": "text0"}, {}) == "7"
    assert slept == [pytest.approx(pause)]


@pytest.mark.parametrize("opens_at, done_by", [(0.25, 0.35), (None, 0.5)])
def test_after_a_button_the_window_it_may_open_is_waited_for(form, monkeypatch, opens_at, done_by):
    drv, now = form
    c = Clock(0.02)
    drv._still = c.still()
    from nightskill.drivers import atspi

    monkeypatch.setattr(atspi.time, "sleep", c.sleep)
    monkeypatch.setattr(drv, "_windows_now", lambda frames: [("dialog", True)] + (
        [("a question", True)] if opens_at is not None and c.now >= opens_at else []))
    drv._still.before()
    drv._done(0.45)
    assert c.now < 0.2  # the button is drawn as pressed, and nothing else happened yet
    drv._opened()
    assert (opens_at or 0.44) <= c.now <= done_by


def test_a_button_that_becomes_available_a_moment_later_is_waited_for(form, monkeypatch):
    drv, now = form
    c = Clock()
    drv._still = c.still()
    from nightskill.drivers import atspi

    monkeypatch.setattr(atspi.time, "sleep", c.sleep)
    acc = drv._last[0][1]
    monkeypatch.setattr(type(acc), "getState", lambda self: types.SimpleNamespace(
        contains=lambda s: s == "showing" or (s == "sensitive" and c.now >= 0.2)))
    drv._still.acted(0.45)
    assert drv._in_place({"role": "spin button", "name": "X:"})[0] is not None and 0.2 <= c.now < 0.3


def test_the_focus_of_a_spinner_is_seen_in_the_box_inside_it(form):
    from nightskill.drivers import atspi

    class Node:
        def __init__(self, focused: bool, *children) -> None:  # noqa: ANN002
            self.children, self.childCount, self.getChildAtIndex = children, len(children), children.__getitem__
            self.getState = lambda: types.SimpleNamespace(contains=lambda s: focused and s == "focused")

    assert atspi._focus_within(Node(False, Node(False, Node(True))))
    assert not atspi._focus_within(Node(False, Node(False)))
