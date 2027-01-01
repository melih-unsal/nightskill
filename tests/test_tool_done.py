"""A tool is done only when the app finished: a dialog it opened and left waiting, or a file it saves that is not
there (or not new), is an error, not a success. A select finds a combo box by the value it shows now, so a tool
that picked "LoHalo" once still finds the box the next time (GIMP's Scale Image dialog remembers the last pick)."""

from __future__ import annotations

import socket
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from nightskill.runtime import ns_runtime as rt

APP = {"name": "paint", "kind": "desktop"}


class FakeApp:
    """An app as the runtime sees it through the daemon: its windows and controls, and what each action does."""

    def __init__(self, host: str | None = None) -> None:
        self.windows = ["photo - Paint"]
        self.front = "photo - Paint"
        self.controls: list[dict[str, Any]] = []
        self.actions: list[dict[str, Any]] = []
        self.on_key: Any = None
        self.on_click: Any = None
        self.host = socket.gethostname() if host is None else host
        self.texts: list[str] = []

    def snapshot(self) -> dict[str, Any]:
        return {"windows": list(self.windows), "window_title": self.front,
                "elements": [{**c, "window": c.get("window", self.front)} for c in self.controls], "texts": list(self.texts)}

    def act(self, action: dict[str, Any], wait: float | None = None) -> dict[str, Any]:
        self.actions.append(action)
        sel = action.get("selector")
        if sel and not any(c["role"] == sel["role"] and c["name"] == sel["name"] for c in self.controls):
            raise rt.ToolError(f"{action['kind']} failed: element not found in the current screen")
        if action["kind"] == "key" and self.on_key:
            self.on_key(self, action["keys"])
        if action["kind"] in ("click", "select") and self.on_click:
            self.on_click(self, action)
        return {"ok": True}


@pytest.fixture
def app(monkeypatch) -> FakeApp:
    fake = FakeApp()
    monkeypatch.setenv("NIGHTSKILL_POLICY", "off")
    monkeypatch.setenv("NIGHTSKILL_FIND_WAIT", "0")
    monkeypatch.setattr(rt, "launch", lambda app, force=False: None)
    monkeypatch.setattr(rt, "snapshot", fake.snapshot)
    monkeypatch.setattr(rt, "_act", fake.act)
    monkeypatch.setattr(rt, "health", lambda url=None: {"ok": True, "slot": 1, "host": fake.host})
    monkeypatch.setattr(rt.time, "sleep", lambda s: None)
    monkeypatch.setattr(rt, "WRITE_WAIT", 0.2)
    monkeypatch.setattr(rt, "WINDOW_WAIT", 0.2)
    monkeypatch.setattr(rt, "_hosts", {})
    return fake


def export_spec() -> dict[str, Any]:
    return {"name": "paint_export_image", "description": "Exports the open image to a file at a full path.",
            "params": [{"name": "name", "type": "string", "description": "File name"}],
            "steps": [{"op": "type", "role": "text", "name": "Name", "text": "{name}", "clear": True},
                      {"op": "key", "keys": "Return"},
                      {"op": "click", "role": "push button", "name": "Replace", "optional": True},
                      {"op": "key", "keys": "Return"},
                      {"op": "read", "source": "window"}]}


def saves_on_second_return(path: Path):
    """The app writes the file at the second Return (its options dialog's Export), as GIMP does."""
    presses = []

    def on_key(fake: FakeApp, keys: str) -> None:
        if keys == "Return":
            presses.append(keys)
            if len(presses) == 2:
                path.write_bytes(b"png")
    return on_key


def test_a_tool_that_writes_the_file_it_exports_succeeds(app, tmp_path) -> None:
    out = tmp_path / "card.png"
    app.controls = [{"role": "text", "name": "Name"}]
    app.on_key = saves_on_second_return(out)
    assert rt.run_tool(APP, export_spec(), {"name": str(out)}).splitlines()[0] == "photo - Paint"
    assert out.read_bytes() == b"png"


def test_steps_that_ran_without_writing_the_file_are_an_error(app, tmp_path) -> None:
    out = tmp_path / "card.png"
    app.controls = [{"role": "text", "name": "Name"}]
    with pytest.raises(rt.ToolError, match="was not written"):
        rt.run_tool(APP, export_spec(), {"name": str(out)})


def test_a_file_that_is_there_already_must_change(app, tmp_path) -> None:
    out = tmp_path / "card.png"
    out.write_bytes(b"old")
    app.controls = [{"role": "text", "name": "Name"}]
    with pytest.raises(rt.ToolError, match="was not changed"):
        rt.run_tool(APP, export_spec(), {"name": str(out)})


def test_the_replace_question_is_answered_when_it_shows(app, tmp_path) -> None:
    out = tmp_path / "card.png"
    out.write_bytes(b"old")
    app.controls = [{"role": "text", "name": "Name"}, {"role": "push button", "name": "Replace"}]

    def on_click(fake: FakeApp, action: dict[str, Any]) -> None:
        if action["selector"]["name"] == "Replace":
            fake.controls = [c for c in fake.controls if c["name"] != "Replace"]
    app.on_click = on_click
    app.on_key = saves_on_second_return(out)
    rt.run_tool(APP, export_spec(), {"name": str(out)})
    assert out.read_bytes() == b"png"
    assert any((a.get("selector") or {}).get("name") == "Replace" for a in app.actions)


def test_a_dialog_left_open_is_an_error_and_is_cancelled(app, tmp_path) -> None:
    out = tmp_path / "card.png"
    app.controls = [{"role": "text", "name": "Name"}]

    def on_key(fake: FakeApp, keys: str) -> None:
        if keys == "Return" and "Export Image as PNG" not in fake.windows:
            fake.windows += ["Export Image", "Export Image as PNG"]
            fake.front = "Export Image as PNG"
        elif keys == "Escape":
            fake.windows.pop()
            fake.front = fake.windows[-1]
    app.on_key = on_key
    with pytest.raises(rt.ToolError, match="'Export Image as PNG' is still open") as err:
        rt.run_tool(APP, export_spec(), {"name": str(out)})
    assert "cancelled" in str(err.value)
    assert app.windows == ["photo - Paint"]


def test_a_dialog_that_closes_once_the_file_is_written_is_no_error(app, tmp_path, monkeypatch) -> None:
    """GIMP writes the file, then closes Export Image: a check right after the last step still sees it open."""
    out = tmp_path / "pop-art.png"
    app.controls = [{"role": "text", "name": "Name"}]
    presses, snaps = [], []
    seen = app.snapshot

    def on_key(fake: FakeApp, keys: str) -> None:
        if keys == "Return":
            presses.append(keys)
            if len(presses) == 1:
                fake.windows += ["Export Image"]
                fake.front = "Export Image"
            else:
                out.write_bytes(b"png")

    def snapshot() -> dict[str, Any]:
        if out.exists():
            snaps.append(1)
            if len(snaps) == 3:  # closes on the third look after the write
                app.windows, app.front = ["photo - Paint"], "photo - Paint"
        return seen()
    app.on_key = on_key
    monkeypatch.setattr(rt, "snapshot", snapshot)
    said = rt.run_tool(APP, export_spec(), {"name": str(out)})
    assert f"Saved {out}" in said and len(snaps) >= 3
    assert said.splitlines()[0] == "photo - Paint"  # read again once Export Image closed


def test_the_visible_text_of_a_desktop_app_says_which_window_changed(app) -> None:
    spec = {"name": "paint_posterize", "description": "Posterizes the image.", "params": [],
            "steps": [{"op": "key", "keys": "ctrl+p"}, {"op": "read", "source": "texts"}]}

    def on_key(fake: FakeApp, keys: str) -> None:
        fake.windows, fake.front = ["*photo - Paint"], "*photo - Paint"
    app.on_key = on_key
    app.texts = ["GEGL Operation", "Lock:"]
    assert rt.run_tool(APP, spec, {}) == "*photo - Paint\nGEGL Operation | Lock:"
    assert rt.run_tool({**APP, "kind": "web"}, spec, {}) == "GEGL Operation | Lock:"


def test_a_window_that_only_changed_its_title_is_no_dialog(app) -> None:
    spec = {"name": "paint_flip", "description": "Flips the image.", "params": [],
            "steps": [{"op": "key", "keys": "ctrl+f"}, {"op": "read", "source": "window"}]}

    def on_key(fake: FakeApp, keys: str) -> None:
        fake.windows, fake.front = ["*photo - Paint"], "*photo - Paint"
    app.on_key = on_key
    assert rt.run_tool(APP, spec, {}) == "*photo - Paint"


def test_a_file_on_another_computer_is_not_checked_here(app, tmp_path) -> None:
    app.host = "sandbox-container"
    app.controls = [{"role": "text", "name": "Name"}]
    assert rt.run_tool(APP, export_spec(), {"name": str(tmp_path / "card.png")}) == "photo - Paint"


def test_a_bare_file_name_lands_in_the_dialogs_folder_and_is_not_checked(app) -> None:
    app.controls = [{"role": "text", "name": "Name"}]
    assert rt.run_tool(APP, export_spec(), {"name": "card.png"}) == "photo - Paint"


def scale_spec() -> dict[str, Any]:
    return {"name": "paint_scale_image_interp", "description": "Scales the image with a chosen interpolation.",
            "params": [{"name": "interpolation", "type": "string", "description": "Interpolation",
                        "options": ["None", "Linear", "Cubic", "NoHalo", "LoHalo"]}],
            "steps": [{"op": "select", "role": "combo box", "name": "Cubic", "text": "{interpolation}"},
                      {"op": "click", "role": "push button", "name": "Scale"},
                      {"op": "read", "source": "window"}]}


def test_a_combo_box_is_found_by_the_value_it_shows_now_call_after_call(app) -> None:
    # Learned as "Cubic", the box is named after its value: after "LoHalo" it is the "LoHalo" box.
    app.controls = [{"role": "combo box", "name": "pixels"}, {"role": "combo box", "name": "Cubic"},
                    {"role": "push button", "name": "Scale"}]

    def on_click(fake: FakeApp, action: dict[str, Any]) -> None:
        if action["kind"] == "select":
            box = next(c for c in fake.controls if c["name"] == action["selector"]["name"])
            box["name"] = action["text"]
    app.on_click = on_click
    for pick in ("LoHalo", "LoHalo", "Linear"):
        rt.run_tool(APP, scale_spec(), {"interpolation": pick})
    picked = [(a["selector"]["name"], a["text"]) for a in app.actions if a["kind"] == "select"]
    assert picked == [("Cubic", "LoHalo"), ("LoHalo", "LoHalo"), ("LoHalo", "Linear")]
    assert [c["name"] for c in app.controls if c["role"] == "combo box"] == ["pixels", "Linear"]


def test_an_optional_step_is_skipped_when_its_control_does_not_show(app) -> None:
    spec = {"name": "paint_close", "description": "Closes the image.", "params": [],
            "steps": [{"op": "click", "role": "push button", "name": "Discard Changes", "optional": True},
                      {"op": "read", "source": "window"}]}
    assert rt.run_tool(APP, spec, {}) == "photo - Paint"


def csv_spec() -> dict[str, Any]:
    return {"name": "calc_export_csv", "description": "Saves the sheet as a CSV file.", "params": [{"name": "path", "type": "string"}],
            "steps": [{"op": "type", "role": "text", "name": "Name", "text": "{path}", "clear": True},
                      *({"op": "click", "role": "push button", "name": n} for n in ("Save", "Use Text CSV Format", "OK")),
                      {"op": "read", "source": "window"}]}


@pytest.mark.parametrize("writes", [True, False])
def test_a_question_that_does_not_come_is_fine_once_the_file_is_written(app, tmp_path, writes) -> None:
    """LibreOffice asks which format to keep, and not when the sheet is a CSV file already: the second export failed."""
    out = tmp_path / "a.csv"
    app.controls = [{"role": "text", "name": "Name"}, {"role": "push button", "name": "Save"}]
    app.on_click = lambda fake, action: out.write_text("a,b") if writes else None
    if writes:
        assert rt.run_tool(APP, csv_spec(), {"path": str(out)}).startswith("photo - Paint\nSaved")
    else:
        with pytest.raises(rt.ToolError, match="not found"):
            rt.run_tool(APP, csv_spec(), {"path": str(out)})


@pytest.mark.parametrize("there", [True, False], ids=["changed by others", "deleted"])
def test_save_anyway_is_answered_when_the_open_document_is_that_file(app, tmp_path, monkeypatch, there) -> None:
    out = tmp_path / "a.csv"
    if there:
        out.write_text("old")
    app.windows, app.front = ["a.csv - Calc"], "a.csv - Calc"
    app.controls = [{"role": "text", "name": "Name"}, {"role": "push button", "name": "Save"}]
    asks = [{"role": "push button", "name": n, "id": n, "window": "Document Has Been Changed"} for n in ("Save Anyway", "Cancel")]

    def act(action: dict[str, Any], wait: float | None = None) -> dict[str, Any]:
        if action.get("element_id") == "Save Anyway":
            out.write_text("new,1")
            app.windows, app.front, app.controls = ["a.csv - Calc"], "a.csv - Calc", app.controls[:2]
        elif (action.get("selector") or {}).get("name") == "Save":
            app.windows, app.front, app.controls = [*app.windows, "Document Has Been Changed"], "Document Has Been Changed", app.controls + asks
        elif (action.get("selector") or {}).get("name") in ("Use Text CSV Format", "OK"):
            raise rt.ToolError("click failed: element not found in the current screen")
        return {"ok": True}

    monkeypatch.setattr(rt, "_act", act)
    rt.run_tool(APP, csv_spec(), {"path": str(out)})
    assert out.read_text() == "new,1"


def test_a_greyed_out_zero_is_not_an_answer() -> None:
    def field(name: str, value: str, *states: str) -> dict[str, Any]:
        return {"role": "spin button", "name": name, "value": value, "states": list(states)}
    snap = {"elements": [field("W", "0.000", "insensitive"), field("H", "12", "insensitive"), field("X", "0.000")]}
    assert rt._fields(snap) == {"H": "12", "X": "0.000"}


PNG_960x640 = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + (960).to_bytes(4, "big") + (640).to_bytes(4, "big") + b"\x08\x02"


def test_the_answer_says_what_was_saved(app, tmp_path) -> None:
    out = tmp_path / "card.png"
    app.controls = [{"role": "text", "name": "Name"}]
    presses = []

    def on_key(fake: FakeApp, keys: str) -> None:
        presses.append(keys)
        if len(presses) == 2:
            out.write_bytes(PNG_960x640)
    app.on_key = on_key
    said = rt.run_tool(APP, export_spec(), {"name": str(out)})
    assert said.splitlines()[-1] == f"Saved {out}: 960x640, {len(PNG_960x640)} bytes, written just now (checked by nightskill)."


def test_the_answer_gives_the_color_of_the_saved_image(tmp_path) -> None:
    from PIL import Image

    red = tmp_path / "mars.png"
    img = Image.new("RGB", (60, 40), (170, 60, 40))
    for x in range(30):
        img.putpixel((x, 5), (230, 120, 90))
    img.save(red)
    note = rt.saved_note({str(red): None})
    assert "60x40" in note and "average color #" in note and "(red)" in note and "flat" not in note


def test_an_image_of_one_flat_color_is_said_to_be_maybe_empty(tmp_path) -> None:
    from PIL import Image

    black = tmp_path / "black.png"
    Image.new("RGB", (60, 40), (0, 0, 0)).save(black)
    assert "average color #000000 (black), all one flat color: it may be empty" in rt.saved_note({str(black): None})


def test_the_answer_gives_the_number_of_pages_of_a_saved_pdf(tmp_path) -> None:
    import zlib

    pdf = tmp_path / "report.pdf"
    page = b"<</Type/Page/Parent 1 0 R>>"
    pdf.write_bytes(b"%PDF-1.4\n1 0 obj\n<</Type/Pages/Count 2>>\nendobj\n2 0 obj\n" + page + b"\nendobj\n3 0 obj\n" + page + b"\nendobj")
    assert f"Saved {pdf}: 2 pages, " in rt.saved_note({str(pdf): None})
    pdf.write_bytes(b"%PDF-1.5\n4 0 obj\n<</Type/ObjStm/Filter/FlateDecode>>\nstream\n" + zlib.compress(page) + b"\nendstream")
    assert f"Saved {pdf}: 1 page, " in rt.saved_note({str(pdf): None})
    pdf.write_bytes(b"%PDF-1.5\nnothing to count")
    assert "page" not in rt.saved_note({str(pdf): None})


def test_color_names() -> None:
    assert [rt.color_name(*c) for c in [(30, 80, 200), (240, 240, 240), (120, 120, 120), (200, 120, 30)]] == \
        ["blue", "white", "gray", "orange"]


def test_a_relative_path_is_from_the_folder_the_agent_works_in(app, tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "photos").mkdir()
    spec = {"name": "paint_open_image", "description": "Opens an image.",
            "params": [{"name": "path", "type": "string", "description": "Path of the image, full or relative"}],
            "steps": [{"op": "type", "role": "text", "name": "Location", "text": "{path}"},
                      {"op": "read", "source": "window"}]}
    app.controls = [{"role": "text", "name": "Location"}]
    rt.run_tool(APP, spec, {"path": "photos/a.jpg"})
    rt.run_tool(APP, spec, {"path": "/elsewhere/b.jpg"})
    typed = [a["text"] for a in app.actions if a["kind"] == "type"]
    assert typed == [str(tmp_path / "photos" / "a.jpg"), "/elsewhere/b.jpg"]


def test_a_relative_path_stays_as_it_is_for_an_app_on_another_computer(app, monkeypatch, tmp_path) -> None:
    monkeypatch.chdir(tmp_path)
    app.host = "sandbox-container"
    spec = {"name": "paint_open_image", "description": "Opens an image.",
            "params": [{"name": "path", "type": "string", "description": "Path of the image"}],
            "steps": [{"op": "type", "role": "text", "name": "Location", "text": "{path}"}]}
    app.controls = [{"role": "text", "name": "Location"}]
    rt.run_tool(APP, spec, {"path": "photos/a.jpg"})
    assert [a["text"] for a in app.actions if a["kind"] == "type"] == ["photos/a.jpg"]


def report_spec(*after: dict[str, Any], **more: Any) -> dict[str, Any]:
    return {"name": "paint_show_report", "description": "Reads the report.", "params": [],
            "steps": [{"op": "click", "role": "menu item", "name": "Report"}, {"op": "read", "source": "window"}, *after], **more}


def opens_a_report(app: FakeApp, closes_on: str) -> None:
    app.controls = [{"role": "menu item", "name": "Report"}]

    def on_click(a: FakeApp, action: dict[str, Any]) -> None:
        a.windows.append("Report")
        a.front = "Report"

    def on_key(a: FakeApp, keys: str) -> None:
        if keys == closes_on and a.windows[-1] == "Report":
            a.windows.pop()
            a.front = a.windows[-1]
    app.on_click, app.on_key = on_click, on_key


def test_a_window_only_opened_to_be_read_is_closed_and_the_answer_is_kept(app):
    opens_a_report(app, closes_on="alt+F4")  # HomeBank's reports do not close with Escape
    assert rt.run_tool(APP, report_spec({"op": "key", "keys": "Escape"}), {}) == "Report"
    assert app.windows == ["photo - Paint"]
    assert rt.run_tool(APP, report_spec(read_only=True), {}) == "Report" and app.windows == ["photo - Paint"]


def test_a_form_that_did_not_take_its_ok_is_still_an_error(app):
    opens_a_report(app, closes_on="alt+F4")
    with pytest.raises(rt.ToolError, match="still open.*was cancelled"):
        rt.run_tool(APP, report_spec(read_only=False), {})
    assert app.windows == ["photo - Paint"]  # and it does not stay in the next call's way


def test_an_edited_document_and_a_tooltip_are_no_window_left_open(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    before = (["A rocket (a.ork)"], "A rocket (a.ork)")
    for windows, front, left in (
            (["*A rocket (a.ork)", ""], "*A rocket (a.ork)", None),  # changed, with a tooltip: its main window is not a dialog
            (["*A rocket (a.ork)", "", "Really?"], "Really?", "Really?"),
            (["Another (b.ork)"], "Another (b.ork)", None)):  # the same window, saved under another name
        monkeypatch.setattr(rt, "_windows", lambda w=windows, f=front: (w, f))
        assert rt.left_open(before) == left


def test_an_app_that_was_started_again_is_told_and_nothing_is_changed_in_it(app, monkeypatch):
    """OpenRocket crashed between two calls and came back with the design as saved: the next change landed on it as
    if nothing had happened, and Claude compared numbers of two different rockets."""
    app.controls = [{"role": "push button", "name": "Bigger"}]
    app.texts = ["Length 30 cm"]
    grow = {"name": "paint_grow", "params": [], "steps": [{"op": "click", "role": "push button", "name": "Bigger"}]}
    look = {"name": "paint_read", "params": [], "steps": [{"op": "read", "source": "texts"}]}
    monkeypatch.setattr(rt, "launch", lambda a, force=False: True)
    with pytest.raises(rt.ToolError, match="nothing was done: paint had closed.*not saved are gone"):
        rt.call_tool(APP, grow, {})
    assert not [a for a in app.actions if a["kind"] == "click"]
    assert "not saved are gone" in rt.call_tool(APP, look, {})["warning"]
    monkeypatch.setattr(rt, "launch", lambda a, force=False: False)
    assert "warning" not in rt.call_tool(APP, grow, {})


@pytest.mark.parametrize(("kind", "is_open", "force", "again"), [
    ("desktop", False, False, True), ("desktop", True, False, False), ("desktop", False, True, False), ("web", False, False, False)])
def test_launch_tells_an_app_that_was_gone(monkeypatch, kind, is_open, force, again):
    class Client:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def post(self, *a, **k): return type("R", (), {"status_code": 200, "text": "", "json": lambda self: {"ok": True, "kept": is_open}})()

    monkeypatch.setattr(rt, "_client", Client)
    monkeypatch.setattr(rt.time, "sleep", lambda s: None)
    monkeypatch.setattr(rt, "ensure_daemon", lambda a: {"app": "paint", "open": is_open})
    monkeypatch.setattr(rt, "_launched", set())
    app = {"name": "paint", "kind": kind, "storage_state": None}
    assert rt.launch(app, force) is False  # the first launch of a session loses nothing
    assert rt._opened is (kind == "desktop" and not is_open)  # nightskill job save: a run opens the app again
    assert rt.launch(app, force) is again


def test_a_question_left_open_names_its_buttons(app) -> None:
    app.controls = [{"role": "menu item", "name": "Save as..."}]

    def on_click(fake: FakeApp, action: dict[str, Any]) -> None:
        fake.windows.append("Save")
        fake.front = "Save"
        fake.controls = [{"role": "push button", "name": "Overwrite"}, {"role": "push button", "name": "Cancel"},
                         {"role": "push button", "name": "Undo", "window": "photo - Paint"}]
    app.on_click = on_click
    spec = {"name": "paint_save_as", "params": [], "steps": [{"op": "click", "role": "menu item", "name": "Save as..."},
                                                            {"op": "read", "source": "window"}]}
    with pytest.raises(rt.ToolError, match="'Save' is still open, with the buttons 'Overwrite', 'Cancel': the app"):
        rt.run_tool(APP, spec, {})


def test_a_question_that_was_cancelled_is_told_with_its_words(app, monkeypatch) -> None:
    monkeypatch.setattr(rt, "self_repair", lambda *a: " It failed 9 times. To relearn this tool and test it again: `x`.")
    app.controls = [{"role": "push button", "name": "Play"}]
    app.texts = ["Money", "Week 11 of 35"]

    def on_click(fake: FakeApp, action: dict[str, Any]) -> None:
        fake.windows.append("???")
        fake.front = "???"
        fake.controls = [{"role": "push button", "name": "Yes"}, {"role": "push button", "name": "No"}]
        fake.texts.append("There are injured players in one of the teams. Continue?")

    def on_key(fake: FakeApp, keys: str) -> None:
        fake.windows, fake.front, fake.texts = ["photo - Paint"], "photo - Paint", fake.texts[:2]
    app.on_click, app.on_key = on_click, on_key
    spec = {"name": "paint_play", "params": [], "steps": [{"op": "click", "role": "push button", "name": "Play"},
                                                          {"op": "read", "source": "window"}]}
    with pytest.raises(rt.ToolError) as failed:
        rt.run_tool(APP, spec, {})
    told = str(failed.value)
    assert "with the buttons 'Yes', 'No'" in told and "said 'There are injured players in one of the teams. Continue?' and was cancelled" in told
    assert "Week 11" not in told and "relearn" not in told and told.endswith("Settle what it asks about, then call the tool again.")


def _asks_after(fake: FakeApp, question: list[str]) -> dict[str, Any]:
    """An app whose Buy button asks a question first. Yes buys, Escape closes the question."""
    home = [{"id": "b", "role": "push button", "name": "Buy"}]
    fake.controls, fake.texts = home, ["Money 300"]

    def back(texts: list[str]) -> None:
        fake.windows, fake.front, fake.controls, fake.texts = ["photo - Paint"], "photo - Paint", home, texts

    def on_click(fake: FakeApp, action: dict[str, Any]) -> None:
        if (action.get("selector") or {}).get("name") == "Buy" and question:
            fake.windows, fake.front = ["photo - Paint", "???"], "???"
            fake.controls = [{"id": "y", "role": "push button", "name": "_Yes"}, {"id": "n", "role": "push button", "name": "No"}]
            fake.texts = [*fake.texts, question[0]]
        elif action.get("element_id") == "y":
            back(["Money 10"])
        elif action.get("element_id") == "n":
            back(["Money 300"])
    fake.on_click, fake.on_key = on_click, lambda fake, keys: back(fake.texts[:1])
    return {"name": "paint_buy", "params": [], "steps": [{"op": "click", "role": "push button", "name": "Buy"}, {"op": "read", "source": "window"}]}


def test_an_agent_answers_the_question_an_app_asks(app, monkeypatch) -> None:
    """A club accepted the offer and the game asked "Do you still want to buy the player?". The tool cancelled it each time, no
    tool could say yes, and the season stood still."""
    monkeypatch.setitem(sys.modules, "server", SimpleNamespace(APP=APP, paint_answer_question=None))
    broken = []
    monkeypatch.setattr(rt, "record_failure", lambda *a: broken.append(a))
    question = ["Do you still want to buy the player?"]
    spec = _asks_after(app, question)
    with pytest.raises(rt.ToolError, match="or answer it: paint_answer_question with one of its buttons, '_Yes' or 'No'"):
        rt.call_tool(APP, spec, {})
    assert app.texts == ["Money 300"] and not broken  # it was cancelled, and a question is no broken tool
    with pytest.raises(rt.ToolError, match="has the buttons '_Yes', 'No', and not 'Maybe'"):
        rt.answer_question(APP, "Maybe")
    answer = rt.answer_question(APP, "yes")
    assert "Money 10" in answer["result"] and app.windows == ["photo - Paint"]
    with pytest.raises(rt.ToolError, match="did not end with a question"):
        rt.answer_question(APP, "Yes")


def test_the_answer_tool_of_another_app_is_not_named(app, monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "server", SimpleNamespace(APP={"name": "calculator"}, calculator_answer_question=None))
    with pytest.raises(rt.ToolError) as failed:
        rt.call_tool(APP, _asks_after(app, ["Do you still want to buy the player?"]), {})
    assert "answer_question" not in str(failed.value) and "Settle what it asks about" in str(failed.value)


def test_a_question_that_changed_is_not_answered(app, monkeypatch) -> None:
    question = ["Do you still want to buy the player?"]
    spec = _asks_after(app, question)
    with pytest.raises(rt.ToolError):
        rt.call_tool(APP, spec, {})
    question[0] = "The club has no money left. Sell the stadium?"
    with pytest.raises(rt.ToolError, match="nothing was pressed: the app asks something else now.*Sell the stadium"):
        rt.answer_question(APP, "Yes")
    assert not [a for a in app.actions if a.get("element_id") == "y"] and app.texts == ["Money 300"]
    question.clear()
    assert "did not come up this time" in rt.answer_question(APP, "Yes")["result"]


def test_a_read_only_policy_lets_no_question_be_answered(app, monkeypatch) -> None:
    spec = _asks_after(app, ["Do you still want to buy the player?"])
    with pytest.raises(rt.ToolError):
        rt.call_tool(APP, spec, {})
    monkeypatch.setattr(rt, "load_policy", lambda: {"mode": "read-only"})
    with pytest.raises(rt.ToolError, match="read-only"):
        rt.answer_question(APP, "Yes")


def test_boxes_that_only_tell_something_are_closed_one_after_the_other_and_told(app) -> None:
    says = ["Ann's contract expires in 1 year.", "Bo's contract expires in 1 year.", "Cem will be too old for the academy soon.",
            "Dee's contract expires in 1 year.", "Eva's contract expires in 1 year."]
    app.controls = [{"role": "push button", "name": "Play"}]
    app.texts = ["Week 16"]

    def show(fake: FakeApp, n: int) -> None:
        fake.texts = ["Week 16", *says[n:n + 1]]
        fake.windows = ["photo - Paint", *(["Erm..."] if n < len(says) else [])]
        fake.front = fake.windows[-1]
        fake.controls = [{"role": "push button", "name": "Close" if n < len(says) else "Play"}]
        fake.n = n
    app.on_click = lambda fake, action: show(fake, 0 if action["selector"]["name"] == "Play" else fake.n + 1)
    spec = {"name": "paint_play", "params": [], "steps": [{"op": "click", "role": "push button", "name": "Play"},
                                                          {"op": "read", "source": "window"}]}
    out = rt.run_tool(APP, spec, {})
    assert app.windows == ["photo - Paint"] and out.startswith("The app said: " + " ".join(says) + "\n")
    assert not [a for a in app.actions if a["kind"] == "key"]


def test_an_empty_table_is_not_answered_with_the_rows_of_the_one_beside_it(monkeypatch) -> None:
    squad = {"columns": ["Name", "Skill"], "rows": [["Ann", "30"], ["Bo", "28"]]}
    market = {"columns": ["Name", "Team"], "rows": []}
    snap = {"windows": ["w"], "window_title": "w", "texts": [], "tables": [squad, market],
            "elements": [{"role": "table row", "name": "1 Ann 30", "window": "w"}]}
    monkeypatch.setattr(rt, "snapshot", lambda: snap)
    assert rt._read({"op": "read", "source": "rows", "name": "Team"}, {}) == "[]"
    assert "Ann" in rt._read({"op": "read", "source": "rows", "name": "Skill"}, {})


def test_items_of_a_drawn_list_are_read_beside_a_table(app, monkeypatch) -> None:
    snap = {"windows": ["w"], "window_title": "w", "texts": [], "tables": [
                {"headers": ["Name", "Price"], "rows": [["Armchair", "199"]]}],
            "elements": [{"role": "list item", "name": "Bar table", "attrs": {"drawn": "1"}, "window": "w"}]}
    monkeypatch.setattr(rt, "snapshot", lambda: snap)
    monkeypatch.setattr(rt, "_records", lambda s, column="": [{"name": "Armchair", "price": "199"}])
    assert rt._read({"op": "read", "source": "items"}, {}) == '["Bar table"]'
    assert "Armchair" in rt._read({"op": "read", "source": "rows"}, {})


def test_the_question_about_the_file_is_answered_by_a_tool_that_never_saw_it(app, tmp_path) -> None:
    """The file was not there when the tool was learned, so no step presses Yes. The call names the file, and the answer
    says that it was replaced. A question about anything else stays, as an error."""
    out = tmp_path / "card.pdf"
    out.write_bytes(b"old")
    spec = {**export_spec(), "steps": [st for st in export_spec()["steps"] if not st.get("optional")][:2]}
    asks = f"A file named {out.name} already exists. Do you want to replace it?"

    def on_key(fake: FakeApp, keys: str) -> None:
        if keys == "Return":
            fake.windows, fake.front, fake.texts = ["photo - Paint", "Question"], "Question", [asks]
            fake.controls = [{"role": "push button", "name": "No", "id": "e1"}, {"role": "push button", "name": "Yes", "id": "e2"}]

    def act(action: dict[str, Any], wait: float | None = None) -> dict[str, Any]:
        if action.get("element_id") == "e2":
            out.write_bytes(b"new pdf")
            app.windows, app.front, app.controls, app.texts = ["photo - Paint"], "photo - Paint", [], []
            return {"ok": True}
        return app.act(action, wait)
    app.controls, app.on_key = [{"role": "text", "name": "Name"}], on_key
    rt._act = act  # the fixture puts the real one back
    said = rt.call_tool(APP, spec, {"name": str(out)})
    assert out.read_bytes() == b"new pdf" and f"replaced the file that was at {out}" in said["explanation"], said

    asks = "Do you want to close without saving?"
    app.controls, out_was = [{"role": "text", "name": "Name"}], out.read_bytes()
    with pytest.raises(rt.ToolError, match="Question"):
        rt.call_tool(APP, spec, {"name": str(out)})
    assert out.read_bytes() == out_was


def test_a_settings_window_without_an_ok_is_done_and_closed(app) -> None:
    """What is set there is in effect at once: the window has fields, and no button that would confirm or cancel them."""
    def opens(a: FakeApp, action: dict[str, Any]) -> None:
        if action["selector"]["name"] == "Document Properties...":
            a.windows, a.front = ["photo - Paint", "Document Properties"], "Document Properties"

    def keys(a: FakeApp, k: str) -> None:
        if k == "Escape":
            a.windows, a.front = ["photo - Paint"], "photo - Paint"
    app.on_click, app.on_key = opens, keys
    page = [{"role": "menu item", "name": "Document Properties...", "window": "photo - Paint"},
            {"role": "spin button", "name": "Width", "value": "210", "window": "Document Properties"},
            {"role": "push button", "name": "Fit to drawing", "window": "Document Properties"}]
    spec = {"name": "paint_page", "params": [], "returns": "", "steps": [
        {"op": "click", "role": "menu item", "name": "Document Properties..."}, {"op": "read", "source": "window"}]}
    app.controls = page
    rt.call_tool(APP, spec, {})
    assert app.windows == ["photo - Paint"]
    app.controls = [*page, {"role": "push button", "name": "OK", "window": "Document Properties"}]
    app.on_key = None
    with pytest.raises(rt.ToolError, match="is still open"):
        rt.call_tool(APP, spec, {})


def test_a_folder_and_a_file_name_in_two_fields_are_one_file(tmp_path, monkeypatch) -> None:
    """Audacity's export asks for them apart. The folder itself was taken for the file: saving over a file that was
    there already left the folder unchanged, and the tool said that nothing was written."""
    monkeypatch.setattr(rt, "_same_machine", lambda: True)
    spec = {"name": "export_wav", "description": "Exports the sound as a WAV file.", "steps": [
        {"op": "type", "text": "{folder}"}, {"op": "type", "text": "{file_name}"}]}
    there = tmp_path / "tone.wav"
    there.write_bytes(b"old")
    was = there.stat().st_mtime_ns
    assert rt.files_to_write(spec, {"folder": str(tmp_path), "file_name": "tone.wav"}) == {str(there): was}
    assert rt.files_to_write(spec, {"folder": str(tmp_path), "file_name": "new.wav"}) == {str(tmp_path / "new.wav"): None}
    assert rt.files_to_write(spec, {"folder": str(tmp_path), "file_name": "Track 1"}) == {}  # not known to be a file
    assert rt.files_to_write(spec, {"folder": "tones", "file_name": str(there)}) == {str(there): was}


def test_saving_the_open_file_is_seen_on_the_disk(app, tmp_path) -> None:
    """Ctrl+s shows nothing on the screen, so a tool that saves could not pass its test. The app was started with the
    file, and its name is in the title: that the file was written is the proof."""
    import subprocess
    import sys

    design = tmp_path / "rocket.ork"
    design.write_text("old")
    other = tmp_path / "notes.txt"  # on the command line too, but in no title
    other.write_text("x")
    app.windows, app.front = ["My rocket (rocket.ork)"], "My rocket (rocket.ork)"
    app.controls = [{"role": "tree item", "name": "Nose cone"}]
    spec = {"name": "save_design", "description": "Saves the open design.", "params": [], "returns": "", "steps": [
        {"op": "key", "keys": "ctrl+s"}, {"op": "read", "source": "items"}]}
    opened = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", str(design), str(other)])
    try:
        seen = rt.open_files(app.windows)
        assert (str(design) in seen) == Path("/proc/self/cmdline").exists() and str(other) not in seen
        app.on_key = lambda a, k: (design.write_text("new design"), other.write_text("y"))
        said = rt.call_tool(APP, spec, {})["result"]
        if Path("/proc/self/cmdline").exists():
            assert f"Saved {design}: 10 bytes" in said and str(other) not in said, said
        app.on_key = None  # nothing was written: the tool does not say so
        assert "Saved" not in rt.call_tool(APP, spec, {})["result"]
    finally:
        opened.kill()
        opened.wait()


def test_a_message_that_was_there_before_is_told_and_no_broken_tool(app, monkeypatch) -> None:
    """A design opened with a warning in front. The tool said "element not found" and offered to learn it again, and the
    warning said what was wrong with the file."""
    failures: list[str] = []
    monkeypatch.setattr(rt, "record_failure", lambda app, spec, params, why: failures.append(why))
    app.windows, app.front = ["Warnings while opening file"], "Warnings while opening file"
    app.controls = [{"role": "icon", "name": ""}, {"role": "push button", "name": "OK"}]
    app.texts = ["No motor with designation 'C11' found."]
    spec = {"name": "read_motors", "params": [], "returns": "", "steps": [
        {"op": "click", "role": "page tab", "name": "Motors"}, {"op": "read", "source": "items"}]}
    with pytest.raises(rt.ToolError, match=r"(?s)message is in front.*No motor with designation 'C11' found.*Close it") as told:
        rt.call_tool(APP, spec, {})
    assert "relearn" not in str(told.value) and not failures
    app.controls = [{"role": "text", "name": "Name"}, {"role": "push button", "name": "OK"}]  # a form is no message
    with pytest.raises(rt.ToolError, match="not found"):
        rt.call_tool(APP, spec, {})
    assert failures


def test_a_reading_tool_that_meets_another_page_goes_back_and_looks_again(app) -> None:
    """The panel "Your next opponent" is on the first page of a game. After the league table was opened, the tool gave the
    table back and said nothing: 24 of 32 answers were not of the next opponent."""
    app.controls, app.texts = [{"role": "page tab", "name": "Players"}], ["Money 300", "League table"]
    app.on_key = lambda fake, keys: setattr(fake, "texts", ["Money 300", "Your next opponent", "Grindavik"])
    spec = {"name": "paint_read_next_opponent", "description": "Reads the 'Your next opponent' panel.", "params": [],
            "tests": [{"args": [], "expect_contains": "Your next opponent"}],
            "steps": [{"op": "click", "role": "page tab", "name": "Players"}, {"op": "read", "source": "texts"}]}
    answer = rt.call_tool(APP, spec, {})
    assert "Grindavik" in answer["result"] and "warning" not in answer
    pressed = len([a for a in app.actions if a["kind"] == "key"])
    assert "Grindavik" in rt.call_tool(APP, spec, {})["result"] and len([a for a in app.actions if a["kind"] == "key"]) == pressed
    app.texts, app.on_key = ["League table"], None  # an app where Escape does not go back
    answer = rt.call_tool(APP, spec, {})
    assert "'Your next opponent', which this tool reads, is not on the screen now" in answer["warning"]


@pytest.mark.parametrize(("change", "label"), [
    ({}, "Your next opponent"),
    ({"params": [{"name": "team"}]}, ""),  # what it reads depends on the call
    ({"tests": [{"expect_contains": "Week 6 of 'x'"}]}, ""),  # a value that changes
    ({"description": "Reads Your next opponent."}, "")])  # not said to be a label
def test_a_promise_is_a_quoted_label_that_does_not_change(change, label) -> None:
    spec = {"name": "paint_read_next_opponent", "description": "Reads the 'Your next opponent' panel.", "params": [],
            "tests": [{"expect_contains": "Your next opponent"}], "steps": [{"op": "read", "source": "texts"}]}
    assert rt.promised({**spec, **change}) == label


def test_a_question_with_the_title_of_the_dialog_behind_it_is_answered(app, tmp_path) -> None:
    """Qt names the question "Save backup" as well: the buttons of both windows were counted, and nothing was answered."""
    out = tmp_path / "vault.kdbx"
    out.write_bytes(b"old")

    def button(name: str, path: str) -> dict[str, Any]:
        return {"role": "push button", "name": name, "id": path, "path": path, "window": "Save backup"}
    snap = {"windows": ["Vault", "Save backup", "Save backup"], "window_title": "Save backup", "messages": [],
            "texts": [f"{out.name} already exists.", "Do you want to replace it?"],
            "elements": [*(button(n, f"1.{i}") for i, n in enumerate(("Back", "Up", "New folder", "Save", "Cancel"))),
                         button("Yes", "2.0"), button("No", "2.1")]}
    pressed: list[Any] = []
    was, rt.snapshot, rt._act = rt.snapshot, lambda: snap, lambda action, wait=None: pressed.append(action) or {"ok": True}
    try:
        assert rt._replace_file(wait=0, paths=[str(out)])
    finally:
        rt.snapshot = was
    assert len(pressed) == 1 and "2.0" in str(pressed[0])


def test_what_a_tool_deleted_is_said_to_be_gone() -> None:
    def screen(*rows: str) -> dict:
        return {"elements": [{"role": "table row", "name": r, "window": "Notes"} for r in rows], "texts": [], "tables": []}
    spec, call = {"name": "notes_delete_node"}, {"node": "Test item 1"}
    said = rt.gone_note(spec, call, screen("One", "Test item 1"), screen("One"))
    assert said == "'Test item 1' is gone (checked by nightskill)."
    assert rt.newly_said("*notes.ctb", f"*notes.ctb\n{said}", "*notes.ctb")
    assert not rt.gone_note(spec, call, screen("One", "Test item 1"), screen("One", "Test item 1"))
    assert not rt.gone_note({"name": "notes_open_node"}, call, screen("One", "Test item 1"), screen("One"))


def test_a_window_that_only_lists_what_was_found_waits_for_nothing(monkeypatch) -> None:
    def window(button: str) -> dict:
        return {"elements": [{"role": "table row", "name": "Example one", "window": "1 Matches"},
                             {"role": "push button", "name": button, "window": "1 Matches"}]}
    monkeypatch.setattr(rt, "snapshot", lambda: window("Hide (Restore with 'Shift+Ctrl+A')"))
    assert rt.sets_at_once("1 Matches")
    monkeypatch.setattr(rt, "snapshot", lambda: window("OK"))
    assert not rt.sets_at_once("1 Matches")


PASSWORD = "Toggle password visibility using Control + H. Open the password generator using Control + G"


def test_a_password_that_is_shown_is_the_same_field(monkeypatch) -> None:
    shown = {"elements": [{"id": "1", "role": "text", "name": "Title"}, {"id": "2", "role": "text", "name": PASSWORD, "value": "a1"}]}
    want = {"role": "password text", "name": PASSWORD[:60]}
    assert rt._find(shown, {**want, "name": PASSWORD})["id"] == "2"
    assert [e["id"] for e in rt._same_role(shown, want)] == ["2"]
    assert rt._find(shown, {"role": "password text", "name": "Title 2"}) is None


def test_the_second_field_of_one_name_gets_the_second_text(monkeypatch) -> None:
    both = {"elements": [{"id": i, "role": "password text", "name": "Password"} for i in ("a", "b")]}
    monkeypatch.setattr(rt, "snapshot", lambda: both)
    step = {"op": "type", "role": "password text", "name": "Password", "text": "{p}"}
    assert rt._next_of_this_name([step, step], 0, {}) is None
    assert rt._next_of_this_name([step, step], 1, {})["id"] == "b"
    assert rt._next_of_this_name([step, {"op": "click", "role": "push button", "name": "Next"}, step], 2, {}) is None


def test_a_page_that_the_menu_item_hid_is_shown_again(monkeypatch) -> None:
    menu = [{"op": "click", "role": "menu", "name": "Tools"}, {"op": "click", "role": "menu item", "name": "Password Generator"}]
    page, pressed = [], []
    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": page})
    monkeypatch.setattr(rt, "_act", lambda action, wait=None: pressed.append(action["selector"]["name"]) or {"ok": True})
    rt._open_again(menu, {"op": "click", "role": "check box", "name": "Numbers"}, {})
    assert pressed == ["Tools", "Password Generator"]
    page.append({"role": "check box", "name": "Numbers"})
    rt._open_again(menu, {"op": "click", "role": "check box", "name": "Numbers"}, {})
    assert len(pressed) == 2


def test_the_field_that_took_a_value_tells_it() -> None:
    answer = SimpleNamespace(data={"result": "ok", "explanation": "Anchor Name: empty -> One; window 'Notes' opened"})
    assert rt.took(answer, {"name": "One"}) and not rt.took(answer, {"name": "Two"}) and not rt.took(answer, {})


def test_a_control_in_another_tab_is_looked_for_there(monkeypatch) -> None:
    """An app opens its settings at the tab that was open last."""
    import contextlib

    pages, state = {"Password": ["Numbers"], "Passphrase": ["Word Count"]}, {"tab": "Passphrase", "clicks": []}

    def snap() -> dict:
        tabs = [{"role": "page tab", "name": t, "window": "W", "states": ["selected"] if t == state["tab"] else []} for t in pages]
        return {"window_title": "W", "elements": [*tabs, *({"role": "check box", "name": n, "window": "W"} for n in pages[state["tab"]])]}

    class Client:
        def post(self, path: str, json: dict) -> SimpleNamespace:  # noqa: ARG002
            state["tab"] = json["selector"]["name"]
            state["clicks"].append(state["tab"])
            return SimpleNamespace(json=lambda: {"ok": True})
    monkeypatch.setattr(rt, "snapshot", snap)
    monkeypatch.setattr(rt, "_client", lambda: contextlib.nullcontext(Client()))
    assert rt._in_another_tab({"role": "check box", "name": "Numbers"}) and state["clicks"] == ["Password"]
    assert not rt._in_another_tab({"role": "check box", "name": "Nothing"})
    assert state["tab"] == "Password"  # none has it: back to the tab that was open
    done = list(state["clicks"])
    assert not rt._in_another_tab({"role": "table row", "name": "Example"}) and not rt._in_another_tab({"role": "push button", "name": "Delete"})
    assert state["clicks"] == done
