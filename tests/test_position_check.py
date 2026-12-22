"""The position check: the boxes an accessibility API reports are compared with where OCR reads the controls' names
on the screen, and a window reported off by one shift is moved by it. The GIMP numbers are what GIMP 2.10 reported
and what tesseract read on a private desktop; the Java ones are what OpenRocket's File menu reported (see
tests/test_java_atspi.py)."""

import subprocess
import sys
import types

import pytest

from nightskill.drivers import position_check as pc
from nightskill.drivers.position_check import Word

SCREEN = (1280, 800)


def _menu_items(names, x=70, y=66, w=272, h=24):
    return [(n, (x, y + i * h, w, h)) for i, n in enumerate(names)]


def _left_texts(controls, dx=0, dy=0, inset=29, height=14):
    """The words of controls whose text starts a little right of their left edge (menu items), drawn moved by
    dx, dy from where they are reported."""
    words = []
    for name, (x, y, w, h) in controls:
        left = x + dx + inset
        for part in name.split():
            words.append(Word(part, (left, y + dy + (h - height) // 2, 8 * len(part), height)))
            left += 8 * len(part) + 6
    return words


def _centered_texts(controls, dx=0, dy=0, height=11):
    words = []
    for name, (x, y, w, h) in controls:
        tw = 7 * len(name)
        words.append(Word(name, (x + dx + (w - tw) // 2, y + dy + (h - height) // 2, tw, height)))
    return words


JAVA_FILE_MENU = ["New", "Open", "Open recent", "Open example", "Import", "Save", "Quit"]

# GIMP 2.10's menu bar and two check boxes of its crop tool, as reported and as tesseract read them. OCR made
# "layer" and "Expand" 26 and 25 px high in a 19 px check box: a tall OCR box is no sign of a wrong position.
GIMP_CONTROLS = [("File", (202, 52, 34, 28)), ("Edit", (236, 52, 37, 28)), ("Select", (273, 52, 53, 28)),
                 ("Layer", (423, 52, 49, 28)), ("Colors", (472, 52, 53, 28)), ("Tools", (525, 52, 46, 28)),
                 ("Filters", (571, 52, 51, 28)), ("Windows", (622, 52, 72, 28)), ("Help", (694, 52, 42, 28)),
                 ("Current layer only", (204, 279, 182, 19)), ("Expand from center", (204, 350, 182, 19)),
                 ("Save Tool Preset...", (204, 791, 45, 26))]  # an icon button named by its tooltip
GIMP_WORDS = [Word("File", (209, 61, 20, 10)), Word("Edit", (243, 61, 23, 10)), Word("Select", (280, 61, 39, 10)),
              Word("Layer", (430, 61, 36, 13)), Word("Colors", (479, 61, 40, 10)), Word("Tools", (532, 61, 33, 10)),
              Word("Filters", (578, 61, 38, 10)), Word("Windows", (628, 61, 60, 10)), Word("Help", (701, 61, 28, 13)),
              Word("current", (225, 284, 40, 9)), Word("layer", (270, 276, 23, 26)), Word("only", (299, 285, 22, 10)),
              Word("Expand", (225, 348, 32, 25)), Word("from", (266, 355, 26, 9)), Word("center", (297, 356, 35, 8)),
              Word("Crop", (204, 267, 27, 11)), Word("Position:", (205, 447, 42, 9))]


def test_a_java_menu_reported_one_menu_bar_too_high_is_moved_down_onto_its_items():
    # File > New is reported at 70,66 and drawn at 70,90: every item of the menu is 24 px lower than reported.
    controls = _menu_items(JAVA_FILE_MENU)
    assert controls[0] == ("New", (70, 66, 272, 24))
    verdict = pc.check_positions(controls, _left_texts(controls, dy=24), SCREEN)
    assert verdict.shift == (0, 24) and not verdict.right
    # "Open" is read three times (Open, Open recent, Open example): it cannot tell which is its own.
    assert verdict.matches == verdict.agree == len(controls) - 1
    x, y, w, h = controls[0][1]
    assert (x + verdict.shift[0], y + verdict.shift[1]) == (70, 90)


def test_gimp_whose_boxes_are_right_is_left_exactly_as_it_is():
    verdict = pc.check_positions(GIMP_CONTROLS, GIMP_WORDS, SCREEN)
    assert verdict.shift is None and verdict.right
    # Layer is left out: "layer" is read twice, in the menu bar and in "Current layer only".
    assert verdict.matches == verdict.agree == 10
    assert pc.position_shift(GIMP_CONTROLS, GIMP_WORDS, SCREEN) is None


def test_a_menu_whose_items_are_where_they_are_reported_is_not_moved():
    controls = _menu_items(JAVA_FILE_MENU, y=90)  # Java after its own fix: New at 70,90 and drawn there
    verdict = pc.check_positions(controls, _left_texts(controls), SCREEN)
    assert verdict.shift is None and verdict.right


def test_a_window_reported_from_0_0_of_the_screen_is_moved_to_where_it_is():
    """The Java wrapper reported a window placed at 69,62 by the window manager as if it were at 0,0."""
    buttons = [("Move up", (403, 27, 128, 23)), ("Move down", (403, 58, 128, 23)), ("Duplicate", (403, 181, 128, 23)),
               ("Delete", (403, 217, 128, 23)), ("Stage", (553, 64, 100, 82))]
    labels = [("View Type:", (5, 266, 90, 17)), ("Stability:", (342, 266, 70, 17))]
    words = _centered_texts(buttons, 68, 42) + _left_texts(labels, 68, 42, inset=1, height=12)
    dx, dy = pc.position_shift(buttons + labels, words, SCREEN)
    # Down exactly; across a few pixels short, as a label's text sits left in its box: every moved box's middle,
    # where a click goes, is still inside the control it belongs to.
    assert dy == 42 and abs(dx - 68) <= 6
    for _, (x, y, w, h) in buttons + labels:
        assert x + 68 < x + dx + w / 2 < x + 68 + w and y + 42 < y + dy + h / 2 < y + 42 + h


def test_small_differences_are_no_shift():
    controls = _menu_items(JAVA_FILE_MENU)
    assert pc.position_shift(controls, _left_texts(controls, dx=2, dy=2), SCREEN) is None
    menu_bar = GIMP_CONTROLS[:9]
    moved = [Word(w.text, (w.box[0] + 3, w.box[1] - 3, w.box[2], w.box[3])) for w in GIMP_WORDS[:9]]
    assert pc.position_shift(menu_bar, moved, SCREEN) is None


def test_matches_that_disagree_change_nothing():
    menu = _menu_items(["New", "Open", "Import", "Save"])
    other = _menu_items(["Copy", "Paste", "Delete", "Rename"], x=400, y=300)
    words = _left_texts(menu, dy=24) + _left_texts(other, dx=-60, dy=-40)
    verdict = pc.check_positions(menu + other, words, SCREEN)
    assert verdict.shift is None and not verdict.right and verdict.matches == 8


def test_a_shift_some_controls_do_not_need_is_not_taken():
    # Five are drawn 24 px lower, three where they are reported: three right ones are too many to move them all.
    menu = _menu_items(["New", "Open", "Import", "Save", "Quit"])
    right = _menu_items(["Copy", "Paste", "Rename"], x=400, y=300)
    verdict = pc.check_positions(menu + right, _left_texts(menu, dy=24) + _left_texts(right), SCREEN)
    assert verdict.shift is None


def test_two_matches_are_too_few_to_move_anything():
    controls = _menu_items(["New", "Open"])
    verdict = pc.check_positions(controls, _left_texts(controls, dy=24), SCREEN)
    assert verdict.shift is None and verdict.matches == 2 and not verdict.right


def test_only_names_shown_once_given_to_one_control_and_on_screen_count():
    controls = _menu_items(["New", "Open", "Save"])
    words = _left_texts(controls, dy=24)
    assert pc.position_shift(controls, words, SCREEN) == (0, 24)
    # "Save" shown twice on the screen (a menu item and a button): it cannot tell where its control is.
    assert pc.position_shift(controls, [*words, Word("Save", (900, 700, 32, 14))], SCREEN) is None
    # Two controls named "Open": neither counts.
    twice = [*controls, ("Open", (600, 400, 100, 24))]
    assert pc.position_shift(twice, words, SCREEN) is None
    # A control reported off the screen is not compared.
    off = [("New", (70, 790, 272, 24)), *controls[1:]]
    assert pc.check_positions(off, _left_texts(off, dy=24), SCREEN).matches == 2


def test_names_too_short_or_too_long_or_without_letters_are_not_used():
    assert not pc.usable_name("OK")
    assert not pc.usable_name("100%")
    assert not pc.usable_name("Export simulation table as CSV file")
    assert pc.usable_name("Save As...") and pc.usable_name("Open example")
    assert pc.norm("Save As\u2026") == "saveas"


def test_a_name_of_several_words_is_read_from_the_words_of_one_line():
    words = [Word("Open", (99, 143, 32, 14)), Word("example", (137, 143, 56, 14)), Word("Open", (99, 400, 32, 14))]
    texts = dict((t, b) for t, b in pc.phrases(words) if t == "openexample")
    assert texts == {"openexample": (99, 143, 94, 14)}
    # Words of two lines, or far apart on one, are no phrase.
    apart = [Word("Open", (99, 143, 32, 14)), Word("example", (400, 143, 56, 14)), Word("Save", (99, 170, 32, 14))]
    assert {t for t, _ in pc.phrases(apart)} == {"open", "example", "save"}


def test_tesseract_tsv_is_read_into_words_in_screen_pixels():
    head = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
    tsv = "\n".join([head, "1\t1\t0\t0\t0\t0\t0\t0\t1280\t800\t-1\t",
                     "5\t1\t1\t1\t1\t1\t418\t122\t40\t20\t96.5\tFile",
                     "5\t1\t1\t1\t1\t2\t500\t122\t40\t20\t30.0\tFi1e",  # too unsure
                     "5\t1\t1\t1\t1\t3\t600\t122\t40\t20\t95.0\t "])
    assert pc.parse_tsv(tsv, scale=2.0, origin=(10, 0)) == [Word("File", (219, 61, 20, 10))]


def test_ocr_runs_tesseract_on_one_thread_and_is_skipped_without_it(monkeypatch):
    from PIL import Image

    image = Image.new("RGB", (40, 20), "white")
    monkeypatch.setattr(pc.shutil, "which", lambda name: None)
    assert pc.ocr_words(image) is None
    monkeypatch.setattr(pc.shutil, "which", lambda name: "/usr/bin/" + name)
    seen = {}

    def run(cmd, **kw):  # noqa: ANN001, ANN202
        seen.update(cmd=cmd, env=kw["env"])
        out = "level\ttop\n5\t1\t1\t1\t1\t1\t4\t5\t30\t10\t91\tSave\n"
        return subprocess.CompletedProcess(cmd, 0, out.encode(), b"")

    monkeypatch.setattr(pc.subprocess, "run", run)
    assert pc.ocr_words(image) == [Word("Save", (4, 5, 30, 10))]
    assert seen["env"]["OMP_THREAD_LIMIT"] == "1" and seen["cmd"][-1] == "tsv"
    assert pc.ocr_words(None) is None


def test_the_check_is_turned_off_by_its_environment_variable(monkeypatch):
    monkeypatch.delenv(pc.ENV_SWITCH, raising=False)
    assert pc.enabled()
    for off in ("0", "off", "false"):
        monkeypatch.setenv(pc.ENV_SWITCH, off)
        assert not pc.enabled()


# The driver ---------------------------------------------------------------------------------------------------


class Acc:
    def __init__(self, role: str, name: str = "", box=(0, 0, 0, 0), children=()) -> None:
        self.role, self.name, self.box, self.children = role, name, box, list(children)

    def getRoleName(self) -> str:
        return self.role

    @property
    def childCount(self) -> int:
        return len(self.children)

    def getChildAtIndex(self, i: int):
        return self.children[i]

    def getState(self):
        return types.SimpleNamespace(contains=lambda st: st in ("showing", "sensitive"))

    def queryComponent(self):
        x, y, w, h = self.box
        return types.SimpleNamespace(getExtents=lambda coords: types.SimpleNamespace(x=x, y=y, width=w, height=h))

    def getApplication(self):
        return types.SimpleNamespace(get_toolkit_name=lambda: "Qt")


BUTTONS = [("Move up", (403, 27, 128, 23)), ("Move down", (403, 58, 128, 23)), ("Duplicate", (403, 181, 128, 23)),
           ("Delete", (403, 217, 128, 23))]
ITEMS = [("New", (403, 300, 200, 24)), ("Open", (403, 324, 200, 24)), ("Save", (403, 348, 200, 24))]


def _window(title="Design"):
    menu = Acc("menu", "File", (10, 5, 40, 24), [Acc("menu item", n, b) for n, b in ITEMS])
    return Acc("frame", title, (0, 0, 1000, 700), [Acc("push button", n, b) for n, b in BUTTONS] + [menu])


@pytest.fixture
def driver(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(
        STATE_SHOWING="showing", STATE_FOCUSED="focused", STATE_CHECKED="checked", STATE_SELECTED="selected",
        STATE_EXPANDED="expanded", STATE_EDITABLE="editable", STATE_SENSITIVE="sensitive", STATE_ACTIVE="active",
        DESKTOP_COORDS=0))
    from nightskill.drivers import atspi

    monkeypatch.delenv(pc.ENV_SWITCH, raising=False)
    monkeypatch.setattr(atspi, "_screen_size", lambda: SCREEN)
    monkeypatch.setattr(atspi.time, "sleep", lambda s: None)
    drv = atspi.LinuxAtspiDriver.__new__(atspi.LinuxAtspiDriver)
    drv.app = {"name": "design"}
    frame = _window()
    drv._frames = lambda: [frame]
    looks: list[int] = []

    def screen(words):  # noqa: ANN001, ANN202
        def look():  # noqa: ANN202
            looks.append(1)
            return words() if callable(words) else words
        monkeypatch.setattr(atspi, "_screen_words", look)

    return drv, screen, looks


def _boxes(snap):
    return {e.name: e.bbox for e in snap.elements}


def test_a_window_drawn_off_its_reported_boxes_is_moved_once_and_remembered(driver):
    drv, screen, looks = driver
    screen(_centered_texts(BUTTONS, 68, 42) + _left_texts(ITEMS))
    boxes = _boxes(drv._snapshot_sync())
    assert boxes["Move up"] == (471, 69, 128, 23) and boxes["Delete"] == (471, 259, 128, 23)
    assert boxes["New"] == ITEMS[0][1]  # the open menu is right where it is reported: it is checked on its own
    assert len(looks) == 2  # the shift was seen on a second look before it was taken
    assert _boxes(drv._snapshot_sync())["Move up"] == (471, 69, 128, 23)
    assert len(looks) == 2  # the window was not looked at again


def test_a_window_whose_boxes_are_right_keeps_them_exactly_and_is_not_looked_at_again(driver):
    drv, screen, looks = driver
    screen(_centered_texts(BUTTONS) + _left_texts(ITEMS))
    boxes = _boxes(drv._snapshot_sync())
    assert boxes == {"File": (10, 5, 40, 24), **dict(BUTTONS), **dict(ITEMS)}
    assert len(looks) == 1
    drv._snapshot_sync()
    assert len(looks) == 1


def test_an_open_menu_drawn_lower_than_reported_is_moved_without_its_window(driver):
    drv, screen, looks = driver
    screen(_centered_texts(BUTTONS) + _left_texts(ITEMS, dy=24))
    boxes = _boxes(drv._snapshot_sync())
    assert boxes["New"] == (403, 324, 200, 24) and boxes["Save"] == (403, 372, 200, 24)
    assert boxes["Move up"] == BUTTONS[0][1] and boxes["File"] == (10, 5, 40, 24)


def test_a_shift_not_seen_again_on_a_second_look_is_not_taken(driver):
    drv, screen, looks = driver
    seen = iter([_centered_texts(BUTTONS, 68, 42), _centered_texts(BUTTONS)])  # a window still sliding into place
    screen(lambda: next(seen))
    assert _boxes(drv._snapshot_sync())["Move up"] == BUTTONS[0][1]
    assert len(looks) == 2


def test_no_screenshot_or_no_tesseract_leaves_the_boxes_as_reported(driver):
    drv, screen, looks = driver
    screen(None)
    assert _boxes(drv._snapshot_sync())["Move up"] == BUTTONS[0][1]
    screen(_centered_texts(BUTTONS, 68, 42))  # tesseract installed later: the window is checked then
    assert _boxes(drv._snapshot_sync())["Move up"] == (471, 69, 128, 23)


def test_the_check_does_not_run_when_turned_off(driver, monkeypatch):
    drv, screen, looks = driver
    monkeypatch.setenv(pc.ENV_SWITCH, "0")
    screen(_centered_texts(BUTTONS, 68, 42))
    assert _boxes(drv._snapshot_sync())["Move up"] == BUTTONS[0][1]
    assert looks == []


def test_a_window_with_too_few_names_to_tell_is_looked_at_a_few_times_then_left(driver, monkeypatch):
    from nightskill.drivers import atspi

    drv, screen, looks = driver
    screen(_centered_texts(BUTTONS[:2], 68, 42))  # the window is not drawn yet: two names are too few
    clock = [1000.0]
    monkeypatch.setattr(atspi.time, "time", lambda: clock[0])
    for _ in range(6):
        drv._snapshot_sync()
        clock[0] += atspi.CHECK_RETRY_S + 1
    assert len(looks) == atspi.CHECK_TRIES


def test_a_moved_window_is_checked_again(driver):
    drv, screen, looks = driver
    screen(_centered_texts(BUTTONS) + _left_texts(ITEMS))
    drv._snapshot_sync()
    assert len(looks) == 1
    frame = drv._frames()[0]
    frame.box = (40, 40, 1000, 700)
    drv._snapshot_sync()
    assert len(looks) == 2


def test_an_element_belongs_to_the_innermost_open_menu_it_is_in():
    from nightskill.drivers.atspi import _check_group

    menus = {"0.0.1.1.0", "0.0.1.1.0.3"}  # File, and its submenu Open example
    assert _check_group("0.0.1.1.0.2", menus) == (0, "0.0.1.1.0")
    assert _check_group("0.0.1.1.0.3.1", menus) == (0, "0.0.1.1.0.3")
    assert _check_group("0.0.1.1.0.3", menus) == (0, "0.0.1.1.0")  # the submenu itself is an item of File
    assert _check_group("0.0.1.1.0", menus) == (0, "")  # File is in the menu bar
    assert _check_group("1.4.2", menus) == (1, "")


class Row(Acc):
    """A Java tree row: a nameless panel named by its tooltip, on screen or scrolled out of view."""

    def __init__(self, title: str, box=(0, 0, 0, 0), children=(), showing: bool = True) -> None:
        super().__init__("panel", "", box, children)
        self.description, self.showing = f"<html><b>{title}</b>", showing

    def getState(self):
        return types.SimpleNamespace(contains=lambda st: (st == "showing" and self.showing) or st == "sensitive")


def test_the_rows_under_a_tree_row_scrolled_out_of_view_are_still_read(driver, monkeypatch):
    drv, screen, looks = driver
    monkeypatch.setenv(pc.ENV_SWITCH, "0")
    parts = [Row("Nose cone", (128, 126, 105, 22)), Row("Body tube", (128, 148, 101, 22))]
    root = Row("A simple model rocket", (-1, -1, -1, -1), [Row("Sustainer", (-1, -1, -1, -1), parts, False)], False)
    frame = Acc("frame", "Design", (0, 0, 1000, 700), [Acc("tree", "", (76, 82, 494, 286), [root])])
    drv._frames = lambda: [frame]
    rows = {e.name: e.bbox for e in drv._snapshot_sync().elements if e.role == "tree item"}
    assert rows == {"Nose cone": (128, 126, 105, 22), "Body tube": (128, 148, 101, 22)}


def test_a_java_combo_box_is_named_by_its_label_and_shows_its_option_as_its_value(driver, monkeypatch):
    from nightskill.drivers import atspi

    drv, screen, looks = driver
    monkeypatch.setenv(pc.ENV_SWITCH, "0")

    class Java(Acc):
        def getApplication(self):
            return types.SimpleNamespace(get_toolkit_name=lambda: "J2SE-access-bridge")

        def getIndexInParent(self):
            return self.parent.children.index(self)

    class Options(Java):
        def getState(self):
            return types.SimpleNamespace(contains=lambda st: st == "sensitive")

    options = Options("popup menu", "", children=[Java("list", "", children=[Java("label", n) for n in
                                                                            ("Conical", "Ogive")])])
    combo = Java("combo box", "Ogive", (320, 242, 206, 22), [options])
    form = Java("panel", "", (190, 240, 340, 200), [Java("label", "Nose cone shape:", (200, 244, 110, 18)), combo])
    for kid in form.children:
        kid.parent = form
    frame = Java("frame", "Nose Cone configuration", (0, 0, 1000, 700), [form])
    form.parent, frame.parent = frame, None
    drv._frames = lambda: [frame]
    drv._frame_shift = lambda f, t: (0, 0)
    monkeypatch.setattr(atspi, "_java_menu_shifts", lambda *a: {})
    monkeypatch.setattr(atspi, "_java_popups", lambda f: [])
    el = next(e for e in drv._snapshot_sync().elements if e.role == "combo box")
    assert (el.name, el.value, el.attrs["options"]) == ("Nose cone shape", "Ogive", "Conical | Ogive")


def test_a_table_s_rows_go_through_the_position_check_like_every_control(driver):
    """Their path did not start with their window's number: each snapshot of a screen with a table that also got a
    position check failed, and with it the whole group that explored it."""
    drv, screen, looks = driver

    class Table(Acc):
        def __init__(self) -> None:
            super().__init__("table", "", (403, 400, 200, 60))
            self.parent = None

        def queryTable(self):
            rows = [["Simulation 1", "50 m"], ["Simulation 4", "317 m"]]
            return types.SimpleNamespace(
                nRows=2, nColumns=2, getColumnHeader=lambda c: Acc("header", ("Name", "Apogee")[c]),
                getColumnDescription=lambda c: "", getIndexAt=lambda r, c: r * 2 + c,
                getAccessibleAt=lambda r, c: Acc("label", rows[r][c], (403 + 100 * c, 400 + 20 * r, 100, 20)))

        def querySelection(self):
            return types.SimpleNamespace(selectChild=lambda i: True)
    frame = _window()
    frame.children.append(Table())
    drv._frames = lambda: [frame]
    screen(_centered_texts(BUTTONS, 68, 42) + _left_texts(ITEMS))
    rows = [e for e in drv._snapshot_sync().elements if e.role == "table row"]
    assert [r.name for r in rows] == ["Simulation 1 50 m", "Simulation 4 317 m"]
    assert len({r.path for r in rows}) == 2 and all(r.path.startswith("0.") for r in rows)
