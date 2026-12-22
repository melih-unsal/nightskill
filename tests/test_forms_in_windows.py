"""Forms inside a window a menu opens, as HomeBank's: a list of payees with an Edit button, and a list of accounts whose
fields show next to it and apply as they are typed (the window only has a Close button). GTK's ways: a combo box named
by its value, a field with no relation to its label, a row called by its second column."""

import asyncio
import json

import pytest

from nightskill.agents import forms as F
from nightskill.agents.survey import MenuEntry
from nightskill.drivers.base import Action, ActionResult, Element, Snapshot, resolve_selector
from nightskill.generation import forms as G
from nightskill.runtime import ns_runtime as rt

DATA = {"accounts": {"Cheque": {"Start balance": "50.00", "Number": "0154"}, "Saving": {"Start balance": "9.50", "Number": ""}},
        "payees": {"EDF": {"Notes": ""}, "Netflix": {"Notes": "tv"}}}
WINDOWS = {"Accounts...": "Manage Accounts", "Payees...": "Manage Payees", "Add...": "Add transaction"}


class App:
    mark = ""  # what a row shows after its name

    def __init__(self, mark: str = "") -> None:
        self.mark = mark
        self.start()

    def start(self) -> None:
        self.data, self.stack, self.row, self.menu, self.edit = json.loads(json.dumps(DATA)), [], "", False, None
        self.log: list[str] = []

    @property
    def rows(self):
        return self.data["accounts" if "Manage Accounts" in self.stack else "payees"]

    def elements(self) -> list[Element]:
        out: list[Element] = []

        def add(role, name, window, value=None, states=(), path="", **attrs):
            out.append(Element(id=f"e{len(out)}", role=role, name=name, value=value, states=list(states), bbox=(1, 1, 9, 9),
                               actions=["click"], path=path or f"{window}/{role}/{name}", window=window, attrs=attrs))
        add("menu", "Manage", "Bank", path="0.0")
        if self.menu:
            for i, m in enumerate(WINDOWS):
                add("menu item", m, "Bank", path=f"0.0.{i}")
        off = [] if self.row else ["insensitive"]
        for w in self.stack:
            if w.startswith("Manage"):
                for i, r in enumerate(self.rows):
                    add("table row", f"{i + 1} {r}{self.mark}", w, first=r + self.mark)
                if w == "Manage Accounts":
                    for k in ("Start balance", "Number"):
                        add("spin button" if k == "Start balance" else "text", k, w, states=off,
                            value=self.rows[self.row][k] if self.row else "0.00" if k == "Start balance" else None)
                else:
                    add("push button", "Edit", w, states=off)
                    add("push button", "Remove", w, states=off)
                add("push button", "Close", w)
            elif w == "Edit Payee":
                add("text", "Name", w, value=self.row)
                add("text", "Notes", w, value=self.edit["Notes"])
                add("push button", "Cancel", w)
                add("push button", "OK", w)
            else:
                add("spin button", "Amount", w, value="0.00")
                add("push button", "Close", w)
        return out

    def snap(self) -> Snapshot:
        windows = ["Bank", *self.stack]
        return Snapshot(app="bank", driver="fake", window_title=windows[-1], windows=windows, elements=self.elements())

    def act(self, a: dict) -> dict:
        sel = a.get("selector") or {}
        self.log.append(f"{a['kind']} {sel.get('name') or a.get('keys')}")
        if a["kind"] == "key":
            self.menu = self.menu and a["keys"] != "Escape"
            return {"ok": True}
        front = self.snap().window_title
        shown = self.elements()
        el = resolve_selector([e for e in shown if e.window == front], sel) or resolve_selector(shown, sel)
        if el is None or "insensitive" in el.states:
            return {"ok": False, "error": "element not found in the current screen"}
        n = el.name
        if a["kind"] == "type":
            target = self.edit if front == "Edit Payee" else self.rows[self.row]
            target[n] = a["text"]
        elif el.role == "menu":
            self.menu = True
        elif el.role == "menu item":
            self.stack, self.menu, self.row = [WINDOWS[n]], False, ""
        elif el.role == "table row":
            self.row = el.attrs["first"].removesuffix(self.mark)
        elif n == "Edit":
            self.edit = dict(self.rows[self.row])
            self.stack.append("Edit Payee")
        elif n in ("OK", "Cancel", "Close"):
            if n == "OK":
                rows = self.rows
                rows.pop(self.row)
                rows[self.edit.get("Name", self.row)] = {"Notes": self.edit["Notes"]}
            self.stack.pop()
        return {"ok": True}


class Driver:
    def __init__(self, app: App) -> None:
        self.app = app

    async def snapshot(self):
        return self.app.snap()

    async def act(self, action: Action):
        r = self.app.act(action.model_dump())
        return ActionResult(ok=r["ok"], error=r.get("error"))


@pytest.fixture
def learned(monkeypatch):
    return learn(monkeypatch, App())


def learn(monkeypatch, app):
    real = asyncio.sleep
    monkeypatch.setattr(F.asyncio, "sleep", lambda s: real(0))
    monkeypatch.setattr("nightskill.agents.survey.SETTLE_S", 0.0)
    monkeypatch.setattr("nightskill.agents.survey.MENU_WAIT_S", 0.0)
    monkeypatch.setattr(F, "OPEN_WAIT_S", 0.0)

    async def relaunch():
        app.start()
        return app.snap()

    async def go():
        menus = [MenuEntry(route=["Manage", m], role="menu item") for m in ("Accounts...", "Payees...", "Add...")]
        forms = await F.discover_menus(Driver(app), menus, relaunch=relaunch)
        assert app.data == DATA and app.stack == [] and "click Remove" not in app.log
        await relaunch()
        await F.prove(Driver(app), forms, relaunch=relaunch)
        return forms
    return app, asyncio.run(go())


def test_the_rows_of_a_window_a_menu_opens_have_their_forms_found_and_proven(learned):
    _, forms = learned
    got = [(f.host, f.window, f.rows, f.opener.get("name"), {x.key: x.proven for x in f.fields if x.proven}) for f in forms if f.host]
    assert got == [
        ("Manage Accounts", "Manage Accounts", ["Cheque", "Saving"], None, {"Start balance": "60.00", "Number": "0155"}),
        ("Manage Payees", "Edit Payee", ["EDF", "Netflix"], "Edit", {"Name": "EDF 2", "Notes": "Test 2"})]
    assert not any(f.window == "Add transaction" for f in forms)  # it makes something: a task, not settings


def test_their_tools_open_the_window_pick_the_row_and_close_everything_again(learned, monkeypatch):
    app, forms = learned
    tools = {t.name: t for t in G.form_tools(forms, "bank")}
    assert {"bank_set_accounts", "bank_set_payee"} <= set(tools)
    number = next(p for p in tools["bank_set_accounts"].params if p.name == "number")
    assert number.type == "string"  # 0154 is no number: it would lose its zero
    monkeypatch.setenv("NIGHTSKILL_READ_SETTLE", "0")
    monkeypatch.setenv("NIGHTSKILL_STEP_DELAY", "0")
    monkeypatch.setattr(rt.time, "sleep", lambda s: None)
    monkeypatch.setattr(rt, "snapshot", lambda: json.loads(app.snap().model_dump_json()))

    def act(action, wait=None):
        r = app.act(action)
        if not r["ok"]:
            raise rt.ToolError(r["error"])
        return r
    monkeypatch.setattr(rt, "_act", act)

    def call(tool, /, **params):
        spec = tools[tool].model_dump()
        params = {**{p["name"]: p["default"] for p in spec["params"] if p["default"] is not None}, **params}
        out = rt.run_steps(rt.chosen(spec, rt.prepared(spec), params), params)
        assert app.stack == [], (tool, app.stack)
        return out
    app.start()
    call("bank_set_accounts", item="Saving", start_balance=12)
    assert app.data["accounts"]["Saving"]["Start balance"] == "12" and app.data["accounts"]["Cheque"] == DATA["accounts"]["Cheque"]
    call("bank_set_payee", item="Netflix", notes="films")
    assert app.data["payees"]["Netflix"]["Notes"] == "films"
    call("bank_set_payee", item="EDF", name="Power")
    assert set(app.data["payees"]) == {"Netflix", "Power"}
    reader = next(c.check.tool for t in tools.values() if t.name == "bank_set_payee" for c in t.tests)
    assert json.loads(call(reader, item="Netflix"))["Notes"] == "films"


def test_gtk_names_and_options_are_read_from_the_label_and_the_closed_menu(monkeypatch):
    import sys
    import types

    from nightskill.drivers import atspi

    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(DESKTOP_COORDS=0, STATE_SHOWING="showing"))

    class Acc:
        def __init__(self, role, name="", box=(0, 0, 0, 0), kids=()):
            self.role, self.name, self.box, self.kids, self.parent = role, name, box, list(kids), None
            for k in self.kids:
                k.parent = self

        childCount = property(lambda self: len(self.kids))

        def getRoleName(self):
            return self.role

        def getChildAtIndex(self, i):
            return self.kids[i]

        def queryText(self):
            raise NotImplementedError

        def queryComponent(self):
            x, y, w, h = self.box
            return types.SimpleNamespace(getExtents=lambda c: types.SimpleNamespace(x=x, y=y, width=w, height=h))
    name, notes = Acc("text", box=(465, 238, 230, 32)), Acc("text", box=(466, 279, 230, 46))
    Acc("panel", kids=[Acc("scroll pane", box=(465, 278, 232, 48), kids=[notes]), Acc("label", "Notes:", (400, 278, 53, 17)), name, Acc("label", "Name:", (400, 246, 53, 17)),
                       Acc("label", "Default Fill", (380, 350, 90, 17))])
    assert atspi._label_left(name) == "Name" and atspi._label_left(notes) == "Notes"
    combo = Acc("combo box", "Bank", kids=[Acc("menu", kids=[Acc("menu item", "(no type)"), Acc("separator"), Acc("menu item", "Bank")])])
    assert atspi._menu_options(combo) == ["(no type)", "Bank"] and atspi._combo_options(combo) == []
    assert atspi._cell_text(Acc("table cell", kids=[Acc("table cell", "Cheque account"), Acc("table cell")])) == "Cheque account"
    row = Element(id="e1", role="table row", name="1 Cheque account", actions=["click"], attrs={"first": "Cheque account"})
    assert resolve_selector([row], {"role": "table row", "name": "cheque account"}) is row


def test_a_row_that_shows_more_than_its_name_can_be_renamed(monkeypatch):
    _, forms = learn(monkeypatch, App(mark=" [-]"))  # "Alimony [-]" is the category Alimony
    payee = next(f for f in forms if f.window == "Edit Payee")
    assert payee.row == "EDF [-]" and {x.key: x.proven for x in payee.fields} == {"Name": "EDF 2", "Notes": "Test 2"}


def test_a_ticked_menu_entry_is_a_switch_not_a_window():
    menus = [MenuEntry(route=["View", "Toolbar"], role="check menu item"), MenuEntry(route=["View", "Sort by"], role="radio menu item"),
             MenuEntry(route=["Tools", "Analysis"], role="menu item"), MenuEntry(route=["Manage", "Payees..."], role="menu item")]
    assert [m.path for m in F.window_entries(menus)] == ["Manage > Payees...", "Tools > Analysis"]


def test_a_name_in_two_windows_is_the_one_in_the_window_in_front():
    from nightskill.drivers.atspi import LinuxAtspiDriver

    def row(id_, name, window, first):
        return Element(id=id_, role="table row", name=name, window=window, actions=["click"], attrs={"first": first})
    behind = row("e1", "+10 03/10/23", "Bank", "Allianz")  # a scheduled payment to Allianz
    front, only = row("e2", "1 Allianz", "Manage Payees", "Allianz"), row("e3", "+10 04/10/23", "Bank", "EDF")
    d = LinuxAtspiDriver()
    d._last, d._front = [(behind, None), (front, None), (only, None)], "Manage Payees"
    assert d._find({"role": "table row", "name": "Allianz"}) is front
    assert d._find({"role": "table row", "name": "EDF"}) is only  # nothing in front has the name


def test_the_check_of_a_rename_looks_for_the_new_name(monkeypatch):
    _, forms = learn(monkeypatch, App(mark=" [-]"))
    payee = next(f for f in forms if f.window == "Edit Payee")
    payee.fields = [f for f in payee.fields if f.renames]
    tool = next(t for t in G.form_tools(forms, "bank") if t.name == "bank_set_payee")
    assert [(a.name, a.value) for a in tool.tests[0].check.args] == [("item", "EDF 2 [-]")]


def test_a_row_out_of_sight_behind_is_not_taken_while_its_window_opens(monkeypatch):
    from nightskill.drivers import atspi

    behind = Element(id="e1", role="table row", name="+10 03/10/23", window="Bank", attrs={"first": "Allianz"})
    asked = Element(id="e2", role="table row", name="Allianz", window="Manage Payees", bbox=(1, 1, 9, 9), attrs={"first": "Allianz"})
    d = atspi.LinuxAtspiDriver()
    d._last, d._last_ts, d._front = [(behind, None)], atspi.time.time(), "Bank"

    def opened():
        d._last, d._front = [(behind, None), (asked, None)], "Manage Payees"
    monkeypatch.setattr(d, "_snapshot_sync", opened)
    monkeypatch.setattr(atspi.time, "sleep", lambda s: None)
    assert d._resolve(Action(kind="click", selector={"role": "table row", "name": "Allianz"}))[0] is asked
