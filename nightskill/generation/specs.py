"""Tool specifications produced by the codegen model from verified knowledge."""

from __future__ import annotations

import re
from keyword import iskeyword
from typing import Any, Callable, Literal

from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema

from nightskill.drivers.base import CUT_NAME
from nightskill.drivers.words import OUTWARD_RX, SEARCH_RX, fold
from nightskill.runtime.ns_runtime import _DESTROY_RX, _written


class Lean(BaseModel):
    """A model whose JSON schema leaves a field out instead of allowing null in it. An answer in this shape is
    compiled to a grammar by the provider, and each "a string or null" doubles a branch of it: with one optional
    field more, every codegen call failed with "The compiled grammar is too large" and a run built no tool at all.
    Python still takes None."""

    @classmethod
    def __get_pydantic_json_schema__(cls, core_schema: Any, handler: Any) -> dict[str, Any]:
        out = handler.resolve_ref_schema(handler(core_schema))
        for prop in (out.get("properties") or {}).values():
            kinds = [k for k in prop.get("anyOf") or [] if k != {"type": "null"}]
            if len(kinds) == 1 and len(prop["anyOf"]) == 2:
                del prop["anyOf"]
                if prop.get("default", 0) is None:
                    del prop["default"]
                prop.update(kinds[0])
        return out


class Step(Lean):
    op: Literal["click", "double_click", "type", "key", "click_each_char", "select", "drag", "draw", "navigate", "read",
                "wait", "upload"]
    role: str | None = None
    name: str | None = None
    text: str | None = None
    keys: str | None = None
    param: str | None = None
    clear: bool = False
    seconds: float | None = None
    source: Literal["text0", "texts", "element", "items", "rows", "fields", "form", "page", "window", "state", "drawn"] | None = None
    state: Literal["on", "off"] | None = Field(default=None, description="click on a toggle: only when it is not on (or off) already")
    # Set by nightskill, never by the model: the argument that says whether the toggle is to be on or off.
    state_from: SkipJsonSchema[str | None] = None
    css: str | None = Field(default=None, description="web only: stable selector shown on the screen (#id, [data-testid=...])")
    row: str | None = Field(default=None, description="web only, click only: what the row (or card) of the control holds, when "
                            "every row has a control of the same name: button 'Delete' with row '{title}'")
    optional: bool = Field(default=False, description="click only: a question the app asks only sometimes (Replace? "
                           "when the file is there already): clicked when it shows, else skipped")
    mode: Literal["drag", "clicks"] | None = Field(default=None, description="draw only: drag (the button held along "
                                                   "each stroke) or clicks (a click on each point)")
    # Set by nightskill, never by the model: the step runs only when one of these optional arguments was given
    # (the tab a field is on, in a tool that sets any of a form's fields).
    when: SkipJsonSchema[list[str] | None] = None
    # Set by nightskill too: a click that opens a record of a web list. It fails when two records have the name.
    record: SkipJsonSchema[bool | None] = None
    # Set by nightskill too: a click on a row that only gives its list the keyboard (ctrl+a comes next). Without a row of
    # that name the first one does.
    any_row: SkipJsonSchema[bool | None] = None


class Param(Lean):
    name: str
    type: Literal["string", "number", "integer", "boolean"]
    description: str
    options: list[str] | None = Field(None, description="Only for an argument that picks one of a fixed set of controls "
                                      "by its name (filter links All/Active/Completed, a status list Lead/Active/"
                                      "Churned): every name, copied exactly from the screens. Leave out for free text "
                                      "and for data (task titles, names, ids)")
    # Set by nightskill, never by the model: the caller may leave it out; the steps that use it are then skipped, or
    # use `default` when there is one.
    optional: SkipJsonSchema[bool] = False
    default: SkipJsonSchema[str | None] = None


class ArgValue(Lean):
    name: str
    value: str


class SetupCall(Lean):
    """Another tool of the same set, called first to create what the test needs (a task to delete)."""

    tool: str
    args: list[ArgValue] = Field(default_factory=list)


class CheckCall(Lean):
    """A tool of the same set that only reads, called after the tool under test: its answer shows the effect when
    the tool's own read cannot (a design opened shows in the read of its name, not in a window title that stays)."""

    tool: str
    args: list[ArgValue] = Field(default_factory=list)
    expect_contains: str = Field(description="text the read tool's answer must hold after the tested tool acted, "
                                 "and not before")


class TestCase(Lean):
    args: list[ArgValue]
    setup: list[SetupCall] = Field(default_factory=list)
    expect_contains: str | None = None
    expect_equals: str | None = None
    check: CheckCall | None = Field(default=None, description="optional: a verified tool that only reads, called "
                                    "after the tool to see its effect")
    # Set by nightskill, never by the model: the same call with another input the app offers. A lookup that
    # answers both the same ignores its input, whatever the expected value says.
    contrast: SkipJsonSchema[list[ArgValue] | None] = None
    # When the second input is another option (New next to Shipped): [tested option, other option]. A list
    # of records answered for the tested option must not hold a record of the other one only.
    options: SkipJsonSchema[list[str] | None] = None
    # The same call was done on this site before the test (`nightskill teach`): it may refuse to do it twice.
    done: SkipJsonSchema[bool] = False
    # What the tool does is only drawn (a sound wave, a shape) and no text tells it: the picture must change.
    drawn: SkipJsonSchema[bool] = False
    # What the test expects must not be on the screen before the tool acts: "of 3" stands there whatever a layout tool did.
    fresh: SkipJsonSchema[bool] = False


class ToolSpec(Lean):
    name: str
    description: str
    params: list[Param] = Field(default_factory=list)
    steps: list[Step]
    returns: str = Field(description="what the tool returns")
    tests: list[TestCase] = Field(default_factory=list)
    evidence: list[int] = Field(default_factory=list, description="L2 ids that support the tool")
    again: bool = Field(False, description="true only when every call is meant to act once more: rotate by 90 degrees, next "
                        "page, undo, zoom in. Never for a tool that sets, opens, adds or reads something")
    confidence: float = Field(0.8, description="0 to 1: how sure you are the steps do the task in the real app. "
                              "It decides alone whether a tool that acts for real (send, post, delete in an "
                              "account) ships, since such a tool is never tested")
    confidence_why: str = Field("", description="For a tool that acts for real: the evidence behind `confidence` "
                                "(the screens where each control was seen, the final control's name and where it "
                                "showed, what the knowledge or the research says)")
    capability: int | None = Field(default=None, description="the C# id of the catalog capability this tool builds, if any")
    # Set by nightskill, never by the model: the MCP hints a client uses to ask before a tool runs.
    read_only: SkipJsonSchema[bool | None] = None
    destructive: SkipJsonSchema[bool | None] = None
    destructive_why: SkipJsonSchema[str | None] = None
    # Set by nightskill: controls flagged as dangerous that an argument picking an entry ("{contact}") must not name.
    # The runtime refuses a call that names one of them.
    never: SkipJsonSchema[list[str] | None] = None
    # Set by nightskill: built from a proven form (generation/forms.py), not by the model: it sets the form's fields or
    # reads them.
    form: SkipJsonSchema[Literal["set", "read", "add"] | None] = None
    # Set by nightskill: why the tool ships without a test (it acts for real), when it does.
    untested: SkipJsonSchema[str | None] = None
    # Set by nightskill: the site's own data address behind the list this tool reads (generation/direct.py). The runtime
    # asks it instead of the screen, and goes back to the screen when the answer is not as learned.
    direct: SkipJsonSchema[dict | None] = None
    # Why each step is done, in the order of `steps`: a tool that was shown once (nightskill teach).
    plan: SkipJsonSchema[list[str] | None] = None
    # Web: the page the lesson began on. The tool goes back to it when another one is open (nightskill teach).
    first_page: SkipJsonSchema[str | None] = None
    # Set by nightskill: the window it opens stays open after a call, since the app does not report it again once closed.
    leaves_open: SkipJsonSchema[bool | None] = None


class CodegenOutput(Lean):
    tools: list[ToolSpec]
    missing: list[str] = Field(default_factory=list,
                               description="wanted capabilities with no tool here, each as 'capability: why'")


PY_TYPES = {"string": "str", "number": "float", "integer": "int", "boolean": "bool"}


def py_type(p: Param) -> str:
    """The Python annotation of a tool argument in server.py: a Literal for a fixed set of options, so the MCP schema
    lists them (an enum) and a value outside it is refused before the app is touched."""
    out = "Literal[" + ", ".join(repr(o) for o in p.options) + "]" if p.options else PY_TYPES[p.type]
    return f"{out} | None" if p.optional and p.default is None else out


def signature(spec: "ToolSpec") -> list[Param]:
    """A tool's arguments in the order of its Python signature: the ones a call must give, then the optional ones."""
    return sorted(spec.params, key=lambda p: p.optional)


def ground_options(spec: ToolSpec, seen: dict[str, set[str]]) -> None:
    """Keep a parameter's `options` only when they are sure: the tool picks a control by the argument alone ("{status}"
    as a click's name or a select's option), every option was seen as a control while exploring, and every test value
    is one of them. Anything less and the argument stays free text, as before."""
    every = set().union(*seen.values()) if seen else set()
    for p in spec.params:
        opts = list(dict.fromkeys(o.strip() for o in p.options or [] if o.strip()))
        whole = re.compile(rf"\s*\{{{re.escape(p.name)}\}}\s*")
        picks = any((st.op in ("click", "double_click") and whole.fullmatch(st.name or ""))
                    or (st.op == "select" and whole.fullmatch(st.text or "")) for st in spec.steps)
        tested = {a.value for case in spec.tests for a in case.args if a.name == p.name}
        sure = (p.type == "string" and len(opts) >= 2 and picks and bool(every) and all(o in every for o in opts)
                and tested <= set(opts))
        p.options = opts if sure else None


def coerce(value: str, type_: str) -> Any:
    if type_ == "integer":
        return int(float(value))
    if type_ == "number":
        f = float(value)
        return int(f) if f.is_integer() else f
    if type_ == "boolean":
        return value.strip().lower() in ("true", "on", "yes", "1", "checked")
    return value


def test_args(spec: ToolSpec, case: TestCase) -> dict[str, Any]:
    types = {p.name: p.type for p in spec.params}
    return {a.name: coerce(a.value, types.get(a.name, "string")) for a in case.args if a.name in types}


def item_params(spec: ToolSpec) -> set[str]:
    """Parameters that name an existing item a step acts on ("Delete {title}", "Open {crate}")."""
    out: set[str] = set()
    for st in spec.steps:
        if st.op in ("click", "double_click", "select") and re.search(r"\{\w+\}", st.name or "") \
                and not re.fullmatch(r"\s*\{\w+\}\s*", st.name or ""):
            out.update(re.findall(r"\{(\w+)\}", st.name or ""))
    return out


_NAME_SAME = {"create": "new", "add": "new", "make": "new", "insert": "new", "blank": "", "empty": "", "a": "",
              "the": "", "an": ""}


def _name_key(name: str) -> frozenset[str]:
    """A tool name's words, with the words for making something new taken as one and filler left out."""
    return frozenset(_NAME_SAME.get(w, w) for w in name.lower().split("_") if _NAME_SAME.get(w, w))


def _made_before(spec: ToolSpec, n: int) -> bool:
    """Whether the tool itself made the item that its step n acts on: it typed the name into a field that is no search
    box and stored it ("Buy milk", Add), and then ticks "Mark Buy milk as done"."""
    from nightskill.drivers.words import SEARCH_RX

    named = set(re.findall(r"\{(\w+)\}", spec.steps[n].name or ""))
    made: set[str] = set()
    typed: set[str] = set()
    for st in spec.steps[:n]:
        if st.op == "type" and (st.role or "").lower() not in QUERY_ROLES | {"searchbox"} and not (
                SEARCH_NAME.search(st.name or "") or SEARCH_RX.search(st.name or "")):
            typed |= set(re.findall(r"\{(\w+)\}", st.text or ""))
        elif (st.op == "key" and (st.keys or "").strip().lower() in ("return", "enter")) or (
                st.op in ("click", "double_click") and STORE_NAME.search(st.name or "") and "{" not in (st.name or "")):
            made |= typed
    return bool(named) and named <= made


def setup_problem(spec: ToolSpec, available: dict[str, "ToolSpec"],
                  existing: Callable[[str], bool] | None = None) -> str | None:
    """A test may only set up state with tools that are shipped too, and must create what it acts on.

    `existing` tells whether a value is data the app already holds (seen on its screens during exploration and
    not typed in by the explorer): a test that acts on such an item (a crate, a repository) needs no setup."""
    # "Delete {title}" acts on an item some tool created; a name that is only the parameter ("{flavor}")
    # picks one of the options the app always offers (a menu entry, a language), which needs no setup.
    acts_on_item = any(st.op in ("click", "double_click", "select") and re.search(r"\{\w+\}", st.name or "")
                       and not re.fullmatch(r"\s*\{\w+\}\s*", st.name or "") and not _made_before(spec, n)
                       for n, st in enumerate(spec.steps))
    # Sample data other tools' tests create ("Test task 1"): expecting it needs a setup that creates it.
    sample = {a.value.strip().lower() for o in available.values() if o.name != spec.name
              for c in o.tests for a in c.args if len(a.value.strip()) > 3 and any(ch.isalpha() for ch in a.value)}
    for case in spec.tests:
        expected = (case.expect_contains or case.expect_equals or "").strip().lower()
        if not case.setup and expected and any(v in expected or expected in v for v in sample) \
                and not any(expected in v or v in expected or v.rsplit("/", 1)[-1] in expected  # "invoice.pdf" of a path
                            for v in (a.value.strip().lower().rstrip("/") for a in case.args) if v) \
                and not (existing and existing(expected)):
            return (f"its test expects {expected!r}, which only exists after another tool created it, but every test "
                    "starts from an empty app: add `setup` calls to the TEST that create it")
        params = item_params(spec)
        values = [a.value for a in case.args if a.name in params and a.value.strip()]
        held = bool(existing and values and len(values) == len(params) and all(existing(v) for v in values))
        if acts_on_item and not case.setup and not held:
            return ("its test acts on an existing item (a control named after a parameter) but every test starts "
                    "from an empty app: keep the tool's steps as they are and add `setup` calls to the TEST that "
                    "create the item with another tool (never add creating steps to the tool itself)")
        for call in case.setup:
            if call.tool == spec.name:
                return "a test cannot set itself up"
            call.tool = _shipped_name(call.tool, spec.name, available)
            if call.tool not in available:
                return f"test setup uses {call.tool}, which is not a verified tool"
        if case.check is not None:
            c = case.check
            if c.tool == spec.name:
                return "a test cannot check a tool with itself: check with another tool, one that only reads"
            c.tool = _shipped_name(c.tool, spec.name, available)
            if c.tool not in available:
                return f"test check uses {c.tool}, which is not a verified tool"
            if not reads_only(available[c.tool]):
                # A check that changes the app would make the result it then reads: it proves nothing.
                return f"test check uses {c.tool}, which changes the app: check with a tool that only reads"
            if not c.expect_contains.strip():
                return "test check needs the text the read tool's answer must hold"
    return None


def _shipped_name(name: str, own: str, available: dict[str, "ToolSpec"]) -> str:
    """The shipped tool a test's setup or check call means, when codegen named it a little differently."""
    if name in available:
        return name
    near = [n for n in available if n != own and (n.startswith(name) or name.startswith(n))]
    if len(near) == 1:
        return near[0]  # a shortened name of a shipped tool ("ed_write" for "ed_write_text")
    same = [n for n in available if n != own and _name_key(n) == _name_key(name)]
    if len(same) == 1:
        return same[0]  # another word for it: codegen batches named one tool create_image and new_image
    return name


def called_by_tests(spec: ToolSpec) -> set[str]:
    """The other tools a tool's tests call: in their setup, and to check its effect."""
    return {c.tool for case in spec.tests for c in case.setup} | {case.check.tool for case in spec.tests if case.check}


def reads_only(spec: ToolSpec) -> bool:
    """Whether a tool only reads the app and returns what it read: a good oracle for the tools that change it."""
    if spec.form:
        return spec.form == "read"
    if not spec.steps or spec.steps[-1].op != "read" or spec.untested:
        return False
    return spec.read_only if spec.read_only is not None else not changes_state(spec)


def reads_first(tools: list[ToolSpec]) -> list[ToolSpec]:
    """Tools that only read before the others, each group in its order: they are built and verified first, so the
    tests of the tools that change the app can check their effect with them."""
    return sorted(tools, key=lambda t: not reads_only(t))


def _action_sig(spec: ToolSpec) -> list[tuple]:
    return [(st.op, st.role, st.name, st.text, st.keys, st.row) for st in spec.steps if st.op not in ("read", "wait")]


def same_steps(spec: ToolSpec) -> tuple:
    """What a tool does, whatever its name and parameter names: two tools with this equal are one tool."""
    return tuple((st.op, st.role, st.name and re.sub(r"\{\w+\}", "{}", st.name), st.text and re.sub(r"\{\w+\}", "{}", st.text),
                  st.keys, st.source, bool(st.row)) for st in spec.steps if st.op != "wait")


def repeats_other_tool(spec: ToolSpec, others: dict[str, "ToolSpec"]) -> str | None:
    """'Mark done' must not first add a task: a tool that replays another tool's steps creates
    duplicate data in the real app every time it is called."""
    mine = _action_sig(spec)
    for name, other in others.items():
        theirs = _action_sig(other)
        if name != spec.name and theirs and len(mine) > len(theirs) and mine[: len(theirs)] == theirs \
                and creates_data(other):
            return (f"its first steps repeat {name}: calling it would create new data every time. Remove those "
                    f"steps from the tool and create the data in the test `setup` with {name}")
    return None


SEARCH_NAME = re.compile(r"\b(search|find|filter|query|terms?|keywords?|look ?up|go to|jump to)\b|" + SEARCH_RX.pattern, re.I)


def creates_data(spec: ToolSpec) -> bool:
    """Steps that store something: text typed into a field that is not a search box. Searching and opening
    pages ("search {crate}, open it") change nothing, so another tool may start with the same steps. A field
    whose typed parameter then names the entry the tool opens is a search box, whatever its name."""
    opened = {m for st in spec.steps if st.op in ("click", "double_click")
              for m in re.findall(r"^\s*\{(\w+)\}\s*$", st.name or "")}
    for st in spec.steps:
        if st.op not in ("type", "click_each_char") or (st.role or "").lower() in QUERY_ROLES | {"searchbox"}:
            continue
        if SEARCH_NAME.search(st.name or ""):
            continue
        typed = set(re.findall(r"\{(\w+)\}", st.text or "")) | ({st.param} if st.param else set())
        if typed and typed <= opened:
            continue
        return True
    return False


# Buttons that store what a form holds: a tool that clicks one changes the app, it does not only look things up.
# "_save" and "save-btn" too: a letter must not touch the word, an underscore may.
STORE_NAME = re.compile(r"(?<![a-z])(save|submit|apply|update|add|create|delete|remove|confirm|ok|send|post|change|set)(?![a-z])", re.I)
NO_MATCH = "zzqx no such entry"


def writes(spec: ToolSpec) -> bool:
    """Whether a tool changes the app. Typing into a field and then pressing Search is a lookup."""
    clicks = [st.name or "" for st in spec.steps if st.op in ("click", "double_click")]
    if any(STORE_NAME.search(n) for n in clicks):
        return True
    return creates_data(spec) and not any(SEARCH_NAME.search(n) for n in clicks)


def lookup_params(spec: ToolSpec) -> dict[str, str]:
    """The inputs of a lookup that decide what it returns: "option" for one it clicks or chooses by name (a filter
    link, a list entry), "query" for one it only types into a search field. One it types and then clicks (search
    an account, open it from the results) is an option: a query that matches nothing would leave nothing to click."""
    if writes(spec) or not any(st.op == "read" for st in spec.steps):
        return {}
    out: dict[str, str] = {}
    for st in spec.steps:
        if st.op in ("click", "double_click") and (m := re.fullmatch(r"\s*\{(\w+)\}\s*", st.name or "")):
            out[m.group(1)] = "option"
        elif st.op == "select" and (m := re.fullmatch(r"\s*\{(\w+)\}\s*", st.text or "")):
            out[m.group(1)] = "option"
        elif st.op == "type":
            for ph in re.findall(r"\{(\w+)\}", st.text or "") + ([st.param] if st.param else []):
                out.setdefault(ph, "query")
    return out


def add_contrast(spec: ToolSpec, siblings: Callable[[str], list[str]]) -> None:
    """Give each test of a lookup a second input: another option the app showed next to the tested one while it
    was explored (Paid next to Shipped), or a query that matches nothing. The generated test calls the tool with
    both and fails when the answers are the same: a tool that ignores its input (an unfiltered list, a search
    that returns everything) passes any expectation taken from that list, but not this."""
    params = lookup_params(spec)
    numbers = {p.name for p in spec.params if p.type in ("number", "integer")}
    for case in spec.tests:
        case.contrast = case.options = None
        if case.setup:
            continue
        for a in case.args:
            kind = params.get(a.name)
            if kind == "query" and a.name in numbers:
                continue  # a number typed into a field (GIMP's Width) is no search: text there would not even convert
            other = NO_MATCH if kind == "query" else next(
                (o for o in siblings(a.value) if o.strip().lower() != a.value.strip().lower()), None) if kind else None
            if other:
                case.contrast = [ArgValue(name=x.name, value=other if x.name == a.name else x.value) for x in case.args]
                case.options = [a.value, other] if kind == "option" else None
                break


def expect_new_words(spec: ToolSpec) -> None:
    """Marks the tests whose expected words have to be new on the screen. Not with a setup (the other task is still there after
    one was deleted), nor for a lookup: its row was on the screen before, and a second input shows that it is chosen."""
    for case in spec.tests:
        if spec.again and any(st.op == "read" for st in spec.steps) and [st for st in spec.steps if st.op == "read"][-1].source == "drawn":
            # A page that was turned is only another picture: what can be read of it is there by chance.
            case.drawn, case.expect_contains, case.expect_equals = True, None, None
        case.fresh = bool(case.expect_contains and not case.setup and not case.contrast and not case.check and not spec.destructive)


def test_by_picture(spec: ToolSpec) -> bool:
    """Has the tests of a tool ask for another picture, when no text of the app tells what it did (a page layout, a table put into
    a note). A name it is given has to be the name of a control. For a value it types, the picture has to be another one with
    another value: else nothing shows that the app took it."""
    named = {p for st in spec.steps if st.op == "click" for p in re.findall(r"\{(\w+)\}", st.name or "")}
    typed = {p.name for p in spec.params} - named
    in_text = {p for st in spec.steps if st.op == "type" for p in re.findall(r"\{(\w+)\}", st.text or "")}
    if typed - in_text or any(st.op == "type" for st in spec.steps) and not typed or any(
            c.drawn or c.setup or c.contrast or c.check for c in spec.tests):
        return False
    for case in spec.tests:
        case.drawn, case.fresh, case.expect_contains, case.expect_equals = True, False, None, None
        if typed:
            case.contrast = [ArgValue(name=a.name, value=another(a.value) if a.name in typed else a.value) for a in case.args]
    return bool(spec.tests)


def another(value: str) -> str:
    """Another value of the same kind: "3" for "2", "Other text" for a text."""
    v = value.strip()
    return str(int(v) + 2) if re.fullmatch(r"\d+", v) else str(float(v) * 2 or 1.0) if re.fullmatch(r"-?\d+\.\d+", v) else f"Other {v or 'text'}"


def read_own_number(spec: ToolSpec, failure: str = "") -> bool:
    """After a test that expected "2 of 3" and read only "of 3", or expected the "of 3" that is always there: a number typed into
    a field is no text of the screen, so the tool reads that field, which shows whether the app took it. False when the tool is
    not of that kind."""
    typed = [st for st in spec.steps if st.op == "type"]
    other = next((st for st in reversed(spec.steps) if st.op == "read"), None)
    if len(typed) != 1 or (typed[0].role or "") not in WRITTEN_ROLES or not re.fullmatch(r"\{\w+\}", typed[0].text or "") or not spec.tests:
        return False
    values = [_filled(typed[0].text, c) for c in spec.tests]
    wants = [(c.expect_equals or c.expect_contains or "").lower() for c in spec.tests]
    if any(st.op == "read" and st.source == "element" and st.name == typed[0].name for st in spec.steps):
        return False
    # "2" expected in the zoom field after the page number 2 was typed: the test means the page number.
    elsewhere = other is not None and other.source == "element"
    if not all(re.fullmatch(r"\d+", v) and (elsewhere if w == v else "not new:" in failure or re.search(rf"(?<!\d){v}(?!\d)", w))
               for v, w in zip(values, wants)):
        return False
    spec.steps = [st for st in spec.steps if st.op != "read"] + [Step(op="read", source="element", role=typed[0].role, name=typed[0].name)]
    for case, value in zip(spec.tests, values):
        case.expect_contains, case.expect_equals, case.fresh = None, value, False
    return True


def leave_open(spec: ToolSpec, failure: str = "") -> bool:
    """After "element not found" in a tool that opens a window, fills it in and closes it again: some apps tell nobody when they
    show a closed window a second time, so it cannot be read any more. The tool leaves the window open instead."""
    first = next((n for n, st in enumerate(spec.steps) if st.op == "type"), None)
    if "element not found" not in failure or first is None or not any(st.op == "click" for st in spec.steps[:first]):
        return False

    def closes(st: Step) -> bool:
        return st.op == "key" and (st.keys or "").lower() == "escape" or st.op == "click" and (st.name or "").lower() == "close"
    kept = [st for st in spec.steps if not closes(st)]
    if len(kept) == len(spec.steps) and spec.leaves_open:
        return False
    spec.steps, spec.leaves_open = kept, True
    return True


def words_of_both(spec: ToolSpec, failure: str) -> bool:
    """After "not repeatable": an app says the same thing in other words the second time ("Your offer will be considered",
    then "Your offer has been updated"). The test expects the words both sentences begin with, at least two and no number."""
    if "not repeatable:" not in failure or len(spec.tests) != 1 or not spec.tests[0].expect_contains:
        return False
    want, best = spec.tests[0].expect_contains.split(), 0
    for line in re.split(r"\\n|\n| \| ", failure):
        same = 0
        for a, b in zip(want, line.split()):
            if a != b or not re.fullmatch(r"[^\W\d_]{2,}", a):
                break
            same += 1
        best = max(best, same)
    if not 2 <= best < len(want):
        return False
    spec.tests[0].expect_contains, spec.tests[0].fresh = " ".join(want[:best]), True
    return True


# Where the mouse pointer is, as an editor's status line writes it: "(7.99, 0.07)".
POINTER = re.compile(r"\(?\s*-?\d+[.,]\d+\s*[,;x]\s*-?\d+[.,]\d+\s*\)?")


def clean_name(name: str, prefix: str) -> str:
    n = re.sub(r"[^a-z0-9_]+", "_", name.lower()).strip("_")
    if not n.startswith(prefix + "_"):
        n = f"{prefix}_{n}"
    return n[:60]


# Words that make a tool name longer without saying more: "open_word_count_dialog" is "open_word_count".
NAME_FILLER = {"the", "a", "an", "this", "that", "currently", "current", "button", "dialog", "dialogue", "window",
               "using", "via", "tool", "then", "and_return"}
NAME_MAX = 48


def simple_name(name: str, prefix: str) -> str:
    """A short tool name: the app prefix, then the words that say what it does. Filler words go, a word repeated
    right after itself goes, and a long name is cut at a word, never inside one. Applying it twice changes
    nothing."""
    n = clean_name(name, prefix)
    rest = n[len(prefix) + 1:].split("_")
    words = [w for w in rest if w and w not in NAME_FILLER] or [w for w in rest if w]
    out: list[str] = []
    for w in words:
        if not out or out[-1] != w:
            out.append(w)
    head = prefix.split("_")
    while out and len(out) > 1 and out[: len(head)] == head:  # "calc_calc_add" said the app twice
        out = out[len(head):]
    name = f"{prefix}_{'_'.join(out)}"
    while len(name) > NAME_MAX and len(out) > 1:
        out = out[:-1]
        name = f"{prefix}_{'_'.join(out)}"
    return name


DESCRIPTION_MAX = 240
_LEAD = re.compile(r"^(use (this tool )?to|this tool|a tool (that|to)|tool (that|to)|call this to|lets you)\s+", re.I)


_ABBREV = re.compile(r"\b(e\.g|i\.e|etc|vs|approx|incl|no|fig)\.$", re.I)


def split_sentences(text: str) -> list[str]:
    """Sentences of a description. Never after "e.g." and the like, and never inside parentheses."""
    out, start, depth = [], 0, 0
    for i, ch in enumerate(text):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        elif ch in ".!?" and depth == 0 and i + 2 < len(text) and text[i + 1] == " " and text[i + 2].isupper() \
                and not _ABBREV.search(text[start:i + 1]):
            out.append(text[start:i + 1].strip())
            start = i + 2
    out.append(text[start:].strip())
    return [x for x in out if x]


def simple_description(text: str, prefix: str = "") -> str:
    """What the tool does in a sentence or two, for the agent that picks it: the first sentence, a sentence that
    names another tool of the app (what to call first), and the sentence that says what it returns. Steps the
    tool takes by itself ("Type the pattern, then read ...") are left out: the agent does not need them."""
    text = " ".join((text or "").split())
    if not text:
        return text
    sentences = split_sentences(text)
    first = _LEAD.sub("", sentences[0])
    first = first[:1].upper() + first[1:]
    keep = [first]
    for x in sentences[1:]:
        if prefix and re.search(rf"\b{re.escape(prefix)}_\w+", x) and x not in keep:
            keep.append(x)
    returns = next((x for x in sentences[1:] if re.search(r"\breturns?\b", x, re.I)), None)
    if returns and returns not in keep:
        keep.append(returns)
    out = " ".join(keep)
    while len(out) > DESCRIPTION_MAX and len(keep) > 1:  # the first sentence always stays whole
        keep.pop(-2 if len(keep) > 2 else -1)
        out = " ".join(keep)
    return out if out.endswith((".", "!", "?")) else out + "."


def simplify_batch(tools: list["ToolSpec"], prefix: str, taken: set[str] | None = None) -> dict[str, str]:
    """Gives a batch of new tools short names and descriptions, and points their tests' setup and check calls at
    the new names. A short name another tool already has keeps the longer one. Returns {old name: new name}."""
    taken = set(taken or ())
    renames: dict[str, str] = {}
    for t in tools:
        short = simple_name(t.name, prefix)
        if short != t.name and short not in taken and short not in renames.values():
            renames[t.name] = short
            t.name = short
        taken.add(t.name)
        t.description = simple_description(t.description, prefix)
    if renames:
        for t in tools:
            for case in t.tests:
                for call in [*case.setup, *([case.check] if case.check else [])]:
                    call.tool = renames.get(call.tool, renames.get(clean_name(call.tool, prefix), call.tool))
            # A description that names a renamed tool names it as it ships.
            for old, new in renames.items():
                t.description = re.sub(rf"\b{re.escape(old)}\b", new, t.description)
    return renames


QUERY_ROLES = {"combo box", "spin button", "search box"}  # fields a tool types its own input into
# A tool that says it returns a computed value (a count, a result) must not read back its own input.
RESULT_WORDS = re.compile(r"\b(counts?|counter|match(es)?|results?|number|total|occurrences?|found|status|output|preview|"
                          r"converted|generated|replaced|substituted)\b", re.I)


def shows_value(st: "Step") -> bool:
    """A control that shows its current value in its name ("Flavor: {flavor}", "Flavor: PCRE2"): reading it
    confirms the choice. The runtime finds it by its label ("Flavor:") whatever value it shows now."""
    return bool(re.match(r"^[^:{}]{2,40}:\s*(\{\w+\}|[^:{}]{1,60})\s*$", st.name or ""))


CELL_ADDRESS = re.compile(r"[A-Z]{1,3}[1-9]\d{0,6}")
CELL = "table cell"
NOT_READABLE_ROLES = {"push button", "button", "menu", "menu item", "menuitem", "toggle button", "link", "page tab", "tab"}
CELL_PARAM = re.compile(r"^(cell|address|cell_address|cell_ref|ref|reference|target|target_cell|at)$", re.I)


def cell_params(spec: ToolSpec) -> list[str]:
    """Parameters that name a cell of a sheet: every test gives them an address ("B2"), or, with no test value,
    their name says so ("cell")."""
    out = []
    for p in spec.params:
        values = [a.value.strip() for c in spec.tests for a in c.args if a.name == p.name]
        if (values and all(CELL_ADDRESS.fullmatch(v.upper()) for v in values)) or (not values and CELL_PARAM.match(p.name)):
            out.append(p.name)
    return out


def fix_cell_steps(spec: ToolSpec) -> None:
    """Point a spreadsheet tool at its cell. Calc shows no Name Box to a tool and a sheet's cells are where its
    results appear, but codegen keeps writing the routes the explorer took by keyboard: type the address into the
    Name Box and press Return, type the value into what had the focus (the sheet's tab), read that tab back. Each
    becomes the cell itself: select it by clicking table cell '{cell}', type into it, read it."""
    params = cell_params(spec)

    def is_return(st: Step | None) -> bool:
        return st is not None and st.op == "key" and (st.keys or "").strip().lower() in ("return", "enter", "kp_enter")

    current: str | None = None  # the cell the tool is on, as a step name ("{cell}" or "B2")
    steps: list[Step] = []
    skip = False
    for i, st in enumerate(spec.steps):
        if skip:
            skip = False
            continue
        nxt = spec.steps[i + 1] if i + 1 < len(spec.steps) else None
        if st.op == "type" and st.role != CELL and is_return(nxt):
            m = re.fullmatch(r"\s*\{(\w+)\}\s*", st.text or "")
            address = ("{" + m.group(1) + "}" if m and m.group(1) in params
                       else (st.text or "").strip() if CELL_ADDRESS.fullmatch((st.text or "").strip()) else None)
            if address:
                # The address typed into a field, then Return: that selects the cell.
                current, skip = address, True
                steps.append(Step(op="click", role=CELL, name=address))
                continue
        if st.op in ("click", "double_click", "type") and st.role == CELL and st.name:
            current = st.name
            skip = st.op == "type" and is_return(nxt)  # typing into a cell ends the edit
        elif st.op == "type" and current and (not st.role or st.role in NOT_READABLE_ROLES):
            # Typed at the sheet's tab, where the focus was: the keys went to the selected cell.
            st = st.model_copy(update={"role": CELL, "name": current})
            skip = is_return(nxt)  # typing into a cell ends the edit: a Return would move the cursor down
        elif st.op == "read" and st.source == "element" and (not st.role or (st.role in NOT_READABLE_ROLES and not shows_value(st))):
            target = current or ("{" + params[0] + "}" if len(params) == 1 else None)
            if target:
                st = st.model_copy(update={"role": CELL, "name": target})
        steps.append(st)
    spec.steps = steps


WRITTEN_ROLES = {"text", "entry", "spin button", "password text", "textbox"}
MARKED = {"radio menu item", "check menu item"}
CLOSES = re.compile(r"^(ok|close|cancel|done|back|dismiss)\b", re.I)


def _filled(text: str | None, case: TestCase) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: next((a.value for a in case.args if a.name == m[1]), m[0]), text or "").strip().lower()


def writes_over(spec: ToolSpec) -> str | None:
    """Two values typed into one field, one after the other: only the last one stays. Seen in a tool that makes an offer: the
    fee and the wage, both in "the spin button without a name", so the club was offered 1,200 for a player."""
    held: dict[tuple[str, str, str], str] = {}
    for st in spec.steps:
        if st.op in ("type", "select") and st.text:
            field = ((st.role or "").lower(), st.name or "", st.css or "")
            before = held.get(field)
            if before and before != st.text and "{" in before and "{" in st.text:
                called = f"the {st.role} '{st.name}'" if st.name else f"the {st.role or 'field'} without a name"
                return (f"it types {before} and then {st.text} into {called}, which is one field: the second replaces the first. "
                        "Name each field as the screens show it, or press Tab between them")
            held[field] = st.text
        elif st.op == "key" or (st.op == "click" and (st.role or "").lower() not in WRITTEN_ROLES):
            held = {}  # Tab went on to the next field, or a button stored what was typed
    return None


def leave_the_opener(spec: ToolSpec) -> None:
    """The state of the button that opens a menu says nothing about the entry that was chosen in it, and an entry without a mark
    (a page layout) has no state: the picture tells."""
    read = next((st for st in reversed(spec.steps) if st.op == "read"), None)
    at = next((n for n, st in reversed(list(enumerate(spec.steps))) if st.op == "click" and st.role == "menu item"), None)
    if read is None or not at or read.source != "state" or read.role not in ("push button", "menu", "menu item") \
            or not any((st.role, st.name) == (read.role, read.name) for st in spec.steps[:at + 1]) or any(st.role in MARKED for st in spec.steps):
        return
    spec.steps = [*spec.steps[:at + 1], Step(op="read", source="texts")]
    test_by_picture(spec)


def fix_reads(spec: ToolSpec) -> str | None:
    """The read of a tool returns what it did, not something that is there anyway (desktop). Three slips, each seen in tools
    that passed: the name of the chosen menu item looked for in the whole screen, another field read than the one filled in,
    and a dialog that was read, closed, and followed by a read of the main window, the only one that is returned."""
    acted = [st for st in spec.steps if st.op in ("click", "double_click", "select", "type")]
    reads = [st for st in spec.steps if st.op == "read"]
    fields = [st for st in acted if st.op == "type" and re.fullmatch(r"\{\w+\}", st.text or "") and st.role not in QUERY_ROLES]
    if not reads and len(fields) == 1 and (fields[0].role or "") in WRITTEN_ROLES and spec.tests and all(
            (c.expect_equals or c.expect_contains or "").strip().lower() == _filled(fields[0].text, c) for c in spec.tests):
        # It expects the value it set and reads nothing: the field shows whether the app took it.
        spec.steps.append(Step(op="read", source="element", role=fields[0].role, name=fields[0].name))
        reads = spec.steps[-1:]
    if not acted or not reads or spec.steps[-1] is not reads[-1] and spec.steps[-1].op not in ("key", "click", "wait"):
        return None
    last = acted[-1]
    if last.role in MARKED and reads[-1].source in ("texts", "window", "element", "drawn") and spec.tests and all(
            c.expect_contains and _filled(c.expect_contains, c) == _filled(last.name, c) for c in spec.tests):
        reads[-1].source, reads[-1].role, reads[-1].name = "state", last.role, last.name
        for case in spec.tests:
            case.expect_contains, case.expect_equals = "checked", None
    entry = next((st for st in reversed(acted) if st.role in MARKED), None)
    if reads[-1].source == "state" and reads[-1].role == "menu" and entry:
        reads[-1].role, reads[-1].name = entry.role, entry.name  # a menu has no mark: the entry chosen in it has
    if reads[-1].source == "state" and reads[-1].role in MARKED:
        chosen = next((n for n, st in enumerate(spec.steps) if st.op == "click" and (st.role, st.name) == (reads[-1].role, reads[-1].name)), None)
        at = spec.steps.index(reads[-1])
        if chosen is not None and chosen < at and all(
                st.op == "wait" or st.op == "key" or (st.op in ("click", "double_click") and (st.role or "") in ("menu", "push button")) for st in spec.steps[chosen + 1:at]):
            del spec.steps[chosen + 1:at]  # the runtime opens the menu again to read the mark
        if reads[-1].role == "radio menu item" and chosen is not None:
            spec.steps[chosen].state = None  # chosen twice it is chosen still
    if reads[-1].source == "element" and reads[-1].role in WRITTEN_ROLES and len(fields) == 1 and fields[0].name != reads[-1].name and spec.tests \
            and all((c.expect_equals or c.expect_contains or "").strip().lower() == _filled(fields[0].text, c) for c in spec.tests):
        reads[-1].role, reads[-1].name = fields[0].role, fields[0].name
    if len(reads) > 1:
        first = spec.steps.index(reads[-2])
        between = [st for st in spec.steps[first + 1:spec.steps.index(reads[-1])] if st.op != "wait"]
        if between and all((st.op == "key" and (st.keys or "").lower() == "escape") or (st.op == "click" and CLOSES.match(st.name or "")) for st in between):
            spec.steps.remove(reads[-1])  # what follows the first read only closes what it read
        else:
            return ("it reads twice and returns only the last read: make one tool for each place it reads, or end with the read "
                    "that matters")
    return None


TOGGLE_LIKE = {"push button", "toggle button", "check box", "checkbox"}
CHECKABLE = {"check box", "checkbox", "radio button", "radio", "switch"}
# Buttons that confirm, close or open something: what they did is elsewhere, never their own state.
NOT_A_TOGGLE = re.compile(r"(?<![a-z])(ok|cancel|close|apply|insert|save|open|new|print|help|next|back|finish|yes|no|delete|"
                          r"remove|add|create|send|search|find|replace|select|more|undo|redo|export|import|scale|resize|convert|crop|"
                          r"rename|run|submit|done|continue|accept|confirm|start|load|merge|flatten|go)(?![a-z])", re.I)


def fix_toggle_steps(spec: ToolSpec, toggles: set[tuple[str, str]],
                     stateless: set[tuple[str, str]] | None = None) -> None:
    """A tool that ends by clicking a toggle (Align Center, Bold) and then reads the window title, its own button or
    nothing proves nothing: none of them changes. What it changed is the toggle's state. Its click is made to turn the
    toggle on (a second call leaves it on instead of turning it off again), it reads the state, and its tests expect
    it on; a tool with no arguments and no test gets that test.

    A toolbar button the exploration never saw checked counts too: a button that is no toggle reads "unchecked"
    before and after, so its test fails as inconclusive instead of a wrong tool shipping.

    `stateless` are buttons a test saw stay "unchecked" after this click (Freeze Panes): they show their effect
    somewhere else, so they are left as plain clicks and the read the model chose."""
    for st in spec.steps:
        if st.state and (st.role, st.name) in (stateless or set()):
            st.state = None
    acted = [st for st in spec.steps if st.op not in ("read", "wait", "key")]
    last = acted[-1] if acted else None
    if last is None or last.op != "click" or not last.name or "{" in last.name or (last.role, last.name) in (stateless or set()):
        return
    known = (last.role, last.name) in toggles
    if not known and any(st.op == "click" and (st.name or "").rstrip().endswith(("...", "\u2026")) for st in acted[:-1]):
        return  # the button that confirms a dialog the tool opened (Image > Scale Image..., then Scale): no toggle
    reads = [st for st in spec.steps if st.op == "read"]
    own = bool(reads) and reads[-1].source == "element" and (reads[-1].role, reads[-1].name) == (last.role, last.name)
    if known:
        if reads and not (reads[-1].source in ("window", "text0", "texts", None) or own):
            return
    elif not ((last.role or "").lower() in TOGGLE_LIKE and not NOT_A_TOGGLE.search(last.name)
              and (not reads or own or reads[-1].source == "window")):
        return
    last.state = last.state or "on"
    spec.steps = [st for st in spec.steps if st.op != "read"] + [Step(op="read", source="state", role=last.role, name=last.name)]
    want = "checked" if last.state == "on" else "unchecked"
    for case in spec.tests:
        case.expect_contains, case.expect_equals = None, want
    if not spec.tests and not spec.params:
        spec.tests = [TestCase(args=[], expect_equals=want)]


CONFIRMS = re.compile(r"_?(ok|yes|no|cancel|close|apply|save|open|done|finish|next|back|continue|accept|confirm)", re.I)


def fix_roles(spec: ToolSpec, seen: dict[str, set[str]] | None) -> None:
    """A control named with a role the screens never gave it ('Align Center' as a toggle button when it was seen as a
    push button) gets the one role it was seen with: the name says which control is meant.
    A cell or a row is data: 'OK' is the button of the dialog, not the status of the players in the table behind it."""
    if not seen:
        return
    for st in spec.steps:
        if not st.role or not st.name or "{" in st.name:
            continue
        if st.name in seen.get(st.role.lower(), set()):
            buttons = [r for r in ("push button", "button") if st.name in seen.get(r, set())]
            if st.op == "click" and st.role.lower() in DATA_ROLES and buttons and CONFIRMS.fullmatch(st.name):
                st.role = buttons[0]
            continue
        roles = [r for r, names in seen.items() if st.name in names and r not in DATA_ROLES] \
            or [r for r, names in seen.items() if st.name in names]
        if len(roles) == 1:
            st.role = roles[0]


DATA_ROLES = {"table cell", "table row", "list item", "tree item"}


def _headers(table: dict[str, Any]) -> list[str]:
    return [str(c).strip() for c in table.get("columns") or [] if str(c).strip()]


def fix_table_reads(spec: ToolSpec, screens: list[list[dict[str, Any]]]) -> None:
    """Point a tool that reads rows at its table when the app shows several at once. `screens` are the tables of the
    screens the exploration saw. A column no table has is dropped. Without one, what the test expects says which table
    is meant: when the longest table of the screen never holds it and a shorter one does, the read is given a column
    only that one has."""
    every = {h.lower() for tables in screens for t in tables for h in _headers(t)}
    wants = [c.expect_contains.strip().lower() for c in spec.tests if c.expect_contains and len(c.expect_contains.strip()) > 2]
    for st in spec.steps:
        if st.op != "read" or st.source not in ("rows", "items"):
            continue
        st.role = None
        if st.name and st.name.strip().lower() not in every:
            st.name = None
        if st.name or len(wants) != 1 or len(spec.tests) != 1:
            continue
        columns: list[str] = []
        for tables in screens:
            named = sorted((t for t in tables if _headers(t)), key=lambda t: -len(t.get("rows") or []))
            holds = [t for t in named if any(wants[0] in str(v).lower() for r in t.get("rows") or [] for v in r)]
            if not holds:
                continue
            if holds[0] is named[0]:
                columns = []
                break
            others = {h for t in named if t is not holds[0] for h in _headers(t)}
            columns += [h for h in _headers(holds[0]) if h not in others]
        if columns:
            st.name = max(dict.fromkeys(columns), key=columns.count)


def _by_param(spec: ToolSpec) -> dict[str, str]:
    """{argument: role} of the arguments that pick a control by its name."""
    out: dict[str, str] = {}
    for st in spec.steps:
        m = re.fullmatch(r"\s*\{(\w+)\}\s*", st.name or "") if st.op in ("click", "double_click") and st.role else None
        if m:
            out.setdefault(m.group(1), st.role.lower())
    return out


def fix_row_names(spec: ToolSpec, screens: list[list[dict[str, Any]]]) -> None:
    """A test names a row by what it is about, not by its place: "6 Viktor Fenelon" is the row of "Viktor Fenelon",
    who is number 7 as soon as somebody is sorted before them."""
    rows = {name for name, role in _by_param(spec).items() if role == "table row"}
    if not rows:
        return
    named: dict[str, str] = {}
    for tables in screens:
        for t in tables:
            if (t.get("columns") or ["-"])[0]:
                continue  # the first column has a name, so its number means something
            for r in t.get("rows") or []:
                if len(r) > 1 and str(r[0]).strip().isdigit() and str(r[1]).strip():
                    named[f"{str(r[0]).strip()} {str(r[1]).strip()}"] = str(r[1]).strip()
    for case in spec.tests:
        for a in [*case.args, *(a for call in case.setup for a in call.args)]:
            if a.name in rows:
                a.value = named.get(a.value.strip(), a.value)


def uses_seen_controls(spec: ToolSpec, seen: dict[str, set[str]] | None) -> bool:
    """Whether the tool clicks at least one control by a fixed name and every control it names was on the screens."""
    if not seen:
        return False
    named = [st for st in spec.steps if st.op in ("click", "double_click", "type", "select") and st.role and st.name
             and "{" not in st.name and not (st.role.lower() == CELL and CELL_ADDRESS.fullmatch(st.name))]
    return any(st.op in ("click", "double_click") for st in named) and \
        all(st.name in seen.get(st.role.lower(), set()) for st in named)


def seen_toggles(lines: list[str]) -> set[tuple[str, str]]:
    """(role, name) of the controls the exploration saw checked: toggles, whatever their role says."""
    out = set()
    for line in lines:
        parsed = parse_element_line(line)
        if parsed and parsed[1] and "checked" in parsed[2]:
            out.add((parsed[0], parsed[1]))
    return out


def safe_arg(name: str) -> str:
    """An argument name Python takes: "from" (a report's first date) is a word of the language, and one such name made
    the whole generated server a syntax error, so every tool in it failed its test."""
    return f"{name}_" if iskeyword(name) or name in ("rt", "APP", "SPECS") else name


def safe_args(spec: ToolSpec) -> None:
    """Renames such arguments everywhere the spec names them: its steps, its tests, and the calls its tests make to
    other tools (whose arguments get the same new names)."""
    own = {p.name for p in spec.params}

    def slots(text: str | None) -> str | None:
        return text and re.sub(r"\{(\w+)\}", lambda m: f"{{{safe_arg(m[1]) if m[1] in own else m[1]}}}", text)
    for p in spec.params:
        p.name = safe_arg(p.name)
    for st in spec.steps:
        st.name, st.text, st.keys, st.css, st.row = (slots(v) for v in (st.name, st.text, st.keys, st.css, st.row))
        st.param = st.param and safe_arg(st.param)
        st.when = st.when and [safe_arg(w) for w in st.when]
    for case in spec.tests:
        calls = [case.args, case.contrast or [], *(s.args for s in case.setup), *([case.check.args] if case.check else [])]
        for a in (a for args in calls for a in args):
            a.name = safe_arg(a.name)


# An app that says no ("No CodeBox is Selected.", "Unable to fetch favicon"): a test that waits for it proves that the tool does not work.
REFUSED = re.compile(r"^(error\b|unable to|can ?not|can't|could ?n.t|could not|failed to)|^no\b.{1,40}\b(is|are|was|were)? ?(selected|open|opened|found)\b"
                     r"|\b(was|were) not found\b|\bnot found[.!]?$", re.I)


def validate_spec(spec: ToolSpec, allowed_evidence: set[int], results: list[dict[str, Any]] | None = None,
                  capabilities: set[int] | None = None, toggles: set[tuple[str, str]] | None = None,
                  seen: dict[str, set[str]] | None = None, stateless: set[tuple[str, str]] | None = None,
                  desktop: bool = False) -> str | None:
    """Static checks before a spec is rendered. Returns a reason when rejected.

    `results` are the controls where the app shows results (see pipeline.result_targets), most used
    first. A read that names no control, or names a button (whose value is only its label), is pointed
    at the first of them: the model knew the procedure and only forgot where to look."""
    # A read that names no control (or a button) is pointed at the control results appear in, when there is only
    # one (an editor's document). With several (a web page's result fields) a guess is often wrong: the model is
    # told which ones exist instead.
    controls = [r for r in results or [] if r.get("role") and not r.get("input")]
    # A sheet's cells are one place results show in, but which cell is the tool's to say: never guessed.
    pointable = [r for r in controls if r.get("role") != "table cell"]

    def weight(r: dict[str, Any]) -> int:  # changes by other actions than typing into it
        return int(r.get("count") or 0) - int(r.get("typed") or 0)
    # One control, or one that changes far more than the others (a document next to a font size field).
    where = controls[0] if len(controls) == 1 or (
        len(controls) > 1 and weight(controls[0]) >= max(5, 5 * max(weight(r) for r in controls[1:]))) else None
    if where not in pointable:
        where = None
    options = " or ".join(f"{r['role']} '{r['name']}'" for r in controls[:3])
    status_text = any(not r.get("role") for r in results or [])  # results also show up as visible text
    typed_queries: set[tuple[str, str]] = set()
    if not spec.steps:
        return "no steps"
    safe_args(spec)
    if len({p.name for p in spec.params}) < len(spec.params):
        return "two arguments have the same name"
    if any(r.get("role") == CELL for r in results or []):
        fix_cell_steps(spec)
    fix_roles(spec, seen)
    for st in spec.steps:
        if st.state and (st.op != "click" or NOT_A_TOGGLE.search(st.name or "")):
            st.state = None  # "on" is how a click leaves a toggle: on a read, or on an OK or Finish, it means nothing
    if desktop:
        leave_the_opener(spec)
    fix_toggle_steps(spec, toggles or set(), stateless)
    if any(POINTER.fullmatch(want := (c.expect_equals or c.expect_contains or "").strip())
           and not any(a.value.strip() and a.value.strip() in want for a in c.args) for c in spec.tests):
        return ("its test expects a pair of numbers like the position of the mouse pointer, which says nothing about what the tool "
                "did: expect a word of the result")
    if refused := next((w for c in spec.tests if REFUSED.search(w := (c.expect_equals or c.expect_contains or "").strip())
                        and not any(a.value.strip() and a.value.strip() in w for a in c.args)), None):
        return (f"its test expects {refused[:80]!r}, what the app says when it did not do it: set up first what the tool needs (select the "
                "thing, create one with another tool, a value that exists) and expect what the app shows when it worked")
    if spec.steps[-1].op == "read" and spec.steps[-1].source == "state" and (spec.steps[-1].role, spec.steps[-1].name) in (stateless or set()):
        return (f"the {spec.steps[-1].role} '{spec.steps[-1].name}' shows no checked state, before and after the click: read its effect where "
                "it shows (a field, a text, or the picture's texts with source drawn)")
    # A tool built from a catalog capability is grounded in the recorded path it names, and one that only uses
    # controls the screens showed (a toolbar's Underline next to the Bold an explorer clicked) in those controls:
    # its test in the real app decides the rest.
    if not any(e in allowed_evidence for e in spec.evidence) and not (capabilities and spec.capability in capabilities) \
            and not uses_seen_controls(spec, seen):
        return "no supporting evidence from confident knowledge"
    if problem := writes_over(spec) or (fix_reads(spec) if desktop else None):
        return problem
    params = {p.name for p in spec.params}
    last_target = None
    for st in spec.steps:
        if st.op == "read" and st.source == "element" and not st.role and last_target is not None:
            # "Read what I just typed into": the element of the previous step.
            st.role, st.name = last_target.role, last_target.name
        if st.op == "read" and st.source == "state" and not st.role and last_target is not None and last_target.op == "click":
            st.role, st.name = last_target.role, last_target.name  # the toggle it just clicked
        if st.op == "read" and st.source == "element" and st.role in NOT_READABLE_ROLES and not shows_value(st) and desktop \
                and last_target is not None and last_target.op == "type" and last_target.role not in QUERY_ROLES:
            st.role, st.name = last_target.role, last_target.name  # the field it filled in last, not the result shown elsewhere
        if st.op == "read" and st.source == "element" and where and (not st.role or (st.role in NOT_READABLE_ROLES and not shows_value(st))):
            st.role, st.name = where["role"], where["name"]
        if st.op == "read" and st.source == "element" and status_text and (st.role, st.name) in typed_queries:
            # Reading the search field the tool typed into returns the query it was given, never a result:
            # the count or status ("2 occurrences") is visible text next to it.
            st.source, st.role, st.name = "texts", None, None
        if st.op == "type" and st.role in QUERY_ROLES:
            typed_queries.add((st.role, st.name))
        if st.op in ("click", "double_click", "type", "select", "drag") and st.role:
            last_target = st
        if st.op in ("click", "double_click", "type", "select", "drag", "upload") and not st.role:
            return f"step {st.op} has no role"
        if st.op == "navigate" and not (st.text or "").startswith("/"):
            return "navigate takes the path of a page of the app, starting with /, never another site"
        if st.op == "read" and st.source == "element" and st.role in ("radio menu item", "check menu item"):
            st.source = "state"
        if st.op == "read" and st.source == "element" and desktop and (
                not st.role or (st.role in NOT_READABLE_ROLES and not shows_value(st))) and not options:
            st.source, st.role, st.name = "texts", None, None  # a button's label is no result, and no control has no value
        if st.op == "read" and st.source in ("element", "state") and not st.role:
            return "read of an element needs its role" if st.source == "element" else "read of a state needs its role"
        if st.state and not (st.op == "click" and st.role):
            return "state is only for a click on a toggle"
        if st.op == "read" and st.source == "element" and st.role in NOT_READABLE_ROLES and not shows_value(st):
            return (f"read of a {st.role} returns its label, not a result: read "
                    + (f"where results appear ({options}, source element) or the visible text (source texts)" if options
                       else "the text, label or document instead"))
        if st.op == "click_each_char" and st.param not in params:
            return f"click_each_char uses unknown param {st.param}"
        for field in (st.name, st.text, st.keys, st.css, st.row):
            for ph in re.findall(r"\{(\w+)\}", field or ""):
                if ph not in params:
                    return f"placeholder {{{ph}}} is not a parameter"
    for p in spec.params:
        if not p.name.isidentifier():
            return f"bad parameter name {p.name}"
    last = spec.steps[-1]
    if (last.op == "read" and last.role in CHECKABLE and last.source in (None, "element") and spec.tests
            and all((c.expect_equals or c.expect_contains or "").strip().lower() in ("checked", "unchecked") for c in spec.tests)):
        last.source = "state"  # reading a checkbox gives its name: the test asks for its tick
    if last.op == "read" and last.source == "state":
        for case in spec.tests:
            # "checked" is in "unchecked": a state is expected whole.
            if (case.expect_contains or "").strip().lower() in ("checked", "unchecked"):
                case.expect_contains, case.expect_equals = None, case.expect_contains.strip().lower()
        ends = {(c.expect_equals or "").strip().lower() for c in spec.tests}
        if ends in ({"checked"}, {"unchecked"}) and "toggle" not in spec.name:
            for st in spec.steps:  # "mark as done" called twice must not take the tick away again
                if st.op == "click" and (st.role, st.name) == (last.role, last.name) and st.state is None:
                    st.state = "on" if ends == {"checked"} else "off"
    # A cell a formula was typed into shows its result, not the formula: reading it back is reading the result.
    typed = {(st.role, st.name) for st in spec.steps if st.op == "type" and st.role and st.role != CELL}
    for st in spec.steps:
        if st.op != "read" or st.source != "element" or (st.role, st.name) not in typed:
            continue
        outputs = [r for r in results or [] if not r.get("input") and (r.get("role"), r.get("name")) not in typed][:3]
        hint = " or ".join(f"{r['role']} '{r['name']}' (source element)" if r.get("role") else "the visible text (source texts)"
                           for r in outputs) or "a control the tool did not type into"
        if not RESULT_WORDS.search(f"{spec.description} {spec.returns}"):
            continue  # a tool that writes text (a new row's fields) reads it back: that is its result
        # "Substitute" typed a pattern, a text and a replacement, then read the replacement back, while one
        # other control shows results ("Substitution result"): read that. The test proves whether it was right.
        own = [r for r in outputs if r.get("role")]
        to = where if where and (where["role"], where["name"]) not in typed else own[0] if len(own) == 1 else None
        if to:
            st.role, st.name = to["role"], to["name"]
            continue
        if status_text and not controls:
            st.source, st.role, st.name = "texts", None, None
            continue
        if len(typed) > 1:
            return (f"it reads back {st.role} '{st.name}', a field it typed into, so it returns its own input: "
                    f"read where the result appears: {hint}")
        return (f"it says it returns {spec.returns!r} but reads back {st.role} '{st.name}', the field it typed into, "
                f"which only holds its input: read where the result appears: {hint}")
    for case in spec.tests:
        if not case.setup and case.expect_equals is not None and not case.expect_equals.strip():
            # An empty cell or field reads as '' in a fresh app, whatever the tool did.
            return ("its test expects an empty result, which a fresh app gives whatever the tool did: set up a value "
                    "with another tool of this answer and expect that value")
    reads_page = any(st.op == "read" and st.source in ("texts", "page", "drawn") for st in spec.steps)
    for case in spec.tests:
        expected = (case.expect_contains or "").strip()
        if reads_page and case.expect_contains is not None and len(expected) < 4:
            # "i" or "42" is somewhere in the whole page's text whatever the tool did.
            return (f"its test expects only {expected!r} in all the visible text, which is there whatever the tool did: "
                    "expect a longer, specific result")
    clicked = [(st.name or "").lower() for st in spec.steps if st.op in ("click", "double_click") and st.name]
    for case in spec.tests:
        expected = (case.expect_contains or case.expect_equals or "").strip().lower()
        if len(expected) >= 3 and any(expected in name for name in clicked) and not any(expected in a.value.lower() for a in case.args):
            # "Explanation" after clicking "Explanation": the label is on screen whatever the tool did.
            return (f"its test expects {expected!r}, the label of a control the tool clicks, which is shown whatever "
                    "the tool did: expect a value that depends on the tool's input or on data the test setup created")
    used = {n for st in spec.steps for n in (st.param, st.state_from) if n} | {ph for st in spec.steps for field in (st.name, st.text, st.keys, st.css, st.row)
                                                         for ph in re.findall(r"\{(\w+)\}", field or "")}
    for p in spec.params:
        if p.name not in used:
            # "percent(a)" that clicks a fixed '2' and '0': the caller's value never reaches the app.
            return (f"parameter {p.name} is never used by a step, so the value a caller gives is ignored: put {{{p.name}}} "
                    "where the steps type or click it (click_each_char for a keypad), or drop the parameter")
    return None


def expectation_met(output: str, case: TestCase) -> bool:
    out = (output or "").strip()
    if case.expect_equals is not None:
        if out == case.expect_equals.strip():
            return True
        try:
            return abs(float(out.replace(",", ".")) - float(case.expect_equals)) < 1e-9
        except ValueError:
            return False
    if case.expect_contains is not None:
        return case.expect_contains.strip().lower() in out.lower()
    return bool(out)


# Controls and tool names that remove or wipe data. "remove_contact" is destructive whatever the HTTP method
# behind it, so the tool's own name counts as much as the buttons it clicks.
DESTROY_RX = _DESTROY_RX


def _named(pattern: str, name: str) -> bool:
    """Whether a step's control name ("Delete {title}") can be the control `name` ("Delete Buy milk")."""
    parts = re.split(r"\{\w+\}", pattern.strip())
    return bool(re.fullmatch(".+?".join(re.escape(p) for p in parts), name.strip(), re.I))


def _searched_for(spec: ToolSpec, click: Step) -> bool:
    """Whether the click opens what the tool searched for: "{contact}" after {contact} was typed into the search. Its
    name could be anything, "Send file" too, but it is an entry: the value is checked when the tool is called."""
    from nightskill.drivers.words import SEARCH_RX

    arg = (click.name or "").strip()
    if not re.fullmatch(r"\{\w+\}", arg):
        return False
    before = spec.steps[:next((i for i, s in enumerate(spec.steps) if s is click), 0)]
    return any(s.op == "type" and s.text == arg and ((s.role or "").lower() in QUERY_ROLES or SEARCH_RX.search(s.name or ""))
               for s in before)


def leaves_its_window(spec: ToolSpec, key: Step) -> bool:
    """Whether the key only closes the window that the tool opened to read it."""
    from nightskill.runtime.ns_runtime import _leaves_its_window

    return _leaves_its_window([s.model_dump() for s in spec.steps], next(i for i, s in enumerate(spec.steps) if s is key))


def annotate(spec: ToolSpec, flagged: set[tuple[str, str]] | None = None) -> ToolSpec:
    """Set the MCP hints of a tool from what it does, not from a hand-kept list of names.

    Destructive: a step clicks a control an explorer flagged as dangerous and never clicked (`flagged`, as
    (role, name)), a control or key that removes or wipes data, or the tool's own name says it removes
    something. A tool already marked destructive (its test saw rows disappear) stays destructive.
    Read-only: the tool changes nothing (see `writes`) and is not destructive."""
    from nightskill.agents.safety import DANGER_KEYS

    if spec.form:  # its buttons open the form and confirm or cancel it, nothing else
        spec.read_only, spec.destructive, spec.destructive_why = spec.form == "read", False, None
        return spec
    why = spec.destructive_why if spec.destructive else None
    clicks = [st for st in spec.steps if st.op in ("click", "double_click", "select") and st.name]
    # The plainest reason first: a flagged control by its exact name, a removing control or key, then a flagged
    # control a placeholder could stand for. "Delete {title}" is a single delete, not the flagged "Delete all".
    for st in clicks:
        hit = next((n for r, n in flagged or () if (not r or not st.role or r == st.role)
                    and n.strip().lower() == st.name.strip().lower()), None)
        if not why and hit:
            why = f"clicks {st.role or 'control'} '{hit}', which exploration flagged as dangerous"
    for st in spec.steps:
        if why:
            break
        if st.op == "key" and (st.keys or "").lower().replace(" ", "") in DANGER_KEYS and not leaves_its_window(spec, st):
            why = f"presses {st.keys}"
        elif st in clicks and DESTROY_RX.search(st.name or ""):
            why = f"clicks {st.role or 'control'} '{st.name}'"
    never: list[str] = []
    for st in clicks:
        hits = [n for r, n in flagged or () if (not r or not st.role or r == st.role) and _named(st.name, n)]
        if hits and _searched_for(spec, st):
            never += [n for n in hits if n not in never]
            continue
        if re.fullmatch(r"\{\w+\}", st.name.strip()):  # it opens an entry or picks a filter: the runtime refuses those names
            never += [n for n in hits if n not in never]
            continue
        hit = next(iter(hits), None)
        if not why and hit:
            why = f"clicks {st.role or 'control'} '{st.name}', which can be '{hit}', flagged as dangerous by exploration"
    if not why and DESTROY_RX.search(spec.name.replace("_", " ")):
        why = f"its name says it removes data ({spec.name})"
    spec.destructive = bool(why)
    spec.destructive_why = why
    spec.never = never[:200] or None
    spec.read_only = not why and not changes_state(spec)
    return spec


def changes_state(spec: ToolSpec) -> bool:
    """Whether a tool may change the app: what `only_reads` of the runtime does not know as a lookup."""
    from nightskill.runtime.ns_runtime import only_reads

    return not only_reads(spec.model_dump())


# Controls that reach other people or spend money: a test would do it for real, so a tool that presses one is
# built from the evidence and ships untested when its confidence is high enough, never tested.
ENTER_KEYS_RX = re.compile(r"(^|\+)(return|enter|kp_enter)$", re.I)


def name_the_contact(spec: ToolSpec) -> ToolSpec:
    """A tool that reaches others, for anyone: built from a run that wrote to one person, it sometimes comes back with
    that person in its steps (search 'Ada', click 'Ada ❤️') and only the message as an argument. The name becomes the
    first argument, and the test keeps the person the run saw. A tool that does not act for real stays as it is:
    searching the settings for 'Dark mode' and opening it is one task."""
    from nightskill.drivers.words import SEARCH_RX

    typed = next((i for i, s in enumerate(spec.steps) if s.op == "type" and s.text and "{" not in s.text
                  and SEARCH_RX.search(s.name or "")), None)
    if typed is None or not acts_for_real(spec):
        return spec
    who = fold(spec.steps[typed].text)
    opened = next((s.name for s in spec.steps[typed + 1:] if s.op in ("click", "double_click") and s.name
                   and "{" not in s.name and who and who in fold(s.name)), None)
    if opened is None:
        return spec
    arg = next(a for a in ("contact", "recipient", "chat_name") if a not in {p.name for p in spec.params})
    text = spec.steps[typed].text or ""
    # longest first: the entry's own name ("Ada ❤️") holds what was typed ("Ada")
    literals = sorted({opened, text}, key=len, reverse=True)

    def open_up(value: str | None) -> str | None:
        for lit in literals:
            value = re.sub(rf"(?<!\w){re.escape(lit)}(?!\w)", f"{{{arg}}}", value) if value else value
        return value

    out = spec.model_copy(deep=True)
    out.steps[typed].text = f"{{{arg}}}"
    for s in out.steps[typed + 1:]:
        s.name = open_up(s.name)
    out.params.insert(0, Param(name=arg, type="string", description="The person or chat to open, as the app names it."))
    for case in out.tests:
        case.args.insert(0, ArgValue(name=arg, value=opened))
    out.name = re.sub(r"_to_\w+$", "", out.name)
    out.description = f"For any {arg.replace('_', ' ')}: {open_up(out.description)}".replace(f"{{{arg}}}", f"the {arg.replace('_', ' ')}")
    return out


_BULK = re.compile(r"(all|every\w*|selected|completed|done|finished|history|account|list|tümü\w*|hepsi\w*|alle\w*|tou[ts]\w*|tod[oa]s?)\b", re.I)


def name_the_row(spec: ToolSpec, seen: dict[str, set[str]]) -> None:
    """A click on "Delete {title}" where every row has a plain "Delete" (a screen shows its row as 'Buy milk Delete'):
    the control is named "Delete", and the argument names its row."""
    for st in spec.steps:
        m = re.fullmatch(r"\s*(?:(\{\w+\})\s+([^{}]+)|([^{}]+?)\s+(\{\w+\}))\s*", st.name or "") if st.op == "click" and not st.row else None
        if not m or not st.role:
            continue
        item, bare = (m.group(1) or m.group(4)), (m.group(2) or m.group(3)).strip()
        names = seen.get(st.role.lower(), set())
        head, tail = ("", f" {bare}") if m.group(1) else (f"{bare} ", "")
        own = [n for n in names if n.startswith(head) and n.endswith(tail) and len(n) > len(head + tail)
               and not _BULK.match(n[len(head):len(n) - len(tail)].strip())]
        if bare in names and not own:
            st.name, st.row, st.css = bare, item, None


def bulk_nobody_asked(spec: ToolSpec, targets: list[str]) -> str | None:
    """Why a tool that deletes everything ("Delete all", "Clear completed") must not ship from a run for the user's tasks
    when none of them says so: it was seen next to the Delete of one item."""
    from nightskill.agents.safety import undoes

    for st in spec.steps:
        if st.op in ("click", "double_click") and undoes(st.name or "") and "{" not in (st.name or "") and not st.row \
                and any(_BULK.match(w) for w in re.findall(r"\w+", st.name or "")) \
                and not any(_BULK.match(w) for g in targets for w in re.findall(r"\w+", g)):
            return f"it presses '{st.name}', which takes away more than any task you named"
    return None


def no_item_named(spec: ToolSpec) -> str | None:
    """Why a tool that deletes and is never tested must not ship: nothing in it says which item. It takes an argument, but
    its Delete is the first one of the page, or it is reached with Tab."""
    from nightskill.agents.safety import undoes

    n = next((i for i, st in enumerate(spec.steps) if st.op in ("click", "double_click") and undoes(st.name or "")
              and st.role not in ("listitem", "list item", "row", "table row")), None)
    if n is None or not spec.params:
        return None
    st = spec.steps[n]
    if "{" in f"{st.name or ''}{st.row or ''}":
        st.css = None  # the stable selector of one item's button would delete that one, whatever is asked for
        return None
    if any(
            "{" in f"{b.name or ''}{b.row or ''}" for b in spec.steps[:n] if b.op in ("click", "double_click") and b.role != "listitem"):
        return None
    return (f"its click on '{st.name}' does not say which item: with a control of that name in every row, give the step "
            "`row` with the argument that names the item (row \"{title}\"), or open the item by its name first")


def acts_for_real(spec: ToolSpec, rules: list[str] | None = None, own_account: bool = False) -> str | None:
    """Why calling the tool would act for real, so its test must not run: it presses a control that reaches other
    people (Send, Post, Reply...), presses Enter in a message box, or, in a run in your own account
    (learn --account, `own_account`), presses a control that changes the account (Delete, Archive, Leave...), or a Delete that the app's `rules` (see
    agents/safety.py app_rules) kept the explorers from pressing. None otherwise."""
    from nightskill.agents.safety import forbidden_by_rules, undoes
    from nightskill.drivers.base import account_mode
    from nightskill.drivers.words import ACCOUNT_DANGER_RX, COMPOSER_RX, MESSAGE_RX, SEARCH_RX

    account = own_account or account_mode()
    last_typed = None
    for st in spec.steps:
        # The control's name, and what the page calls it whatever language it shows ("compose-box-input").
        name = " ".join(x for x in (st.name, re.sub(r"[\W_]+", " ", st.css or "").strip()) if x)
        lookup = (st.role or "").lower() in QUERY_ROLES | {"searchbox"}
        looks_up, says_message = bool(SEARCH_RX.search(name)), bool(MESSAGE_RX.search(name))
        # "Search messages" is a search, "Message Ara" is not: in your own account the doubtful one is not tested.
        message = not lookup and (says_message and (account or not looks_up) or bool(COMPOSER_RX.search(name)) and not looks_up)
        if st.op == "type":
            # In your own account, Enter after typing anywhere but in a search may send, whatever the field is called.
            last_typed = name if message or (account and not lookup and not looks_up) else None
            if account and message:
                return f"writes into '{st.name or name}', where others may see it"
        if st.op == "upload":
            return f"uploads a file to '{st.name or name}', where others may see it"
        if st.op in ("click", "double_click", "select"):
            label = f"{name} {st.text or ''}" if st.op == "select" else name
            if m := OUTWARD_RX.search(label):
                return f"presses '{name}' ({m.group(0).lower()}), which reaches other people"
            if account and (m := ACCOUNT_DANGER_RX.search(label)) and not SEARCH_RX.search(label):
                return f"presses '{name}' ({m.group(0).lower()}), which changes your account"
            if undoes(st.name or "") and forbidden_by_rules(st.name or "", rules or []):
                return f"presses '{st.name}', and what that deletes does not come back"
        if st.op == "key" and last_typed is not None and any(ENTER_KEYS_RX.search(k) for k in (st.keys or "").split()):
            return f"presses Enter in '{last_typed}', which sends it"
        if st.op == "type" and "\n" in (st.text or "") and message:
            return f"types a line break into '{name}', which sends it"
    return None


SEEN_CONFIDENCE = 0.85


def confidence_from_evidence(spec: ToolSpec, seen: dict[str, set[str]], seen_css: set[str]) -> ToolSpec:
    """A tool that acts for real ships on its confidence, and the model's number for the same evidence moves a few
    points from run to run. What can be checked is checked here: when every control it clicks or types into was on a
    recorded screen, and it ends with a control that was seen or with Return in a message field, which is how
    messengers send, the confidence is at least SEEN_CONFIDENCE. It never lowers the model's own.

    On its way to that control it may open a page or press Return in a search field: when that leads nowhere, the
    control is not there and nothing is pressed."""
    from nightskill.drivers.words import COMPOSER_RX, MESSAGE_RX, SEARCH_RX
    from nightskill.agents.safety import undoes

    last_typed, in_search = "", False
    for n, st in enumerate(spec.steps):
        if st.op in ("read", "wait"):
            continue
        on_the_way = any(s.op in ("click", "double_click") for s in spec.steps[n + 1:])
        if st.op == "navigate" and on_the_way and not (undoes(st.text or "") or OUTWARD_RX.search(st.text or "")):
            continue
        if st.op == "key":
            keys = (st.keys or "").split()
            if any(ENTER_KEYS_RX.search(k) for k in keys) and not (in_search and on_the_way) \
                    and not (MESSAGE_RX.search(last_typed) or COMPOSER_RX.search(last_typed)):
                return spec
            continue
        if st.op not in ("click", "double_click", "type", "select") or not st.role:
            return spec
        names = seen.get(st.role.lower(), set())
        pattern = fold(re.sub(r"\{\w+\}", "\0", st.name or "")).split("\0")
        match = re.compile(".+".join(re.escape(p) for p in pattern))
        if not (st.css and st.css in seen_css) and not any(n and match.fullmatch(fold(n)) for n in names):
            return spec
        if st.op == "type":
            last_typed = f"{st.name or ''} {re.sub(r'[^a-zA-Z]+', ' ', st.css or '')}"
            in_search = st.role.lower() in ("searchbox", "search box") or bool(SEARCH_RX.search(st.name or ""))
    if spec.confidence < SEEN_CONFIDENCE:
        spec.confidence = SEEN_CONFIDENCE
        spec.confidence_why = f"every control it uses was on a recorded screen. {spec.confidence_why or ''}".strip()
    return spec


UNTESTED_NOTE = "Not tested, since it acts for real"
ASKED_NOTE = "Call it when the user asked for it."


def mark_untested(spec: ToolSpec, why: str) -> ToolSpec:
    """A tool that acts for real ships without a test: destructive (a policy of the user's can
    ask before each call), and its description says so, with its confidence, to the agent that would call it."""
    spec.untested = why
    spec.destructive = True
    spec.destructive_why = spec.destructive_why if (spec.destructive_why or "").startswith("acts for real") \
        else f"acts for real: {why}"
    spec.read_only = False
    if UNTESTED_NOTE not in spec.description:
        spec.description = (f"{spec.description.rstrip()} {UNTESTED_NOTE} (it {why}); built from the controls seen "
                            f"while exploring, confidence {spec.confidence:.2f}. "
                            + ASKED_NOTE)
    if _written([s.model_dump() for s in spec.steps]) is not None and "`status`" not in spec.returns:
        spec.returns = ('`status`: "sent" when the app shows the message as sent, else "not confirmed" and why; '
                        f"`screen`: {spec.returns}")
    return spec


def mcp_annotations(spec: ToolSpec) -> dict[str, bool]:
    """The ToolAnnotations of a rendered tool. Every tool drives one local app, so none is open-world."""
    if spec.read_only is None and spec.destructive is None:
        annotate(spec)
    out = {"readOnlyHint": bool(spec.read_only), "openWorldHint": False}
    if not spec.read_only:
        out["destructiveHint"] = bool(spec.destructive)
    return out


def parse_element_line(line: str) -> tuple[str, str, set[str]] | None:
    """(role, name, flags) of one element line of a recorded screen: "e111 text 'Decimal' value='1' [editable]"."""
    from nightskill.drivers.base import parse_short

    if not re.match(r"^e\d+\s", line.strip()):
        return None
    role, name, rest = parse_short(line)
    if not role:
        return None
    flags = re.search(r"(?:^|\s)\[([a-z, ]+)\]", rest)
    return role.lower(), name.strip(), {f.strip() for f in flags.group(1).split(",")} if flags else set()


def seen_controls(lines: list[str]) -> dict[str, set[str]]:
    """{role: {names}} of every control the exploration saw, from the element lines of the recorded screens."""
    from nightskill.drivers.base import parse_short

    out: dict[str, set[str]] = {}
    for line in lines:
        if re.match(r"^e\d+\s", line.strip()):
            role, name, _ = parse_short(line)
            if role:
                out.setdefault(role.lower(), set()).add(name.strip())
    return out


def _close(name: str, names: set[str], n: int = 4) -> list[str]:
    import difflib

    return difflib.get_close_matches(name, sorted(x for x in names if x), n=n, cutoff=0.5)


def grounding_problem(spec: ToolSpec, seen: dict[str, set[str]]) -> str | None:
    """Every control a tool names must be one the exploration saw, with that role, and every test value of an
    argument that picks a control by its name ("{style}") must be the name of one: a test that fails because an
    argument names nothing on the screen says nothing about the tool. Returns what to fix, or None."""
    if not seen:
        return None
    every = set().union(*seen.values())
    for st in spec.steps:
        if st.op not in ("click", "double_click", "type", "select", "upload") or not st.role or st.name is None:
            continue
        names = seen.get(st.role.lower(), set())
        if "{" in st.name:
            continue  # named after data or an argument ("Delete {title}"): the test values are checked below
        if st.name in names or (st.op == "type" and st.name == ""):
            continue
        if st.op == "type" and names == {""}:
            st.name = ""  # the app has only one kind of this field and gives it no name: the label is the model's own
            continue
        same = {n for n in names if fold(n) == fold(st.name)} if fold(st.name) else set()
        if len(same) == 1:  # written without its emoji or accents: the control's own name, as the screen shows it
            st.name = same.pop()
            continue
        cut = {n for n in names if len(n) >= CUT_NAME - 1 and st.name.startswith(n.rstrip())}
        if len(cut) == 1:  # the screens cut long names short: the whole name is that control, named as they show it
            st.name = cut.pop()
            continue
        if st.role.lower() == "table cell" and CELL_ADDRESS.fullmatch(st.name):
            continue  # a sheet lists only the cells that hold a value: any address is a cell
        if st.name in every:
            roles = sorted(r for r, ns in seen.items() if st.name in ns)
            return f"'{st.name}' was seen as {' / '.join(roles)}, not as {st.role}: use the role the screen shows"
        written = st.op == "type" or st.role.lower() in WRITTEN_ROLES
        if written and names == {""}:
            st.name = ""  # none of these fields has a name: the label is the model's own
            continue
        near = _close(st.name, names or every)
        if not near and len(names - {""}) <= 8:
            near = sorted(names - {""})
        return (f"the exploration never saw a {st.role} named '{st.name}'"
                + (f"; close names it saw: {near}" if near else "") + ". Copy names exactly from the route and the screens"
                + (f". One {st.role} has no name: for that one leave the name empty" if written and "" in names else ""))
    by_param = _by_param(spec)
    for case in spec.tests:
        if case.setup:
            continue  # the setup creates what the argument names
        for a in case.args:
            role = by_param.get(a.name)
            if role == CELL and CELL_ADDRESS.fullmatch(a.value.strip().upper()):
                continue  # any address is a cell of the sheet
            if role == "table row" and a.value.strip() and any(
                    f" {a.value.strip().lower()} " in f" {n.lower()} " for n in seen.get(role, ())):
                continue  # a row by the cell a person calls it by, "Armchair" for "Armchair 120": the driver finds it so too
            if role and seen.get(role) and a.value.strip() not in seen[role] \
                    and fold(a.value) not in {fold(n) for n in seen[role]}:
                near = _close(a.value.strip(), seen[role])
                return (f"its test passes {a.name}={a.value!r}, but no {role} with that name was seen, so the click "
                        f"finds nothing: use one the screens show" + (f", e.g. {near}" if near else ""))
    return None
