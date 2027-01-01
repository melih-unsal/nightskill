"""Teach by doing: `nightskill teach`. An agent does a task once, and it becomes a tested tool."""

from __future__ import annotations

import asyncio
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

from nightskill import record as R
from nightskill import teach as T
from nightskill.drivers.base import Element, Snapshot

ROOT = Path(__file__).resolve().parent.parent
S = T.Shown


def lesson(shown: list[T.Shown], task: str = "") -> T.Lesson:
    out = T.Lesson({"name": "bank", "kind": "desktop"}, task, Path("/nowhere"))
    out.shown = shown
    return out


def test_a_detour_is_what_leads_back_to_the_same_screen() -> None:
    shown = [S("click", before="a", after="b"), S("click", before="b", after="c"), S("key", before="c", after="a"),
             S("click", before="a", after="d")]
    assert T.detours(shown) == {0, 1, 2}
    # typing into a field that shows nothing of it (the screen looks the same) is not one, nor is everything that was done
    assert T.detours([S("type", before="a", after="a"), S("click", before="a", after="b")]) == set()
    assert T.detours([S("click", before="a", after="a")]) == set()


def test_a_setting_that_was_kept_is_not_a_detour() -> None:
    def dialog(last: str) -> list[T.Shown]:
        return [S("click", "menu item", "Page Style...", before="a", after="b"),
                S("click", "radio button", "Landscape", before="b", after="c", changed=["Landscape: off -> on"]),
                S("click", "push button", last, before="c", after="a"), S("click", "menu", "File", before="a", after="d")]
    assert T.detours(dialog("OK")) == set()
    assert T.detours(dialog("Cancel")) == {0, 1, 2}


def test_a_click_right_before_a_key_stays_also_when_it_showed_nothing() -> None:
    # OpenRocket: the first row was selected already, so the click on it changed nothing to see. Without it ctrl+a went
    # to the tab, and one simulation of five was run.
    shown = [S("click", "page tab", "Flight simulations", before="a", after="b"), S("click", "table row", "Simulation 1", before="b", after="b"),
             S("key", keys="ctrl+a", before="b", after="c"), S("click", "push button", "Run simulations", before="c", after="d")]
    assert T.without_keys_lost(shown, {1}) == set()
    assert T.without_keys_lost(shown, {1, 2}) == {1, 2}  # the key is left out, too
    menu = [S("click", "menu", "Edit", before="a", after="b"), S("key", keys="Escape", before="b", after="b")]
    assert T.without_keys_lost(menu, {0}) == {0}


def test_before_ctrl_a_any_row_of_the_list_will_do() -> None:
    shown = [S("click", "page tab", "Flight simulations"), S("click", "table row", "Simulation 1"), S("key", keys="ctrl+a"),
             S("click", "table row", "Simulation 2"), S("click", "push button", "Run simulations")]
    steps = T.build("rocket", T.Notes(name="run_all", description="d"), shown, set(), "rows", None).steps
    assert [s.any_row for s in steps] == [None, True, None, None, None, None]


def test_the_ok_before_a_second_look_is_not_a_detour() -> None:
    shown = [S("click", "menu item", "Page Style...", before="a", after="b"),
             S("click", "radio button", "Landscape", before="b", after="c", changed=["Landscape: off -> on"]),
             S("click", "push button", "OK", before="c", after="a", changed=["window 'Page Style' closed"]),
             S("click", "menu item", "Page Style...", before="a", after="c")]  # shows the same dialog as before the OK
    assert T.detours(shown) == set()


def _picture(turned: bool) -> bytes:
    import io

    from PIL import Image, ImageDraw

    img = Image.new("RGB", (400, 300), "white")
    ImageDraw.Draw(img).rectangle((180, 100, 220, 200) if turned else (150, 130, 250, 170), fill="black")
    img.save(out := io.BytesIO(), format="PNG")
    return out.getvalue()


def test_what_is_only_drawn_is_not_a_detour() -> None:
    """Object, Rotate 90: the texts of the screen are the same afterwards, the shape is not."""
    def turn(after: bytes) -> list[T.Shown]:
        return [S("click", "menu item", "Select All", before="a", after="b", shot=_picture(False)),
                S("click", "menu", "Object", before="b", after="c", was_shot=_picture(False), shot=_picture(False)),
                S("click", "menu item", "Rotate 90", before="c", after="b", was_shot=_picture(False), shot=after)]
    assert T.detours(turn(_picture(True))) == set()
    assert T.detours(turn(_picture(False))) == {1, 2}


def test_a_tool_that_goes_to_a_cell_clicks_it() -> None:
    def steps(name: str) -> list[str]:
        notes = T.Notes(name=name, description="d", inputs=[T.Input(name="cell", value="A3", other="A5")])
        return [s.op for s in T.build("calc", notes, [S("click", T.CELL, "A3")], set(), "element", None).steps]
    assert steps("navigate_to_cell") == ["click", "read"]
    assert steps("read_cell") == ["read"]


def test_a_check_box_is_left_as_it_was_shown() -> None:
    """OBS remembers its "Show auto-configuration wizard": a second click would tick it again."""
    shown = [S("click", "check box", "Show wizard", changed=["Show wizard: on -> off"]), S("click", "push button", "OK")]

    def states(name: str, shown: list[T.Shown]) -> list[str | None]:
        return [s.state for s in T.build("obs", T.Notes(name=name, description="d"), shown, set(), "window", None).steps]
    assert states("create_profile", shown) == ["off", None, None]
    assert states("toggle_wizard", shown) == [None, None, None]
    assert states("create_profile", [S("click", "check box", "Show wizard")]) == [None, None]


def test_a_dialog_opened_again_to_look_is_cancelled() -> None:
    opened = S("click", "menu item", "Page Style...", changed=["window 'Page Style' opened"])
    choose = S("click", "radio button", "Landscape", changed=["Landscape: off -> on"])
    ok = S("click", "push button", "OK", changed=["window 'Page Style' closed"])
    assert T.only_checked([opened, choose, ok, opened], {"Page Style"})
    assert not T.only_checked([opened, choose], {"Page Style"})  # still asks: cancelling it would undo the task
    assert not T.only_checked([opened, choose, ok, opened, choose], {"Page Style"})
    assert not T.only_checked([opened], {"Page Style"})


def test_a_window_whose_title_changed_is_not_a_new_one():
    main = "OBS 30.0.2 - Profile: Untitled - Scenes: "
    assert T.new_windows([main + "Untitled", "Stats"], [main + "Interviews", "Stats"]) == set()
    assert T.new_windows([main + "Untitled"], [main + "Interviews", "Settings"]) == {"Settings"}
    assert T.new_windows(["Welcome", "Report"], ["Report", "Page Style"]) == {"Page Style"}



def test_the_values_of_one_time_become_arguments() -> None:
    assert T._follow("Mark Buy milk as done", {"title": "Buy milk"}) == "Mark {title} as done"
    assert T._follow("400x300", {"width": "400", "height": "300"}) == "{width}x{height}"
    assert T._follow("1400 pixels", {"width": "400"}) == "1400 pixels"
    assert T._follow("Anna", {"name": "Ann"}) == "Anna"
    # the argument's own name holds the value: it is not replaced once more
    assert T._follow("title of it", {"title": "title of it", "x": "title"}) == "{title}"
    assert T._follow("400", {"width": "400", "height": "400"}, "Height") == "{height}"


def test_the_tool_has_a_plan_its_arguments_and_two_tests() -> None:
    shown = [S("click", "menu", "File", css="#f"), S("type", "text", "Search:", text="Bed", css="#s"),
             S("double_click", "table row", "Bed 129 cm", css="#row1", others=["Bed 129 cm", "Desk 80 cm"])]
    notes = T.Notes(name="open_piece", description="Opens a piece.", inputs=[
        T.Input(name="piece", value="Bed", other="Desk"), T.Input(name="unused", value="Lamp")],
        plan=[T.PlanStep(action=1, why="a wrong menu", needed=False), T.PlanStep(action=2, why="find Bed"),
              T.PlanStep(action=3, why="open it")])
    spec = T.build("sweet-home", notes, shown, {0}, "rows", "Bed")
    assert spec.name == "sweet_home_open_piece" and [p.name for p in spec.params] == ["piece"]
    assert [(s.op, s.name, s.text, s.css) for s in spec.steps] == [
        ("type", "Search:", "{piece}", "#s"), ("double_click", "{piece}", None, None), ("read", None, None, None)]
    assert spec.steps[0].clear and spec.plan == ["find {piece}", "open it"]
    assert [([a.value for a in t.args], t.expect_contains) for t in spec.tests] == [(["Bed"], "Bed"), (["Desk"], "Desk")]
    assert T.plan_lines(spec)[1] == "Double click table row '{piece}': open it"
    # nothing to look for in the answer: the other value must at least give another one
    blind = T.build("sweet-home", notes, shown, {0}, "rows", None)
    assert blind.tests[0].contrast == blind.tests[1].args and blind.tests[1].expect_contains is None
    with pytest.raises(T.TeachError, match="nothing was shown"):
        T.build("sweet-home", notes, shown, {0, 1, 2}, "rows", None)


def test_a_field_without_a_name_is_called_by_its_role() -> None:
    assert S("type", "text", None, text="Ada").says() == "Type `Ada` into text"


def test_a_desktop_app_on_windows_or_macos_is_shown_on_the_daemon_you_started(monkeypatch) -> None:
    from nightskill.runtime import ns_runtime as rt

    app = {"name": "notes", "title": "Notes", "kind": "desktop", "platform": "macos"}
    monkeypatch.delenv("NIGHTSKILL_DAEMON", raising=False)
    monkeypatch.setenv("NIGHTSKILL_SANDBOX_URL", "http://127.0.0.1:7001")
    monkeypatch.setattr(rt, "health", lambda url=None: None)
    with pytest.raises(T.TeachError, match="start `nightskill daemon`"):
        T.Slot(app)
    monkeypatch.setattr(rt, "health", lambda url=None: {"ok": True})
    monkeypatch.setattr(rt, "_serves", lambda h, app: True)
    slot = T.Slot(app)
    assert slot.proc is None and slot.url == "http://127.0.0.1:7001"
    slot.stop()
    assert T.os.environ["NIGHTSKILL_SANDBOX_URL"] == "http://127.0.0.1:7001"


def test_lessons_at_the_same_time_have_a_home_folder_each(tmp_path, monkeypatch) -> None:
    from nightskill import config

    monkeypatch.setattr(config, "get_settings", lambda: SimpleNamespace(data_dir=tmp_path))
    one, held = T.own_slot()
    two, other = T.own_slot()
    assert (one, two) == (121, 122)
    held.close()
    again, third = T.own_slot()
    assert again == 121  # a lesson that ended gives its place back
    other.close(), third.close()


def test_one_thing_is_one_input() -> None:
    twice = [T.Input(name="search", value="Bed", other="Desk"), T.Input(name="piece", value="Bed", other="Lamp")]
    notes = T.Notes(name="add", description="Adds.", inputs=twice)
    spec = T.build("home", notes, [S("type", "text", "Search:", text="Bed"), S("click", "list item", "Bed")], set(), "rows", "Bed")
    assert [p.name for p in spec.params] == ["search"] and spec.steps[1].name == "{search}"
    square = T.Notes(name="new", description="New.", inputs=[T.Input(name="width", value="400"), T.Input(name="height", value="400")])
    spec = T.build("gimp", square, [S("type", "spin button", "Width", text="400"), S("type", "spin button", "Height", text="400")],
                   set(), "window", None)
    assert [s.text for s in spec.steps[:2]] == ["{width}", "{height}"]


def test_the_other_value_to_test_with() -> None:
    chosen = [S("click", "list item", "Bed", others=["Bed", "Desk"])]
    typed = [S("type", "text", "Title", text="Buy milk")]
    assert T._another(T.Input(name="x", value="Bed", other="desk"), chosen) == "Desk"
    assert T._another(T.Input(name="x", value="Bed"), chosen) == "Desk"
    assert T._another(T.Input(name="x", value="Bed", other="Lamp"), chosen) == "Desk"  # the app does not offer a lamp
    searched = [S("type", "text", "Search", text="Bed"), *chosen]
    assert T._another(T.Input(name="x", value="Bed", other="Lamp"), searched) == "Lamp"  # a search finds what is not listed
    alone = [S("click", "list item", "Bed", others=["Bed"])]
    assert T._another(T.Input(name="x", value="Bed", other="Lamp"), alone) == "Lamp"  # nothing else is listed: the model's word
    assert T._another(T.Input(name="x", value="Buy milk"), typed) == "Buy milk two"
    assert T._another(T.Input(name="x", value="12.50"), typed) == "12.50"  # what another amount may be is not known


def test_the_notes_without_a_model() -> None:
    shown = [S("type", "text", "Payee", text="Ada"), S("click", "menu", "Edit", others=["Edit", "File"]),
             S("click", "list item", "Food", others=["Food", "Rent"], why="its category")]
    notes = T.notes_from_actions("Add a payee with the category Food", shown)
    assert [(i.name, i.value) for i in notes.inputs] == [("payee", "Ada"), ("list_item", "Food")]
    assert notes.name == "add_a_payee_with" and notes.plan[2].why == "its category"


def test_the_result_is_cut_to_what_the_inputs_say() -> None:
    size = [T.Input(name="w", value="400"), T.Input(name="h", value="300")]
    assert T._shortest("[Untitled]-1.0 (RGB, 1 layer) 400x300 - GIMP", size) == "400x300"
    assert T._shortest("Buy milk is done", [T.Input(name="t", value="Buy milk")]) == "Buy milk"
    assert T._shortest("saved", size) == "saved"


def test_a_search_box_is_no_proof(monkeypatch) -> None:
    """'Bed' in the search field does not show that a bed was added; the table that holds one does."""
    me = lesson([S("type", "text", "Search:", text="Bed"), S("click", "push button", "Add")])
    notes = T.Notes(name="add", description="", inputs=[T.Input(name="piece", value="Bed")])
    me.first = {"rows": "[]", "fields": "{}", "window": "Home"}
    monkeypatch.setattr(me, "new_table", lambda: False)
    monkeypatch.setattr(me, "answers", lambda: {"rows": "[]", "fields": '{"Search:": "Bed"}', "window": "Home: a Bed"})
    assert me.result(notes) == ("window", "Bed")
    monkeypatch.setattr(me, "answers", lambda: {"rows": '["Bed"]', "fields": '{"Search:": "Bed"}', "window": "Home"})
    assert me.result(notes) == ("rows", "Bed")
    # a list that opened is the answer, also when only its window says whose it is
    monkeypatch.setattr(me, "answers", lambda: {"rows": '[{"Payee": "Ada"}]', "window": "Bed - Home"})
    monkeypatch.setattr(me, "new_table", lambda: True)
    assert me.result(notes) == ("rows", None)


def on_screen(me: T.Lesson, *elements: Element) -> None:
    me.snap = Snapshot(app="bank", driver="fake", elements=list(elements))
    me.raw = me.snap.model_dump()


def button(name: str, n: int = 1, **kw: object) -> Element:
    return Element(id=f"e{n}", role=str(kw.pop("role", "push button")), name=name, actions=["click"], **kw)


def test_what_the_agent_may_not_do(monkeypatch) -> None:
    me = lesson([], task="Add a task called Buy milk and mark it done")
    acted: list[dict] = []
    monkeypatch.setattr(me.rt, "_act", lambda a, wait=None: acted.append(a))
    monkeypatch.setattr(me, "look", lambda: me.snap)
    monkeypatch.setattr(me, "picture", lambda: b"")
    monkeypatch.setattr(T.time, "sleep", lambda _: None)
    on_screen(me, button("Mark Buy milk as done", role="checkbox"), button("Delete all", 2, states=["focused"]),
              button("PIN", 3, role="password text"), button("Buy now", 4))
    with pytest.raises(T.TeachError, match="refused"):
        me.do("click", "e2")
    with pytest.raises(T.TeachError, match="refused"):  # nor by the key that presses the same button
        me.do("key", keys="space")
    with pytest.raises(T.TeachError, match="refused"):
        me.do("click", "e4")
    with pytest.raises(T.TeachError, match="password"):
        me.do("type", "e3", "1234")
    with pytest.raises(T.TeachError, match="unknown action"):
        me.do("shell", "e1")
    with pytest.raises(T.TeachError, match="not on this screen"):
        me.do("click", "e9")
    assert acted == [] and me.shown == []
    me.shown.append(S("type", "text", "Title", text="Buy milk"))
    assert me.do("click", "e1", keys="junk") == "the screen is the same as before"  # "Buy" was typed: nothing is bought
    assert len(acted) == 1 and me.shown[-1].name == "Mark Buy milk as done" and me.shown[-1].keys is None


def test_the_same_effects_with_the_shown_and_the_other_values(monkeypatch) -> None:
    shown = [S("click", "list item", "Bed", others=["Bed", "Desk"]), S("click", "push button", "Add", changed=["new row 'Bed'"])]
    me = lesson(shown)
    notes = T.Notes(name="add", description="Adds.", inputs=[T.Input(name="piece", value="Bed", other="Desk")])
    calls: list[dict] = []
    results: list[set[str]] = []
    monkeypatch.setattr(me.rt, "reset_app", lambda app: None)
    monkeypatch.setattr(me.rt, "call_tool", lambda app, spec, args: calls.append(args) or {"result": "Bed"})
    monkeypatch.setattr(me, "effects", lambda: results.pop(0))
    monkeypatch.setattr(T.time, "sleep", lambda _: None)
    spec = T.build("bank", notes, shown, set(), "rows", "Bed")
    results[:] = [{"new row 'Bed'"}, {"new row 'Desk'"}]
    assert me.same_effects(spec, set(), {"new row 'Bed'"}) == "" and calls == [{"piece": "Bed"}, {"piece": "Desk"}]
    results[:] = [{"new row 'Bed'"}, {"new row 'Bed'"}]  # it adds a bed whatever it is asked for
    assert "new row 'Desk'" in me.same_effects(spec, set(), {"new row 'Bed'"})
    results[:] = [set()]
    assert "the tool did not" in me.same_effects(spec, {0}, {"new row 'Bed'"})


def test_a_lookup_is_compared_by_its_answer(monkeypatch) -> None:
    me = lesson([S("double_click", "table row", "Cheque account", others=["Cheque account", "Savings"])])
    notes = T.Notes(name="show_account", description="Shows it.", inputs=[T.Input(name="account", value="Cheque account")])
    spec = T.build("bank", notes, me.shown, set(), "rows", None)
    assert spec.read_only and me.rt.only_looked(spec.model_dump())
    monkeypatch.setattr(me.rt, "reset_app", lambda app: None)
    monkeypatch.setattr(me.rt, "call_tool", lambda app, spec, args: {"result": f"rows of {args['account']}"})
    me.answer = "rows of Cheque account"
    assert me.same_effects(spec, set(), {"window 'Cheque account' opened"}) == ""
    me.answer = '[{"payee": "Ada", "amount": "12"}]'
    assert "the demonstration ended with" in me.same_effects(spec, set(), set())


def test_a_value_the_app_shows_nowhere_is_looked_up_in_its_form(monkeypatch) -> None:
    """OpenRocket draws a rocket's length and tells it to nobody: every length gave the same answer, the window's title."""
    me = lesson([S("double_click", "tree item", "Nose cone"), S("type", "text", "Length", text="12"), S("click", "push button", "OK")])
    notes = T.Notes(name="set_length", description="Sets it.", inputs=[T.Input(name="length", value="12", other="15")])
    spec = T.build("rocket", notes, me.shown, set(), "window", None)
    assert not spec.read_only and spec.tests[0].contrast is None and len(spec.tests) == 2
    form = {"length": "10", "keeps": True}

    def call(app, spec, args):  # noqa: ANN001, ANN202
        old = form["length"]
        me.rt._changes[:] = [f"Length was {old} already" if old == args["length"] else f"Length: {old} -> {args['length']} cm"]
        if form["keeps"]:
            form["length"] = args["length"] + form.get("tail", "")
        return {"result": "*rocket.ork"}
    monkeypatch.setattr(me.rt, "call_tool", call)
    monkeypatch.setattr(me.rt, "reset_app", lambda app: form.update(length="10"))
    monkeypatch.setattr(T.time, "sleep", lambda _: None)
    monkeypatch.setattr(me, "effects", set)
    assert me.same_effects(spec, set(), set()) == ""
    form["tail"] = ".0"
    assert me.same_effects(spec, set(), set()) == ""
    form["keeps"] = False  # it typed, and the app forgot
    assert "nothing the app shows says that it took {'length': '15'}" in me.same_effects(spec, set(), set())
    me.rt._changes.clear()


def test_one_more_row_of_a_name_that_was_there_is_a_new_row(monkeypatch) -> None:
    """The sample home has an armchair already: adding one was not told as a new row, and the tool was not saved."""
    def home(*names: str) -> dict:
        return {"tables": [{"columns": ["", "Name"], "rows": [["", n] for n in names]}]}
    me = lesson([])
    me.begin = home("Armchair", "Door")
    monkeypatch.setattr(me.rt, "snapshot", lambda: home("Armchair", "Door", "Armchair"))
    assert me.one_more("new row 'Armchair'") and not me.one_more("new row 'Door'") and not me.one_more("new row 'Bed'")
    assert not me.one_more("window 'Armchair' opened")


def test_a_row_is_called_by_its_first_cell(monkeypatch) -> None:
    me = lesson([])
    monkeypatch.setattr(me.rt, "_act", lambda a, wait=None: None)
    monkeypatch.setattr(me, "look", lambda: me.snap)
    monkeypatch.setattr(me, "picture", lambda: b"")
    monkeypatch.setattr(T.time, "sleep", lambda _: None)
    on_screen(me, button("Cheque account 66", role="table row", attrs={"first": "Cheque account"}),
              button("Savings 12", 2, role="table row", attrs={"first": "Savings"}),
              button("Total 4", 3, role="table row", attrs={"first": "Total"}), button("Total 9", 4, role="table row", attrs={"first": "Total"}))
    me.do("double_click", "e1")
    me.do("double_click", "e3")  # two rows begin with it: the whole name tells them apart
    assert [s.name for s in me.shown] == ["Cheque account", "Total 4"] and me.shown[0].others[:2] == ["Cheque account", "Savings"]


def test_one_of_several_links_with_the_same_name_is_told_by_its_address() -> None:
    """An admin panel has an "Add" link next to every list: the tool must open the one that was shown."""
    def link(href: str, name: str = "Add") -> dict:
        return {"role": "link", "name": name, "attrs": {"href": href}}

    def pick(href: str, *page: dict, name: str = "Add") -> str | None:
        return T._which_link(Element(id="e1", role="link", name=name, attrs={"href": href}), list(page))

    page = [link("/admin/auth/group/add/"), link("/admin/crm/customer/add/"), link("/admin/crm/customer/", "Customers")]
    assert pick("/admin/crm/customer/add/", *page) == 'a[href="/admin/crm/customer/add/"]'
    assert pick("/admin/crm/customer/", *page, name="Customers") is None  # its name is enough
    assert pick("/orders/3/edit", link("/orders/3/edit", "Edit"), link("/orders/4/edit", "Edit"), name="Edit") is None
    shown = T.Shown("click", "link", "Edit", css='a[href="/users/ada/edit"]')
    assert T._pinned(shown, {"user": "Ada"}) is None  # the page of the one that was shown, not of the one asked for
    assert T._pinned(shown, {"city": "London"}) == shown.css


def test_a_learned_tool_keeps_its_name(tmp_path) -> None:
    server = tmp_path / "bank" / "mcp_server"
    server.mkdir(parents=True)
    (server / "tool_specs.json").write_text(json.dumps({"bank_add_payee": {}, "bank_open_payee": {}}))
    R.write_recording(tmp_path / "bank", "open_payee", {"tool": "bank_open_payee", "status": "verified"})
    R.write_recording(tmp_path / "bank", "list_payees", {"tool": "bank_list_payees", "status": "failed"})
    me = T.Lesson({"name": "bank", "kind": "desktop"}, "", tmp_path)
    assert [me.free_name(n) for n in ("add_payee", "open_payee", "new")] == ["add_payee_2", "open_payee", "new"]
    assert me.free_name("bank_new") == "new"  # not bank_bank_new
    me.replace = True
    assert me.free_name("bank_add_payee") == "add_payee"
    assert R.statuses(tmp_path / "bank") == {"bank_open_payee": "verified"}


def test_a_tool_that_deletes_on_a_site_is_not_tested(monkeypatch) -> None:
    """Its test would delete the shown record again, and then another one."""
    shown = [S("click", "button", "Delete Buy milk", before="a", after="b")]
    notes = T.Notes(name="delete_task", description="Deletes a task.", inputs=[T.Input(name="title", value="Buy milk", other="Call")])
    tested: list[str] = []

    async def test(spec):  # noqa: ANN001, ANN202
        tested.append(spec.name)
        return {"one": {"passed": True, "message": ""}}

    for kind, runs in (("web", 0), ("desktop", 1)):
        me = lesson(shown, "Delete the task Buy milk")
        me.app = {"name": "todo", "kind": kind}
        for name, value in {"test": test, "result": lambda n: ("page", None), "effects": set, "same_effects": lambda *a: "",
                            "keep": lambda n, o: None, "free_name": lambda n: n}.items():
            monkeypatch.setattr(me, name, value)
        tested.clear()
        out = asyncio.run(me.learn(notes))
        assert out["ok"] and len(tested) == runs and bool(out["spec"].untested) is (kind == "web")
        assert out["spec"].destructive


def test_nightskills_own_agent_does_it(monkeypatch) -> None:
    me = lesson([], task="Open the file")
    on_screen(me, button("Open"))
    moves = [T.Move(action="click", element="e7", why="open"), T.Move(action="click", element="e1", why="open it"),
             T.Move(done=True)]
    asked: list[str] = []

    async def ask(role, system, content, schema):  # noqa: ANN001, ANN202
        asked.append(content)
        return moves.pop(0)

    def do(action, element, *_):  # noqa: ANN001, ANN202
        if element != "e1":
            raise T.TeachError("not on this screen")
        me.shown.append(S("click", "push button", "Open"))
        return "window 'File' opened"

    monkeypatch.setattr(me, "do", do)
    said: list[str] = []
    asyncio.run(T.show(me, SimpleNamespace(ask=ask), said.append))
    assert said == ["1. Click push button 'Open': open it"] and "not on this screen" in asked[1] and "'File' opened" in asked[2]
    moves[:] = [T.Move(stuck="there is no file")]
    with pytest.raises(T.TeachError, match="there is no file"):
        asyncio.run(T.show(me, SimpleNamespace(ask=ask), said.append))


def test_the_model_sees_the_picture_when_the_list_of_controls_says_nothing(monkeypatch) -> None:
    me = lesson([], task="Add a node")
    on_screen(me, button("New"))
    asked: list[tuple] = []
    blind = False

    async def ask(role, system, content, schema):  # noqa: ANN001, ANN202
        asked.append((role, content))
        if blind and role == "teacher":
            raise ValueError("this model takes no images")
        return T.Move(done=True) if len(me.shown) == 3 else T.Move(action="key", keys="Tab")

    def do(*_):  # noqa: ANN001, ANN202
        listed = len(me.shown) == 1
        me.shown.append(S("key", keys="Tab", changed=["window 'Name' opened"] if listed else [], shot=b"jpeg"))
        return "the screen is the same as before"

    monkeypatch.setattr(me, "do", do)
    asyncio.run(T.show(me, SimpleNamespace(ask=ask), lambda _m: None))
    assert [r for r, _ in asked] == ["demonstrator", "teacher", "demonstrator", "teacher"]
    assert asked[1][1][1]["type"] == "image" and "The picture shows" in asked[1][1][0]["text"] and "The picture shows" not in asked[2][1]
    me.shown.clear()
    asked.clear()
    blind = True
    asyncio.run(T.show(me, SimpleNamespace(ask=ask), lambda _m: None))
    assert [r for r, _ in asked] == ["demonstrator", "teacher", "demonstrator", "demonstrator", "demonstrator"]


def test_the_budget_stops_the_model() -> None:
    spent = T.Spent(0.1)
    spent.usd = 0.1
    with pytest.raises(T.TeachError, match="budget"):
        asyncio.run(spent.ask("teacher", "", "", T.Notes))


def test_an_address_gives_a_name_that_python_takes() -> None:
    assert R.app_name_for("http://127.0.0.1:8000/x") == "app-127-0-0-1-8000"


def test_the_first_action_does_not_load_the_learning_stack() -> None:
    """It loaded 1300 modules at the first click: a wait of seconds in front of a page that was open and ready."""
    import subprocess
    import sys

    code = ("import sys, nightskill.teach, nightskill.agents.actions; "
            "print([m for m in ('langgraph', 'langchain_core', 'sqlalchemy') if m in sys.modules])")
    assert subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip() == "[]"


def test_the_model_is_loaded_while_the_app_opens(tmp_path, monkeypatch) -> None:
    order: list[str] = []
    loaded = threading.Event()

    def start(self: object) -> str:
        assert loaded.wait(5), "the app is open and the model is not loaded"
        order.append("open")
        return ""

    async def show(*_: object, **__: object) -> None:
        order.append("show")
        raise T.TeachError("enough")

    monkeypatch.setattr(T, "app_for", lambda target: {"name": "todo", "title": "Todo", "kind": "web", "url": target})
    monkeypatch.setattr(T, "warm_up", loaded.set)
    monkeypatch.setattr(T.Lesson, "start", start)
    monkeypatch.setattr(T, "show", show)
    with pytest.raises(T.TeachError, match="enough"):
        asyncio.run(T.teach("http://x/", "Add a task", tmp_path))
    assert order == ["open", "show"]


def test_no_key_is_said_by_the_first_call_and_not_by_the_warm_up(monkeypatch) -> None:
    from nightskill.models import router

    def none(*_: object) -> None:
        raise RuntimeError("no provider")

    monkeypatch.setattr(router, "get_router", none)
    T.warm_up()


def test_your_own_agent_shows_a_task_over_mcp(tmp_path, chromium, monkeypatch) -> None:
    """The whole way on a real page: open, act with a detour, save. No model is called."""
    from fastmcp import Client
    from fastmcp.exceptions import ToolError

    from nightskill.generation.install import install
    from nightskill.models import llm

    async def no_model(*_, **__):  # noqa: ANN002, ANN003, ANN202
        raise AssertionError("no model is needed")

    monkeypatch.setattr(llm, "invoke", no_model)
    monkeypatch.setattr(T, "SAVE_WAIT", 1.0)

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *_: object) -> None:
            pass

    web = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(ROOT / "docker" / "todoapp")))
    threading.Thread(target=web.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{web.server_address[1]}/"

    def named(screen: str, name: str) -> str:
        return next(ln.split()[0] for ln in screen.splitlines() if name in ln)

    heard: list[str] = []

    async def progress(_: float, __: float | None, message: str | None) -> None:
        heard.append(message or "")

    async def go() -> str:
        async with Client(T.mcp_server(tmp_path), progress_handler=progress) as c:
            async def call(tool: str, **args: object) -> str:
                return (await c.call_tool(tool, args)).content[0].text

            with pytest.raises(ToolError, match="open_app first"):
                await call("act", action="click", why="", element="e1")
            screen = await call("open_app", app=url, task="Add a task called Buy milk and mark it as done")
            assert (await c.call_tool("see", {})).content[0].type == "image"
            screen = await call("act", action="type", element=named(screen, "'New task title'"), text="Buy milk", why="the title")
            screen = await call("act", action="click", element=named(screen, "'Add'"), why="add it")
            assert "Buy milk" in screen.split("\n")[0]
            screen = await call("act", action="click", element=named(screen, "'Active'"), why="a look at the open ones")
            screen = await call("act", action="click", element=named(screen, "'All'"), why="back to all")
            await call("act", action="click", element=named(screen, "'Mark Buy milk as done'"), why="tick it")
            with pytest.raises(ToolError, match="save_tool first"):
                await call("test_result")
            said = await call("save_tool", name="add_done_task", description="Adds a task and marks it as done.",
                              inputs=[{"name": "title", "value": "Buy milk", "other": "Call Ada"}], result="Buy milk")
            assert said.startswith("Not saved yet, testing "), said  # the client is not kept waiting
            with pytest.raises(ToolError, match="still running"):
                await call("act", action="click", why="", element="e1")
            for _ in range(200):
                if not (said := await call("test_result")).startswith("Not saved yet"):
                    break
            return said

    try:
        said = asyncio.run(go())
    finally:
        web.shutdown()
    app = next(p for p in tmp_path.iterdir() if p.is_dir())
    assert said.startswith(f"Saved {app.name.replace('-', '_')}_add_done_task: 3 of 3 tests passed"), said
    assert heard and heard[0].startswith("testing "), heard
    spec = next(iter(json.loads((app / "mcp_server" / "tool_specs.json").read_text()).values()))
    assert [s["name"] for s in spec["steps"]] == ["New task title", "Add", "Mark {title} as done", None]
    assert spec["plan"] == ["the title", "add it", "tick it"]
    skill = next((app / "skills").glob("*/SKILL.md")).read_text()
    assert "An agent did this task once" in skill and "## Plan" in skill and "in this order" in skill and ": tick it" in skill
    assert "in this order)\n\n1. Type" in skill and "memory items" not in skill
    # installed again after the task was shown again: the folder is known as nightskill's own
    for _ in range(2):
        done = install(app.name, tmp_path / "agent", outputs=tmp_path)
        assert len(done["installed"]) == 1 and not done["skipped"]
    rec = json.loads(next((app / "recordings").glob("*.json")).read_text())
    assert rec["status"] == "verified" and rec["left_out"] == [2, 3] and len(rec["events"]) == 5
    assert len(list((app / "recordings" / "add_done_task").glob("*.jpg"))) == 6
    assert R.statuses(app) == {spec["name"]: "verified"}


def test_a_window_left_open_is_closed_after_it_was_read() -> None:
    me = lesson([S("type", "text", None, text="Ada")])
    me.begin = {"windows": ["Bank"]}
    on_screen(me, button("Close", window="Bank"), button("Add", 2, window="Payees"), button("Close", 3, window="Payees"))
    me.raw["windows"] = ["Bank", "Payees"]
    leave = me.way_out()
    assert leave is not None and (leave.role, leave.name) == ("push button", "Close")
    notes = T.Notes(name="add_payee", description="Adds a payee.", inputs=[T.Input(name="payee", value="Ada")])
    spec = T.build("bank", notes, me.shown, set(), "items", "Ada", leave)
    assert [s.op for s in spec.steps] == ["type", "read", "click"] and me.rt.only_looked(spec.model_dump())
    assert T.plan_lines(spec)[-1] == "Click push button 'Close': leave the app as it was"
    me.raw["windows"] = ["Bank"]
    assert me.way_out() is None
    # a form nobody confirmed is not closed: the tool would cancel it and look as if it had worked
    for name in ("Cancel", "OK", "_Apply"):
        on_screen(me, button(name, window="New payee"), button("Close", 2, window="New payee"))
        me.raw["windows"] = ["Bank", "New payee"]
        assert me.way_out() is None


def test_a_site_that_does_not_take_the_same_thing_twice() -> None:
    from nightskill.runtime import ns_runtime as rt

    page = {"title": "Error: Add customer", "messages": ["Customer with this Email already exists."],
            "fields": {"Name": "Ada Byron", "Email": "ada@byron.example", "Status": "Lead"}}
    ada = {"name": "Ada Byron", "email": "ada@byron.example"}
    assert rt.refused_twice(json.dumps(page), ada)
    assert not rt.refused_twice(json.dumps(page), {**ada, "city": "London"})  # it did not get as far as the city
    assert not rt.refused_twice(json.dumps({**page, "messages": []}), ada)
    assert not rt.refused_twice(json.dumps({"title": "Customers", "messages": ["Added."], "rows": [ada]}), ada)
    assert not rt.refused_twice("Ada Byron", ada) and not rt.refused_twice(json.dumps(page), {})


# A CAPTCHA on a site: the solver of `learn` answers it, the person only when it cannot -------------------------------


def web_lesson(url: str = "https://shop.example/login", spent: T.Spent | None = None) -> T.Lesson:
    out = T.Lesson({"name": "shop", "kind": "web", "url": url}, "Buy a book", Path("/nowhere"))
    out.snap = Snapshot(app="shop", driver="fake", platform="web", url=url)
    out.raw = out.snap.model_dump()
    out.spent = spent
    return out


def test_a_captcha_on_a_site_is_answered_by_the_solver_of_learn(monkeypatch) -> None:
    from nightskill.agents import captcha

    me, told, asked = web_lesson(), [], []
    me.tell = told.append

    async def has(driver) -> bool:
        return True

    async def solve(driver, ctx, url="", **kw):
        asked.append((ctx.role, url))
        await kw["on_event"]("tick", {"kind": "recaptcha_checkbox"})
        return {"found": True, "solved": 1, "cost_usd": 0.004, "results": [{"status": "solved"}]}

    monkeypatch.setattr(captcha, "has_captcha", has)
    monkeypatch.setattr(captcha, "solve_page", solve)
    assert me.solve_captcha() is True
    assert asked == [("captcha", "https://shop.example/login")]
    assert "the CAPTCHA solver: tick" in told and me.captcha_tries == {"https://shop.example/login": 1}


def test_the_solver_spend_counts_in_the_budget_of_the_lesson(monkeypatch) -> None:
    from nightskill.agents import captcha

    async def has(driver) -> bool:
        return True

    async def solve(driver, ctx, url="", **kw):
        return {"found": True, "solved": 1, "cost_usd": 0.25, "results": []}

    monkeypatch.setattr(captcha, "has_captcha", has)
    monkeypatch.setattr(captcha, "solve_page", solve)
    spent = T.Spent(0.5)
    me = web_lesson(spent=spent)
    me.solve_captcha()
    assert spent.usd == pytest.approx(0.25)
    spent.usd = 0.5  # the budget is spent: the solver is not asked, and the person answers
    assert me.solve_captcha() is False and spent.usd == pytest.approx(0.5)


def test_a_page_without_a_captcha_is_not_solved(monkeypatch) -> None:
    from nightskill.agents import captcha

    async def has(driver) -> bool:
        return False

    async def solve(driver, ctx, url="", **kw):  # pragma: no cover - must not run
        raise AssertionError("the solver ran on a page with no CAPTCHA")

    monkeypatch.setattr(captcha, "has_captcha", has)
    monkeypatch.setattr(captcha, "solve_page", solve)
    assert web_lesson().solve_captcha() is False


def test_a_page_the_solver_failed_on_twice_is_left_to_the_person(monkeypatch) -> None:
    from nightskill.agents import captcha

    calls = []

    async def has(driver) -> bool:
        return True

    async def solve(driver, ctx, url="", **kw):
        calls.append(url)
        return {"found": True, "solved": 0, "cost_usd": 0.0, "results": [{"status": "failed"}]}

    monkeypatch.setattr(captcha, "has_captcha", has)
    monkeypatch.setattr(captcha, "solve_page", solve)
    me = web_lesson()
    assert [me.solve_captcha(), me.solve_captcha(), me.solve_captcha()] == [True, True, False]
    assert len(calls) == T.CAPTCHA_TRIES


def test_a_page_the_solver_got_through_does_not_count_as_a_failure(monkeypatch) -> None:
    from nightskill.agents import captcha

    there = [True]

    async def has(driver) -> bool:
        return there[0]

    async def solve(driver, ctx, url="", **kw):
        there[0] = False
        return {"found": True, "solved": 1, "cost_usd": 0.0, "results": [{"status": "solved"}]}

    monkeypatch.setattr(captcha, "has_captcha", has)
    monkeypatch.setattr(captcha, "solve_page", solve)
    me = web_lesson()
    for _ in range(4):
        there[0] = True
        assert me.solve_captcha() is True
    assert me.captcha_tries == {"https://shop.example/login": 0}


def test_a_desktop_app_has_no_captcha_solver(monkeypatch) -> None:
    from nightskill.agents import captcha

    async def has(driver) -> bool:  # pragma: no cover - must not run
        raise AssertionError("a desktop app was checked for a CAPTCHA")

    monkeypatch.setattr(captcha, "has_captcha", has)
    me = lesson([])
    me.snap = Snapshot(app="bank", driver="fake", platform="linux", url="")
    assert me.solve_captcha() is False


def test_a_solver_that_cannot_run_leaves_the_check_to_the_person(monkeypatch) -> None:
    from nightskill.agents import captcha

    async def has(driver) -> bool:
        raise RuntimeError("the browser is gone")

    monkeypatch.setattr(captcha, "has_captcha", has)
    me = web_lesson()
    told = []
    me.tell = told.append
    assert me.solve_captcha() is False
    assert any("did not run" in t for t in told)


def test_a_check_the_solver_answers_is_read_again_before_the_person_is_asked(monkeypatch) -> None:
    me = web_lesson()
    screens = [{"url": "https://shop.example/login", "human_check": "Prove your humanity", "app": "shop", "driver": "fake",
                "platform": "web"},
               {"url": "https://shop.example/login", "app": "shop", "driver": "fake", "platform": "web"}]
    monkeypatch.setattr(me.rt, "snapshot", lambda: screens.pop(0) if len(screens) > 1 else screens[0])
    monkeypatch.setattr(me, "solve_captcha", lambda: True)
    waited = []
    monkeypatch.setattr(me, "wait_for_you", lambda: waited.append(True))
    me.look()
    assert me.snap.human_check == "" and waited == []  # the screen after the solver, with no check left


def test_a_taught_tool_goes_back_to_the_page_its_lesson_began_on(monkeypatch) -> None:
    from nightskill.runtime import ns_runtime as rt

    here, launches = ["http://127.0.0.1:9/"], []  # where the site went after the first post
    monkeypatch.setattr(rt, "snapshot", lambda: {"url": here[0]})
    assert rt._elsewhere("https://board.example/submit") and not rt._elsewhere("https://board.example/")

    def launch(app: dict, force: bool = False) -> bool:
        launches.append(force)
        return False

    monkeypatch.setattr(rt, "launch", launch)
    monkeypatch.setattr(rt, "run_steps", lambda steps, params: "ok")
    monkeypatch.setattr(rt, "_look", lambda: None)
    app = {"name": "board", "kind": "web", "url": "https://board.example/submit"}
    spec = {"name": "post", "params": [], "steps": [{"op": "click", "role": "button", "name": "New"}],
            "first_page": "https://board.example/submit"}
    rt._run_tool(app, spec, {})
    assert launches == [False, True]
    here[0] = "http://127.0.0.1:9/submit"
    rt._run_tool(app, spec, {})
    rt._run_tool(app, {**spec, "first_page": None}, {})
    assert launches == [False, True, False, False]


SHEET = [Element(id="e1", role="table cell", name="A1", value="Item", actions=["click"]),
         Element(id="e2", role="table cell", name="B1", value="Price", actions=["click"])]


def test_a_cell_or_a_range_is_named_by_its_address(monkeypatch) -> None:
    me = lesson([], task="Write a table into the sheet")
    acted: list[dict] = []
    monkeypatch.setattr(me.rt, "_act", lambda a, wait=None: acted.append(a))
    monkeypatch.setattr(me, "look", lambda: me.snap)
    monkeypatch.setattr(me, "picture", lambda: b"")
    monkeypatch.setattr(T.time, "sleep", lambda _: None)
    on_screen(me, *SHEET, button("Save", 3))
    me.do("click", "a1:c5", why="choose the table")
    me.do("type", "B2:C3", text="1\t2\n3\t4", why="fill it")
    assert [(s.op, s.role, s.name) for s in me.shown] == [("click", "table cell", "A1:C5"), ("type", "table cell", "B2")]
    assert acted[0]["selector"] == {"role": "table cell", "name": "A1:C5"}
    on_screen(me, button("Save", 3))  # no sheet on the screen: B2 is the id of nothing
    assert T._in_sheet({"tool": "click", "element_id": "B2", "text": "", "keys": ""}, me.snap) is None


def test_a_typed_table_is_one_input_and_its_place_another() -> None:
    table = "Item\tPrice\nBread\t3.20"
    shown = [S("click", "table cell", "A1"), S("type", "table cell", "A1", text=table)]
    notes = T.Notes(name="write_table", description="Writes a table.", inputs=[
        T.Input(name="item", value="Bread", other="Milk"), T.Input(name="price", value="3.20", other="1.10")])
    spec = T.build("calc", notes, shown, {0}, "rows", "Bread")
    assert sorted(p.name for p in spec.params) == ["cell", "table"]
    assert (spec.steps[0].name, spec.steps[0].text) == ("{cell}", "{table}")
    other = {a.name: a.value for a in spec.tests[1].args}
    assert other == {"cell": "A3", "table": "Item two\tPrice two\nBread two\t3.20"}


def test_the_question_about_a_file_that_is_there_is_asked_only_sometimes() -> None:
    shown = [S("type", "text", "Name", text="/tmp/a.pdf"), S("click", "push button", "Export"), S("click", "push button", "Yes")]
    notes = T.Notes(name="export", description="Exports.", inputs=[T.Input(name="path", value="/tmp/a.pdf", other="/tmp/b.pdf")])
    spec = T.build("calc", notes, shown, set(), "window", None)
    assert [bool(s.optional) for s in spec.steps] == [False, False, True, False]
    asked = T.Notes(name="agree", description="Agrees.", inputs=[])  # no file: the question belongs to the task
    assert not any(s.optional for s in T.build("calc", asked, shown[1:], set(), "window", None).steps)


def test_another_file_is_in_the_same_folder() -> None:
    other = T._another(T.Input(name="path", value="/tmp/drawing.svg", other="/home/user/art/poster.svg"), [])
    assert Path(other) == Path("/tmp/poster.svg")  # the model's folder is not on this machine


def test_the_cells_chosen_last_are_the_answer() -> None:
    notes = T.Notes(name="read_range", description="Reads a range.", inputs=[T.Input(name="range", value="A1:B3", other="A1:B2")])
    spec = T.build("calc", notes, [S("click", "table cell", "A1:B3")], set(), "element", "Bread")
    assert [(s.op, s.role, s.name) for s in spec.steps] == [("read", "table cell", "{range}")]
    typed = [S("type", "table cell", "B6", text="=SUM(B2:B5)"), S("click", "table cell", "B6")]
    notes = T.Notes(name="write_formula", description="Writes a formula.", inputs=[T.Input(name="formula", value="=SUM(B2:B5)")])
    spec = T.build("calc", notes, typed, set(), "element", "95")
    assert [(s.op, s.name) for s in spec.steps] == [("type", "{cell}"), ("read", "{cell}")]


def test_what_comes_before_the_task(tmp_path) -> None:
    from nightskill.generation.specs import Param, Step, ToolSpec

    write = ToolSpec(name="calc_write", description="Writes.", params=[
        Param(name="cell", type="string", description="where"), Param(name="table", type="string", description="what")],
                     steps=[Step(op="type", role="table cell", name="{cell}", text="{table}")], returns="the sheet", tests=[])
    (tmp_path / "mcp_server").mkdir()
    (tmp_path / "mcp_server" / "tool_specs.json").write_text(json.dumps({"calc_write": write.model_dump()}))
    calls, used = T.before_it(tmp_path, ["calc_write cell=A1 table='a b=c'"])
    assert [(a.name, a.value) for a in calls[0].args] == [("cell", "A1"), ("table", "a b=c")] and list(used) == ["calc_write"]
    with pytest.raises(T.TeachError, match="has no tool 'calc_read'; it has calc_write"):
        T.before_it(tmp_path, ["calc_read"])
    with pytest.raises(T.TeachError, match="'A1' has no name"):
        T.before_it(tmp_path, ["calc_write A1"])
    assert T.before_it(tmp_path / "none", []) == ([], {})
    notes = T.Notes(name="sort", description="Sorts.", inputs=[T.Input(name="column", value="Price", other="Item")])
    spec = T.build("calc", notes, [S("click", "list item", "Price")], set(), "rows", None, None, calls)
    assert [[c.tool for c in t.setup] for t in spec.tests] == [["calc_write"], ["calc_write"]]


def test_a_value_that_only_the_picture_shows(monkeypatch) -> None:
    import io

    from PIL import Image, ImageDraw

    def screen(title: str) -> bytes:
        img = Image.new("RGB", (400, 200), "white")
        ImageDraw.Draw(img).rectangle((10, 10, 10 + 12 * len(title), 40), fill="black")
        out = io.BytesIO()
        img.save(out, format="PNG")
        return out.getvalue()

    me = lesson([])
    monkeypatch.setattr(me.rt, "call_tool", lambda *a: {"result": ""})
    monkeypatch.setattr(me.rt, "_changes", [])
    spec = SimpleNamespace(model_dump=lambda: {})
    first, second = {"title": "Spending", "range": "A1:B5"}, {"title": "Cost", "range": "A1:B4"}
    monkeypatch.setattr(me, "drawn", lambda spec, args: screen(args["title"]))
    # the title changes the picture, the range does not: only the range is not shown to have been taken
    assert "'range': 'A1:B4'" in (why := me.not_kept(spec, second, first)) and "title" not in why
    monkeypatch.setattr(me, "drawn", lambda spec, args: screen(args["title"] + args["range"][-1] * int(args["range"][-1])))
    assert me.not_kept(spec, second, first) == ""
    assert "title" in me.not_kept(spec, second)  # without the first values there is nothing to compare with


def test_a_report_without_a_close_button_is_closed_with_a_key(monkeypatch) -> None:
    me = lesson([S("click", "menu item", "Report")])
    me.begin = {"windows": ["Bank"]}
    on_screen(me, button("Print", window="Report"))
    me.raw["windows"] = ["Bank", "Report"]
    now, pressed = {"windows": ["Bank", "Report"], "window_title": "Report"}, []

    def act(a: dict, wait: float | None = None) -> None:
        pressed.append(a["keys"])
        if a["keys"] == "alt+F4":
            now.update(windows=["Bank"], window_title="Bank")
    monkeypatch.setattr(me.rt, "_act", act)
    monkeypatch.setattr(me.rt, "snapshot", lambda: dict(now))
    monkeypatch.setattr(T.time, "sleep", lambda _: None)
    leave = me.way_out()
    assert leave is not None and (leave.op, leave.keys) == ("key", "alt+F4") and pressed == ["Escape", "ctrl+w", "alt+F4"]
    pressed.clear()
    now.update(windows=["Bank", "Report"], window_title="Bank")  # the report is behind: a key would close the bank
    assert me.way_out() is None and not pressed


def test_a_tool_that_only_draws_is_proven_by_the_picture(tmp_path, monkeypatch) -> None:
    from nightskill.generation.render import render_server
    from nightskill.generation.specs import Step, TestCase, ToolSpec
    from nightskill.runtime import ns_runtime as rt

    assert rt.drew(_picture(False), _picture(True)) and not rt.drew(_picture(True), _picture(True))
    spec = ToolSpec(name="wave_silence", description="Adds silence", returns="", tests=[TestCase(args=[])], steps=[
        Step(op="click", role="push button", name="Silence"), Step(op="read", source="rows")])

    def tests() -> str:
        d = render_server({"name": "wave", "title": "Wave", "kind": "desktop", "launch": "true"}, [spec], "r1", tmp_path)
        text = (d / "tests" / "test_wave_tools.py").read_text()
        compile(text, "tests", "exec")
        return text
    assert "rt.drew(" not in tests() and "the same as before it acted, so the test" in tests()
    spec.tests[0].drawn = True
    assert "assert rt.drew(blank, rt.picture())" in tests()


def test_the_picture_is_taken_once_the_app_stands_still(monkeypatch) -> None:
    from nightskill.runtime import ns_runtime as rt

    taken = [_picture(False), _picture(True), _picture(True), _picture(False)]

    class Client:
        def __enter__(self) -> "Client":
            return self

        def __exit__(self, *a: object) -> None: ...

        def get(self, path: str) -> SimpleNamespace:
            return SimpleNamespace(content=taken.pop(0), raise_for_status=lambda: None)
    monkeypatch.setattr(rt, "_client", Client)
    monkeypatch.setattr(rt.time, "sleep", lambda _: None)
    assert rt.picture() == _picture(True) and len(taken) == 1


def test_a_row_is_called_by_the_cell_the_task_names(monkeypatch) -> None:
    """A part is picked by its number, not by its maker, who makes a hundred of them."""
    me = lesson([])
    me.task = "Choose the part P-7 for the pump"
    monkeypatch.setattr(me.rt, "_act", lambda a, wait=None: None)
    monkeypatch.setattr(me, "look", lambda: me.snap)
    monkeypatch.setattr(me, "picture", lambda: b"")
    monkeypatch.setattr(T.time, "sleep", lambda _: None)
    on_screen(me, button("Acme P-7", role="table row", attrs={"first": "Acme", "cells": "Acme\nP-7\n40"}),
              button("Bolt P-8", 2, role="table row", attrs={"first": "Bolt", "cells": "Bolt\nP-8\n60"}))
    me.do("click", "e1")
    assert me.shown[0].name == "P-7" and me.shown[0].others == ["P-7", "P-8"]


def test_a_cell_keeps_its_column_when_only_that_is_an_input() -> None:
    cell = S("click", "table row", "Order 7, Invoice")
    cell.column = "Invoice"
    notes = T.Notes(name="open_cell", description="Opens a cell.", inputs=[T.Input(name="column", value="Invoice", other="Delivery")])
    spec = T.build("shop", notes, [cell], set(), "rows", None)
    assert spec.steps[0].name == "Order 7, {column}"


def test_a_tool_opens_the_page_its_first_step_was_on() -> None:
    first = S("click", "tree item", "Pump")
    first.tabs = ["Parts"]
    notes = T.Notes(name="open_pump", description="Opens it.")
    spec = T.build("shop", notes, [first, S("click", "page tab", "Prices")], set(), "rows", None)
    assert [(s.op, s.name) for s in spec.steps] == [("click", "Parts"), ("click", "Pump"), ("click", "Prices"), ("read", None)]
    assert spec.plan[0] == "open its page"
    first.role = "page tab"
    assert len(T.build("shop", notes, [first], set(), "rows", None).steps) == 2


def test_the_column_of_a_chosen_cell_is_an_input() -> None:
    cell = S("click", "table row", "Chair, North shop", others=["Chair, North shop", "Chair, South shop", "Table, North shop"])
    cell.column = "North shop"
    spec = T.build("shop", T.Notes(name="open_price", description="Opens a price."), [cell], set(), "rows", None)
    assert spec.steps[0].name == "Chair, {shop}" and "North shop, South shop" in spec.params[0].description
    assert [[a.value for a in t.args] for t in spec.tests] == [["North shop"], ["South shop"]]


def test_the_text_a_test_looks_for_does_not_depend_on_its_place() -> None:
    piece = [T.Input(name="part", value="P-7")]
    assert T._shortest("[P-3; P-7]", piece) == "P-7"
    assert T._shortest("Pump (P-7) 3", piece) == "(P-7)"
    assert T._shortest("[P-7; P-3]", piece) == "P-7"
