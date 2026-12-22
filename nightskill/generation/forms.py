"""Tools from proven forms (agents/forms.py), written by rules, not by a model.

A form becomes one tool that sets any of its fields, each an optional argument the app was seen to keep, and all the
forms a button opens become one tool that reads the form of any row. Both are tested like every other tool before
they ship: a set tool is called, then the read tool must show the new value, which it did not show before.
"""

from __future__ import annotations

import json
import re
from typing import Any

from nightskill.agents.forms import Form, FormField, renamed_row
from nightskill.generation.specs import ArgValue, CheckCall, Param, Step, TestCase, ToolSpec, clean_name

GENERIC = {"manage", "configuration", "configure", "settings", "setting", "properties", "property", "dialog", "edit", "editor",
           "options", "option", "details", "detail", "select", "choose", "change", "the", "of", "for", "a"}
LIST_OPTIONS = 25  # a longer list of options is described by its first ones instead of sent with every request
MAX_FIELDS = 24    # arguments of one tool, in the form's own order


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def subject(form: Form) -> str:
    """What the form is about, for a tool's name: 'Nose Cone configuration' is nose_cone, 'Edit simulation' is
    simulation; a title that says nothing gives way to the row's name."""
    words = [w for w in _words(form.window) if w not in GENERIC]
    return "_".join(words[1:] if words[:1] == ["set"] else words) or "_".join(_words(form.row)) or "form"


def kind_word(forms: list[Form]) -> str:
    """The word the titles of a group's forms share ('configuration'), for the tool that reads them all."""
    if len({f.window for f in forms}) == 1:
        return subject(forms[0])
    shared = [w for w in _words(forms[0].window) if all(w in _words(f.window) for f in forms)]
    return shared[-1] if shared else "settings"


def arg_name(f: FormField, taken: set[str]) -> str:
    name = re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", f.key.lower())).strip("_")[:40].strip("_") or "value"
    if name[0].isdigit():
        name = f"n{name}"
    from keyword import iskeyword

    if iskeyword(name):
        name += "_"
    base, i = name, 2
    while name in taken:
        name, i = f"{base}_{i}", i + 1
    taken.add(name)
    return name


def _param(f: FormField, name: str) -> Param:
    if f.renames:
        return Param(name=name, type="string", optional=True, description="a new name: it is called by it afterwards")
    where = f" on the {f.tab} tab" if f.tab and not f.key.startswith(f"{f.tab}:") else ""
    label = f.label.rstrip(": ")
    if f.checked is not None:
        return Param(name=name, type="boolean", description=f"{label}{where}: on or off", optional=True)
    if f.role == "combo box":
        # A fixed list refuses any other spelling: "20 \u03bcm" for the app's "20 \u00b5m", which look the same. Such
        # options are told instead, and the driver finds the one meant.
        typed = all(o.isascii() for o in f.options)
        few = typed and 2 <= len(f.options) <= LIST_OPTIONS
        short = len(f.options) <= 12
        some = "" if few else (f", one of {', '.join(repr(o) for o in f.options)}" if short else
                               f", one of {len(f.options)} such as {', '.join(repr(o) for o in f.options[:8])}")
        return Param(name=name, type="string", description=f"{label}{where}{some}", optional=True,
                     options=list(dict.fromkeys(f.options)) if few else None)
    unit = f" in {f.unit}" if f.unit else ""
    example = f", e.g. {f.value}" if f.value else ""
    number = re.fullmatch(r"-?(0|[1-9]\d*)(\.\d+)?", (f.value or f.proven or "").strip()) is not None
    return Param(name=name, type="number" if number else "string", description=f"{label}{where}{unit}{example}", optional=True)


def _route(form: Form, row: str) -> list[Step]:
    steps = [Step(op="key", keys="Escape")]
    if form.menu:
        steps += [*(Step(op="click", role="menu", name=m) for m in form.menu[:-1]),
                  Step(op="click", role="menu item", name=form.menu[-1])]
        if not form.host:
            return steps
    steps += [Step(op="click", role="page tab", name=t) for t in form.view]
    if form.row_role and form.opener.get("op") != "double_click":
        steps.append(Step(op="click", role=form.row_role, name=row))
    if not form.opener:  # the window shows the row's fields next to its list
        return steps
    return [*steps, Step(op=form.opener.get("op", "click"), role=form.opener["role"], name=form.opener["name"] or row)]


def shown(f: FormField, value: str) -> str:
    """How the read tool's JSON shows a field that holds `value`."""
    held: Any = value == "on" if f.checked is not None else f"{value} {f.unit}".strip()
    return f"{json.dumps(f.key, ensure_ascii=False)}: {json.dumps(held, ensure_ascii=False)}"


def _group(form: Form) -> tuple:
    return tuple(form.view), form.row_role, tuple(sorted(form.opener.items())), tuple(form.menu), form.host


def read_tool(forms: list[Form], prefix: str, word: str) -> ToolSpec:
    """One tool that reads the form of any row the button opens."""
    first = forms[0]
    rows = list(dict.fromkeys(r for f in forms for r in (f.rows or [f.row]) if r))
    data = first.row_role == "table row"
    params = []
    if rows:
        params = [Param(name="item", type="string", description=(
            f"which {first.row_role.split()[0]} row: its name as the app shows it, e.g. {rows[0]!r}" if data or len(rows) < 2
            else f"which one, by its name in the app: {', '.join(rows)}, or another one of the open file"))]
    close = [Step(op="click", role="push button", name=first.cancel)] if first.cancel else [Step(op="key", keys="Escape")]
    if first.host and first.opener and first.host_cancel:
        close.append(Step(op="click", role="push button", name=first.host_cancel))
    tests = []
    for f in forms:
        known = next((x for x in f.fields if x.value and x.checked is None and x.role != "slider"), None)
        if known is not None and len(tests) < 2:
            tests.append(TestCase(args=[ArgValue(name="item", value=f.row)] if rows else [],
                                  expect_contains=shown(known, known.value)))
    tests = tests if rows else tests[:1]
    if first.sample:  # its table is what it is read for
        tests = [TestCase(args=[ArgValue(name="item", value=first.row)] if rows else [],
                          expect_contains=json.dumps(first.sample, ensure_ascii=False)), *tests][:2]
    about = f"of a row of '{first.view[-1]}'" if first.view else "of a row"
    if first.host:
        about = f"of a row of '{first.host}'"
    if first.menu and not first.host:
        parts = [t for t in first.tables if t]
        return ToolSpec(
            name=clean_name(f"read_{word}", prefix), form="read", confidence=0.95, params=params, tests=tests,
            description=f"Reads the window '{first.window}'" + (f": its tables {', '.join(parts)}" if parts else
                                                               ": its table" if first.tables else "")
                        + (" and its fields" if first.fields else "") + ", without changing anything.",
            steps=[*_route(first, ""), Step(op="read", source="form"), *close],
            returns="one JSON record: each field with its value and unit, each table as a list of its rows")
    return ToolSpec(
        name=clean_name(f"read_{word}", prefix), form="read", confidence=0.95, params=params, tests=tests,
        description=f"Reads every setting {about if rows else 'of ' + repr(first.window)} without changing it."
                    + (f" item: {', '.join(rows[:16])}." if rows and not data else ""),
        steps=[*_route(first, "{item}"), Step(op="read", source="form"), *close],
        returns="the settings as one JSON record, numbers with their unit")


def set_tool(form: Form, prefix: str, name: str, reader: str) -> ToolSpec | None:
    """One tool that sets any of the form's proven fields, None when none is proven."""
    proven = [f for f in form.fields if f.proven is not None][:MAX_FIELDS]
    if not proven:
        return None
    taken: set[str] = {"item"}
    args = {f.key: arg_name(f, taken) for f in proven}
    params = [_param(f, args[f.key]) for f in proven]
    rows = bool(form.row)
    if rows:
        params.append(Param(name="item", type="string", optional=True, default=form.row,
                            description=f"which one, by its name in the app (default {form.row!r})"))
    steps = _route(form, "{item}" if rows else "")
    for tab in ["", *form.tabs]:
        here = [f for f in proven if f.tab == tab]
        if tab and here:
            steps.append(Step(op="click", role="page tab", name=tab, when=[args[f.key] for f in here]))
        for f in here:
            arg = args[f.key]
            if f.checked is not None:
                steps.append(Step(op="click", role=f.role, name=f.label, param=arg))
            elif f.role == "combo box":
                steps.append(Step(op="select", role=f.role, name=f.label, text=f"{{{arg}}}"))
            else:
                steps += [Step(op="type", role=f.role, name=f.label, text=f"{{{arg}}}", clear=True),
                          Step(op="key", keys="Tab", when=[arg])]
    steps.append(Step(op="click", role="push button", name=form.confirm))
    if form.host and form.opener and form.host_cancel:
        steps.append(Step(op="click", role="push button", name=form.host_cancel))
    steps.append(Step(op="read", source="window"))
    tests = []
    # One test: every field was tried on the app already, so it is the tool as a whole that is checked, with a number
    # when the form has one. Each test starts the app again, which takes most of a slow app's verification.
    for f in sorted(proven, key=lambda f: (f.renames, f.checked is not None or f.role == "combo box"))[:1]:
        tests.append(TestCase(
            args=[ArgValue(name=args[f.key], value=f.proven or "")], expect_contains=None,
            check=CheckCall(tool=reader, args=[ArgValue(name="item", value=renamed_row(form, f, f.proven or "") if f.renames else form.row)]
                            if rows else [], expect_contains=shown(f, f.proven or ""))))
    what = ", ".join(f.key for f in proven[:8]) + (f" and {len(proven) - 8} more" if len(proven) > 8 else "")
    return ToolSpec(
        name=clean_name(name, prefix), form="set", confidence=0.95, params=params, steps=steps, tests=tests,
        description=f"Changes any settings of {form.row or form.window!r} in one call: {what}. Give only what should "
                    f"change. {reader} shows them all.",
        returns="the window title once the change is applied")


def form_tools(forms: list[Form], prefix: str) -> list[ToolSpec]:
    """The tools of the app's forms: per button one that reads the form of any row, per form one that sets it."""
    groups: dict[tuple, list[Form]] = {}
    for f in forms:
        if (f.fields or f.tables) and (f.row or not f.row_role):
            groups.setdefault(_group(f), []).append(f)
    out: list[ToolSpec] = []
    used: set[str] = set()

    def unique(name: str, other: str) -> str:
        name = name if clean_name(name, prefix) not in used else f"{name}_{'_'.join(_words(other))}"[:44].strip("_")
        base, i = name, 2
        while clean_name(name, prefix) in used:
            name, i = f"{base}_{i}", i + 1
        used.add(clean_name(name, prefix))
        return name

    for group in groups.values():
        if not any(x.value for f in group for x in f.fields) and not any(f.tables for f in group):
            continue
        word = kind_word(group)
        reader = read_tool(group, prefix, unique(f"read_{word}", " ".join(group[0].view))[len("read_"):])
        if not reader.tests:
            continue
        out.append(reader)
        for f in group:
            name = unique(f"set_{subject(f)}", f.row)
            if (t := set_tool(f, prefix, name, reader.name)) is not None:
                out.append(t)
    return out


def covered(tool: ToolSpec, forms: list[ToolSpec]) -> str | None:
    """The form tool that does all `tool` does, or None: a tool that opens the same form and sets some of its fields
    (one written by the model for one field) is not needed next to the one that sets them all."""
    if tool.form:
        return None
    if any(f.steps and f.steps[0].op == "navigate" for f in forms):  # a web app's (generation/webforms.py)
        from nightskill.generation.webforms import covered as web_covered

        return web_covered(tool, forms)
    acts = [(st.op, (st.role or "").lower(), (st.name or "").strip().lower()) for st in tool.steps
            if st.op not in ("read", "wait") and not (st.op == "key" and (st.keys or "").lower() in ("escape", "tab"))]
    if not any(a[0] in ("type", "select") for a in acts):
        return None
    for f in forms:
        if f.form != "set":
            continue
        row = next((p.default or "" for p in f.params if p.name == "item"), "")
        mine = {(st.op, (st.role or "").lower(), (st.name or "").replace("{item}", row).strip().lower()) for st in f.steps}
        if all(a in mine for a in acts):
            return f.name
    return None


def describe(tools: list[ToolSpec]) -> str:
    """The form tools as codegen reads them: built already, so it spends its answer on what no form does."""
    return "\n".join(f"- {t.name}({', '.join(p.name for p in t.params)}): {t.description[:240]}" for t in tools)

