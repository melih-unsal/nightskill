"""A field that suggests while it is typed in: the list must not take the next click, and the text must not land in the field
before (HomeBank: from the third row of a table on, the category became the payee and the row was never added)."""

from __future__ import annotations

import time

import pytest

from nightskill.drivers import atspi as A
from nightskill.drivers.base import Element

LIST = (100, 200, 250, 48)  # where the suggestions are


@pytest.fixture
def desk(monkeypatch: pytest.MonkeyPatch):
    """A driver without an app: `did` says what it pressed, `keyboard` which field has the keyboard."""
    d = A.LinuxAtspiDriver.__new__(A.LinuxAtspiDriver)
    d.app, d.did, d.open, d.keyboard, d.opens_at = {"wm_class": "bank"}, [], False, None, 0.0

    def rects(self):  # noqa: ANN001, ANN202
        assert "_NET_WM_WINDOW_TYPE_COMBO" in self.types
        return [LIST] if d.open or (d.opens_at and time.monotonic() >= d.opens_at) else []

    def xdotool(*args: str) -> str:
        d.did.append(args)
        if args[-1] == "Escape":
            d.open, d.opens_at = False, 0.0
        return ""

    monkeypatch.setattr(A._Popups, "rects", rects)
    monkeypatch.setattr(A, "xdotool", xdotool)
    monkeypatch.setattr(A, "_has_focus", lambda acc: acc == d.keyboard)
    monkeypatch.setattr(A, "_focus_within", lambda acc: acc == d.keyboard)
    return d


def test_the_list_is_closed_before_the_next_field_and_only_then(desk) -> None:
    desk.open = True
    desk._close_suggestions((150, 300))
    assert desk.did == []  # nothing was typed: a list the user opened stays
    desk._may_suggest = time.monotonic() - 1
    desk._close_suggestions((150, 220))
    assert desk.did == []  # a click on a row of the list
    desk._may_suggest = time.monotonic() - 1
    desk._close_suggestions((150, 300))
    assert desk.did == [("key", "--clearmodifiers", "Escape")]
    desk._close_suggestions((150, 300))
    assert len(desk.did) == 1


def test_no_escape_without_a_list_it_would_close_the_form(desk) -> None:
    desk._may_suggest = time.monotonic() - 1
    desk._close_suggestions(None)
    assert desk.did == []


def test_a_list_with_nothing_to_suggest_closes_by_itself(desk, monkeypatch) -> None:
    """The name of a new file: the Escape came when the list was gone, and closed the whole dialog."""
    closes = time.monotonic() + 0.15
    monkeypatch.setattr(A._Popups, "rects", lambda self: [LIST] if time.monotonic() < closes else [])
    desk._may_suggest = time.monotonic() - 1
    desk._close_suggestions((150, 300))
    assert desk.did == []


def test_a_list_that_opens_a_moment_after_the_last_key_is_seen(desk) -> None:
    desk._may_suggest, desk.opens_at = time.monotonic(), time.monotonic() + 0.12
    desk._close_suggestions(None)
    assert desk.did == [("key", "--clearmodifiers", "Escape")]


@pytest.mark.parametrize(("moves_at", "typed_in", "taken", "clicks"), [
    (1, "payee", True, 1), (2, "payee", True, 2), (9, "payee", False, 2),
    (9, None, True, 1),  # nothing was typed before, and the app does not say where the keyboard is: believed
])
def test_text_goes_only_where_the_keyboard_is(desk, moves_at, typed_in, taken, clicks) -> None:  # noqa: ANN001
    desk.keyboard = desk._typed = typed_in
    did = []

    def click(el, acc, double=False):  # noqa: ANN001, ANN202
        did.append(acc)
        if len(did) >= moves_at:
            desk.keyboard = acc

    desk._click = click
    assert desk._take_focus(Element(id="e1", role="text", name="Category"), "category") is taken and len(did) == clicks


def test_the_list_of_a_qt_app_is_seen_though_it_calls_itself_a_normal_window(monkeypatch) -> None:
    """Qt 5's list of file names. Saving over a file only closed the list, and the dialog stayed open."""
    import subprocess

    windows = {"1": ("_NORMAL", "no", "Position: 0,0\nGeometry: 800x600"), "2": ("_NORMAL", "yes", "Position: 424,554\nGeometry: 408x23"),
               "3": ("_TOOLTIP, _NET_WM_WINDOW_TYPE_NORMAL", "yes", "Position: 10,10\nGeometry: 90x20")}

    def run(cmd, timeout=10.0, check=False):  # noqa: ANN001, ANN202, ARG001
        kind, unmanaged, _ = windows[cmd[2]]
        return subprocess.CompletedProcess(cmd, 0, f"= _NET_WM_WINDOW_TYPE{kind}" if cmd[0] == "xprop" else
                                           f"Override Redirect State: {unmanaged}", "")

    monkeypatch.setattr(A, "xdotool", lambda *a: " ".join(windows) if a[0] == "search" else windows[a[-1]][2])
    monkeypatch.setattr(A, "_run", run)
    monkeypatch.setattr(A.shutil, "which", lambda name: "/usr/bin/" + name)
    assert A._Popups("vault", A._Popups.LIST_TYPES).rects() == [(424, 554, 408, 23)]
    assert A._Popups("vault").rects() == []  # no menu
