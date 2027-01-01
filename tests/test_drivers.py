import sys
from types import SimpleNamespace

import pytest
from nightskill.drivers import atspi as A
from nightskill.drivers.base import Action, Element, Snapshot, resolve_selector
from nightskill.drivers.statehash import describe_effect, effect_text, near_same, state_hash, structure, volatile_view


def calc(display: str, extra: list[Element] | None = None, title: str = "Calculator") -> Snapshot:
    els = [Element(id=f"e{i}", role="push button", name=n, actions=["click"], path=f"0.1.{i}") for i, n in enumerate("0123456789+=")]
    els.append(Element(id="d", role="label", name="", value=display, path="0.0"))
    return Snapshot(app="calculator", driver="atspi", window_title=title, windows=[title], elements=els + (extra or []), texts=[display])


def test_hash_ignores_volatile_content():
    assert state_hash(calc("0")) == state_hash(calc("12345"))


def test_hash_changes_with_structure():
    dialog = [Element(id="x", role="push button", name="Close", actions=["click"], path="1.0")]
    assert state_hash(calc("0")) != state_hash(calc("0", dialog))
    assert state_hash(calc("0")) != state_hash(calc("0", title="Preferences"))


def test_editor_titles_with_file_names_hash_the_same():
    a = Snapshot(app="te", driver="atspi", window_title="notes.txt - Mousepad", windows=["notes.txt - Mousepad"])
    b = Snapshot(app="te", driver="atspi", window_title="*Untitled 1 - Mousepad", windows=["*Untitled 1 - Mousepad"])
    assert state_hash(a) == state_hash(b)


def test_list_items_do_not_explode_the_graph():
    def todo(n: int) -> Snapshot:
        items = []
        for i in range(n):
            items.append(Element(id=f"i{i}", role="list item", name=f"task {i}", actions=["click"], path=f"0.2.{i}"))
            items.append(Element(id=f"c{i}", role="checkbox", name=f"Mark task {i} as done", actions=["click"], path=f"0.2.{i}.0"))
        return Snapshot(app="todo", driver="browser", window_title="Tasks", windows=["Tasks"], elements=items)

    assert state_hash(todo(2)) == state_hash(todo(7))
    assert state_hash(todo(0)) != state_hash(todo(3))


def test_a_web_page_with_a_few_controls_made_from_its_data_is_one_screen():
    chrome = [f"Tool {a}{b}" for a in "abcde" for b in "abcdefgh"]  # 40 controls (digits would fold into one)

    def page(extra: list[str], url: str = "https://regex.test/", title: str = "Tester") -> dict:
        els = [Element(id=f"e{i}", role="button", name=n, actions=["click"], path=f"div0/button{i}")
               for i, n in enumerate(chrome + extra)]
        return structure(Snapshot(app="r", driver="browser", platform="web", url=url, window_title=title,
                                  windows=[title], elements=els))

    digits = page(["a digit", "at least once", "Match 1"])
    letters = page(["a letter", "at least once", "Match 1", "Match 2"])  # another regex typed: 3 controls apart
    assert near_same(digits, letters)
    popover = page([f"Flag {a}" for a in "abcdefghij"])  # a popover or a panel opened: many new controls
    assert not near_same(digits, popover)
    assert not near_same(digits, page(["a digit", "at least once", "Match 1"], url="https://regex.test/substitution"))
    assert not near_same(digits, page(["a digit", "at least once", "Match 1"], title="Settings"))
    # A control that shows its current value ("Flavor: Python") keeps the screen where it was when the value changes.
    assert page(["Flavor: Python", "Change regex flavor: Python"]) == page(["Flavor: Golang", "Change regex flavor: Golang"])
    assert structure(Snapshot(app="r", driver="browser", platform="web", window_title="T", elements=[
        Element(id="f", role="button", name="Flavor: Python", actions=["click"])]))["elements"] == ["button:flavor:"]
    tiny = lambda extra: structure(Snapshot(app="r", driver="browser", platform="web", url="https://regex.test/",  # noqa: E731
                                            window_title="T", windows=["T"], elements=[
        Element(id=f"e{i}", role="button", name=n, actions=["click"], path=f"b{i}") for i, n in enumerate(["OK", *extra])]))
    assert not near_same(tiny(["Next"]), tiny(["Back"]))  # on a small screen two controls are a real difference


def test_effect_description():
    eff = describe_effect(volatile_view(calc("7")), volatile_view(calc("21")))
    assert "'7' -> '21'" in effect_text(eff)
    assert effect_text(describe_effect({}, {})) == "no visible change"


def test_selector_resolution_order():
    els = [
        Element(id="a", role="push button", name="7", path="0.1"),
        Element(id="b", role="push button", name="7", path="0.2"),
        Element(id="c", role="text", name="", path="0.3"),
        Element(id="d", role="menu item", name="Save As…", path="0.4"),
    ]
    assert resolve_selector(els, {"role": "push button", "name": "7", "path": "0.2"}).id == "b"
    assert resolve_selector(els, {"role": "push button", "name": "7", "path": "9.9"}).id == "a"
    assert resolve_selector(els, {"role": "menu", "name": "save as…"}).id == "d"
    assert resolve_selector(els, {"role": "text"}).id == "c"
    assert resolve_selector(els, {"role": "slider", "name": "nope"}) is None


def test_action_key_is_stable_and_described():
    a = Action(kind="click", selector={"role": "push button", "name": "7", "path": "0.1"})
    assert a.key() == "click:push button|7|0.1:"
    assert Action(kind="type", text="hi", selector={"role": "text", "name": ""}).describe() == "type 'hi' into text ''"
    assert Action(kind="key", keys="ctrl+s").describe() == "press ctrl+s"


def test_an_old_java_app_is_started_again_with_what_a_new_java_needs(monkeypatch, tmp_path):
    from nightskill.drivers.atspi import OLD_JAVA, LinuxAtspiDriver

    d, started = LinuxAtspiDriver(), tmp_path / "options"
    command = (f"echo \"$JAVA_TOOL_OPTIONS\" >> {started}; case \"$JAVA_TOOL_OPTIONS\" in *manager=allow*) echo no display >&2; exit 3;; esac; "
               "echo 'at java.lang.System.setSecurityManager(System.java:431)' >&2; exit 1")
    monkeypatch.setattr(d, "_find_app", lambda: None)
    monkeypatch.setattr(d, "_frames", lambda: [])
    d.app = {"name": "mindmap", "launch": command, "startup_timeout": 10}
    with pytest.raises(RuntimeError, match="code 3.*no display"):  # once more, not for ever
        d._launch_sync()
    runs = started.read_text().splitlines()
    assert [OLD_JAVA in r for r in runs] == [False, True]


def test_snapshot_usefulness_drives_vision_fallback():
    assert calc("0").useful
    canvas = Snapshot(app="x", driver="atspi", elements=[Element(id="e0", role="canvas", actions=["click"])])
    assert not canvas.useful


def test_compact_rendering_is_bounded():
    text = calc("0").compact(max_elements=5)
    assert "actionable elements (12)" in text and "... 7 more" in text


def test_atspi_launch_reports_a_missing_command_at_once(monkeypatch):
    # An app that is not installed must fail with the shell's error, not after its whole startup_timeout.
    import time

    from nightskill.drivers.atspi import LinuxAtspiDriver

    d = LinuxAtspiDriver()
    monkeypatch.setattr(d, "_find_app", lambda: None)
    monkeypatch.setattr(d, "_frames", lambda: [])
    d.app = {"name": "libreoffice-calc", "launch": "nightskill-no-such-command --calc", "startup_timeout": 30}
    t0 = time.time()
    with pytest.raises(RuntimeError, match=r"could not be started.*code 127.*not found"):
        d._launch_sync()
    assert time.time() - t0 < 5


def test_a_control_that_shows_its_value_is_found_by_its_label():
    from nightskill.drivers.base import resolve_selector

    els = [Element(id="e0", role="button", name="Flavor: Python", actions=["click"]),
           Element(id="e1", role="button", name="Delimiter: /", actions=["click"])]
    assert resolve_selector(els, {"role": "button", "name": "Flavor: PCRE2 (PHP)"}).id == "e0"
    assert resolve_selector(els, {"role": "button", "name": "Copy"}) is None


async def test_vision_locate_refines_the_first_guess_in_a_zoomed_crop(monkeypatch) -> None:
    import io

    from PIL import Image

    from nightskill.drivers import vision
    from nightskill.models.llm import CallContext

    img = Image.new("RGB", (1600, 1000), "white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    calls: list[str] = []

    async def fake_invoke(ctx, messages, schema=None, **kw):  # noqa: ANN001, ANN003
        calls.append(ctx.role)
        if len(calls) == 1:  # first look: a rough point
            return None, vision.VisionLocation(found=True, x=700, y=400, confidence=0.5)
        return None, vision.VisionLocation(found=True, x=540, y=360, confidence=0.9)  # centre of the zoomed crop

    async def no_emit(*a, **k):  # noqa: ANN002, ANN003
        return None

    monkeypatch.setattr(vision, "invoke", fake_invoke)
    monkeypatch.setattr(vision, "emit", no_emit)
    out = await vision.locate(buf.getvalue(), "the checkbox", CallContext(role="explorer", persist=False))
    assert calls == ["vision_locate", "vision_locate"]
    assert out["found"] and out.get("refined")
    assert out["confidence"] == 0.9
    assert abs(out["x"] - 700) < 400 and abs(out["y"] - 400) < 300  # inside the crop around the first guess


async def test_without_a_vision_model_the_explorer_goes_on_with_the_tree(monkeypatch) -> None:
    import io

    from PIL import Image

    from nightskill.drivers import vision
    from nightskill.models.llm import CallContext

    buf = io.BytesIO()
    Image.new("RGB", (64, 40), "white").save(buf, format="PNG")

    async def missing(ctx, messages, schema=None, **kw):  # noqa: ANN001, ANN003
        raise RuntimeError("Error code: 404 - model 'qwen2.5vl:7b' not found")

    monkeypatch.setattr(vision, "invoke", missing)
    ctx = CallContext(role="explorer", persist=False)
    summary, elements = await vision.describe_screen(buf.getvalue(), ctx, "all controls")
    assert elements == [] and "not available" in summary
    assert (await vision.locate(buf.getvalue(), "the checkbox", ctx))["found"] is False


def test_a_word_processor_page_reads_as_one_text_field() -> None:
    from nightskill.drivers.atspi import _document_text

    class Para:
        def __init__(self, text: str) -> None:
            self.text = text
            self.characterCount = len(text)

        def queryText(self):  # noqa: ANN202, N802
            return self

        def getText(self, start: int, end: int) -> str:  # noqa: N802
            return self.text[start:end]

    class Page:
        def __init__(self, paras: list[str]) -> None:
            self.paras = [Para(p) for p in paras]
            self.childCount = len(self.paras)

        def getChildAtIndex(self, i: int) -> Para:  # noqa: N802
            return self.paras[i]

    assert _document_text(Page(["Dear Ada,", "", "Thanks for the order."])) == "Dear Ada,\n\nThanks for the order."
    assert _document_text(Page(["x" * 50] * 10), limit=120) == ("x" * 50 + "\n") * 2 + "x" * 18


def test_an_unnamed_field_takes_the_label_of_the_combo_box_next_to_it(monkeypatch):
    """LibreOffice's Find and Replace: both entries are unnamed, the combo boxes beside them are labelled."""
    import sys
    import types

    from nightskill.drivers import atspi

    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(RELATION_LABELLED_BY="labelled-by"))

    class Rel:
        def __init__(self, label):  # noqa: ANN001
            self.label = label

        def getRelationType(self):  # noqa: ANN201, N802
            return "labelled-by"

        def getNTargets(self):  # noqa: ANN201, N802
            return 1

        def getTarget(self, i):  # noqa: ANN001, ANN201, N802, ARG002
            return types.SimpleNamespace(name=self.label)

    class Acc:
        def __init__(self, role, label=None, children=()):  # noqa: ANN001
            self.role, self.label, self.children, self.parent = role, label, list(children), None
            for c in self.children:
                c.parent = self

        def getRoleName(self):  # noqa: ANN201, N802
            return self.role

        def getRelationSet(self):  # noqa: ANN201, N802
            return [Rel(self.label)] if self.label else []

        @property
        def childCount(self):  # noqa: ANN201, N802
            return len(self.children)

        def getChildAtIndex(self, i):  # noqa: ANN001, ANN201, N802
            return self.children[i]

    find, replace = Acc("text"), Acc("text")
    Acc("panel", children=[Acc("filler", children=[find, Acc("combo box", "Find:"), Acc("toggle button")]),
                           Acc("filler", children=[replace, Acc("combo box", "~Replace:")])])
    assert atspi._labelled_by(find) == "Find" and atspi._labelled_by(replace) == "Replace"
    assert atspi._labelled_by(Acc("text", "Name:")) == "Name"
    assert atspi._labelled_by(Acc("push button")) == ""


def test_a_reset_stops_the_app_on_its_own_display_only():
    import subprocess
    import sys
    from pathlib import Path

    from nightskill.drivers import atspi

    # Two copies of one program on two displays: only the one on this slot's display stops.
    code = "import time; time.sleep(30)"
    mine = subprocess.Popen([sys.executable, "-c", code], env={"DISPLAY": ":41"})
    other = subprocess.Popen([sys.executable, "-c", code], env={"DISPLAY": ":42"})
    try:
        name = Path(f"/proc/{mine.pid}/comm").read_text().strip()
        atspi._kill_on_display(name, ":41")
        assert mine.wait(timeout=5) == -15
        assert other.poll() is None
    finally:
        for p in (mine, other):
            p.kill()
            p.wait()


def test_a_reset_waits_until_the_app_has_ended():
    import subprocess
    import sys
    import time

    from nightskill.drivers import atspi

    slow = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.5)"])
    stuck = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        began = time.monotonic()
        atspi._wait_gone([slow.pid])
        assert 0.2 < time.monotonic() - began < 4
        atspi._wait_gone([stuck.pid], 0.2)
        assert stuck.wait(timeout=5) == -9
    finally:
        for p in (slow, stuck):
            p.kill()
            p.wait()


async def test_a_snapshot_reads_again_when_a_closing_dialog_vanishes_under_it(monkeypatch):
    from nightskill.drivers import atspi
    from nightskill.drivers.base import Snapshot

    drv = atspi.LinuxAtspiDriver.__new__(atspi.LinuxAtspiDriver)
    calls = []

    def sync():  # noqa: ANN202
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("atspi_error: object /org/a11y/atspi/accessible/2010 does not exist")
        return Snapshot(app="writer", driver="atspi", screen=(1, 1))

    async def call(fn, *a):  # noqa: ANN001, ANN202
        return fn(*a)

    monkeypatch.setattr(drv, "_snapshot_sync", sync, raising=False)
    monkeypatch.setattr(drv, "_call", call, raising=False)
    monkeypatch.setattr(atspi.asyncio, "sleep", lambda s: call(lambda: None))
    assert (await drv.snapshot()).app == "writer" and len(calls) == 2


def test_a_new_window_is_swept_once_so_its_toolbars_report_where_they_are(monkeypatch):
    """LibreOffice reports its toolbar buttons 25 px too high until the mouse first passes over them."""
    import sys
    import types

    from nightskill.drivers import atspi

    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(DESKTOP_COORDS=0))
    frame = types.SimpleNamespace(queryComponent=lambda: types.SimpleNamespace(
        getExtents=lambda coords: types.SimpleNamespace(x=0, y=0, width=1280, height=800)))
    moves: list[tuple[str, ...]] = []
    monkeypatch.setattr(atspi, "xdotool", lambda *a: moves.append(a) or "")
    monkeypatch.setattr(atspi.time, "sleep", lambda s: None)
    drv = atspi.LinuxAtspiDriver.__new__(atspi.LinuxAtspiDriver)
    drv._click_mode = "mouse"
    drv._frames = lambda: [frame]
    drv._settle_geometry()
    sweep = moves[0]
    ys = [int(sweep[i + 2]) for i in range(0, len(sweep), 5)]
    assert ys[0] == 10 and ys[-1] >= 780 and all(sweep[i + 1] == "640" for i in range(0, len(sweep), 5))
    assert moves[1] == ("mousemove", "1278", "798")  # parked in a corner, off the toolbars
    moves.clear()
    drv._click_mode = "action"  # clicks that do not use the mouse need no sweep
    drv._settle_geometry()
    assert moves == []


def test_a_sheet_lists_the_cells_on_screen_that_hold_a_value(monkeypatch):
    import sys
    import types

    from nightskill.drivers import atspi

    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(STATE_SHOWING="showing", STATE_FOCUSED="focused"))
    values = {(0, 0): "5", (1, 0): "7", (2, 0): "12", (1, 2): "x"}

    def cell(r: int, c: int):  # noqa: ANN202
        states = {"showing"} if r < 30 and c < 15 else set()
        if (r, c) == (3, 0):
            states.add("focused")
        return types.SimpleNamespace(
            getState=lambda: types.SimpleNamespace(contains=lambda s: s in states),
            queryText=lambda: types.SimpleNamespace(getText=lambda a, b: values.get((r, c), "")))

    table = types.SimpleNamespace(queryTable=lambda: types.SimpleNamespace(nRows=1048576, nColumns=16384, getAccessibleAt=cell))
    assert atspi._shown_cells(table) == [0, 16384, 16386, 2 * 16384, 3 * 16384]


def test_a_filter_hides_rows_and_the_ones_below_are_still_listed(monkeypatch):
    import sys
    import types

    from nightskill.drivers import atspi

    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(STATE_SHOWING="showing", STATE_FOCUSED="focused"))

    def cell(r: int, c: int):  # noqa: ANN202
        on = r < 30 and c < 3 and r not in (2, 3, 4)
        return types.SimpleNamespace(
            getState=lambda: types.SimpleNamespace(contains=lambda s: on and s == "showing"),
            queryText=lambda: types.SimpleNamespace(getText=lambda a, b: "x" if c == 0 and r in (0, 1, 2, 3, 5) else ""))

    table = types.SimpleNamespace(queryTable=lambda: types.SimpleNamespace(nRows=1000, nColumns=10, getAccessibleAt=cell))
    assert atspi._shown_cells(table) == [0, 10, 50]


def test_what_has_no_name_does_not_push_the_menus_out_of_the_prompt():
    from nightskill.drivers.base import Element, Snapshot

    swatches = [Element(id=f"e{n}", role="list item", name="", actions=["click"]) for n in range(90)]
    snap = Snapshot(app="draw", driver="fake", elements=[*swatches, Element(id="e99", role="menu", name="File", actions=["click"])])
    assert "e99" in snap.compact(40) and "... 51 more" in snap.compact(40)
    assert snap.compact(120).index("e99") > snap.compact(120).index("e89")  # all fit: the order of the screen


def test_an_app_whose_dialogs_are_of_another_window_class():
    calc = {"wm_class": "libreoffice", "atspi_name": "soffice", "process": "soffice.bin"}
    assert A._window_classes(calc) == "libreoffice|soffice"  # its file dialog's suggestions are found too
    assert A._window_classes({"wm_class": "homebank", "process": "homebank"}) == "homebank"
    assert A._window_classes({"process": "gedit"}) == "gedit"


def test_of_controls_with_one_name_the_one_that_can_be_used():
    rows = [Element(id=str(n), role="combo box", name="Field name", states=["insensitive"] if n < 2 else []) for n in range(3)]
    assert resolve_selector(rows, {"role": "combo box", "name": "Field name"}).id == "2"
    assert resolve_selector(rows[:2], {"role": "combo box", "name": "Field name"}).id == "0"


def test_two_boxes_of_a_slide_with_one_name():
    boxes = [Element(id=str(n), role="text", name="PresentationOutliner", attrs={"box": "slide"}) for n in range(2)]
    A._number_boxes([*boxes, other := Element(id="9", role="text", name="PresentationOutliner")])
    assert [b.name for b in boxes] == ["PresentationOutliner", "PresentationOutliner 2"] and other.name == "PresentationOutliner"


def test_the_text_of_a_box_on_a_slide():
    class Node:
        def __init__(self, role, text="", kids=()):
            self.role, self.text, self.kids, self.childCount = role, text, kids, len(kids)

        def getChildAtIndex(self, i):
            return self.kids[i]

        def getRoleName(self):
            return self.role

        def queryText(self):
            return SimpleNamespace(getText=lambda a, b: self.text)

    lines = [Node("paragraph", "Rent"), Node("paragraph", "Car\n")]
    assert A._box_text(Node("panel", kids=lines)) == "Rent\nCar"
    assert A._box_text(Node("panel")) is None  # a picture or a line
    assert A._box_text(Node("panel", kids=[Node("table")])) is None


def test_the_ends_of_a_range():
    from nightskill.drivers.atspi import range_ends

    assert range_ends("B2:D6") == ((1, 1), (5, 3))
    assert range_ends("B2") is None and range_ends("a:b") is None and range_ends("") is None


def test_a_table_is_typed_cell_by_cell(monkeypatch):
    from nightskill.drivers import atspi

    did: list[str] = []
    monkeypatch.setattr(atspi, "xdotool", lambda *a: did.append(a[-1] if a[0] == "type" else "+".join(a[2:])) or "")
    atspi.type_in_cells("Item\tPrice\nFood\t12.50\n")
    assert did == ["Item", "Delete+Tab", "Price", "Delete+Return", "Food", "Delete+Tab", "12.50", "Delete+Return"]


def test_a_cell_address_gives_its_row_and_column():
    from nightskill.drivers.atspi import cell_index

    assert cell_index("A1") == (0, 0)
    assert cell_index("c7") == (6, 2)
    assert cell_index("AB12") == (11, 27)
    assert cell_index("Total") is None and cell_index("A0") is None


def test_an_empty_cell_on_screen_is_found_by_its_address_and_filled(monkeypatch):
    import sys
    import types

    from nightskill.drivers import atspi
    from nightskill.drivers.base import Action

    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(
        STATE_SHOWING="showing", STATE_FOCUSED="focused", STATE_CHECKED="checked", STATE_SELECTED="selected",
        STATE_EXPANDED="expanded", STATE_EDITABLE="editable", STATE_SENSITIVE="sensitive", DESKTOP_COORDS=0))
    monkeypatch.setattr(atspi, "_screen_size", lambda: (1280, 800))
    monkeypatch.setattr(atspi.time, "sleep", lambda s: None)
    keys: list[tuple] = []
    monkeypatch.setattr(atspi, "xdotool", lambda *a: keys.append(a) or "")

    def cell(r: int, c: int):  # noqa: ANN202
        states = {"showing", "editable", "sensitive"} if r < 30 and c < 15 else {"editable", "sensitive"}
        return types.SimpleNamespace(
            name=f"{chr(65 + c)}{r + 1}", getState=lambda: types.SimpleNamespace(contains=lambda s: s in states),
            queryComponent=lambda: types.SimpleNamespace(getExtents=lambda _: types.SimpleNamespace(
                x=50 + 80 * c, y=200 + 20 * r, width=80, height=20)),
            queryText=lambda: types.SimpleNamespace(characterCount=0))

    table = types.SimpleNamespace(queryTable=lambda: types.SimpleNamespace(nRows=1048576, nColumns=16384, getAccessibleAt=cell))
    drv = atspi.LinuxAtspiDriver.__new__(atspi.LinuxAtspiDriver)
    drv._last, drv._last_ts, drv._click_mode = [], 1e18, "mouse"
    drv._tables = [(table, "0.3", "Untitled 1")]
    drv._snapshot_sync = lambda: None
    el, _ = drv._cell("C7")
    assert (el.role, el.name, el.bbox) == ("table cell", "C7", (210, 320, 80, 20))
    assert drv._cell("Z99") == (None, None)  # not on screen
    res = drv._act_sync(Action(kind="type", selector={"role": "table cell", "name": "C7"}, text="=2+3", clear=True))
    assert res.ok
    # A click on the cell, Delete (never ctrl+a: that selects the whole sheet), the text, Delete once more (what the sheet
    # offers to complete it with), then Return to end the edit.
    assert [k for k in keys if k[0] in ("click", "key", "type")] == [
        ("click", "--delay", "0", "1"), ("key", "--clearmodifiers", "Delete"), ("type", "--delay", "25", "--", "=2+3"),
        ("key", "--clearmodifiers", "Delete", "Return")]


def test_a_button_that_stands_for_a_hidden_combo_box_is_one(monkeypatch):
    import sys
    import types

    from nightskill.drivers import atspi

    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(STATE_SHOWING="showing"))

    def node(role: str, shown: bool, kids: tuple = ()):  # noqa: ANN202
        me = types.SimpleNamespace(getRoleName=lambda: role, childCount=len(kids), getChildAtIndex=lambda i: kids[i], parent=None,
                                   getState=lambda: types.SimpleNamespace(contains=lambda s: shown))
        for k in kids:
            k.parent = me
        return me
    button, hidden = node("toggle button", True), node("combo box", False)
    node("filler", True, (node("text", False), hidden, button))
    assert atspi._drop_down(button) is hidden
    beside = node("toggle button", True)
    node("filler", True, (node("combo box", True), beside))  # a button next to a combo box a person sees is a button
    assert atspi._drop_down(beside) is None and atspi._drop_down(node("toggle button", True)) is None


def test_an_open_gtk2_menu_is_read_from_its_popup_window(monkeypatch) -> None:
    """GIMP 2.10 never marks the items of an open menu as showing, and a closed menu keeps its last position: an item
    counts as shown only inside a visible popup or dropdown menu window of the app."""
    import subprocess
    from types import SimpleNamespace

    from nightskill.drivers import atspi as A

    windows = {"11": ("_NET_WM_WINDOW_TYPE_DROPDOWN_MENU", "Position: 370,80 (screen: 0)\n  Geometry: 296x648"),
               "12": ("_NET_WM_WINDOW_TYPE_NORMAL", "Position: 202,72 (screen: 0)\n  Geometry: 1069x768")}
    calls: list[str] = []

    def xdotool(*args: str) -> str:
        calls.append(args[0])
        return " ".join(windows) if args[0] == "search" else windows[args[-1]][1]

    def run(cmd, timeout=10.0, check=False):  # noqa: ANN001, ANN202, ARG001
        return subprocess.CompletedProcess(cmd, 0, f"_NET_WM_WINDOW_TYPE(ATOM) = {windows[cmd[2]][0]}", "")

    monkeypatch.setattr(A, "xdotool", xdotool)
    monkeypatch.setattr(A, "_run", run)
    monkeypatch.setattr(A.shutil, "which", lambda name: "/usr/bin/" + name)
    popups = A._Popups("gimp-2.10")
    assert popups.contain(500, 100)  # in the open Image menu
    assert not popups.contain(900, 500)  # in the main window only: a closed menu's stale item
    assert calls.count("search") == 1 and popups.contain(400, 600)  # read once per snapshot
    pyatspi = pytest.importorskip("pyatspi")
    states = SimpleNamespace(contains=lambda st: st == pyatspi.STATE_VISIBLE)

    def item(x: int, y: int) -> SimpleNamespace:
        ext = SimpleNamespace(x=x, y=y, width=290, height=26)
        return SimpleNamespace(queryComponent=lambda: SimpleNamespace(getExtents=lambda coords: ext))

    assert A._open_menu_item(item(372, 83), states, popups)
    assert not A._open_menu_item(item(-2147483648, -2147483648), states, popups)


def test_the_dialog_in_front_is_listed_before_the_main_window() -> None:
    """GIMP's main window has about 90 controls: with Export Image open, its Export button must not be cut off."""
    main = "[Untitled]-1.0 - GIMP"
    els = [Element(id=f"e{i}", role="toggle button", name=f"Tool {i}", actions=["click"], window=main)
           for i in range(1, 95)]
    els.append(Element(id="e95", role="push button", name="Export", actions=["click"], window="Export Image"))
    snap = Snapshot(app="gimp", driver="atspi", window_title="Export Image", windows=[main, "Export Image"],
                    elements=els)
    text = snap.compact(10)
    assert "in the window in front, 'Export Image':" in text and "push button 'Export'" in text
    assert text.index("'Export'") < text.index("Tool 1") and "... 85 more" in text
    single = Snapshot(app="gimp", driver="atspi", window_title=main, windows=[main], elements=els[:3])
    assert "in the window in front" not in single.compact()


def test_a_question_the_app_asks_as_it_opens_gets_escape(monkeypatch):
    # GIMP killed with an image open asks about Image Recovery at its next start, and its menus do nothing until
    # it is answered: in a real run 102 of 113 tool tests failed on it. An app that is only a dialog is left alone.
    import sys
    import types

    from nightskill.drivers import atspi
    from nightskill.drivers.atspi import LinuxAtspiDriver

    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(STATE_SHOWING="showing"))
    windows = [["frame", "dialog"]]

    class Win:
        def __init__(self, role: str) -> None:
            self.role = role

        def getRoleName(self) -> str:  # noqa: N802
            return self.role

        def getState(self):  # noqa: ANN201, N802
            return types.SimpleNamespace(contains=lambda s: True)

    keys = []

    def xdotool(*args: str) -> str:
        if args[0] == "key":
            keys.append(args[-1])
            windows[0] = [r for r in windows[0] if r != "dialog"]  # Escape answers it
        return "1" if args[0] in ("search", "getactivewindow") else ""

    monkeypatch.setattr(atspi, "xdotool", xdotool)
    monkeypatch.setattr(atspi.time, "sleep", lambda s: None)
    d = LinuxAtspiDriver()
    d.app = {"name": "gimp", "wm_class": "gimp-2.10"}
    monkeypatch.setattr(d, "_frames", lambda: [Win(r) for r in windows[0]])
    d._answer_startup_question(wait=0)
    assert keys == ["Escape"] and windows[0] == ["frame"]
    windows[0] = ["dialog"]  # a dialog app: nothing to answer
    keys.clear()
    d._answer_startup_question(wait=0)
    assert keys == []


def test_an_app_that_opens_with_a_warning_is_found_by_its_process(monkeypatch):
    """A Java app is named after its first window. OpenRocket opened a file with a warning in front, was called
    "Warnings while opening file" on the bus, and counted as an app that did not open."""
    import types

    from nightskill.drivers import atspi
    from nightskill.drivers.atspi import LinuxAtspiDriver

    def app(name: str, pid: int, *roles: str):  # noqa: ANN202
        return types.SimpleNamespace(name=name, get_process_id=lambda: pid,
                                     windows=[types.SimpleNamespace(getRoleName=lambda r=r: r) for r in roles])

    on_bus = [app("panel", 7, "frame"), app("Warnings while opening file", 42, "dialog")]
    desktop = types.SimpleNamespace(getChildAtIndex=lambda i: on_bus[i])
    d = LinuxAtspiDriver()
    d.app, d.proc = {"name": "openrocket", "atspi_name": "rocket"}, types.SimpleNamespace(pid=40)
    monkeypatch.setattr(d, "_registry", lambda: types.SimpleNamespace(Registry=types.SimpleNamespace(
        getDesktop=lambda n: types.SimpleNamespace(childCount=len(on_bus), getChildAtIndex=desktop.getChildAtIndex))))
    monkeypatch.setattr(atspi, "_descends_from", lambda pid, root, depth=6: (pid, root) == (42, 40))
    monkeypatch.setattr(d, "_frames", lambda: d._find_app().windows)
    assert d._find_app() is on_bus[1] and not d._is_named(on_bus[1]) and d._other_window()
    on_bus[1] = app("Loading", 42, "window")  # a splash screen: the main window is still to come
    assert not d._other_window()
    on_bus.append(app("OpenRocket", 43, "frame"))  # its name wins
    assert d._find_app() is on_bus[2]


def test_a_window_behind_the_main_one_comes_forward_before_a_click_in_it(monkeypatch) -> None:
    """A question the app did not tie to its main window is covered once the main window is clicked: its button is pressed
    in its own window, not on what covers it. A click in the window in front asks the window manager nothing."""
    from nightskill.drivers import atspi

    titles, active, asked = {"11": "Football Manager", "12": "Sponsorship offers"}, ["11"], []

    def xdotool(*args: str) -> str:
        asked.append(args[0])
        if args[0] == "windowactivate":
            active[0] = args[-1]
        return {"search": "11\n12", "getwindowname": titles.get(args[-1], ""), "getactivewindow": active[0]}.get(args[0], "")

    monkeypatch.setattr(atspi, "xdotool", xdotool)
    monkeypatch.setattr(atspi.time, "sleep", lambda s: None)
    d = atspi.LinuxAtspiDriver()
    d.app = {"name": "bygfoot", "wm_class": "bygfoot"}
    d._front = "Football Manager"
    d._bring_forward("Football Manager")
    assert asked == []
    d._bring_forward("Sponsorship offers")
    assert active == ["12"]
    asked.clear()
    d._bring_forward("Sponsorship offers")  # it is in front already: an open menu keeps the keyboard
    d._bring_forward("closed by now")
    assert "windowactivate" not in asked


def test_a_window_that_cannot_come_forward_is_not_waited_for(monkeypatch) -> None:
    """The window behind a file dialog: xdotool waited 10 s for it, and the question that came meanwhile was missed."""
    from nightskill.drivers import atspi

    now, asked = [0.0], []

    def xdotool(*args: str) -> str:
        asked.append(args)
        return {"search": "11\n12", "getwindowname": {"11": "Vault", "12": "Save"}.get(args[-1], ""), "getactivewindow": "12"}.get(args[0], "")

    monkeypatch.setattr(atspi, "xdotool", xdotool)
    monkeypatch.setattr(atspi.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))
    monkeypatch.setattr(atspi.time, "monotonic", lambda: now[0])
    d = atspi.LinuxAtspiDriver()
    d.app = {"name": "vault", "wm_class": "vault"}
    d._to_front("Vault")
    assert ("windowactivate", "11") in asked and now[0] < 1.0


def test_a_question_that_blocks_the_app_comes_forward_when_another_window_covers_it(monkeypatch) -> None:
    import sys
    import types

    from nightskill.drivers import atspi

    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(
        STATE_MODAL="modal", STATE_ACTIVE="active", STATE_SHOWING="showing"))

    class Frame:
        def __init__(self, name: str, *states: str) -> None:
            self.name, self.states = name, states

        def getState(self):  # noqa: ANN202, N802
            return types.SimpleNamespace(contains=lambda s: s in self.states)

    raised: list[str] = []
    d = atspi.LinuxAtspiDriver()
    monkeypatch.setattr(d, "_to_front", raised.append)
    main, news = Frame("Manager", "showing"), Frame("News", "showing", "active")
    d._show_question([main, news, Frame("Not enough players", "showing", "modal")])
    assert raised == ["Not enough players"]
    d._show_question([main, news])  # nothing asks
    d._show_question([main, Frame("Save as", "showing", "modal"), Frame("Overwrite?", "showing", "modal", "active")])
    d._show_question([main, Frame("Closed", "modal"), news])
    assert raised == ["Not enough players"]


def test_a_reset_never_runs_in_your_own_home(monkeypatch, tmp_path) -> None:
    """The command that clears an app empties Documents too. On your own screen those are your files: a daemon started
    without --private deleted them at the second start of the app."""
    from pathlib import Path

    from nightskill.drivers import base

    (tmp_path / "thesis.txt").write_text("my thesis")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    for name in ("DESKTOP_SLOTS", "NIGHTSKILL_OWN_HOME"):
        monkeypatch.delenv(name, raising=False)
    app = {"name": "gnumeric", "reset": 'rm -f "$HOME/"*.txt'}
    assert base.clean_up(app) is False and (tmp_path / "thesis.txt").exists()
    monkeypatch.setenv("NIGHTSKILL_OWN_HOME", str(tmp_path / "other"))  # inherited from another desktop
    assert base.clean_up(app) is False and (tmp_path / "thesis.txt").exists()
    monkeypatch.setenv("NIGHTSKILL_OWN_HOME", str(tmp_path))
    assert base.clean_up(app) is True and not (tmp_path / "thesis.txt").exists()
    assert base.clean_up({"name": "x"}) is False


def test_starting_an_app_does_not_write_over_your_settings() -> None:
    """A start command may write settings that are missing (no splash screen), never replace yours."""
    import re

    from nightskill.config import load_apps_config

    for name, app in load_apps_config().items():
        launch = app.get("launch") or ""
        for command in re.split(r";\s+", launch):
            if re.search(r"printf .*> \"\$HOME/", command, re.S):
                assert re.match(r"\s*\[ -e \"\$HOME/[^\"]+\" \] \|\| printf", command), f"{name}: {command[:80]}"
            assert not re.match(r"\s*cp (?!-n ).*\$HOME/Documents", command), f"{name}: {command[:80]}"


def test_a_menu_item_is_not_taken_for_the_menu_of_the_same_name(monkeypatch) -> None:
    """GIMP's Windows > Dockable Dialogs > Colors: while the submenu opens, only the top menu 'Colors' is in the tree.
    The driver reads the screen again rather than click that menu for the menu item."""
    from nightskill.drivers import atspi
    from nightskill.drivers.base import Action, Element

    monkeypatch.setattr(atspi.time, "sleep", lambda _s: None)
    menu = Element(id="e7", role="menu", name="Colors", bbox=(472, 52, 53, 28))
    item = Element(id="e26", role="menu item", name="Colors", bbox=(919, 391, 272, 26))
    screens = iter([[(menu, None)], [(menu, None), (item, None)]])
    drv = atspi.LinuxAtspiDriver.__new__(atspi.LinuxAtspiDriver)
    drv._last, drv._last_ts = [(menu, None)], 1e18

    def snap() -> None:
        drv._last = next(screens)

    drv._snapshot_sync = snap
    el, _ = drv._resolve(Action(kind="click", selector={"role": "menu item", "name": "Colors"}))
    assert el is item


def test_a_click_on_a_menu_waits_for_its_items_to_show(monkeypatch) -> None:
    """GIMP's submenus slide open: the look after a click on 'Dockable Dialogs' must hold its items, not the parent's."""
    from nightskill.drivers import atspi
    from nightskill.drivers.base import Element

    monkeypatch.setattr(atspi.time, "sleep", lambda _s: None)
    parent = [(Element(id="e1", role="menu item", name="Toolbox"), None)]
    opened = parent + [(Element(id="e2", role="menu item", name="Colors"), None)]
    screens = iter([parent, parent, opened, opened])
    drv = atspi.LinuxAtspiDriver.__new__(atspi.LinuxAtspiDriver)
    drv._last = parent

    def snap() -> None:
        drv._last = next(screens)

    drv._snapshot_sync = snap
    drv._menu_opened(Element(id="e0", role="menu", name="Dockable Dialogs"))
    assert any(e.name == "Colors" for e, _ in drv._last)


def test_a_name_found_under_another_role_is_never_a_disabled_control():
    from nightskill.drivers.base import Element, resolve_selector

    add = Element(id="e1", role="push button", name="Body Tube", states=["insensitive"], actions=["click"])
    menu = Element(id="e2", role="menu", name="Edit", actions=["click"])
    button = Element(id="e3", role="push button", name="edit", actions=["click"])
    # The 'Body tube' row of a parts tree is not the disabled button that adds a body tube.
    assert resolve_selector([add], {"role": "tree item", "name": "Body tube"}) is None
    assert resolve_selector([add], {"role": "push button", "name": "body tube"}) is add
    # Of the controls named alike, the one with the role asked for.
    assert resolve_selector([menu, button], {"role": "push button", "name": "EDIT"}) is button
    assert resolve_selector([menu], {"role": "push button", "name": "EDIT"}) is menu


def test_a_field_is_still_found_by_the_tooltip_it_was_once_named_after():
    from nightskill.drivers.base import Element, resolve_selector

    fins = Element(id="e1", role="spin button", name="Number of fins", actions=["type"],
                   attrs={"tooltip": "The number of fins in the fin set."})
    assert resolve_selector([fins], {"role": "spin button", "name": "The number of fins in the fin set."}) is fins
    assert resolve_selector([fins], {"role": "text", "name": "The number of fins in the fin set."}) is None


def test_a_row_of_data_is_never_taken_for_a_button_of_its_name():
    from nightskill.drivers.base import Element, resolve_selector

    add = Element(id="e1", role="push button", name="Engine Block", actions=["click"])
    assert resolve_selector([add], {"role": "tree item", "name": "Engine block"}) is None
    entry = Element(id="e2", role="link", name="engine block", actions=["click"])
    assert resolve_selector([add, entry], {"role": "list item", "name": "Engine block"}) is entry


def test_two_buttons_with_one_name_are_told_apart_by_their_panel():
    from nightskill.drivers.base import name_apart

    def screen(*paths: str) -> list[Element]:
        els = [Element(id=p, role="push button", name="Add", path=p, window="Studio") for p in paths]
        name_apart(els, {"0.3": "Scenes", "0.4": "Sources"})
        return els
    both = screen("0.3.1", "0.3.2", "0.4.0.1", "0.7")
    assert [e.name for e in both] == ["Add", "Add", "Add (Sources)", "Add"]  # the first panel keeps the name tools know

    def click(els: list[Element], name: str) -> str:
        return resolve_selector(els, {"role": "push button", "name": name}).id
    assert click(both, "Add (Sources)") == "0.4.0.1" and click(both, "Add") == "0.3.1"
    assert click(screen("0.4.0.1"), "Add (Sources)") == "0.4.0.1"  # the other panel is hidden
    both[0].states, both[1].states = ["insensitive"], ["insensitive"]
    both[3].states = ["insensitive"]
    assert click(both, "Add") == "0.4.0.1"  # as before: of controls with one name, the one that can be used


def test_an_open_menu_that_qt_does_not_list_is_found_by_its_event(monkeypatch):
    import sys
    import types

    class Node:
        def __init__(self, role, parent=None, showing=True):
            self.role, self.parent, self.showing, self.childCount = role, parent, showing, 2

        def getRoleName(self):
            return self.role

        def getState(self):
            return types.SimpleNamespace(contains=lambda s: self.showing)
    listeners, waiting = [], []
    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(STATE_SHOWING=1, Registry=types.SimpleNamespace(
        registerEventListener=lambda fn, kind: listeners.append(fn))))

    class Context:
        def iteration(self, block):
            return bool(waiting) and (listeners[0](waiting.pop(0)) or True)
    glib = types.SimpleNamespace(MainContext=types.SimpleNamespace(default=Context))
    monkeypatch.setitem(sys.modules, "gi", types.SimpleNamespace(repository=types.SimpleNamespace(GLib=glib)))
    monkeypatch.setitem(sys.modules, "gi.repository", types.SimpleNamespace(GLib=glib))
    monkeypatch.setattr(A, "toolkit_name", lambda app: app)
    drv = A.LinuxAtspiDriver.__new__(A.LinuxAtspiDriver)
    assert drv._loose_menus("GTK") == [] and not listeners
    menu, of_the_bar = Node("popup menu"), Node("popup menu", parent=Node("menu item"))
    waiting += [types.SimpleNamespace(detail1=1, source=n) for n in (menu, of_the_bar, Node("frame"))]
    assert drv._loose_menus("Qt") == [menu] == drv._loose_menus("Qt") and len(listeners) == 1
    menu.showing = False
    assert drv._loose_menus("Qt") == []


def test_a_label_in_a_box_of_its_own_names_the_field_beside_it(monkeypatch):
    class Node:
        def __init__(self, role, name="", box=None, kids=()):
            self.role, self.name, self.box, self.kids, self.childCount, self.parent = role, name, box, kids, len(kids), None
            for k in kids:
                k.parent = self

        def getRoleName(self):
            return self.role

        def getChildAtIndex(self, i):
            return self.kids[i]
    monkeypatch.setattr(A, "_extents", lambda acc: acc.box)
    field = Node("spin button", box=(173, 766, 72, 34))
    Node("panel", kids=[Node("label", "Stroke:", (30, 784, 46, 16)), Node("panel", kids=[Node("label", "O:", (158, 774, 14, 16))]), field])
    assert A._label_left(field) == "O"


def test_the_tooltip_explains_a_name_of_one_letter():
    assert Element(id="e1", role="spin button", name="O", attrs={"hint": "Opacity (%)"}).short().endswith("hint=Opacity (%)")


def _manager(right: list[list[str]], squad: list[str], tip: str = "") -> Snapshot:
    """A window with the squad on the left and another table on the right, as in many old desktop apps."""
    left = [[str(i), name, "D", "40"] for i, name in enumerate(squad, 1)]
    cells = [Element(id=f"e{n}", role="table cell", name=c, value=c, path=f"0.{n}")
             for n, c in enumerate(c for row in [*left, *right] for c in row)]
    menus = [Element(id="m1", role="menu", name="Figures", path="1.0")]
    return Snapshot(app="manager", driver="atspi", screen=(1, 1), window_title="Manager", elements=[*menus, *cells],
                    texts=[*([tip] if tip else []), "Season", "Week", "Money"],
                    tables=[{"columns": ["", "Name", "Pos", "Sk"], "rows": left}, {"columns": ["", ""], "rows": right}])


def test_a_table_that_an_action_opens_beside_another_is_seen() -> None:
    squad = [f"Player {i}" for i in range(30)]
    before = _manager([["Next opponent", "Reykjavik"]], squad, tip="Left click to show")
    after = _manager([["League", "PTS"], ["1 Reykjavik", "9"], ["12 Hafnar", "0"]], squad)
    text = after.compact(20)
    assert "1 Reykjavik | 9" in text and "12 Hafnar | 0" in text and "... 16 more rows" in text
    said = effect_text(describe_effect(volatile_view(before), volatile_view(after)))
    # The tooltip that went moved every text by one: that is not what the action did.
    assert "now shows a table [League] with 3 rows" in said and "Season" not in said and "Money" not in said


def test_two_rows_that_change_places_are_a_change() -> None:
    names = [f"Player {i}" for i in range(17)]
    swapped = [*names[:9], names[15], *names[10:15], names[9], names[16]]
    said = effect_text(describe_effect(volatile_view(_manager([["a", "b"]], names)), volatile_view(_manager([["a", "b"]], swapped))))
    assert said == "in the table [Name | Pos | Sk] 'Player 9' (row 10) and 'Player 15' (row 16) changed places"


def test_a_cell_that_changed_is_told_with_its_row_and_its_column() -> None:
    before = _manager([["a", "b"]], ["Ann", "Bob", "Cem"])
    after = before.model_copy(deep=True)
    after.tables[0]["rows"][1][2] = "F"
    said = effect_text(describe_effect(volatile_view(before), volatile_view(after)))
    assert said == "in the table [Name | Pos | Sk] 1 row changed, row 2 'Bob': Pos 'D' -> 'F'"


def test_a_menu_item_with_a_mark_says_that_it_is_the_one_now(monkeypatch) -> None:
    from nightskill.drivers import atspi as A

    monkeypatch.setitem(sys.modules, "pyatspi", SimpleNamespace(STATE_CHECKED="checked", STATE_DEFUNCT="defunct"))

    def item(role: str, *states: str, before: tuple[str, ...] = (), always: tuple[str, ...] = ("enabled",)) -> str:
        has = (*always, *states)
        state = SimpleNamespace(contains=has.__contains__, getStates=lambda: list(has))
        return A._ticked(Element(id="e1", role=role, name="Attack", states=list(before)), SimpleNamespace(getState=lambda: state))
    assert item("radio menu item", "checked") == "it is the one chosen in its menu now, so the app took it"
    assert item("radio menu item") == ""
    assert item("check menu item", before=("checked",)) == "it is not ticked now"
    assert item("check menu item", "checked") == "it is ticked now"
    assert item("check menu item") == ""  # its menu was built anew: this is the old one, with the old mark
    # An item that went with its menu has no mark, which does not say that the app took the mark away.
    assert item("check menu item", before=("checked",), always=()) == ""
    assert item("check menu item", "defunct", before=("checked",)) == ""
    assert item("menu item", "checked") == ""


def test_a_box_with_a_short_text_is_a_button_of_an_electron_app(monkeypatch) -> None:
    from nightskill.drivers import atspi as A

    monkeypatch.setitem(sys.modules, "pyatspi", SimpleNamespace(STATE_EDITABLE="editable", DESKTOP_COORDS=0))

    def node(role: str, name: str, w: int, h: int, *children, states: tuple[str, ...] = ()):  # noqa: ANN002, ANN202
        place = SimpleNamespace(getExtents=lambda _kind: SimpleNamespace(x=0, y=0, width=w, height=h))
        return SimpleNamespace(name=name, childCount=len(children), getChildAtIndex=lambda i: children[i], getRoleName=lambda: role,
                               queryComponent=lambda: place, states=SimpleNamespace(contains=states.__contains__))

    def button(box) -> str:  # noqa: ANN001
        return A._plain_button(box, box.name, box.states)

    # The sizes are the ones of Typora's find bar.
    assert button(node("section", "", 54, 27, node("static", "All", 14, 18))) == "All"
    assert button(node("section", "Whole Word", 24, 19, node("image", "", 20, 14))) == "Whole Word"
    assert button(node("section", "", 24, 19, node("image", "", 20, 14))) == ""  # nothing to call it by
    assert button(node("section", "", 28, 28, node("static", "\uf126", 11, 13))) == ""  # a sign of an icon font
    assert button(node("section", "", 700, 26, node("static", "Faster search", 100, 23))) == ""  # a line of text
    assert button(node("section", "", 46, 18, node("static", "Replace", 44, 18))) == ""  # no room around it: a text
    assert button(node("section", "", 54, 27, node("static", "All", 14, 18), states=("editable",))) == ""


def test_a_qt_entry_that_opens_a_menu_is_a_menu() -> None:
    """Qt calls the menus of its menu bar items: the survey of the menus saw none of them in KeePassXC and SpeedCrunch."""
    from nightskill.drivers import atspi

    class Acc:
        def __init__(self, role: str, *kids: "Acc") -> None:
            self.role, self.kids, self.childCount = role, kids, len(kids)

        def getRoleName(self) -> str:  # noqa: N802
            return self.role

        def getChildAtIndex(self, i: int) -> "Acc":  # noqa: N802
            return self.kids[i]

    assert atspi._has_submenu(Acc("menu item", Acc("popup menu", Acc("menu item"))))
    assert not atspi._has_submenu(Acc("menu item")) and not atspi._has_submenu(Acc("menu item", Acc("label")))


def test_a_field_that_is_open_in_a_cell_shows_in_the_picture(monkeypatch) -> None:
    from PIL import Image, ImageDraw

    from nightskill.drivers import atspi

    row = Image.new("RGB", (400, 20), (50, 130, 230))
    monkeypatch.setattr(atspi, "_grab", lambda x, y, w, h: row.crop((x, y, x + w, y + h)))
    assert not atspi._field_in_cell((100, 0, 100, 20))
    ImageDraw.Draw(row).rectangle([122, 0, 199, 19], fill=(255, 255, 255))
    assert atspi._field_in_cell((100, 0, 100, 20)) and not atspi._field_in_cell((260, 0, 60, 20))


def test_a_window_to_open_a_file_gets_its_box_for_the_path(monkeypatch) -> None:
    """GTK 3 hides it until Ctrl+L is pressed. A window that saves has a box for the name, and is left alone."""
    import sys
    import types

    from nightskill.drivers import atspi

    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(STATE_SHOWING="showing", STATE_ACTIVE="active"))

    class Acc:
        def __init__(self, role: str, *children: "Acc", kit: str = "gtk") -> None:
            self.role, self.children, self.kit, self.childCount = role, children, kit, len(children)

        def getRoleName(self) -> str:  # noqa: N802
            return self.role

        def getChildAtIndex(self, i: int) -> "Acc":  # noqa: N802
            return self.children[i]

        def getState(self):  # noqa: ANN202, N802
            return types.SimpleNamespace(contains=lambda s: True)

        def getApplication(self):  # noqa: ANN202, N802
            return types.SimpleNamespace(get_toolkit_name=lambda: self.kit)

    pressed: list[tuple] = []
    d = atspi.LinuxAtspiDriver()
    monkeypatch.setattr(atspi, "xdotool", lambda *a: pressed.append(a))
    monkeypatch.setattr(d, "_screen", lambda: types.SimpleNamespace(wait=lambda **k: None))
    d._show_path_box([Acc("frame"), Acc("file chooser", Acc("filler", Acc("text")))])
    d._show_path_box([Acc("file chooser", Acc("push button"), kit="Qt"), Acc("dialog", Acc("push button"))])
    assert pressed == []
    d._show_path_box([Acc("frame"), Acc("file chooser", Acc("filler", Acc("push button")))])
    assert pressed == [("key", "--clearmodifiers", "ctrl+l")]


def test_a_field_in_a_box_of_its_own_is_called_by_the_label_beside_the_box(monkeypatch) -> None:
    """KeePassXC: each password field shares a box with its two buttons, and the labels stand beside the boxes."""
    from nightskill.drivers import atspi

    class Acc:
        def __init__(self, role: str, box: tuple, *children: "Acc", name: str = "") -> None:
            self.role, self.box, self.children, self.name, self.childCount, self.parent = role, box, children, name, len(children), None
            for c in children:
                c.parent = self

        def getRoleName(self) -> str:  # noqa: N802
            return self.role

        def getChildAtIndex(self, i: int) -> "Acc":  # noqa: N802
            return self.children[i]

    monkeypatch.setattr(atspi, "_extents", lambda acc: acc.box)
    fields = [Acc("password text", (100, y, 200, 30)) for y in (10, 60)]
    boxes = [Acc("panel", f.box, f, Acc("check box", (270, f.box[1], 20, 30))) for f in fields]
    Acc("panel", (0, 0, 400, 100), Acc("label", (0, 10, 90, 30), name="Enter password:"), boxes[0],
        Acc("label", (0, 60, 90, 30), name="Confirm password:"), boxes[1])
    assert [atspi._label_left(f) for f in fields] == ["Enter password", "Confirm password"]


def test_a_field_is_still_found_by_the_tooltip_that_was_its_name() -> None:
    from nightskill.drivers.base import Element, resolve_selector

    tip = "Toggle password visibility using Control + H. Open the password generator using C"
    els = [Element(id="1", role="text", name="Title"), Element(id="2", role="text", name="Password", attrs={"tooltip": tip})]
    for name in (tip, tip[:60]):
        assert resolve_selector(els, {"role": "password text", "name": name}).id == "2"
