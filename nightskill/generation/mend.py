"""Corrections of a tool that failed its test, made without a model. The failure says exactly what is missing: a file window that
waits for a name, a question that waits for a yes. Each corrected tool is tested again on the app like any other."""

from __future__ import annotations

import re

from nightskill import samples
from nightskill.generation.specs import ArgValue, Param, Step, ToolSpec

WAITS = re.compile(r"the window (?:'([^']+)'|\"([^\"]+)\") is still open(?:, with the buttons ((?:'[^']+'(?:, )?)+))?"
                   r"(?:,? (?:and|with) the fields ((?:'[^']+'(?: \([^)]*\))?(?:, )?)+))?")
SAVES = re.compile(r"_?(save|export|ok|write)\b", re.I)
NAME_FIELD = re.compile(r"\s*_?(file ?name|name|location|path)\s*:?\s*$", re.I)
WRITES = re.compile(r"\b(export|save|write|download)", re.I)
REMOVES = re.compile(r"\b(delete|remove|clear|erase|discard)", re.I)
YES = re.compile(r"_?(yes|ok|delete|remove|discard|clear|erase)\b", re.I)
NO = re.compile(r"_?(no|cancel|keep)\b", re.I)
ENDINGS = ("pdf", "html", "csv", "xml", "txt", "png", "jpg", "svg", "json", "ods", "odt", "md", "rtf", "xlsx", "docx", "zip", "gif",
           "bmp", "tiff", "eps", "ps")


def quoted(text: str | None) -> list[str]:
    return re.findall(r"'([^']+)'", text or "")


def waits_for_a_file(failure: str) -> bool:
    m = WAITS.search(failure or "")
    return bool(m and m[4] and any(NAME_FIELD.match(f) for f in quoted(m[4])))


def ending(spec: ToolSpec, window: str, suggested: str) -> str:
    """The ending of the file a tool writes: of the name the window suggests, else the kind the tool or the window names."""
    if m := re.search(r"\.[A-Za-z][A-Za-z0-9]{1,7}$", suggested.strip()):
        return m.group().lower()
    words = re.findall(r"[a-z]+", f"{spec.name} {spec.description} {window}".lower())
    kind = next((w for w in ("text" in words and "txt" or "", *words) if w in ENDINGS), "")
    return f".{kind}" if kind else ""


def name_the_file(spec: ToolSpec, failure: str) -> bool:
    """A tool that saves or exports and stopped at the window that asks for the name: it gets the full path as an argument, types
    it and presses the button. The runtime checks that the file is there and new, and says so: that is what the test expects."""
    m = WAITS.search(failure or "")
    if not m or not m[4] or not WRITES.search(f"{spec.name.replace('_', ' ')} {spec.description}") or not spec.tests:
        return False
    button = next((b for b in quoted(m[3]) if SAVES.match(b)), None)
    fields = re.findall(r"'([^']+)'(?: \(([^)]*)\))?", m[4])
    field = next(((n, v) for n, v in fields if NAME_FIELD.match(n)), None)
    if not button or not field or any(st.op == "type" and st.name == field[0] for st in spec.steps):
        return False
    param = "file_path" if not any(p.name == "file_path" for p in spec.params) else "save_to"
    path = str(samples.samples_dir() / f"result{ending(spec, m[1] or m[2] or '', field[1])}")
    last = max((n for n, st in enumerate(spec.steps) if st.op != "read"), default=-1)
    spec.steps[last + 1:last + 1] = [Step(op="type", role="text", name=field[0], text=f"{{{param}}}", clear=True),
                                     Step(op="click", role="push button", name=button)]
    spec.params.append(Param(name=param, type="string", description="The full path of the file to write, such as " + path))
    for case in spec.tests:
        case.args.append(ArgValue(name=param, value=path))
        case.expect_contains, case.expect_equals, case.check, case.drawn = f"Saved {path}", None, None, False
    return True


def say_yes(spec: ToolSpec, failure: str) -> bool:
    """A tool that deletes something, and the app asks whether to delete it: the call said so, and the question is answered yes."""
    m = re.search(r"the app answered with a message, (.*?)with one of its buttons, ((?:'[^']+'(?:,? or |, )?)+)", failure or "", re.S)
    if not m or not (REMOVES.search(spec.name.replace("_", " ")) and REMOVES.search(m[1])):
        return False
    buttons = quoted(m[2])
    yes = [b for b in buttons if YES.match(b)]
    if len(buttons) > 3 or len(yes) != 1 or not any(NO.match(b) for b in buttons) or any(st.name == yes[0] for st in spec.steps):
        return False
    last = max((n for n, st in enumerate(spec.steps) if st.op != "read"), default=-1)
    spec.steps.insert(last + 1, Step(op="click", role="push button", name=yes[0], optional=True))
    return True


def on_or_off(spec: ToolSpec, failure: str) -> bool:
    """A tool that turns on what is on when the app starts ("Hide passwords") does nothing its test could see. It gets an argument,
    on or off, and is tested with the one that changes something and then with the other."""
    marks = [st for st in spec.steps if st.state and st.op == "click"]
    reads = [st for st in spec.steps if st.op == "read"]
    m = re.search(r"inconclusive: the tool read '(checked|unchecked)', the same as before|"
                  r"inconclusive: the tool read '(checked|unchecked)' and the picture", failure or "")
    if not m or spec.params or len(marks) != 1 or not reads or reads[-1].source != "state" or reads[-1].name != marks[0].name:
        return False
    shows = m[1] or m[2]
    if (shows == "checked") != (marks[0].state == "on"):
        return False  # the click changed nothing though it should have: not a matter of how the app starts
    now, other = ("on", "off") if shows == "checked" else ("off", "on")
    marks[0].state, marks[0].state_from = None, "state"
    spec.params = [Param(name="state", type="string", options=["on", "off"], description="on or off")]
    spec.description = f"{spec.description.rstrip('. ')}. With state off it does the opposite."
    for case in spec.tests:
        case.args, case.contrast = [ArgValue(name="state", value=other)], [ArgValue(name="state", value=now)]
        case.expect_equals, case.expect_contains, case.check = "unchecked" if other == "off" else "checked", None, None
        case.drawn = case.fresh = False
    return True


def it_is_gone(spec: ToolSpec, failure: str) -> bool:
    """A tool that deletes did it, as the runtime saw on the screen, and the test expected other words ("*notes.ctb")."""
    m = re.search(r"(?:'[^'\n]+'|\"[^\"\n]+\") is gone \(checked by nightskill\)\.", (failure or "").replace("\\'", "'"))
    if not m or len(spec.tests) != 1 or spec.tests[0].expect_contains == m[0]:
        return False
    case = spec.tests[0]
    case.expect_contains, case.expect_equals, case.check, case.drawn, case.fresh = m[0], None, None, False, True
    return True


def acts_each_time(spec: ToolSpec, failure: str) -> bool:
    """A button that sets a format and takes it away again, in an app that shows no mark at it: the second call undoes the first.
    That is what the tool does, and its description says so; the test then expects each call to change something."""
    if "not repeatable:" not in (failure or "") or spec.again or spec.params or any(st.state for st in spec.steps) or \
            not re.search(r"toggle|switch|set.?unset|on.?off", " ".join([spec.name, spec.description, *(st.name or "" for st in spec.steps)]), re.I):
        return False
    spec.again = True
    spec.description = f"{spec.description.rstrip('. ')}. Each call switches it: a second call takes it back."
    return True


def correct(spec: ToolSpec, failure: str) -> bool:
    return any(rule(spec, failure) for rule in (name_the_file, say_yes, it_is_gone, on_or_off, acts_each_time))


def type_what_is_given(spec: ToolSpec) -> None:
    """A step that clicks on a field and holds a text ("click the spin button Word Count, 3") types it: a click ignores the text,
    and the tool answered as if it had used the value."""
    for st in spec.steps:
        if st.op == "click" and st.text and (st.role or "") in ("spin button", "text", "entry", "password text"):
            st.op, st.clear = "type", True


def drop_unused(spec: ToolSpec) -> bool:
    """Takes out the arguments no step uses ("node_type" of a tool that adds a page): the value of a caller would be ignored. Only
    when another argument is used, else the tool does not do what it says. A sentence that is about the argument goes with it."""
    text = " ".join(str(v) for st in spec.steps for v in st.model_dump().values() if v)
    used = {p.name for p in spec.params if f"{{{p.name}}}" in text or any(p.name in (st.param, st.state_from) for st in spec.steps)}
    unused = [p.name for p in spec.params if p.name not in used]
    if not unused or not used:
        return False
    spec.params = [p for p in spec.params if p.name in used]
    for case in spec.tests:
        case.args = [a for a in case.args if a.name in used]
        if case.contrast:
            case.contrast = [a for a in case.contrast if a.name in used]
    about = re.compile("|".join(rf"\b{re.escape(n)}\b|\b{re.escape(n.replace('_', ' '))}\b" for n in unused), re.I)
    kept = [s for s in re.split(r"(?<=[.!])\s+", spec.description) if not about.search(s)]
    if kept:
        spec.description = " ".join(kept)
    return True

