"""Java apps (Swing) on the accessibility bus: the Java ATK wrapper reports some positions wrong, and the driver
puts them where they are on the screen. The numbers are the ones a Swing app reported on a private desktop."""

import sys
import types

import pytest


class Acc:
    def __init__(self, role: str, name: str = "", box=(0, 0, 0, 0), children=(), description: str = "",
                 showing: bool = True, visible: bool = True) -> None:
        self.role, self.name, self.box, self.children = role, name, box, list(children)
        self.description, self.showing, self.visible = description, showing, visible
        self.parent = None

    def getRoleName(self) -> str:
        return self.role

    @property
    def childCount(self) -> int:
        return len(self.children)

    def getChildAtIndex(self, i: int):
        return self.children[i]

    def getState(self):
        return types.SimpleNamespace(contains=lambda st: (st == "showing" and self.showing)
                                     or (st == "visible" and self.visible))

    def queryComponent(self):
        x, y, w, h = self.box
        return types.SimpleNamespace(getExtents=lambda coords: types.SimpleNamespace(x=x, y=y, width=w, height=h))


@pytest.fixture
def atspi(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(DESKTOP_COORDS=0, STATE_SHOWING="showing", STATE_VISIBLE="visible"))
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
    # Where the first item of each popup menu is on the screen (each is in a window of its own).
    popups = [("New", 2, 70, 90), ("A simple model rocket", 2, 339, 162)]
    return frame, file_menu, popups


def test_the_items_of_a_java_menu_are_moved_into_their_popup(atspi):
    frame, file_menu, popups = _menus()
    shifts = atspi._java_menu_shifts([frame], popups)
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
    assert atspi._java_menu_shifts([frame], []) == {}
    # Another menu with the same first item but more items is not this one.
    assert atspi._java_menu_shifts([frame], [("New", 5, 69, 86)]) == {}


def test_a_popup_menu_is_where_its_window_is_not_where_java_says(atspi, monkeypatch):
    """In one start of OpenRocket the File menu reported 1,44, in the next 69,86: its window was at 69,86 in both."""
    tree = ('  Root window id: 0x50a\n     0x1200007 (has no name): ()  274x347+69+86  +69+86\n'
            '     0x1200009 "old": ()  274x347+400+300  +400+300\n     0x140001 "Rocket": ("r" "R")  1150x718+68+42  +68+42\n')
    monkeypatch.setattr(atspi.shutil, "which", lambda prog: "/usr/bin/" + prog)
    monkeypatch.setattr(atspi, "_run", lambda cmd, **kw: types.SimpleNamespace(
        stdout=tree if "-root" in cmd else "Map State: " + ("IsUnMapped" if cmd[-1] == "0x1200009" else "IsViewable")))
    for reported in ((69, 86), (1, 44)):
        popup = Acc("popup menu", box=(*reported, 274, 347), children=[
            Acc("menu item", "New", (reported[0] + 1, reported[1] + 4, 272, 24)), Acc("menu", "Open recent")])
        app = Acc("application", children=[Acc("window", children=[popup])])
        frame = Acc("frame")
        frame.getApplication = lambda a=app: a
        assert atspi._java_popups(frame) == [("New", 2, 70, 90)]
    assert atspi._x_popup((0, 0, 100, 50)) is None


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


class Table(Acc):
    """A table that tells its cells by row and column, as OpenRocket's simulation table did."""

    def __init__(self, columns, rows) -> None:
        super().__init__("table")
        self.columns, self.rows = columns, rows

    def queryTable(self):
        cols, rows = self.columns, self.rows
        return types.SimpleNamespace(
            nRows=len(rows), nColumns=len(cols),
            getColumnHeader=lambda c: Acc("table column header", cols[c]), getColumnDescription=lambda c: "",
            getAccessibleAt=lambda r, c: Acc("label", rows[r][c]))


SIMS = (["", "Name", "Configuration", "Velocity off rod", "Apogee"],
        [["", "Simulation 2", "[B4-4]", "17.8 m/s", "135 m"], ["", "Simulation 4", "[C6-5]", "17.8 m/s", "317 m"]])


def test_a_table_is_read_as_rows_so_a_value_two_rows_share_stays_in_both(atspi):
    # Read as texts, the second "17.8 m/s" was dropped as a repeat, and 317 m moved into the velocity column.
    grid = atspi._table_grid(Table(*SIMS))
    assert grid == {"columns": SIMS[0], "rows": SIMS[1]}
    from nightskill.runtime import ns_runtime as rt

    assert rt._grid_text(grid).splitlines() == ["Name | Configuration | Velocity off rod | Apogee",
                                                "Simulation 2 | [B4-4] | 17.8 m/s | 135 m",
                                                "Simulation 4 | [C6-5] | 17.8 m/s | 317 m"]


def test_a_sheet_or_an_empty_table_is_not_read_as_rows(atspi):
    sheet = Table([f"C{i}" for i in range(atspi.GRID_COLS + 1)], [["x"] * (atspi.GRID_COLS + 1)])
    assert atspi._table_grid(sheet) is None
    assert atspi._table_grid(Table(["A"], [[""]])) is None
    assert atspi._table_grid(Acc("table")) is None  # no queryTable


def test_a_desktop_texts_read_ends_with_the_tables_and_a_web_one_does_not(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    grid = {"columns": ["Name", "Apogee"], "rows": [["Simulation 4", "317 m"]]}
    monkeypatch.setenv("NIGHTSKILL_READ_SETTLE", "0")
    monkeypatch.setattr(rt, "snapshot", lambda: {"texts": ["Run simulations"], "tables": [grid], "elements": []})
    assert rt._read({"op": "read", "source": "texts"}, {}) == "Run simulations\nName | Apogee\nSimulation 4 | 317 m"
    monkeypatch.setattr(rt, "snapshot", lambda: {"texts": ["Orders"], "tables": [grid], "elements": [],
                                                 "platform": "web"})
    assert rt._read({"op": "read", "source": "texts"}, {}) == "Orders"


class Combo(Acc):
    """A Java combo box: named after the option it shows, its options labels in the list of its closed popup."""

    def __init__(self, shown: str, options, box=(320, 242, 206, 22)) -> None:
        items = Acc("list", children=[Acc("label", o) for o in options])
        popup = Acc("popup menu", children=[Acc("scroll pane", children=[Acc("viewport", children=[items])])],
                    showing=False)
        super().__init__("combo box", shown, box, [popup])
        self.picked = None

    def querySelection(self):
        def select(i: int) -> bool:
            self.picked = i
            return True
        return types.SimpleNamespace(selectChild=select)


SHAPES = ["Conical", "Ogive", "Ellipsoid", "Haack series"]


def test_a_combo_whose_popup_is_a_list_is_picked_by_the_place_of_the_option(atspi):
    combo = Combo("Ogive", SHAPES)
    assert atspi._combo_options(combo) == SHAPES
    assert atspi._pick_option(combo, "haack series") and combo.picked == 3
    assert not atspi._pick_option(combo, "Parabolic") and combo.picked == 3
    wood = Combo("Balsa (0.17 g/cm\u00b3)", ["Balsa (0.17 g/cm\u00b3)", "Birch (0.67 g/cm\u00b3)", "Paper (office)", "Paper (waxed)"])
    assert atspi._pick_option(wood, "Birch (0.67 g/cm3)") and wood.picked == 1  # as it is typed on a keyboard
    assert atspi._pick_option(wood, "balsa") and wood.picked == 0
    assert not atspi._pick_option(wood, "Paper")  # two fit: not guessed
    # A GTK combo's popup is a menu: its items are clicked as before.
    gtk = Acc("combo box", "Normal", children=[Acc("menu", children=[Acc("menu item", "Normal"), Acc("menu item", "Multiply")])])
    assert atspi._combo_options(gtk) == [] and not atspi._pick_option(gtk, "Multiply")


class Pickable(Table):
    """A table whose rows can be picked: its cells tell their place, its viewport shows the first two rows."""

    def __init__(self, columns, rows, view=(336, 244, 848, 40)) -> None:
        super().__init__(columns, rows)
        self.parent = Acc("viewport", box=view)
        self.picked = None

    def queryTable(self):
        base, ncols = super().queryTable(), len(self.columns)

        def at(r, c):
            return Acc("label", self.rows[r][c], (336 + 424 * min(c, 1), 244 + 20 * r, 424, 20))
        return types.SimpleNamespace(**{**vars(base), "getAccessibleAt": at,
                                        "getIndexAt": lambda r, c: r * ncols + c})

    def querySelection(self):
        def select(i: int) -> bool:
            self.picked = i
            return True
        return types.SimpleNamespace(selectChild=select)


def test_the_rows_of_a_table_are_controls_named_by_their_first_cells_and_placed_on_their_last(atspi):
    table = Pickable(["Configuration", "Inner Tube"], [["[A8-3]", "A8-3"], ["[B4-4]", "B4-4"], ["[C6-5]", "C6-5"]])
    grid = atspi._table_grid_at(table)
    rows = atspi._row_elements(table, grid["rows"], grid["_at"], "Design", (0, 0), (1280, 800))
    assert [(e.role, e.name) for e, _ in rows] == [("table row", "[A8-3] A8-3"), ("table row", "[B4-4] B4-4"),
                                                   ("table row", "[C6-5] C6-5")]
    assert rows[0][0].bbox == (760, 244, 424, 20)
    # The third row is under the buttons below the table, out of its view: no place to click until picked.
    assert rows[2][0].bbox is None
    assert rows[2][1].select() and table.picked == 5  # its last cell, the motor under the mount
    # A row is found by its first cell alone.
    from nightskill.drivers.base import resolve_selector

    assert resolve_selector([e for e, _ in rows], {"role": "table row", "name": "[B4-4]"}) is rows[1][0]


def test_a_row_of_a_table_wider_than_its_view_is_clicked_inside_the_view(atspi):
    # OpenRocket's simulation table: the click on a row's last cell landed beside the window, and the keys after it
    # (ctrl+a) went nowhere.
    table = Pickable(["Name", "Ground hit velocity"], [["Simulation 1", "4.4 m/s"]], view=(336, 244, 460, 40))
    grid = atspi._table_grid_at(table)
    (row, _), = atspi._row_elements(table, grid["rows"], grid["_at"], "Design", (0, 0), (1280, 800))
    assert row.bbox == (336, 244, 424, 20)  # the name: the middle of the last cell is outside the view


def test_an_app_whose_launch_ended_with_an_error_is_no_longer_open(atspi):
    import asyncio
    import subprocess

    from nightskill.sandbox import daemon

    drv = atspi.LinuxAtspiDriver()
    assert drv.is_open  # not launched here
    drv.proc = subprocess.Popen(["sleep", "5"])
    assert drv.is_open
    drv.proc.kill()
    drv.proc.wait()
    assert not drv.is_open  # crashed or killed: the runtime starts it again
    # Another process of the same name (a zombie of it, another desktop's copy) is not this app.
    assert not asyncio.run(daemon._running(drv, {"process": "python3"}))
    drv.proc = subprocess.Popen(["true"])
    drv.proc.wait()
    assert drv.is_open  # a launcher that handed off and exited 0


def test_a_field_named_by_its_tooltip_takes_the_label_in_front_of_it(atspi):
    assert atspi._is_tooltip("The number of fins in the fin set.") and atspi._is_tooltip("<html>The drag <br>A larger")
    assert not any(atspi._is_tooltip(n) for n in ("Length", "Number of fins", "Override mass", "Simulation 3 - too short delay", ""))
    assert atspi._plain("<html>The drag &amp; lift coefficient.<br>A larger one") == "The drag & lift coefficient."


def test_a_java_dialog_that_was_closed_is_no_window_any_more(atspi, monkeypatch):
    """Swing keeps a closed dialog in the app's children, showing and visible both off."""
    app = Acc("application", "OpenRocket", children=[Acc("frame", "Two stage rocket"),
                                                     Acc("dialog", "Select a rocket motor", showing=False, visible=False)])
    driver = atspi.LinuxAtspiDriver.__new__(atspi.LinuxAtspiDriver)
    monkeypatch.setattr(driver, "_find_app", lambda: app, raising=False)
    monkeypatch.setattr(driver, "_helper_apps", lambda _a: [], raising=False)
    monkeypatch.setattr(driver, "_loose_menus", lambda _a: [], raising=False)
    assert [w.name for w in driver._frames()] == ["Two stage rocket"]
    app.children[1].visible = True  # only hidden behind the window in front: still open
    assert [w.name for w in driver._frames()] == ["Two stage rocket", "Select a rocket motor"]
