"""Tools from a web app's proven lists and forms (agents/webforms.py), written by rules, not by a model.

A kind of record becomes up to four tools: list the records (searched and filtered), read one, change any of its
fields in one call, add one. Each ships only when its generated test passes, like every other tool.
"""

from __future__ import annotations

import json
import re

from nightskill.agents.forms import FormField
from nightskill.agents.webforms import PLACEHOLDER, WebForm, WebList
from nightskill.generation.forms import arg_name, shown
from nightskill.generation.specs import ArgValue, CheckCall, Param, Step, TestCase, ToolSpec, clean_name

FIXED_OPTIONS = 8  # a choice of up to this many is a fixed set (a status); a longer one is data (every customer)


def plural(word: str) -> str:
    if word.endswith("y") and word[-2:-1] not in "aeiou":
        return word[:-1] + "ies"
    return word + ("es" if re.search(r"(s|x|ch|sh)$", word) else "s")


def _param(f: FormField, name: str, optional: bool) -> Param:
    label = f.label.rstrip(":* ")
    if f.checked is not None:
        return Param(name=name, type="boolean", description=f"{label}: on or off", optional=True)
    if f.role == "combobox":
        options = [o for o in dict.fromkeys(f.options) if not PLACEHOLDER.search(o)]
        fixed = 2 <= len(options) <= FIXED_OPTIONS and all(o.isascii() for o in options)
        some = "" if fixed else f", one of the app's own choices, e.g. {', '.join(repr(o) for o in options[:4])}"
        return Param(name=name, type="string", description=f"{label}{some}", optional=optional, options=options if fixed else None)
    number = f.kind == "number" or bool(re.fullmatch(r"-?\d+(\.\d+)?", f.proven or ""))
    example = f", e.g. {f.value}" if f.value and f.kind != "email" else ""
    return Param(name=name, type="number" if number else "string", description=f"{label}{example}", optional=optional)


def _set(f: FormField, arg: str) -> Step:
    at = {"role": f.role, "name": f.label, "css": f.css or None}
    if f.checked is not None:
        return Step(op="click", param=arg, **at)
    if f.role == "combobox":
        return Step(op="select", text=f"{{{arg}}}", **at)
    return Step(op="type", text=f"{{{arg}}}", clear=True, **at)


def _search(x: WebList, text: str, when: list[str] | None = None) -> list[Step]:
    return [Step(op="type", role=x.search["role"], name=x.search["name"], css=x.search["css"] or None, text=text, clear=True),
            Step(op="key", keys="Return", when=when)]


def _open(x: WebList) -> list[Step]:
    """To the record named by `item`: by the list's search when that finds it, so any page of a long list works."""
    steps = [Step(op="navigate", text=x.path)]
    if x.search and x.finds_item:
        steps += _search(x, "{item}")
    steps.append(Step(op="click", role="link", name="{item}", record=True, text=x.row_link or None))
    return steps + ([Step(op="click", role="link", name=x.opens)] if x.opens else [])


def _item(x: WebList) -> Param:
    return Param(name="item", type="string", description=f"which {x.subject.replace('_', ' ')}: its {x.item_column.lower()} as the "
                                                         f"list shows it, e.g. {x.item!r}. When two have the same, "
                                                         "another value that only its row shows")


def _save(form: WebForm) -> Step:
    return Step(op="click", role=form.save_role, name=form.save, css=form.save_css or None)


def list_tool(x: WebList, prefix: str) -> ToolSpec:
    steps, params, tests = [Step(op="navigate", text=x.path)], [], []
    kinds = {f.key.lower(): f for f in (x.edit.fields if x.edit else []) if f.role == "combobox"}
    if x.search:
        params.append(Param(name="search", type="string", optional=True, description=f"only the ones that match this text, e.g. {x.search['text']!r}"))
        steps += _search(x, "{search}", ["search"])
        tests.append(TestCase(args=[ArgValue(name="search", value=x.search["text"])], expect_contains=json.dumps(x.search["row"] or x.item, ensure_ascii=False)))
    for f in x.filters:
        if f.name in {p.name for p in params}:
            continue
        fixed = f.name.replace("_", " ") in kinds and len(f.options) <= FIXED_OPTIONS and all(o.isascii() for o in f.options)
        params.append(Param(name=f.name, type="string", optional=True, options=f.options if fixed else None,
                            description=f"only the ones with this {f.name.replace('_', ' ')}" + ("" if fixed else f", e.g. {', '.join(repr(o) for o in f.options[:6])}")))
        steps.append(Step(op="click", role="link", name=f"{{{f.name}}}"))
        other = next((o for o in f.options if o != f.sample), None)
        tests.insert(0 if fixed else len(tests), TestCase(
            args=[ArgValue(name=f.name, value=f.sample)], expect_contains=json.dumps(f.sample_row, ensure_ascii=False),
            contrast=[ArgValue(name=f.name, value=other)] if other else None))
    steps.append(Step(op="read", source="rows"))
    if not tests:
        tests = [TestCase(args=[], expect_contains=json.dumps(x.item, ensure_ascii=False))]
    name = plural(x.subject)
    how = [p.name for p in params]
    return ToolSpec(
        name=clean_name(f"list_{name}", prefix), form="read", confidence=0.95, params=params, steps=steps, tests=tests[:2],
        description=f"Lists the {name.replace('_', ' ')} with {', '.join(c.lower() for c in x.columns[:10])}"
                    + (f", all of them or narrowed by {', '.join(how)}" if how else "") + ".",
        returns="the rows as JSON records")


def read_tool(x: WebList, prefix: str) -> ToolSpec | None:
    if x.edit is None and not x.detail:
        return None
    source, tests = "form" if x.edit else "fields", []
    if x.edit:
        known = next((f for f in x.edit.fields if f.value and f.checked is None and f.value != x.item), None) or next(
            (f for f in x.edit.fields if f.value and f.checked is None), None)
        want = shown(known, known.value) if known else ""
    else:
        want = next((v for v in x.first.values() if v and v != x.item), x.item)
    if not want:
        return None
    tests.append(TestCase(args=[ArgValue(name="item", value=x.item)], expect_contains=want))
    return ToolSpec(
        name=clean_name(f"read_{x.subject}", prefix), form="read", confidence=0.95, params=[_item(x)], tests=tests,
        steps=[*_open(x), Step(op="read", source=source)],
        description=f"Reads every field of one {x.subject.replace('_', ' ')} without changing it.",
        returns="the fields as one JSON record")


def set_tool(x: WebList, prefix: str, reader: str) -> ToolSpec | None:
    proven = [f for f in (x.edit.fields if x.edit else []) if f.proven is not None]
    if x.edit is None or not proven:
        return None
    taken = {"item"}
    args = {f.key: arg_name(f, taken) for f in proven}
    # The test changes a field that does not name the record: it is read back by its name.
    tested = next((f for f in proven if f.value != x.item and f.checked is None), None) or next(
        (f for f in proven if f.value != x.item), None)
    tests = []
    if tested is not None:
        tests = [TestCase(args=[ArgValue(name="item", value=x.item), ArgValue(name=args[tested.key], value=tested.proven or "")],
                          check=CheckCall(tool=reader, args=[ArgValue(name="item", value=x.item)],
                                          expect_contains=shown(tested, tested.proven or "")))]
    word = x.subject.replace("_", " ")
    return ToolSpec(
        name=clean_name(f"set_{x.subject}", prefix), form="set", confidence=0.95, tests=tests,
        params=[_item(x), *(_param(f, args[f.key], True) for f in proven)],
        steps=[*_open(x), *(_set(f, args[f.key]) for f in proven), _save(x.edit), Step(op="read", source="page")],
        description=f"Changes any fields of one {word} in one call: {', '.join(f.key for f in proven[:12])}. Give only what "
                    f"should change. {reader} shows them all.",
        returns="the page after saving, with the app's confirmation or its error")


def _another(f: FormField) -> str:
    """A value for the test of adding a record, other than the one proving it left in the app."""
    if f.role == "combobox" or f.kind == "number" or re.fullmatch(r"-?\d+(\.\d+)?", f.proven or ""):
        return f.proven or ""
    return re.sub(r"^Test ", "Check ", f.proven or "").replace("nightskill.test", "nightskill.check")


def add_tool(x: WebList, prefix: str, lister: ToolSpec) -> ToolSpec | None:
    form = x.create
    if form is None or not form.works:
        return None
    taken: set[str] = set()
    fields = [f for f in form.fields if f.proven is not None]
    args = {f.key: arg_name(f, taken) for f in fields}
    given = {f.key: f.required and (not f.value or bool(PLACEHOLDER.search(f.value))) for f in fields}  # a filled in one may stay
    name = next((f for f in fields if f.role == "textbox" and not f.kind and f.required), None) or next(
        (f for f in fields if f.role == "textbox" and not f.kind), None)
    if name is None:
        return None
    word = x.subject.replace("_", " ")
    return ToolSpec(
        name=clean_name(f"add_{x.subject}", prefix), form="add", confidence=0.95,
        params=[_param(f, args[f.key], not given[f.key]) for f in fields],
        steps=[Step(op="navigate", text=form.path), *(_set(f, args[f.key]) for f in fields), _save(form), Step(op="read", source="page")],
        tests=[TestCase(args=[ArgValue(name=args[f.key], value=_another(f)) for f in fields],
                        check=CheckCall(tool=lister.name, args=[], expect_contains=json.dumps(_another(name), ensure_ascii=False)))],
        description=f"Adds a new {word}: {', '.join(f.key for f in fields[:12])}.",
        returns="the page after saving, with the app's confirmation or its error")


def web_tools(lists: list[WebList], prefix: str) -> list[ToolSpec]:
    out: list[ToolSpec] = []
    names: set[str] = set()
    for x in lists:
        if x.subject in names:  # two sections with a list of the same name: told apart by their folder
            folder = [w for w in re.split(r"[/_.-]+", x.path) if w and not w.isdigit()][-2:-1]
            x.subject = "_".join([*folder, x.subject]).lower()
        names.add(x.subject)
        lister, reader = list_tool(x, prefix), read_tool(x, prefix)
        out.append(lister)
        if reader is not None:
            out.append(reader)
            if (t := set_tool(x, prefix, reader.name)) is not None:
                out.append(t)
        if (t := add_tool(x, prefix, lister)) is not None:
            out.append(t)
    return out


def covered(tool: ToolSpec, made: list[ToolSpec]) -> str | None:
    """The tool written by rules that does all `tool` does, or None: the model's change_status next to set_customer,
    which changes every field. It has to be about the same kind of record, by its name or its description."""
    if tool.form:
        return None
    sets = {(st.role, (st.name or "").strip()) for st in tool.steps if st.op in ("type", "select") and st.role and st.name}
    if not sets:
        return None
    text = f"{tool.name.replace('_', ' ')} {tool.description}".lower()
    presses = any(st.op == "click" and st.role == "button" for st in tool.steps)
    for f in made:
        word = f.name.split("_set_")[-1].split("_add_")[-1].replace("_", " ")
        mine = {(st.role, (st.name or "").strip()) for st in f.steps if st.op in ("type", "select")}
        if f.form in ("set", "add") and presses and word in text and sets <= mine and \
                (f.form == "add") == bool(re.search(r"\b(add|adds|create|creates|new)\b", text)):
            return f.name
    return None
