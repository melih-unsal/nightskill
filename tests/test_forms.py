"""Forms behind the rows of an app: found, proven field by field and turned into tools, without a model call.

The app is a small one with the traits of OpenRocket that hid its forms from the app graph: one Edit button for every
row of a tree, forms with tabs, two fields of one name, a field that depends on another, one that names the row."""

import asyncio
import json
import types

import pytest

from nightskill.agents import forms as F
from nightskill.drivers.base import Action, ActionResult, Element, Snapshot
from nightskill.generation import forms as G
from nightskill.generation.specs import signature
from nightskill.runtime import ns_runtime as rt

SHAPES = ["Conical", "Ogive"]


def _parts():
    return {
        "Nose cone": {"window": "Nose Cone configuration", "tabs": {
            "": [["text", "Component name", "Nose cone", ""]],
            "General": [["combo box", "Shape", "Ogive", ""], ["spin button", "Length", "10", "cm"],
                        ["check box", "Filled", False, ""], ["spin button", "Automatic size", "3", "cm"]],
            "Shoulder": [["spin button", "Length", "2.50", "cm"]]}},
        "Body tube": {"window": "Body Tube configuration", "tabs": {
            "General": [["spin button", "Length", "30", "cm"]]}},
    }


class App:
    """The app: its main window with a tree and an Edit button, and one form at a time."""

    def __init__(self) -> None:
        self.log: list[str] = []
        self.start()

    def start(self) -> None:
        self.saved, self.row, self.form, self.tab, self.asks, self.tooltip = _parts(), "", None, "", False, False

    def _cells(self):
        tabs = self.form["tabs"]
        return [(t, c) for t in ("", self.tab) for c in tabs.get(t, [])]

    def elements(self) -> list[dict]:
        out = []

        def add(role, name, window, value=None, states=(), path="", attrs=None):
            out.append(Element(id=f"e{len(out)}", role=role, name=name, value=value, states=list(states), bbox=(1, 1, 9, 9),
                               actions=["click"], path=path or f"{window}/{role}/{name}", window=window, attrs=attrs or {}))
        for r in self.saved:
            add("tree item", r, "Rocket", states=["selected"] if r == self.row else [])
        for b in ("Edit", "Delete", "New part"):
            add("push button", b, "Rocket", states=[] if self.row else ["insensitive"])
        if self.form:
            w = self.form["window"]
            for t in [t for t in self.form["tabs"] if t]:
                add("page tab", t, w, states=["selected"] if t == self.tab else [])
            for t, (role, name, value, unit) in self._cells():
                attrs = {"unit": unit} if unit else {}
                if role == "combo box":
                    attrs["options"] = " | ".join(SHAPES)
                add(role, name, w, value=None if isinstance(value, bool) else value, attrs=attrs, path=f"{w}/{t}/{name}",
                    states=["checked"] if value is True else [])
            add("push button", "Cancel", w)
            if self.tab != "Shoulder" or self.changed:  # the last tab shows other buttons until something is set
                add("push button", "OK", w)
        if self.asks:
            for b in ("Yes", "No"):
                add("push button", b, "Discard changes?")
        return out

    def snap(self) -> Snapshot:
        windows = ["Rocket"] + ([self.form["window"]] if self.form else []) + (["Discard changes?"] if self.asks else [])
        # A tooltip that stays behind once a form was open: a window without a title.
        self.tooltip = self.tooltip or bool(self.form)
        return Snapshot(app="rocket", driver="fake", window_title=windows[-1], elements=self.elements(),
                        windows=[*windows, *([""] if self.tooltip else [])])

    def act(self, a: dict) -> dict:
        kind, sel = a["kind"], a.get("selector") or {}
        self.log.append(f"{kind} {sel.get('name') or a.get('keys')}")
        if kind == "key":
            return {"ok": True}
        shown = self.elements()
        el = next((e for e in shown if e.role == sel["role"] and e.name.lower() == sel["name"].lower()
                   and e.window == self.snap().window_title), None) or next(
            (e for e in shown if e.role == sel["role"] and e.name.lower() == sel["name"].lower()), None)
        if el is None:
            return {"ok": False, "error": "element not found in the current screen"}
        name = el.name
        if kind in ("type", "select") or el.role == "check box":
            cell = next(c for _, c in self._cells() if c[1] == name)
            cell[2] = (not cell[2]) if el.role == "check box" else a["text"]
            self.changed = True
        elif el.role == "tree item":
            self.row = name
        elif el.role == "page tab":
            self.tab = name
        elif name == "Edit":
            self.form = json.loads(json.dumps(self.saved[self.row]))
            self.tab, self.changed = next(t for t in self.form["tabs"] if t), False
        elif name == "Cancel":
            self.asks = self.changed
            if not self.changed:
                self.form = None
        elif name == "Yes":
            self.asks, self.form = False, None
        elif name == "OK":
            for t in self.form["tabs"].values():
                for c in t:
                    if c[1] == "Automatic size":
                        c[2] = "3"  # the app works this one out itself
                    if c[1] == "Length" and c[2].replace(".", "").isdigit() and "." in c[2]:
                        c[2] = str(float(c[2]))  # 3.00 is shown as 3.0
            self.saved[self.row], self.form = self.form, None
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
def app(monkeypatch):
    a = App()
    real = asyncio.sleep
    monkeypatch.setattr(F.asyncio, "sleep", lambda s: real(0))
    monkeypatch.setattr(F, "OPEN_WAIT_S", 0.0)
    return a


def _learn(app: App, rules=()):
    async def relaunch():
        app.start()
        return app.snap()

    async def go():
        driver = Driver(app)
        forms = await F.discover(driver, relaunch=relaunch, rules=list(rules))
        assert app.saved == _parts()  # finding them changed nothing
        await relaunch()
        await F.prove(driver, forms, relaunch=relaunch)
        return forms
    return asyncio.run(go())


def test_every_row_s_form_is_found_and_only_fields_it_keeps_are_proven(app):
    forms = _learn(app)
    assert [(f.row, f.window, f.tabs) for f in forms] == [
        ("Nose cone", "Nose Cone configuration", ["General", "Shoulder"]), ("Body tube", "Body Tube configuration", ["General"])]
    fields = {f.key: f for f in forms[0].fields}
    assert fields["Shoulder: Length"].label == "Length" and fields["Shoulder: Length"].tab == "Shoulder"
    assert {k: f.proven for k, f in fields.items()} == {
        "Component name": None, "Shape": "Conical", "Length": "11", "Filled": "on", "Automatic size": None,
        "Shoulder: Length": "3.0"}
    assert "names the row" in fields["Component name"].why and "did not keep" in fields["Automatic size"].why
    # Only what opens and confirms a form was pressed, never what adds or removes a part.
    assert not {"click Delete", "click New part"} & set(app.log)


def test_a_rule_of_the_goal_keeps_a_button_closed(app):
    assert _learn(app, ['Never press "Edit"']) == []


def test_a_form_becomes_one_tool_with_an_optional_argument_per_proven_field_and_the_tools_work(app, monkeypatch):
    tools = {t.name: t for t in G.form_tools(_learn(app), "rocket")}
    assert list(tools) == ["rocket_read_configuration", "rocket_set_nose_cone", "rocket_set_body_tube"]
    nose = tools["rocket_set_nose_cone"]
    assert {p.name: (p.type, p.optional, p.default) for p in signature(nose)} == {
        "shape": ("string", True, None), "length": ("number", True, None), "filled": ("boolean", True, None),
        "shoulder_length": ("number", True, None), "item": ("string", True, "Nose cone")}
    assert next(p for p in nose.params if p.name == "shape").options == SHAPES
    assert "cm" in next(p for p in nose.params if p.name == "length").description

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

    def call(name, **params):
        spec = tools[name].model_dump()
        params = {**{p["name"]: p["default"] for p in spec["params"] if p["default"] is not None}, **params}
        return rt.run_steps(rt.chosen(spec, rt.prepared(spec), params), params)

    app.start()
    for t in tools.values():  # every test the generated suite would run passes, and shows an effect
        for case in t.tests:
            app.start()
            args = {a.name: (a.value == "on" if t.form == "set" and a.value in ("on", "off") else a.value) for a in case.args}
            if case.check:
                want, item = case.check.expect_contains, {a.name: a.value for a in case.check.args}
                assert want not in call(case.check.tool, **item)
                call(t.name, **args)
                assert want in call(case.check.tool, **item), (t.name, args)
            else:
                assert case.expect_contains in call(t.name, **args)
            assert app.form is None  # no tool leaves its form open
    app.start()
    app.log.clear()
    call("rocket_set_nose_cone", length=5)
    assert "click Shoulder" not in app.log and "select Shape" not in app.log  # what was not asked for is not touched
    call("rocket_set_nose_cone", filled=True, shoulder_length=4)
    call("rocket_set_nose_cone", filled=True)  # already on: it stays on
    assert json.loads(call("rocket_read_configuration", item="Nose cone")) == {
        "Component name": "Nose cone", "Shape": "Ogive", "Length": "5 cm", "Filled": True, "Automatic size": "3 cm",
        "Shoulder: Length": "4 cm"}
    with pytest.raises(rt.ToolError, match="give at least one of"):
        call("rocket_set_nose_cone")


def test_a_task_a_proven_form_does_needs_no_group(app):
    forms = _learn(app)
    for task in ("change the body tube length", "change the nose cone shape or length", "read the nose cone length"):
        assert F.covers_task(forms, task), task
    for task in ("add a body tube", "run all flight simulations", "change the motor", "export the body tube length",
                 "change the body tube color"):
        assert not F.covers_task(forms, task), task
    assert "Nose Cone configuration of 'Nose cone': Shape, Length" in F.text(forms)


def test_a_model_s_tool_for_one_field_gives_way_to_the_form_s_tool(app):
    from nightskill.generation.specs import Param, Step, ToolSpec

    tools = G.form_tools(_learn(app), "rocket")

    def tool(field, *more):
        return ToolSpec(name="rocket_set_length", description="", returns="", params=[Param(name="x", type="number", description="")],
                        steps=[Step(op="click", role="tree item", name="Nose cone"), Step(op="click", role="push button", name="Edit"),
                               Step(op="type", role="spin button", name=field, text="{x}"), *more,
                               Step(op="click", role="push button", name="OK"), Step(op="read", source="window")])
    assert G.covered(tool("Length"), tools) == "rocket_set_nose_cone"
    assert G.covered(tool("Mass"), tools) is None
    assert G.covered(tool("Length", Step(op="click", role="push button", name="Export")), tools) is None


def test_a_server_of_form_tools_takes_optional_arguments(app, tmp_path, monkeypatch):
    from nightskill.generation import render as R

    tools = G.form_tools(_learn(app), "rocket")
    d = R.render_server({"name": "rocket", "title": "Rocket", "kind": "desktop", "launch": "true"}, tools, "r1", tmp_path)
    text = (d / "server.py").read_text()
    assert "length: float | None = None" in text and "item: str = 'Nose cone'" in text
    assert "shape: Literal['Conical', 'Ogive'] | None = None" in text
    compile(text, "server.py", "exec")
    compile(next((d / "tests").glob("test_rocket*.py")).read_text(), "t.py", "exec")
    assert all(tools[1].model_dump()["read_only"] is False and not t.destructive for t in tools)


def test_a_unit_is_the_short_label_right_after_a_field():
    from nightskill.drivers import atspi

    class Acc(types.SimpleNamespace):
        def getRoleName(self):
            return self.role

        def getIndexInParent(self):
            return self.parent.kids.index(self)

    def unit(role, name):
        panel = types.SimpleNamespace()
        field, after = Acc(role="spin button", name="Length", parent=panel), Acc(role=role, name=name, parent=panel)
        panel.kids = [field, after]
        panel.childCount, panel.getChildAtIndex = 2, lambda i: panel.kids[i]
        return atspi._unit_after(field)
    assert unit("label", "cm") == "cm" and unit("label", "m/s") == "m/s" and unit("label", "\u00b0") == "\u00b0"
    assert unit("label", "Width:") == "" and unit("push button", "OK") == "" and unit("label", "12") == ""


def test_a_run_that_was_stopped_goes_on_with_the_forms_not_tried_yet(app, tmp_path):
    kept = F.Progress(tmp_path / "run" / "forms.json")
    assert kept.load() == ([], False)

    async def relaunch():
        app.start()
        return app.snap()

    class Killed(Exception):
        pass

    async def first():
        driver = Driver(app)
        forms = await F.discover(driver, relaunch=relaunch)
        kept.save(forms)

        def save(fs):
            kept.save(fs)
            raise Killed
        await relaunch()
        await F.prove(driver, forms, relaunch=relaunch, save=save)
    with pytest.raises(Killed):
        asyncio.run(first())
    forms, found = kept.load()
    assert found and [f.tried for f in forms] == [True, False]
    app.start()
    app.log.clear()
    assert asyncio.run(F.prove(Driver(app), forms, relaunch=relaunch, save=kept.save)) == 5
    assert "click Nose cone" not in app.log and "click Body tube" in app.log
    (tmp_path / "run" / "forms.json").write_text("{")
    assert kept.load() == ([], False)  # cut off while it was written: found again


def test_options_that_cannot_be_typed_are_told_not_enforced():
    def param(*options):
        return G._param(F.FormField(key="Finish", label="Finish", role="combo box", options=list(options)), "finish")
    assert param("Rough", "Smooth").options == ["Rough", "Smooth"]
    micro = param("Rough (500 \u00b5m)", "Smooth (20 \u00b5m)")
    assert micro.options is None and "'Smooth (20 \u00b5m)'" in micro.description


class ToolbarApp(App):
    """Sweet Home 3D's trait: "Edit preferences" in the toolbar works for no row and shows every row the same form, and
    a row's own form opens with a double click."""

    PREFERENCES = {"window": "Preferences", "tabs": {"General": [["combo box", "Unit", "Ogive", ""]]}}

    def elements(self):
        out = super().elements()
        for e in out:
            if e.name == "Edit":
                e.name, e.states = "Edit preferences", []
        return out

    def act(self, a):
        name = (a.get("selector") or {}).get("name")
        if name == "Edit preferences" or a["kind"] == "double_click":
            self.log.append(f"{a['kind']} {name}")
            self.row = self.row if name == "Edit preferences" else name
            self.form = json.loads(json.dumps(self.PREFERENCES if name == "Edit preferences" else self.saved[name]))
            self.tab, self.changed = next(t for t in self.form["tabs"] if t), False
            return {"ok": True}
        return super().act(a)


def test_a_button_that_is_the_app_s_is_not_taken_for_a_row_s(app):
    a = ToolbarApp()

    async def relaunch():
        a.start()
        return a.snap()
    forms = asyncio.run(F.discover(Driver(a), relaunch=relaunch))
    assert [(f.window, f.row, f.opener["op"]) for f in forms] == [
        ("Preferences", "", "click"), ("Nose Cone configuration", "Nose cone", "double_click"),
        ("Body Tube configuration", "Body tube", "double_click")]
    # The app's language, units and fonts are never tried: with another language no control has its name any more.
    asyncio.run(F.prove(Driver(a), forms, relaunch=relaunch))
    assert [f.proven for f in forms[0].fields] == [None] and "whole app" in forms[0].fields[0].why
