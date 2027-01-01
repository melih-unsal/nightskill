"""Toolbars, menus and texts that an app only draws, and what lies over a control."""
import shutil
from types import SimpleNamespace

import pytest

from nightskill.drivers import drawn_labels
from nightskill.drivers.base import Element
from nightskill.drivers.position_check import Word


def picture(captions, size=(700, 120), dark=()):
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.load_default(size=14)
    img = Image.new("RGB", size, "#f2f2f2")
    d = ImageDraw.Draw(img)
    for text, x, y in captions:
        if text in dark:
            d.rectangle((x - 12, y - 6, x + 50, y + 22), fill="#4a7fb5")
        d.text((x, y), text, font=font, fill="white" if text in dark else "black")
    return img


needs_ocr = pytest.mark.skipif(shutil.which("tesseract") is None, reason="needs tesseract")


@needs_ocr
def test_the_captions_of_a_drawn_toolbar_are_read_with_their_places():
    img = picture([("Home", 80, 10), ("View", 180, 10), ("Layout", 80, 50), ("Rotate left", 200, 50), ("Search", 340, 50)])
    got = dict(drawn_labels.read_labels(img, (100, 20)))
    assert list(got) == ["Home", "View", "Layout", "Rotate left", "Search"]
    x, y, w, h = got["Layout"]
    assert 178 <= x <= 184 and 70 <= y <= 78 and w < 60 and h < 20


@needs_ocr
def test_a_title_alone_is_no_toolbar():
    assert drawn_labels.read_labels(picture([("Untitled", 80, 10)]), (0, 0)) == []


def test_the_strip_ends_at_the_first_control_the_tree_knows():
    assert drawn_labels.strip((0, 20, 1280, 780), [(3, 189, 20, 18), (28, 214, 20, 20)]) == (0, 20, 1280, 169)
    assert drawn_labels.strip((0, 20, 1280, 780), [(3, 25, 40, 20)]) is None  # a menu bar at the top
    assert drawn_labels.strip((0, 20, 1280, 780), [(3, 700, 40, 20)]) is None  # most of the window: a document, not a toolbar
    assert drawn_labels.strip((0, 20, 1280, 780), []) is None


def test_two_words_are_one_caption_and_a_second_line_goes_on_under_the_first():
    words = [Word("Fit", (10, 10, 20, 11)), Word("To", (35, 10, 16, 11)), Word("Width", (12, 27, 38, 11)), Word("Left", (120, 10, 24, 11))]
    assert [t for t, _ in drawn_labels._two_lines(drawn_labels._lines(words))] == ["Fit To Width", "Left"]


@needs_ocr
def test_only_text_the_tree_does_not_tell_is_read_as_drawn():
    img = picture([("Release notes", 40, 10), ("12 Words", 40, 50), ("Print", 400, 50)])
    assert drawn_labels.read_lines(img, ["Release notes"], [(380, 40, 80, 30)]) == ["12 Words"]


# The driver, without a screen


class Acc:
    def __init__(self, role, parent=None):
        self.role, self.parent = role, parent

    def getRoleName(self):
        return self.role


def driver(monkeypatch, screens):
    from nightskill.drivers import atspi

    d = atspi.LinuxAtspiDriver.__new__(atspi.LinuxAtspiDriver)
    d._last, keys = screens[0], []
    left = iter(screens[1:])
    d._snapshot_sync = lambda: setattr(d, "_last", next(left))
    monkeypatch.setattr(atspi, "xdotool", lambda *a: keys.append(a) or "")
    monkeypatch.setattr(atspi.time, "sleep", lambda s: None)
    return d, keys


def el(role, name, path, **k):
    return Element(id="e1", role=role, name=name, path=path, bbox=k.pop("bbox", (0, 0, 10, 10)), **k)


def test_an_open_menu_is_closed_before_a_click_outside_it(monkeypatch):
    bar = Acc("menu bar")
    menu = Acc("menu", bar)
    tab, item = el("page tab", "Player list 1", "0.4.0"), el("menu item", "Show last match", "0.0.5.1")
    d, keys = driver(monkeypatch, [[(tab, Acc("page tab")), (item, Acc("menu item", menu))], [(tab, Acc("page tab"))]])
    assert d._out_of_menu(tab, None)[0].name == "Player list 1"
    assert len(keys) == 1 and "Escape" in keys[0]


def test_an_entry_of_the_menu_and_an_entry_that_is_always_there_leave_it_alone(monkeypatch):
    bar = Acc("menu bar")
    tab, item = el("page tab", "Home", "0.4.0"), el("menu item", "Search", "0.0.5")
    d, keys = driver(monkeypatch, [[(tab, Acc("page tab")), (item, Acc("menu item", bar))]])
    assert d._out_of_menu(item, None)[0] is item and d._out_of_menu(tab, None)[0] is tab and keys == []


def test_news_over_a_control_is_closed_and_a_question_is_not(monkeypatch):
    from nightskill.drivers import atspi

    target = el("push button", "Zoom In", "0.1", window="invoice.pdf", bbox=(60, 200, 20, 20))
    ok = el("push button", "OK", "1.1", window="News")
    d, _ = driver(monkeypatch, [[(target, None), (ok, None)], [(target, None)]])
    d._front, clicked = "News", []
    d._bring_forward = lambda title: None
    d._click = lambda e, a, double=False: (clicked.append(e.name), setattr(d, "_front", "invoice.pdf"))
    monkeypatch.setattr(atspi, "_front_window", lambda: ("News", (0, 0, 450, 800)))
    assert d._covered(target) == "" and clicked == ["OK"]
    ask = [(target, None), (el("push button", "Yes", "1.1", window="Save?"), None), (el("push button", "No", "1.2", window="Save?"), None)]
    d._last, d._front = ask, "Save?"
    monkeypatch.setattr(atspi, "_front_window", lambda: ("Save?", (0, 0, 450, 800)))
    assert "asks a question" in d._covered(target) and clicked == ["OK"]


def test_an_advertisement_is_closed_before_the_screen_is_read(monkeypatch):
    zoom = el("push button", "Zoom In", "0.1", window="invoice.pdf")
    ok, box = el("push button", "OK", "1.1", window="News"), el("check box", "Don't show again", "1.2", window="News")
    d, _ = driver(monkeypatch, [[(zoom, None)], [(zoom, None)], [(zoom, None)]])
    d._rest, clicked = lambda: None, []
    d._last = [(zoom, None), (ok, None), (box, None)]
    look, first = d._snapshot_sync, [1]
    d._snapshot_sync = lambda: None if first and first.pop() else look()  # the first look finds the news
    d._click = lambda e, a, double=False: clicked.append(e.name)
    d._look_sync()
    assert clicked == ["OK"] and d._advert() == ""
    asks = [(zoom, None), (el("push button", "Yes", "1.1", window="Quit?"), None), (el("push button", "No", "1.3", window="Quit?"), None),
            (el("check box", "Do not show again", "1.2", window="Quit?"), None)]
    d._last, d._snapshot_sync = asks, lambda: None
    d._look_sync()
    assert clicked == ["OK"]  # a question stays for whoever is asked


def test_a_nameless_field_is_called_what_stands_beside_it():
    from nightskill.drivers.atspi import _name_fields

    first = el("entry", "", "0.1", bbox=(367, 231, 121, 35), states=["editable"])
    second = el("entry", "", "0.2", bbox=(540, 231, 142, 35), states=["editable"])
    page = el("text", "", "0.3", bbox=(130, 300, 700, 400), states=["editable"])
    _name_fields([first, second, page], [("Columns", (306, 240, 54, 17)), ("Rows:", (500, 240, 32, 17)), ("Release notes", (100, 490, 25, 20))])
    assert (first.name, second.name, page.name) == ("Columns", "Rows", "")


def test_a_nameless_field_with_nothing_beside_it_is_called_what_stands_above_it():
    from nightskill.drivers.atspi import _name_fields
    from nightskill.drivers.base import resolve_selector

    fee = el("spin button", "", "0.1", bbox=(306, 357, 335, 34), states=["editable"])
    wage = el("spin button", "", "0.2", bbox=(641, 357, 334, 34), states=["editable"])
    _name_fields([fee, wage], [("Fee", (460, 336, 28, 18)), ("Wage", (790, 336, 38, 18)), ("You are making an offer.", (306, 290, 669, 18))])
    assert (fee.name, wage.name) == ("Fee", "Wage")
    assert resolve_selector([fee, wage], {"role": "spin button", "name": "Wage"}) is wage
    assert resolve_selector([fee, wage], {"role": "spin button", "name": ""}) is fee  # how a tool learned before calls it
    wage.states.append("focused")  # Tab went on to it
    assert resolve_selector([fee, wage], {"role": "spin button", "name": ""}) is wage


def test_a_column_of_labels_is_a_side_menu_and_a_form_is_not():
    from nightskill.drivers.atspi import _entries

    menu = [(el("label", n, f"0.{i}", window="w", bbox=(26, 95 + 43 * i, 80, 21)), None) for i, n in enumerate(["Properties", "Open", "Save", "Save As", "Print"])]
    form = [(el("label", n, f"1.{i}", window="w", bbox=(400, 95 + 28 * i, 60, 20)), None) for i, n in enumerate(["Title:", "Author:", "Subject:", "Path:", "Version:"])]
    assert [e.name for e, _ in _entries(menu + form, [])] == ["Properties", "Open", "Save", "Save As", "Print"]


def test_a_tool_reads_what_is_only_drawn(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": [{"role": "label"}], "texts": ["x"]})
    monkeypatch.setattr(rt, "_act", lambda action, wait=None: {"note": "12 Words"} if action == {"kind": "read_drawn"} else {})
    assert rt._read({"op": "read", "source": "drawn"}, {}) == "12 Words"


def test_letters_do_not_go_to_a_control_that_takes_none(monkeypatch):
    from nightskill.drivers import atspi

    table = SimpleNamespace(held=True)
    d, _ = driver(monkeypatch, [[], [(el("table row", "1 Ada", "0.1"), table)], [(el("entry", "Name", "0.2"), table)]])
    monkeypatch.setattr(atspi, "_has_focus", lambda acc: bool(acc and acc.held))
    assert "table row" in d._not_a_field() and d._not_a_field() == ""


@pytest.mark.parametrize("controls,tells", [
    ([("push button", "Close", []), ("text", "", ["focused"])], True),
    ([("push button", "Close", []), ("entry", "Name", ["editable"])], False),
    ([("push button", "OK", [])], False),
    ([("push button", "Close", []), ("push button", "Save", [])], False),
])
def test_a_window_that_only_tells_something(monkeypatch, controls, tells):
    from nightskill.runtime import ns_runtime as rt

    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": [{"role": r, "name": n, "states": s, "window": "News"} for r, n, s in controls]})
    assert rt.only_tells("News") is tells


def test_a_field_keeps_the_name_it_had_from_the_text_above_it():
    from nightskill.drivers.atspi import _keep_names

    def field(name: str = "", **attrs: str) -> Element:
        return Element(id="e1", role="text", name=name, states=["editable"], bbox=(321, 638, 640, 22), path="0.1.1", window="Calc", attrs=attrs)
    told: dict = {}
    _keep_names([field("Type an expression here", nameless="1")], told, {"Type an expression here"})
    after = field()
    _keep_names([after], told, set())
    assert after.name == "Type an expression here"
    result = field("ans = 5", nameless="1")  # the list of results says something else now
    _keep_names([result], told, {"ans = 5"})
    assert result.name == "Type an expression here"
    label = field("Unit", nameless="1")  # another label beside it: another page of the window
    _keep_names([label], told, set())
    assert label.name == "Unit" and label.attrs["tooltip"] == "Type an expression here"
    own = field("Search")
    _keep_names([own], told, set())
    assert own.name == "Search"


def test_the_buttons_of_the_window_frame_are_no_controls_of_the_app():
    from nightskill.drivers.atspi import _without_frame

    def button(name: str, path: str) -> tuple:
        return Element(id="e", role="push button", name=name, path=path, window="Notes"), None
    bar = [button(n, f"0.0.{i}") for i, n in enumerate(("Minimize", "Maximize", "Close"))]
    other = button("Restore", "0.4.1")
    assert [p[0].name for p in _without_frame([*bar, other])] == ["Close", "Restore"]


def test_buttons_are_named_after_the_captions_under_them() -> None:
    from nightskill.drivers.atspi import _name_captioned

    def side(n: int, role: str = "toggle button", name: str = "") -> Element:
        return Element(id=f"e{n}", role=role, name=name, bbox=(8, 100 + 91 * n, 68, 58))
    said = [("Gantt", (25, 160, 33, 16)), ("Tasks", (24, 251, 36, 16)), ("Resource\nUsage", (12, 342, 60, 33)), ("2 rows", (300, 160, 40, 16))]
    views = [side(0), side(1), side(2)]
    _name_captioned(views, said)
    assert [v.name for v in views] == ["Gantt", "Tasks", "Resource Usage"] and views[0].attrs["nameless"] == "1"
    alone = [side(0), side(1, name="Zoom")]
    _name_captioned(alone, said)  # one text under one button is no row of captions
    assert [v.name for v in alone] == ["", "Zoom"]


def test_a_reset_puts_the_settings_back(monkeypatch, tmp_path) -> None:
    from nightskill.drivers import atspi

    monkeypatch.setattr(atspi, "own_home", lambda: True)
    monkeypatch.setattr(atspi, "_kept_settings", {})
    monkeypatch.setattr(atspi, "SETTINGS_BYTES", 1000)
    monkeypatch.setenv("HOME", str(tmp_path))
    d, config = atspi.LinuxAtspiDriver(), tmp_path / ".config"
    d.app = {"name": "tags"}
    (config / "dconf").mkdir(parents=True)
    (config / "dconf/user").write_bytes(b"view=gantt")
    (config / "Mail").mkdir()
    (config / "Mail/inbox").write_bytes(b"m" * 2000)
    d._settings()
    (config / "dconf/user").write_bytes(b"view=resources")
    (config / "Tags").mkdir()
    (config / "Tags/Tags.conf").write_text("Language=ca")
    (tmp_path / ".tagsrc").write_text("x")
    (tmp_path / "my notes.txt").write_text("x")
    (config / "Mail/inbox").write_bytes(b"n" * 2000)
    d._settings()  # opened again: what it was the first time counts
    d._settings(back=True)
    assert (config / "dconf/user").read_bytes() == b"view=gantt"
    assert not (config / "Tags/Tags.conf").exists() and not (tmp_path / ".tagsrc").exists()
    assert (tmp_path / "my notes.txt").exists() and (config / "Mail/inbox").read_bytes()[:1] == b"n"  # no settings, or too much
    monkeypatch.setattr(atspi, "own_home", lambda: False)  # on your own screen they are yours
    (config / "dconf/user").write_bytes(b"mine")
    d._settings(back=True)
    assert (config / "dconf/user").read_bytes() == b"mine"


def test_a_link_an_app_opens_is_noted_on_the_private_desktop(monkeypatch, tmp_path) -> None:
    import subprocess

    from nightskill.drivers import atspi

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(atspi, "own_home", lambda: False)
    assert atspi.links_noted() == {} and not list(tmp_path.iterdir())  # your own desktop opens your browser
    monkeypatch.setattr(atspi, "own_home", lambda: True)
    opener = atspi.links_noted()["BROWSER"]
    subprocess.run([opener, "https://example.com/a b"], check=True)
    assert (tmp_path / ".local/share/nightskill/links.txt").read_text() == "https://example.com/a b\n"
    assert "x-scheme-handler/https=nightskill-link.desktop" in (tmp_path / ".config/mimeapps.list").read_text()


def test_the_first_start_is_ended_once_and_only_on_the_private_desktop(monkeypatch, tmp_path) -> None:
    from nightskill.drivers import atspi

    pressed = []
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(atspi, "xdotool", lambda *a: pressed.append(a[-1]) or "")
    monkeypatch.setattr(atspi, "_group", lambda leader: [])
    d = atspi.LinuxAtspiDriver()
    d.app, d.proc = {"name": "notes"}, SimpleNamespace(poll=lambda: 0, pid=1)
    monkeypatch.setattr(d, "_frames", lambda: [])
    monkeypatch.setattr(atspi, "own_home", lambda: False)
    assert not d._end_first_start() and not pressed  # your own copy of the app stays open
    monkeypatch.setattr(atspi, "own_home", lambda: True)
    assert d._end_first_start() and pressed == ["alt+F4"]
    assert not d._end_first_start() and pressed == ["alt+F4"]
