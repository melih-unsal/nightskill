"""Corrections of a tool that failed its test, made without a model. The failure says exactly what is missing: a file window that
waits for a name, a question that waits for a yes. Each corrected tool is tested again on the app like any other."""

from __future__ import annotations

import json
import re
from collections import deque
from collections.abc import Callable, Iterable
from typing import Any

from nightskill import samples
from nightskill.generation.specs import ArgValue, Param, SetupCall, Step, ToolSpec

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


GO_ON = re.compile(r"(?!.*\bfolder\b)_?(ok|apply|done|finish|continue|next|following|forward|insert|export|import|save|create|print|add|yes)\b", re.I)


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
    m = re.search(r"inconclusive: the tool read '(checked|unchecked)', the same as before", failure or "")
    if not m or spec.params or len(marks) != 1 or not reads or reads[-1].source != "state" or reads[-1].name != marks[0].name:
        return False
    shows = m[1]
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


def prove_it_is_gone(spec: ToolSpec, failure: str) -> bool:
    """A tool that deletes a row, and a test that looks for the rows that stay: they stood there before. The row that went is the proof."""
    if not re.search(r"inconclusive: ", failure or "") or not REMOVES.search(spec.name.replace("_", " ")) or len(spec.tests) != 1:
        return False
    case = spec.tests[0]
    rows = [st.name for st in spec.steps if st.op == "click" and st.role in ("table cell", "table row", "tree item", "list item")]
    given = [a.value for a in case.args if f"{{{a.name}}}" in rows]
    want = f"{given[0]!r} is gone (checked by nightskill)." if len(given) == 1 and given[0] else ""
    if not want or case.expect_contains == want:
        return False
    case.expect_contains, case.expect_equals, case.check, case.drawn, case.fresh = want, None, None, False, not case.setup
    return True


CLOSES = re.compile(r"_?(ok|close|done|save|apply)\b", re.I)


def open_it_again(spec: ToolSpec, failure: str) -> bool:
    """A tool that fills in a field of a window and closes it ("Organization" of the project's properties) changes nothing a person
    still sees. It opens the window again and answers with what the field holds, so the answer is what the app kept."""
    if not re.search(r"inconclusive: the tool read|the same as before it acted", failure or "") or len(spec.tests) != 1:
        return False
    acts, case = [st for st in spec.steps if st.op not in ("read", "wait")], spec.tests[0]
    sets = [n for n, st in enumerate(acts) if st.op in ("type", "select")]
    if not sets or len(acts) < 3 or len(acts) - 1 != sets[-1] + 1 or not CLOSES.match(acts[-1].name or "") or acts[-1].op != "click":
        return False
    opening, field = acts[:sets[0]], acts[sets[-1]]
    param = re.fullmatch(r"\{(\w+)\}", field.text or "")
    value = next((a.value for a in case.args if param and a.name == param[1]), "")
    if not opening or not value or not field.name or any(st.op != "click" or "{" in (st.name or "") for st in opening):
        return False
    spec.steps = [*acts, *(st.model_copy() for st in opening), Step(op="read", source="element", role=field.role, name=field.name),
                  Step(op="key", keys="Escape")]
    spec.returns = f"What {field.name} holds when its window is opened again."
    case.expect_contains, case.expect_equals, case.check, case.contrast, case.options = value, None, None, None, None
    case.drawn, case.fresh = False, False
    return True


def close_after_adding(spec: ToolSpec, failure: str) -> bool:
    """A window that stays open for the next entry after its Insert, or after its Replace All: it is closed by its own button, and the
    work is done. Cancel may take an Apply back, Close does not."""
    waits = WAITS.search(failure or "")
    acts = [st for st in spec.steps if st.op != "read"]
    names = quoted(waits[3]) if waits else []
    away = [b for b in names if re.fullmatch(r"_?(cancel|close|done)", b, re.I)]
    works = r"_?(insert|add|create)\b" if away and re.search("cancel", away[0], re.I) else r"_?(insert|add|create|replace|apply|set|find all)\b"
    if not acts or len(away) != 1 or acts[-1].name not in names or not re.match(works, acts[-1].name or "", re.I):
        return False
    spec.steps.insert(next(n for n, st in enumerate(spec.steps) if st is acts[-1]) + 1, Step(op="click", role="push button", name=away[0]))
    return True


def read_the_entry_not_its_menu(spec: ToolSpec, failure: str) -> bool:
    """A menu has no mark of its own: a tool that ticks an entry and then reads the menu answers "unchecked" always."""
    reads = [st for st in spec.steps if st.op == "read"]
    ticked = [st for st in spec.steps if st.op == "click" and st.role in ("check menu item", "radio menu item") and st.name]
    if not re.search(r"got 'unchecked'|read 'unchecked'", failure or "") or not reads or reads[-1].role != "menu" or not ticked:
        return False
    reads[-1].role, reads[-1].name, reads[-1].source = ticked[-1].role, ticked[-1].name, "state"
    return True


def confirm_the_path(spec: ToolSpec, failure: str) -> bool:
    """A file window that is still open though its path is typed and its button was pressed: the list of suggestions took the click
    (Qt). Return in the field takes the path."""
    m = WAITS.search(failure or "")
    acts = [st for st in spec.steps if st.op != "read"]
    given = [a.value for case in spec.tests for a in case.args if a.value.startswith("/")]
    if not m or not any(f"({v}" in (m[4] or "") or f"({v}" in failure for v in given) or not any(st.op == "type" for st in acts) \
            or acts[-1].keys == "Return":
        return False
    spec.steps.insert(next(n for n, st in enumerate(spec.steps) if st is acts[-1]) + 1, Step(op="key", keys="Return"))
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


def read_where_it_shows(spec: ToolSpec, failure: str) -> bool:
    """The tool did its work and its test looked in the wrong place: the name of the new page is in the tree, and the tool read
    the page's empty text. The runtime saw where the value of the call came up (shown_note): the tool reads that."""
    m = re.search(r'It shows in (answer|rows|texts|window|fields): ("(?:[^"\\]|\\.)*")\. ', failure or "")
    if not m or len(spec.tests) != 1 or spec.again:
        return False
    try:
        value = json.loads(m[2])
    except ValueError:
        return False
    case, read = spec.tests[0], next((st for st in reversed(spec.steps) if st.op == "read"), None)
    if m[1] == "answer":
        if case.expect_contains == value and not case.check:
            return False
        case.expect_contains, case.expect_equals, case.check, case.drawn, case.fresh = value, None, None, False, not case.setup
        return True
    if read and read.source == m[1] and not read.name and case.expect_contains == value and not case.check:
        return False
    after = spec.steps[spec.steps.index(read) + 1:] if read else []  # what closes the window again
    acts = [st for st in spec.steps if st.op != "read" and not any(st is a for a in after)]
    spec.steps = [*acts, Step(op="read", source=m[1]), *after]
    case.expect_contains, case.expect_equals, case.check, case.contrast, case.options = value, None, None, None, None
    case.drawn, case.fresh = False, not case.setup
    spec.returns = {"rows": "The rows on the screen after it.", "texts": "The text on the screen after it.",
                    "window": "The title of the window.", "fields": "The fields on the screen and what they hold."}[m[1]]
    return True


def read_the_screen(spec: ToolSpec, failure: str) -> bool:
    """A tool whose last step reads a control that is not there, or that reads nothing: every step before it ran. It reads the
    text on the screen, and the next test says where the effect shows."""
    if "got 'ok'" in (failure or "") and not any(st.op == "read" for st in spec.steps) and len(spec.tests) == 1:
        spec.steps.append(Step(op="read", source="texts"))
        return True
    if not re.search(r"not found to read(?! its state)|no table with a column", failure or "") or len(spec.tests) != 1:
        return False
    read = next((n for n in range(len(spec.steps) - 1, -1, -1) if spec.steps[n].op == "read"), None)
    if read is None or spec.steps[read].source in ("texts", "window"):
        return False
    spec.steps[read] = Step(op="read", source="texts")
    return True


NO_MARK = "The text on the screen after this command of the menu."


def read_the_mark(spec: ToolSpec, failure: str) -> bool:
    """A choice in a menu ("Engineering") that changed nothing a person sees yet: the menu marks what is chosen. Qt calls such an
    entry a menu item like any other, so nothing told before that it has a mark."""
    acts = [st for st in spec.steps if st.op not in ("read", "wait")]
    reads = [st for st in spec.steps if st.op == "read"]
    if not acts or acts[-1].op != "click" or "menu item" not in (acts[-1].role or "") or not acts[-1].name or len(spec.tests) != 1 \
            or not re.search(r"inconclusive: the tool read|the same as before it acted|got 'ok'", failure or ""):
        return False
    case = spec.tests[0]
    if spec.returns == NO_MARK:
        return False  # it was read already, and has no mark
    if reads and reads[-1].source == "state":
        if not case.drawn:
            return False
        case.drawn = case.fresh = False  # its mark is the proof, also when the picture stays the same
        return True
    if "picture of the app did change" in failure:
        return False
    spec.steps = [*acts, Step(op="read", source="state", role=acts[-1].role, name=acts[-1].name)]
    spec.returns = "Whether the menu marks it as chosen: checked or unchecked."
    case.expect_equals, case.expect_contains, case.check, case.contrast, case.options = "checked", None, None, None, None
    case.drawn = case.fresh = False
    return True


def it_has_no_mark(spec: ToolSpec, failure: str) -> bool:
    """An entry that stays "unchecked" after the click is a command and no choice ("Map statistics"): the tool answers with the text
    on the screen, and the picture tells whether it did anything."""
    reads = [n for n, st in enumerate(spec.steps) if st.op == "read"]
    if "got 'unchecked'" not in (failure or "") or not reads or len(spec.tests) != 1:
        return False
    read, case = spec.steps[reads[-1]], spec.tests[0]
    if read.source == "state" and read.role == "menu item" and case.expect_equals == "checked":
        spec.steps[reads[-1]], spec.returns = Step(op="read", source="texts"), NO_MARK
        case.expect_equals, case.drawn = None, True  # what it changes is in the picture, if anywhere
        return True
    return False


def give_the_full_path(spec: ToolSpec, failure: str) -> bool:
    """A tool that saves under a bare name saves somewhere: in the folder the app used last, and nobody knows whether the file is
    there. Its argument is the full path, and the runtime looks at the file."""
    typed = next((st for st in spec.steps if st.op == "type" and NAME_FIELD.match(st.name or "")), None)
    param = re.fullmatch(r"\{(\w+)\}", (typed.text if typed else "") or "")
    if not param or not failure or not WRITES.search(f"{spec.name.replace('_', ' ')} {spec.description}"):
        return False
    given = [a for case in spec.tests for a in case.args if a.name == param[1]]
    if not given or any("/" in a.value for a in given):
        return False
    for p in spec.params:
        if p.name == param[1]:
            p.description = "The full path of the file to write"
    for case in spec.tests:
        for a in case.args:
            if a.name == param[1]:
                a.value = str(samples.samples_dir() / (a.value if "." in a.value else a.value + ending(spec, "", "")))
                case.expect_contains, case.expect_equals, case.check, case.contrast, case.drawn = f"Saved {a.value}", None, None, None, False
    return True


def press_the_button_there(spec: ToolSpec, failure: str) -> bool:
    """"Open" in a window whose button is called "Save": there is one button that goes on, and it is that one."""
    m = re.search(r"click failed: element not found in the current screen: push button '([^']+)'\. There are: ((?:'[^']+'(?:, )?)+)", failure or "")
    go = [b for b in quoted(m[2]) if GO_ON.match(b)] if m else []
    mine = [st for st in spec.steps if m and st.op == "click" and st.role == "push button" and st.name == m[1]]
    if len(go) != 1 or not mine or not re.match(r"_?(open|ok|save|export|import|apply|yes|done|finish)\b", m[1], re.I):
        return False
    mine[-1].name = go[0]
    return True


def a_row_that_is_there(spec: ToolSpec, failure: str) -> bool:
    """A test with a name that only the explorer's own session had ("nightskill test entry"): it takes a row that is there."""
    m = re.search(r"element not found in the current screen: (?:table cell|table row|tree item|list item) '([^']+)'\. There are: ((?:'[^']+'(?:, )?)+)",
                  failure or "")
    if not m or len(spec.tests) != 1 or spec.tests[0].setup:
        return False
    case, there = spec.tests[0], [n for n in quoted(m[2]) if re.search(r"[^\W\d_]{2}", n)]
    mine = [a for a in case.args if a.value == m[1]]
    if not there or not mine:
        return False
    row = next((n for n in there if n.lower().startswith("example")), there[0])  # what the survey put into the sample document
    for a in mine:
        a.value = row
    case.expect_contains = case.expect_contains and case.expect_contains.replace(m[1], row)
    case.expect_equals = case.expect_equals and case.expect_equals.replace(m[1], row)
    if case.check:
        case.check.expect_contains = case.check.expect_contains.replace(m[1], row)
        for a in case.check.args:
            a.value = a.value.replace(m[1], row)
    case.contrast = case.options = None
    return True


def press_on(spec: ToolSpec, failure: str) -> bool:
    """A tool that stopped at a window with an OK: it presses it. A window that only has an OK says something ("0 Matches"): the
    tool reads that first and then closes the window."""
    m = WAITS.search(failure or "")
    if not m or waits_for_a_file(failure):
        return False
    buttons = quoted(m[3])
    go = [b for b in buttons if GO_ON.match(b)]
    last = max((n for n, st in enumerate(spec.steps) if st.op != "read"), default=-1)
    page = re.search(r"\((\d{1,2}) (?:of|/) (\d{1,2})\)", m[1] or m[2] or "")  # an assistant that counts its pages
    left = max(1, int(page[2]) - int(page[1])) if page else 1
    if page and not go:
        go = [b for b in buttons if re.fullmatch(r"_?close", b, re.I)]  # its last page
    if len(go) != 1 or sum(st.name == go[0] for st in spec.steps) >= (int(page[2]) if page else 3):
        return False
    if len(buttons) == 1:
        if any(st.name == go[0] and st.optional for st in spec.steps):
            return False
        spec.steps = [*(st for st in spec.steps if st.op != "read"), Step(op="read", source="texts"),
                      Step(op="click", role="push button", name=go[0], optional=True)]
        return True
    spec.steps[last + 1:last + 1] = [Step(op="click", role="push button", name=go[0]) for _ in range(left)]
    return True


MISSING = re.compile(r"click failed: element not found in the current screen: ([a-z ]+) '([^']+)'")
SWITCHES = ("toggle button", "radio button", "page tab", "check menu item", "radio menu item")
ROWS = ("table cell", "table row", "list item", "tree item")
ENTRIES = ("menu item", "check menu item", "radio menu item")
Way = Callable[[str, str], list[Step]]


def way_from(states: list[dict[str, Any]], edges: list[dict[str, Any]]) -> Way:
    """Finds the switch the explorer used before it saw a control: the button of a view, a tab, an entry of the View menu."""
    lines = {s["hash"]: {line.partition(" ")[2] for line in s.get("elements") or []} for s in states}
    window = {s["hash"]: s.get("window") or "" for s in states}
    out: dict[str, list[dict[str, Any]]] = {}
    for e in edges:
        if e["to_hash"] not in ("?", e["from_hash"]) and not e.get("dangerous"):
            out.setdefault(e["from_hash"], []).append(e)

    def click(e: dict[str, Any]) -> tuple[str, str]:
        sel = e["action"].get("selector") or {}
        return (sel.get("role") or "", sel.get("name") or "") if e["action"].get("kind") == "click" else ("", "")

    def way(role: str, name: str) -> list[Step]:
        want = f"{role} '{name}'"
        with_it = {h for h, ls in lines.items() if any(ln.startswith(want) for ln in ls)}
        if not states or not with_it:
            return []
        queue: deque[tuple[str, list[tuple[str, str]]]] = deque([(states[0]["hash"], [])])
        seen = {states[0]["hash"]}
        while queue:
            here, path = queue.popleft()
            if here in with_it:
                last = max((n for n, c in enumerate(path) if c[0] in SWITCHES and c[1]), default=-1)
                if last < 0:
                    return shown_by(with_it)
                steps = path[last - 1:last + 1] if last and path[last - 1][0] == "menu" else path[last:last + 1]
                return [Step(op="click", role=c[0], name=c[1]) for c in steps]
            for e in out.get(here, []):
                if e["to_hash"] not in seen:
                    seen.add(e["to_hash"])
                    queue.append((e["to_hash"], [*path, click(e)]))
        return shown_by(with_it)

    def shown_by(with_it: set[str]) -> list[Step]:
        """The menu entry that brought the control up in the window it was chosen in (View > Keypad), when no switch is on the
        recorded way there."""
        for e in edges:
            last = click(e)
            if e["to_hash"] not in with_it or e["from_hash"] in with_it or last[0] not in ENTRIES or not last[1] or e.get("dangerous") \
                    or not window.get(e["to_hash"]) or window.get(e["from_hash"]) != window.get(e["to_hash"]):
                continue
            menu = next((c for o in edges if o["to_hash"] == e["from_hash"] and (c := click(o))[0] == "menu" and c[1]), None)
            if menu:  # an entry the app ticks hides the panel when it is chosen again
                ticked = any(ln.startswith(f"{last[0]} '{last[1]}'") and "checked" in ln for ls in lines.values() for ln in ls)
                return [Step(op="click", role=menu[0], name=menu[1]), Step(op="click", role=last[0], name=last[1], state="on" if ticked else None)]
        return []
    return way


def go_to_its_view(spec: ToolSpec, failure: str, way: Way) -> bool:
    """A tool that begins in the wrong view of the app ("Insert Resource" is a button of the resources only) goes to the view first."""
    m = MISSING.search(failure or "")
    at = next((n for n, st in enumerate(spec.steps) if m and (st.role, st.name) == (m[1], m[2])), None)
    if at is None or any(st.op not in ("type", "key") and (st.op != "click" or st.role != "menu") for st in spec.steps[:at]):
        return False
    first = way(m[1], m[2])
    if not first or any((st.role, st.name) == (first[-1].role, first[-1].name) for st in spec.steps):
        return False
    spec.steps = [*first, *spec.steps]
    return True


def open_something_first(spec: ToolSpec, failure: str, openers: Iterable[ToolSpec]) -> bool:
    """A tool that works on what is open (the title of a song) did not find it in an app that starts empty: its test opens a sample file
    or folder first, with a tool that passed its own test."""
    m = MISSING.search(failure or "")
    if not m or not any((st.role, st.name) == (m[1], m[2]) for st in spec.steps) or not spec.tests or any(c.setup for c in spec.tests):
        return False
    folder = str(samples.samples_dir())
    for t in openers:
        args = t.tests[0].args if t.tests else []
        if t.name == spec.name or "_open_" not in t.name or len(args) != 1 or not args[0].value.startswith(folder) or t.tests[0].setup:
            continue
        value = args[0].value
        if value != folder and m[2] in (samples.PHOTO, samples.NOTES, samples.SOUND):  # the row of one of the sample files
            value = f"{folder}/{m[2]}"
        for case in spec.tests:
            case.setup = [SetupCall(tool=t.name, args=[ArgValue(name=args[0].name, value=value)])]
        return True
    return False


def close_by_its_name(spec: ToolSpec, failure: str) -> bool:
    """The last step closes a window that stays open, by a name its button does not have ("Close" of a window with Insert and Cancel)."""
    acts = [st for st in spec.steps if st.op != "read"]
    if not acts or acts[-1].role != "push button" or not re.fullmatch(r"_?(close|done)", acts[-1].name or "", re.I):
        return False
    missing = MISSING.search(failure or "")
    listed = re.search(r"There are: ((?:'[^']+'(?:, )?)+)", failure or "") if missing and missing[2] == acts[-1].name else None
    waits = WAITS.search(failure or "")
    names = quoted(listed[1]) if listed else quoted(waits[3]) if waits else []
    there = [b for b in names if re.fullmatch(r"_?(cancel|close|done)", b, re.I)]
    if acts[-1].name in names or len(there) != 1:
        return False
    acts[-1].name = there[0]
    return True


def correct(spec: ToolSpec, failure: str, way: Way | None = None, openers: Iterable[ToolSpec] = ()) -> bool:
    m = MISSING.search(failure or "")
    if m and m[1] in ROWS and open_something_first(spec, failure, openers):  # a row comes with a file, another control with a view
        return True
    if way is not None and go_to_its_view(spec, failure, way):
        return True
    return open_something_first(spec, failure, openers) or any(rule(spec, failure) for rule in (
        close_by_its_name, confirm_the_path, name_the_file, give_the_full_path, say_yes, it_is_gone, prove_it_is_gone, on_or_off, it_has_no_mark, read_where_it_shows, open_it_again,
        read_the_entry_not_its_menu, acts_each_time, read_the_mark, read_the_screen, press_the_button_there, a_row_that_is_there, close_after_adding,
        press_on))


def type_what_is_given(spec: ToolSpec) -> None:
    """A step that clicks on a field and holds a text ("click the spin button Word Count, 3") types it: a click ignores the text,
    and the tool answered as if it had used the value."""
    for st in spec.steps:
        if st.op == "click" and st.text and (st.role or "") in ("spin button", "text", "entry", "password text"):
            st.op, st.clear = "type", True
        if st.op == "read" and st.name and st.role in ("text", "entry", "spin button", "combo box") and st.source in (None, "text0"):
            st.source = "element"  # a read that names its field answered with the first text on the screen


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

