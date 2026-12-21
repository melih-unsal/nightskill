"""Java apps (Swing) on the accessibility bus: the Java ATK wrapper reports some positions wrong, and the driver
puts them where they are on the screen. The numbers are the ones a Swing app reported on a private desktop."""

import sys
import types

import pytest


class Acc:
    def __init__(self, role: str, name: str = "", box=(0, 0, 0, 0), children=(), description: str = "",
                 showing: bool = True) -> None:
        self.role, self.name, self.box, self.children = role, name, box, list(children)
        self.description, self.showing = description, showing
        self.parent = None

    def getRoleName(self) -> str:
        return self.role

    @property
    def childCount(self) -> int:
        return len(self.children)

    def getChildAtIndex(self, i: int):
        return self.children[i]

    def getState(self):
        return types.SimpleNamespace(contains=lambda st: st == "showing" and self.showing)

    def queryComponent(self):
        x, y, w, h = self.box
        return types.SimpleNamespace(getExtents=lambda coords: types.SimpleNamespace(x=x, y=y, width=w, height=h))


@pytest.fixture
def atspi(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(DESKTOP_COORDS=0, STATE_SHOWING="showing"))
    from nightskill.drivers import atspi as module

    return module


def _menus():
    """File menu open in a window whose content is at 69,62, with its submenu "Open example" open."""
    example = [Acc("menu item", "A simple model rocket", (71, 166, 326, 24)), Acc("menu item", "Tube fin rocket")]
    file_items = [Acc("menu item", "New", (70, 66, 272, 24)),
                  Acc("menu", "Open example", (70, 138, 272, 24), example)]
    file_menu = Acc("menu", "File", (69, 62, 38, 24), file_items)
    frame = Acc("frame", "Design", children=[Acc("root pane", box=(69, 62, 1150, 695), children=[
        Acc("layered pane", children=[Acc("menu bar", children=[file_menu, Acc("menu", "Edit", children=[])])])])])
    # The popup menus report their real place on the screen (each is in a window of its own).
    popups = [("New", 2, 69, 86), ("A simple model rocket", 2, 338, 158)]
    return frame, file_menu, popups


def test_the_items_of_a_java_menu_are_moved_into_their_popup(atspi):
    frame, file_menu, popups = _menus()
    shifts = atspi._java_menu_shifts([frame], popups, lambda f, t: (0, 0))
    new, example = file_menu.children
    # New is reported at 70,66, in the menu bar; it is drawn in the popup under File, at 70,90.
    dx, dy = shifts[atspi._items_key(file_menu)]
    assert (new.box[0] + dx, new.box[1] + dy) == (70, 90)
    assert (example.box[0] + dx, example.box[1] + dy) == (70, 162)
    # The submenu's items follow their menu's real place: A simple model rocket is at 339,162, not 71,166.
    sx, sy = shifts[atspi._items_key(example)]
    first = example.children[0]
    assert (first.box[0] + sx, first.box[1] + sy) == (339, 162)


def test_a_java_menu_that_is_not_open_moves_nothing(atspi):
    frame, file_menu, _ = _menus()
    assert atspi._java_menu_shifts([frame], [], lambda f, t: (0, 0)) == {}
    # Another menu with the same first item but more items is not this one.
    assert atspi._java_menu_shifts([frame], [("New", 5, 69, 86)], lambda f, t: (0, 0)) == {}


def test_the_window_offset_comes_from_x_when_java_reports_its_window_at_0_0(atspi, monkeypatch):
    """A window the window manager placed after Java showed it reports its controls as if it were at 0,0."""
    frame = Acc("frame", "A rocket (r.ork)", children=[Acc("root pane", box=(1, 20, 1150, 695))])
    searched: list[tuple[str, ...]] = []
    monkeypatch.setattr(atspi, "xdotool", lambda *a: searched.append(a) or "4242")
    monkeypatch.setattr(atspi.shutil, "which", lambda prog: "/usr/bin/" + prog)
    info = ("  Absolute upper-left X:  69\n  Absolute upper-left Y:  62\n  Relative upper-left X:  1\n"
            "  Width: 1150\n  Height: 695\n")
    monkeypatch.setattr(atspi, "_run", lambda cmd, **kw: types.SimpleNamespace(stdout=info))
    assert atspi._x_shift(frame, frame.name) == (68, 42)
    assert searched[0][-1] == r"^A rocket \(r\.ork\)$"  # the title as a whole, its brackets and dots literal
    # A window of another size with that title is not this one.
    assert atspi._client_origin(info, 800, 600) is None


def test_a_nameless_java_tree_row_is_named_by_its_tooltip(atspi):
    row = Acc("panel", description="<html><b>Nose cone</b> (13.2 g)")
    assert atspi._tooltip_title(row) == "Nose cone"
    long = Acc("panel", description="<html>Shock cord (0.72 g)<br>Only a mass component.")
    assert atspi._tooltip_title(long) == "Shock cord (0.72 g)"
    assert atspi._tooltip_title(Acc("panel", description="Fins &amp; tabs")) == "Fins &amp; tabs"
    assert atspi._tooltip_title(Acc("panel")) == ""


def test_only_the_java_toolkit_counts_as_java(atspi):
    def app_of(kit: str):
        app = types.SimpleNamespace(get_toolkit_name=lambda: kit)
        return types.SimpleNamespace(getApplication=lambda: app)

    assert atspi._is_java(app_of("J2SE-access-bridge"))
    assert not atspi._is_java(app_of("GTK"))
    assert not atspi._is_java(types.SimpleNamespace())


def test_a_java_form_field_is_named_by_the_label_just_before_it(atspi):
    def form(*children):
        panel = Acc("panel", children=list(children))
        for c in children:
            c.parent = panel
        return panel

    inner = Acc("text", children=[])
    editor = Acc("panel", children=[inner])
    length = Acc("spin button", children=[editor])
    inner.parent, editor.parent = editor, length
    shape = Acc("spin button")
    unit_first = Acc("spin button")
    name_field = Acc("text")
    form(Acc("label", "Component name:"), name_field, Acc("label", "Shape parameter:"), shape, Acc("slider"),
         Acc("label", "Length:"), length, Acc("label", "cm"), unit_first)
    assert atspi._label_before(name_field) == "Component name"
    assert atspi._label_before(shape) == "Shape parameter"
    assert atspi._label_before(length) == "Length"
    assert atspi._label_before(inner) == "Length"  # the spin button's own text box
    assert atspi._label_before(unit_first) == ""  # after a unit, not a label of its own
