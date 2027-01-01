"""Specs -> FastMCP server + Agent Skills (no sandbox needed)."""

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastmcp import Client

from nightskill.generation import render as R
from nightskill.generation import specs as S

HUB = Path(__file__).resolve().parent.parent / "outputs"

APP = {"name": "calculator", "title": "Calculator", "kind": "desktop", "launch": "galculator", "process": "galculator"}


def multiply() -> S.ToolSpec:
    return S.ToolSpec(
        name="calculator_multiply",
        description="Multiply two numbers with the calculator.",
        params=[S.Param(name="a", type="number", description="first"), S.Param(name="b", type="number", description="second")],
        steps=[
            S.Step(op="key", keys="Escape"),
            S.Step(op="click_each_char", role="push button", param="a"),
            S.Step(op="click", role="push button", name="*"),
            S.Step(op="click_each_char", role="push button", param="b"),
            S.Step(op="click", role="push button", name="="),
            S.Step(op="read", source="text0"),
        ],
        returns="the product as shown on the display",
        tests=[S.TestCase(args=[S.ArgValue(name="a", value="6"), S.ArgValue(name="b", value="7")], expect_equals="42")],
        evidence=[1],
    )


def test_validation_rejects_unsupported_or_broken_specs():
    good = multiply()
    assert S.validate_spec(good, {1}) is None
    assert "evidence" in S.validate_spec(good, {2})
    bad = good.model_copy(update={"steps": [S.Step(op="click", name="=")]})
    assert "no role" in S.validate_spec(bad, {1})
    bad = good.model_copy(update={"steps": [S.Step(op="type", role="text", text="{missing}")]})
    assert "placeholder" in S.validate_spec(bad, {1})
    bad = good.model_copy(update={"steps": [S.Step(op="read", source="element")]})
    assert "role" in S.validate_spec(bad, {1})


def test_names_args_and_expectations():
    assert S.clean_name("Multiply Numbers!", "calculator") == "calculator_multiply_numbers"
    assert S.test_args(multiply(), multiply().tests[0]) == {"a": 6, "b": 7}
    assert S.expectation_met("42", multiply().tests[0])
    assert S.expectation_met("42.0", multiply().tests[0])
    assert not S.expectation_met("41", multiply().tests[0])


async def test_rendered_server_exposes_the_tools(tmp_path, monkeypatch):
    d = R.render_server(APP, [multiply()], run_id="run-gen")
    for f in ("server.py", "ns_runtime.py", "tool_specs.json", "requirements.txt", "tests/test_calculator_tools.py"):
        assert (d / f).exists(), f
    compile((d / "server.py").read_text(), "server.py", "exec")
    compile((d / "tests" / "test_calculator_tools.py").read_text(), "t.py", "exec")
    spec = importlib.util.spec_from_file_location("gen_server", d / "server.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["gen_server"] = mod
    spec.loader.exec_module(mod)

    seen = {}
    monkeypatch.setattr(mod.rt, "run_tool", lambda app, s, args: seen.update(app=app, spec=s, args=args) or "42")
    async with Client(mod.mcp) as client:
        tools = await client.list_tools()
        assert [t.name for t in tools] == ["calculator_multiply", "calculator_answer_question"]
        assert set(tools[0].input_schema["properties"]) == {"a", "b"}
        res = await client.call_tool("calculator_multiply", {"a": 6, "b": 7})
    assert res.data["result"] == "42"
    assert seen["args"] == {"a": 6, "b": 7} and seen["app"]["process"] == "galculator"
    assert json.loads((d / "tool_specs.json").read_text())["calculator_multiply"]["steps"][2]["name"] == "*"

    # The generated test module runs (with the runtime faked) and checks the expected value.
    test_src = (d / "tests" / "test_calculator_tools.py").read_text()
    assert "null" not in test_src and "None" in test_src
    tspec = importlib.util.spec_from_file_location("gen_tests", d / "tests" / "test_calculator_tools.py")
    tmod = importlib.util.module_from_spec(tspec)
    sys.modules["server"] = mod
    tspec.loader.exec_module(tmod)
    monkeypatch.setattr(tmod.rt, "reset_app", lambda app: None)
    monkeypatch.setattr(tmod.rt, "picture", lambda: b"")
    monkeypatch.setattr(tmod.rt, "drew", lambda one, two: False)
    monkeypatch.setattr(tmod.rt, "read_before", lambda app, s, args: "0")
    await tmod.test_calculator_multiply_1()
    monkeypatch.setattr(mod.rt, "run_tool", lambda app, s, args: "41")
    with pytest.raises(AssertionError):
        await tmod.test_calculator_multiply_1()
    # The right value that was on the screen before the tool acted proves nothing about the tool.
    monkeypatch.setattr(mod.rt, "run_tool", lambda app, s, args: "42")
    monkeypatch.setattr(tmod.rt, "read_before", lambda app, s, args: "42")
    with pytest.raises(AssertionError, match="inconclusive"):
        await tmod.test_calculator_multiply_1()
    # A tool that only works on a fresh app fails when it is called a second time.
    monkeypatch.setattr(tmod.rt, "read_before", lambda app, s, args: "0")
    calls = iter(["42", "4242"])
    monkeypatch.setattr(mod.rt, "run_tool", lambda app, s, args: next(calls))
    with pytest.raises(AssertionError, match="not repeatable"):
        await tmod.test_calculator_multiply_1()
    # An app that says no to the same thing twice was reached by the tool: only that error is no failure.
    def twice(error):
        calls = iter(["42", error])

        def run(app, s, args):
            out = next(calls)
            if out == error:
                raise mod.rt.ToolError(error)
            return out
        return run
    monkeypatch.setattr(mod.rt, "run_tool", twice(f"{mod.rt.REFUSED}, 'Error': It exists already"))
    await tmod.test_calculator_multiply_1()
    monkeypatch.setattr(mod.rt, "run_tool", twice("button 'OK' not found"))
    with pytest.raises(Exception, match="not found"):
        await tmod.test_calculator_multiply_1()


def test_the_report_lists_each_danger_once_and_skips_trivial_facts():
    from nightskill.generation.pipeline import dedupe_dangers, useful_facts

    dangers = dedupe_dangers([
        "DANGEROUS, not performed: AC clears the calculator state",
        "DANGEROUS, not performed: AC clears the whole calculator state",
        "DANGEROUS, not performed: Quit closes the calculator application",
        "DANGEROUS, not performed: License Information only opens informational text; not dangerous",
        "DANGEROUS, not performed: not needed here; placeholder guard",
    ])
    assert dangers == ["AC clears the calculator state (seen 2 times)", "Quit closes the calculator application"]
    facts = useful_facts([
        {"title": "Opening menus does not change calculator state", "kind": "fact", "text": "x", "support": 6, "confidence": .9},
        {"title": "Divide two numbers on the keypad", "kind": "procedure", "text": "x", "support": 1, "confidence": .9},
        {"title": "Divide two numbers using the basic keypad", "kind": "procedure", "text": "x", "support": 2, "confidence": .9},
        {"title": "AC clears the state", "kind": "warning", "text": "it does not change settings", "support": 8, "confidence": .99},
    ])
    assert [f["title"] for f in facts] == ["AC clears the state", "Divide two numbers using the basic keypad"]


def test_skills_follow_the_agent_skills_format():
    paths = R.render_skills(APP, [multiply()], {"calculator_multiply": "verified"}, "run-gen", ["Never press Delete all"])
    text = (paths[0] / "SKILL.md").read_text()
    assert paths[0].name == "calculator-multiply"
    head = text.split("---")[1]
    assert "name: calculator-multiply" in head and "description:" in head
    assert "Never press Delete all" in text
    assert "Click the push button '*'" in text or "push button '*'" in text


def test_install_only_copies_on_request(tmp_path, monkeypatch):
    from nightskill.generation.install import install

    R.render_skills(APP, [multiply()], {"calculator_multiply": "verified"}, "run-gen", [])
    target = tmp_path / ".claude" / "skills"
    (tmp_path / ".claude").mkdir()
    old = target / "nightskill-calculator-calculator-multiply"  # how earlier versions named the folder
    old.mkdir(parents=True)
    (old / "SKILL.md").write_text("---\nname: x\n---\nLearned automatically by nightskill from Galculator")
    res = install("calculator", target)
    # The folder is the skill's own name, as the Agent Skills format expects; the old folder is gone.
    assert (target / "calculator-multiply" / "SKILL.md").exists() and not old.exists()
    assert "name: calculator-multiply" in (target / "calculator-multiply" / "SKILL.md").read_text()
    assert len(res["installed"]) == 1


def test_install_never_replaces_a_skill_it_did_not_write(tmp_path):
    from nightskill.generation.install import install

    R.render_skills(APP, [multiply()], {"calculator_multiply": "verified"}, "run-gen", [])
    mine = tmp_path / "skills" / "calculator-multiply"
    mine.mkdir(parents=True)
    (mine / "SKILL.md").write_text("---\nname: calculator-multiply\n---\nmy own skill")
    res = install("calculator", tmp_path / "skills")
    assert res["installed"] == [] and "not written by nightskill" in res["skipped"][0]
    assert (mine / "SKILL.md").read_text().endswith("my own skill")


def test_install_into_every_coding_agent(tmp_path, monkeypatch):
    from nightskill.generation.install import AGENTS, host_commands, install, mcp_setup, skills_dir

    R.render_skills(APP, [multiply()], {"calculator_multiply": "verified"}, "run-gen", [])
    monkeypatch.setenv("HOME", str(tmp_path))
    assert skills_dir("codex") == tmp_path / ".agents" / "skills"  # the folder Codex reads
    assert skills_dir("gemini") == tmp_path / ".gemini" / "skills"
    with pytest.raises(FileNotFoundError, match="Codex"):
        install("calculator", agent="codex")  # Codex is not installed in this HOME
    (tmp_path / ".codex").mkdir()
    res = install("calculator", agent="codex")
    assert (tmp_path / ".agents" / "skills" / "calculator-multiply" / "SKILL.md").exists() and res["agent"] == "codex"
    monkeypatch.setenv("NIGHTSKILL_GEMINI_SKILLS_DIR", str(tmp_path / "g"))
    assert skills_dir("gemini") == tmp_path / "g"
    with pytest.raises(ValueError):
        install("calculator", agent="cursor-ish")

    server = "/opt/my repo/outputs/calculator/mcp_server/server.py"
    assert mcp_setup("calculator", "claude", server).startswith("claude mcp add -s user nightskill-calculator -e NIGHTSKILL_SANDBOX_URL=")
    assert mcp_setup("calculator", "codex", server).endswith("-- python '/opt/my repo/outputs/calculator/mcp_server/server.py'")
    conda = mcp_setup("calculator", "claude", server, python="/home/me/miniconda3/envs/ns 312/bin/python")
    assert conda.endswith("-- '/home/me/miniconda3/envs/ns 312/bin/python' '/opt/my repo/outputs/calculator/mcp_server/server.py'")
    assert mcp_setup("calculator", "gemini", server).startswith("gemini mcp add -s user -e NIGHTSKILL_SANDBOX_URL=")
    copilot = mcp_setup("calculator", "copilot", server)
    assert copilot.startswith("# add to ~/.copilot/mcp-config.json") and '"type": "local"' in copilot
    for agent in AGENTS:
        cmds = host_commands("calculator", agent)
        assert cmds["nightskill"] == f"nightskill install-skills calculator --agent {agent}"
        assert AGENTS[agent]["dir"] in cmds["copy"] and '"$PWD/outputs/calculator/mcp_server/server.py"' in cmds["mcp"] + cmds["requirements"].replace("requirements.txt", "server.py")


def test_openclaw_gets_one_skill_per_app(tmp_path, monkeypatch):
    """OpenClaw puts every skill it finds in the prompt: GIMP alone would be 135 of them."""
    import yaml

    from nightskill.generation import app_skill as A
    from nightskill.generation.install import MARK, agent_path, install, mcp_setup, skills_dir

    for name in ("OPENCLAW_STATE_DIR", "OPENCLAW_HOME", "OPENCLAW_PROFILE", "OPENCLAW_CONFIG_PATH"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    with pytest.raises(FileNotFoundError, match="OpenClaw"):
        install("gimp-2-10", agent="openclaw", outputs=HUB)
    (tmp_path / ".openclaw" / "skills" / "mine").mkdir(parents=True)
    for _ in range(2):
        for app in ("gimp-2-10", "homebank"):
            res = install(app, agent="openclaw", outputs=HUB)
            assert res["installed"] == [str(tmp_path / ".openclaw" / "skills" / f"nightskill-{app}")] and not res["skipped"]
    assert sorted(p.name for p in skills_dir("openclaw").iterdir()) == ["mine", "nightskill-gimp-2-10", "nightskill-homebank"]
    text = (skills_dir("openclaw") / "nightskill-gimp-2-10" / "SKILL.md").read_text()
    head = yaml.safe_load(text.split("---")[1])
    assert head["name"] == "nightskill-gimp-2-10" and len(head["description"]) <= A.MAX_DESCRIPTION
    assert MARK in text and len(text) < 6000 and f"and {len(A.specs_of(HUB / 'gimp-2-10')) - A.MAX_TOOLS} more" in text
    mine = skills_dir("openclaw") / "nightskill-homebank" / "SKILL.md"
    mine.write_text("my own notes")
    assert "not written by nightskill" in install("homebank", agent="openclaw", outputs=HUB)["skipped"][0]
    assert mine.read_text() == "my own notes"

    assert mcp_setup("homebank", "openclaw", "/a b/server.py", python="/x y/python").startswith(
        "openclaw mcp add nightskill-homebank --command '/x y/python' --arg '/a b/server.py' --env NIGHTSKILL_SANDBOX_URL=")
    # OpenClaw's own ways to keep its state somewhere else
    monkeypatch.setenv("OPENCLAW_PROFILE", "work")
    assert agent_path("openclaw", "home") == tmp_path / ".openclaw-work"
    monkeypatch.setenv("OPENCLAW_HOME", str(tmp_path / "svc"))
    assert agent_path("openclaw", "mcp") == tmp_path / "svc" / ".openclaw-work" / "openclaw.json"
    monkeypatch.setenv("OPENCLAW_STATE_DIR", str(tmp_path / "state"))
    assert skills_dir("openclaw") == tmp_path / "state" / "skills"
    monkeypatch.setenv("OPENCLAW_CONFIG_PATH", str(tmp_path / "c.json"))
    assert agent_path("openclaw", "mcp") == tmp_path / "c.json"


def test_read_element_inherits_the_previous_target():
    from nightskill.generation.specs import ToolSpec, validate_spec

    spec = ToolSpec.model_validate({
        "name": "texteditor_write_text", "description": "Use to write text.", "returns": "text",
        "params": [{"name": "text", "type": "string", "description": "text"}],
        "steps": [{"op": "type", "role": "text", "name": "", "text": "{text}", "clear": True},
                  {"op": "read", "source": "element"}],
        "tests": [{"args": [{"name": "text", "value": "hello"}], "expect_contains": "hello"}],
        "evidence": [1], "confidence": 0.8,
    })
    assert validate_spec(spec, {1}) is None
    assert (spec.steps[1].role, spec.steps[1].name) == ("text", "")
    alone = spec.model_copy(deep=True)
    alone.steps = [alone.steps[1].model_copy(update={"role": None, "name": None})]
    assert validate_spec(alone, {1}) == "read of an element needs its role"


def test_reading_a_button_is_rejected():
    from nightskill.generation.specs import ToolSpec, validate_spec

    spec = ToolSpec.model_validate({
        "name": "texteditor_replace", "description": "Use to replace.", "returns": "text", "params": [],
        "steps": [{"op": "click", "role": "push button", "name": "Replace"},
                  {"op": "read", "source": "element", "role": "push button", "name": "Replace"}],
        "tests": [{"args": [], "expect_contains": "x"}], "evidence": [1], "confidence": 0.8,
    })
    assert "returns its label" in validate_spec(spec, {1})


def test_codegen_prompt_shows_repair_failures():
    from nightskill.prompts import render

    out = render("codegen", app="t", title="T", tool_hint="", knowledge="", skills="", screens="", edges="",
                 only="t_count", app_prefix="t", failures="- t_count: steps [read texts] failed with: got 0 occurrences", results="", second_look="")
    assert "got 0 occurrences" in out and "do not repeat" in out


def _todo_tools():
    add = S.ToolSpec.model_validate({
        "name": "todo_add", "description": "Use to add a task.", "returns": "items",
        "params": [{"name": "title", "type": "string", "description": "title"}],
        "steps": [{"op": "type", "role": "textbox", "name": "New task", "css": '[data-testid="new-task"]', "text": "{title}"},
                  {"op": "click", "role": "button", "name": "Add"}, {"op": "read", "source": "items"}],
        "tests": [{"args": [{"name": "title", "value": "Test task 1"}], "expect_contains": "Test task 1"}],
        "evidence": [1],
    })
    delete = S.ToolSpec.model_validate({
        "name": "todo_delete", "description": "Use to delete a task.", "returns": "items",
        "params": [{"name": "title", "type": "string", "description": "title"}],
        "steps": [{"op": "click", "role": "button", "name": "Delete {title}"}, {"op": "read", "source": "items"}],
        "tests": [{"args": [{"name": "title", "value": "Verify two"}], "expect_contains": "Verify one",
                   "setup": [{"tool": "todo_add", "args": [{"name": "title", "value": "Verify one"}]},
                             {"tool": "todo_add", "args": [{"name": "title", "value": "Verify two"}]}]}],
        "evidence": [1],
    })
    return add, delete


def test_tests_set_up_their_own_data():
    add, delete = _todo_tools()
    app = {"name": "todo", "title": "Todo", "kind": "web", "url": "http://todoapp/"}
    d = R.render_server(app, [add, delete], run_id="run-gen")
    code = (d / "tests" / "test_todo_tools.py").read_text()
    compile(code, "t.py", "exec")
    body = code.split("async def test_todo_delete_1")[1]
    assert body.index("'Verify one'") < body.index("'Verify two'") < body.index('call_tool("todo_delete"')
    # A setup may only use tools that ship.
    assert S.setup_problem(delete, {"todo_delete": delete}) == "test setup uses todo_add, which is not a verified tool"
    assert S.setup_problem(delete, {"todo_add": add, "todo_delete": delete}) is None


def test_runtime_passes_the_web_selector(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    sent = []
    monkeypatch.setattr(rt, "_act", lambda action: sent.append(action) or {"ok": True})
    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": [], "texts": []})
    add, _ = _todo_tools()
    rt.run_steps([s.model_dump() for s in add.steps[:2]], {"title": "Milk"})
    assert sent[0]["selector"]["css"] == '[data-testid="new-task"]' and sent[0]["text"] == "Milk"
    assert "css" not in sent[1]["selector"]


def test_runtime_reads_an_empty_field_as_empty(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    monkeypatch.setenv("NIGHTSKILL_READ_SETTLE", "0")
    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": [
        {"role": "textbox", "name": "Replacement", "value": ""},
        {"role": "label", "name": "Total 3", "value": None}], "texts": []})
    assert rt._read({"source": "element", "role": "textbox", "name": "Replacement"}, {}) == ""
    assert rt._read({"source": "element", "role": "label", "name": "Total 3"}, {}) == "Total 3"  # no value: its name
    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": [{"role": "button", "name": "Flavor: Python", "value": None}]})
    # Written while it showed PCRE2: after the switch the same control is found by its label.
    assert rt._read({"source": "element", "role": "button", "name": "Flavor: PCRE2 (PHP)"}, {}) == "Flavor: Python"


def test_runtime_reads_a_sheet_cell_by_its_address(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    monkeypatch.setenv("NIGHTSKILL_READ_SETTLE", "0")
    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": [
        {"role": "table cell", "name": "A3", "value": "12"},
        {"role": "table cell", "name": "A4", "value": None}], "texts": []})
    assert rt._read({"source": "element", "role": "table cell", "name": "{cell}"}, {"cell": "A3"}) == "12"
    assert rt._read({"source": "element", "role": "table cell", "name": "A4"}, {}) == ""  # the cursor's empty cell
    assert rt._read({"source": "element", "role": "table cell", "name": "B9"}, {}) == ""  # not listed: empty


def test_runtime_reads_a_sheet_as_rows(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    def cell(name, value):  # noqa: ANN001, ANN202
        return {"role": "table cell", "name": name, "value": value}
    sheet = {"elements": [cell("B2", "Item"), cell("C2", "Price"), cell("B3", "Bread"), cell("C3", "3.2"), cell("B4", "Milk"),
                          cell("A9", None)], "texts": [], "tables": []}
    monkeypatch.setattr(rt, "snapshot", lambda: sheet)
    assert json.loads(rt._read({"source": "rows"}, {})) == [{"Item": "Bread", "Price": "3.2"}, {"Item": "Milk", "Price": ""}]
    # a range is a list of rows, with what is empty in it
    ranged = {"source": "element", "role": "table cell", "name": "{range}"}
    assert json.loads(rt._read(ranged, {"range": "C2:B4"})) == [["Item", "Price"], ["Bread", "3.2"], ["Milk", ""]]
    # what a tool wrote into the sheet is told by the cells' addresses
    before = {"elements": [cell("B2", "Item")], "texts": [], "tables": []}
    assert "cell C2: empty -> Price" in rt.screen_changes(before, sheet)


def test_a_tool_may_name_any_cell_of_a_sheet():
    spec = S.ToolSpec.model_validate({
        "name": "calc_put", "description": "Use to put a value.", "returns": "value", "evidence": [1],
        "params": [{"name": "value", "type": "string", "description": "v"}],
        "steps": [{"op": "click", "role": "table cell", "name": "C7"}, {"op": "type", "role": "page tab", "name": "Sheet1",
                                                                         "text": "{value}"},
                  {"op": "read", "source": "element", "role": "table cell", "name": "C7"}],
        "tests": [{"args": [{"name": "value", "value": "42"}], "expect_contains": "42"}]})
    seen = {"table cell": {"A1", "B1"}, "page tab": {"Sheet1"}}
    assert S.grounding_problem(spec, seen) is None
    spec.steps[0].name = "Total"
    assert "never saw a table cell named 'Total'" in S.grounding_problem(spec, seen)
    # A read that names no control is pointed at the cell the tool selected, and the value typed at the sheet's tab
    # goes into that cell.
    cells = [{"role": "table cell", "name": "<cell address, e.g. A1>", "count": 30, "typed": 0, "examples": []}]
    spec.steps[0].name = "C7"
    spec.steps[-1].role, spec.steps[-1].name = None, None
    assert S.validate_spec(spec, {1}, cells) is None
    assert [(st.op, st.role, st.name) for st in spec.steps] == [
        ("click", "table cell", "C7"), ("type", "table cell", "C7"), ("read", "table cell", "C7")]
    # With no cell of its own, which cell to read is the tool's to say: never guessed.
    alone = S.ToolSpec.model_validate({
        "name": "calc_sum", "description": "Use to read the sum.", "returns": "value", "evidence": [1],
        "steps": [{"op": "click", "role": "push button", "name": "Sum"}, {"op": "read", "source": "element"}],
        "tests": [{"args": [], "expect_contains": "42"}]})
    assert "read where results appear (table cell '<cell address" in S.validate_spec(alone, {1}, cells)


CELLS = [{"role": "table cell", "name": "<cell address, e.g. A1>", "count": 30, "typed": 0, "examples": []}]


def _cell_tool(steps, params=("cell", "value"), tests=None):
    return S.ToolSpec.model_validate({
        "name": "calc_set", "description": "Use to set a cell.", "returns": "Content of the cell", "evidence": [1],
        "params": [{"name": p, "type": "string", "description": p} for p in params], "steps": steps,
        "tests": tests or [{"args": [{"name": "cell", "value": "A1"}, {"name": "value", "value": "42"}],
                            "expect_contains": "42"}]})


def test_the_name_box_route_becomes_the_cell_itself():
    # What codegen wrote for Calc: the Name Box, which a tool never sees, then the sheet's tab as the place to type
    # and to read. The tool selects, fills and reads the cell instead.
    spec = _cell_tool([
        {"op": "key", "keys": "Escape"}, {"op": "key", "keys": "ctrl+shift+F5"},
        {"op": "type", "role": "text", "name": "Name Box", "text": "{cell}", "clear": True}, {"op": "key", "keys": "Return"},
        {"op": "type", "role": "page tab", "name": "Sheet1", "text": "{value}"}, {"op": "key", "keys": "Return"},
        {"op": "read", "source": "element", "role": "page tab", "name": "Sheet1"}])
    assert S.validate_spec(spec, {1}, CELLS) is None
    assert [(st.op, st.role, st.name, st.text) for st in spec.steps if st.op != "key"] == [
        ("click", "table cell", "{cell}", None), ("type", "table cell", "{cell}", "{value}"),
        ("read", "table cell", "{cell}", None)]
    assert [st.keys for st in spec.steps if st.op == "key"] == ["Escape", "ctrl+shift+F5"]  # no Return after typing


def test_a_cell_reader_reads_the_cell_its_parameter_names():
    spec = _cell_tool([{"op": "key", "keys": "Escape"}, {"op": "read", "source": "element"}], params=("cell",),
                      tests=[{"args": [{"name": "cell", "value": "A1"}], "expect_contains": "42"}])
    assert S.validate_spec(spec, {1}, CELLS) is None
    assert (spec.steps[-1].role, spec.steps[-1].name) == ("table cell", "{cell}")
    # Without the sheet's cells among the places results appear, nothing is rewritten.
    plain = _cell_tool([{"op": "read", "source": "element"}], params=("cell",),
                       tests=[{"args": [{"name": "cell", "value": "A1"}], "expect_contains": "42"}])
    assert S.validate_spec(plain, {1}, []) == "read of an element needs its role"


def test_an_empty_expectation_without_setup_is_refused():
    spec = _cell_tool([{"op": "read", "source": "element", "role": "table cell", "name": "{cell}"}], params=("cell",),
                      tests=[{"args": [{"name": "cell", "value": "A1"}], "expect_equals": ""}])
    assert "expects an empty result" in S.validate_spec(spec, {1}, CELLS)


def _align(read):
    return S.ToolSpec.model_validate({
        "name": "calc_align_center", "description": "Use to center the selected cells.", "returns": "window title",
        "evidence": [1], "steps": [{"op": "key", "keys": "Escape"}, {"op": "click", "role": "push button", "name": "Align Center"},
                                   read], "tests": [{"args": [], "expect_contains": "LibreOffice Calc"}]})


def test_a_tool_that_clicks_a_toggle_turns_it_on_and_reads_its_state():
    toggles = S.seen_toggles(["e92 push button 'Align Center' [checked]", "e93 push button 'Align Left'",
                              "e5 check box 'Wrap' [focused, checked]", "e6 toggle button 'Bold' [focused]"])
    assert toggles == {("push button", "Align Center"), ("check box", "Wrap")}
    spec = _align({"op": "read", "source": "window"})
    assert S.validate_spec(spec, {1}, [], toggles=toggles) is None
    assert spec.steps[1].state == "on"
    assert (spec.steps[-1].source, spec.steps[-1].role, spec.steps[-1].name) == ("state", "push button", "Align Center")
    assert (spec.tests[0].expect_equals, spec.tests[0].expect_contains) == ("checked", None)
    # A toolbar button never seen checked is read by its state too: one that is no toggle reads "unchecked" before
    # and after, and its test fails as inconclusive. A button that confirms or closes something is left alone.
    other = _align({"op": "read", "source": "window"})
    assert S.validate_spec(other, {1}, [], toggles=set()) is None
    assert other.steps[1].state == "on" and other.steps[-1].source == "state"
    insert = _align({"op": "read", "source": "window"})
    insert.steps[1].name = "Insert"
    assert S.validate_spec(insert, {1}, [], toggles=set()) is None
    assert insert.steps[1].state is None and insert.steps[-1].source == "window"
    # A tool that reads something else after the toggle (a cell) keeps its read.
    cell = _align({"op": "read", "source": "element", "role": "table cell", "name": "A1"})
    S.validate_spec(cell, {1}, [], toggles=toggles)
    assert cell.steps[-1].source == "element" and cell.steps[1].state is None


def test_runtime_opens_the_menu_again_to_read_the_mark_of_its_item(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    monkeypatch.setenv("NIGHTSKILL_READ_SETTLE", "0")
    monkeypatch.setenv("NIGHTSKILL_STEP_DELAY", "0")
    monkeypatch.setattr(rt.time, "sleep", lambda s: None)
    app = {"open": False, "style": "Balanced"}
    done: list[str] = []

    def screen() -> dict:
        items = [{"role": "radio menu item", "name": n, "states": ["checked"] if app["style"] == n else []} for n in ("Balanced", "Attack")]
        return {"elements": [{"role": "menu", "name": "Style"}, *(items if app["open"] else [])], "texts": ["x"]}

    def act(action, **kw):  # noqa: ANN001, ANN003, ARG001
        name = action["keys"] if action["kind"] == "key" else action["selector"]["name"]
        done.append(name)
        if name in ("Balanced", "Attack"):
            app["style"] = name
        app["open"] = name == "Style"
        return {"ok": True}

    monkeypatch.setattr(rt, "snapshot", screen)
    monkeypatch.setattr(rt, "_act", act)
    steps = [{"op": "click", "role": "menu", "name": "Style"}, {"op": "click", "role": "radio menu item", "name": "{style}"},
             {"op": "read", "source": "state", "role": "radio menu item", "name": "{style}"}]
    assert rt.run_steps(steps, {"style": "Attack"}) == "checked"
    assert done == ["Style", "Attack", "Style", "Escape"] and not app["open"] and app["style"] == "Attack"


def test_a_read_that_names_a_button_or_nothing_reads_the_visible_text_of_a_desktop_app():
    for read in ({"op": "read", "source": "element"}, {"op": "read", "source": "element", "role": "push button", "name": "Count"}):
        spec = S.ToolSpec.model_validate({"name": "ed_count", "description": "Use to count.", "returns": "text", "params": [],
                                          "steps": [{"op": "key", "keys": "ctrl+t"}, read],
                                          "tests": [{"args": [], "expect_contains": "12 Words"}], "evidence": [1]})
        web = spec.model_copy(deep=True)
        assert S.validate_spec(spec, {1}, [], desktop=True) is None
        assert (spec.steps[-1].source, spec.steps[-1].role) == ("texts", None)
        assert S.validate_spec(web, {1}, [])  # a page's text is its menus too: the model is told instead


def test_state_is_only_for_a_click():
    spec = _align({"op": "read", "source": "window"})
    spec.steps[0].state = "on"
    assert S.validate_spec(spec, {1}, []) is None
    assert spec.steps[0].state is None  # a key press is not left as a toggle


def test_runtime_turns_a_toggle_on_only_once(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    monkeypatch.setenv("NIGHTSKILL_READ_SETTLE", "0")
    monkeypatch.setenv("NIGHTSKILL_STEP_DELAY", "0")
    on: list[str] = []
    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": [
        {"role": "push button", "name": "Align Center", "states": ["checked"] if on else []}], "texts": ["x"]})
    monkeypatch.setattr(rt, "_act", lambda action: on.append(action["selector"]["name"]) or {"ok": True})
    steps = [{"op": "click", "role": "push button", "name": "Align Center", "state": "on"},
             {"op": "read", "source": "state", "role": "push button", "name": "Align Center"}]
    assert rt.run_steps(steps, {}) == "checked"
    assert rt.run_steps(steps, {}) == "checked"  # already on: not clicked off again
    assert on == ["Align Center"]
    assert rt.run_steps([{**steps[0], "state": "off"}, steps[1]], {}) == "checked"  # the fake stays on once clicked
    assert on == ["Align Center", "Align Center"]


def test_a_reader_that_only_presses_escape_is_a_lookup():
    from nightskill.generation.render import acts

    reader = _cell_tool([{"op": "key", "keys": "Escape"}, {"op": "read", "source": "element", "role": "table cell",
                                                         "name": "{cell}"}], params=("cell",))
    assert not acts(reader)
    writer = _cell_tool([{"op": "type", "role": "table cell", "name": "{cell}", "text": "{value}"},
                         {"op": "read", "source": "element", "role": "table cell", "name": "{cell}"}])
    assert acts(writer)


def test_render_refuses_a_setup_tool_that_is_not_shipped():
    _, delete = _todo_tools()
    with pytest.raises(ValueError, match="todo_add"):
        R.render_server({"name": "todo", "title": "Todo", "kind": "web", "url": "http://todoapp/"}, [delete], run_id="r")


def test_acting_on_an_item_needs_setup():
    add, delete = _todo_tools()
    bare = delete.model_copy(deep=True)
    bare.tests[0].setup = []
    assert "empty app" in S.setup_problem(bare, {"todo_add": add})
    assert S.setup_problem(add, {}) is None  # creating things needs no setup


def test_a_tool_must_not_replay_another_tool():
    add, delete = _todo_tools()
    bad = delete.model_copy(deep=True)
    bad.steps = [s.model_copy() for s in add.steps if s.op != "read"] + bad.steps
    assert "repeat todo_add" in S.repeats_other_tool(bad, {"todo_add": add})
    assert S.repeats_other_tool(delete, {"todo_add": add}) is None


def test_expecting_data_from_nowhere_needs_setup():
    add, _ = _todo_tools()
    listing = S.ToolSpec.model_validate({
        "name": "todo_list", "description": "Use to list.", "returns": "items", "params": [],
        "steps": [{"op": "read", "source": "items"}],
        "tests": [{"args": [], "expect_contains": "Test task 1"}], "evidence": [1],
    })
    assert "empty app" in S.setup_problem(listing, {"todo_add": add})
    listing.tests[0].setup = [S.SetupCall(tool="todo_add", args=[S.ArgValue(name="title", value="Test task 1")])]
    assert S.setup_problem(listing, {"todo_add": add}) is None
    assert S.setup_problem(add, {"todo_list": listing}) is None  # add creates what it expects


async def test_run_pytest_reports_each_test_as_it_starts(tmp_path):
    # The live view labels every app restart during testing with the tool under test.
    from nightskill.generation.testing import run_pytest

    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_tools.py").write_text("def test_app_add_1():\n    pass\n\ndef test_app_clear_1():\n    assert False, 'boom'\n")
    started: list[str] = []

    async def on_test(name: str) -> None:
        started.append(name)

    results = await run_pytest(tmp_path, "http://unused", timeout=60, on_test=on_test)
    assert started == ["test_app_add_1", "test_app_clear_1"]
    assert results["test_app_add_1"]["passed"] is True
    assert results["test_app_clear_1"]["passed"] is False and "boom" in results["test_app_clear_1"]["message"]


# Where results appear, and fixing tools from their test output ------------------------------------


def _replace_spec(read_role: str | None, read_name: str | None) -> S.ToolSpec:
    return S.ToolSpec.model_validate({
        "name": "texteditor_replace_one", "description": "Use to replace.", "returns": "text",
        "params": [{"name": "search", "type": "string", "description": "s"}, {"name": "repl", "type": "string", "description": "r"}],
        "steps": [{"op": "type", "role": "combo box", "name": "Search for", "text": "{search}"},
                  {"op": "type", "role": "combo box", "name": "Replace with", "text": "{repl}"},
                  {"op": "click", "role": "push button", "name": "Replace"},
                  {"op": "click", "role": "push button", "name": "Close"},
                  {"op": "read", "source": "element", "role": read_role, "name": read_name}],
        "tests": [{"args": [{"name": "search", "value": "apple"}, {"name": "repl", "value": "pear"}], "expect_contains": "pear"}],
        "evidence": [1],
    })


def test_a_read_of_a_button_or_of_nothing_goes_to_where_results_appear():
    document = [{"role": "text", "name": "", "count": 12, "examples": []}]
    for role, name in (("push button", "Close"), (None, None)):
        spec = _replace_spec(role, name)
        assert S.validate_spec(spec, {1}, document) is None
        assert (spec.steps[-1].role, spec.steps[-1].name) == ("text", "")
    assert "returns its label" in S.validate_spec(_replace_spec("push button", "Close"), {1})  # nothing known: rejected
    # A document changed by 19 other actions next to a font size field changed by one: the document it is.
    both = [{"role": "text", "name": "Document", "count": 52, "typed": 33, "examples": []},
            {"role": "text", "name": "", "count": 3, "typed": 2, "examples": []}]
    spec = _replace_spec("push button", "Redo")
    assert S.validate_spec(spec, {1}, both) is None and spec.steps[-1].name == "Document"
    even = [both[0], {"role": "label", "name": "Total", "count": 30, "typed": 0, "examples": []}]
    assert "returns its label" in S.validate_spec(_replace_spec("push button", "Redo"), {1}, even)  # not guessed


@pytest.mark.db
async def test_result_targets_come_from_what_changed(db):
    from nightskill.agents import graph_store
    from nightskill.generation.pipeline import render_results, result_targets

    typed = {"changed": {"text:0.0.2.0": {"from": None, "to": "apple banana apple"}, "label:x": {"from": "a", "to": "b"}}}
    replaced = {"changed": {"text:0.0.2.0": {"from": "apple banana apple", "to": "pear banana apple"},
                            "combo box:Search for": {"from": None, "to": "apple"}}}
    await graph_store.add_edge("ed-results", "h1", "h1", {"kind": "type", "selector": {"role": "text", "name": ""}}, "k1",
                               "type 'apple banana apple' into text '' -> x", typed, "r")
    await graph_store.add_edge("ed-results", "h2", "h2", {"kind": "click"}, "k2", "click push button 'Replace' -> x", replaced, "r")
    counted = {"changed": {"text3": {"from": "0 occurrences", "to": "2 occurrences"}, "combo box:Search for": {"from": "", "to": "apple"}}}
    await graph_store.add_edge("ed-results", "h3", "h3", {"kind": "type", "selector": {"role": "combo box", "name": "Search for"}}, "k3",
                               "type 'apple' into combo box 'Search for' -> x", counted, "r")
    found = await result_targets("ed-results")
    assert (found[0]["role"], found[0]["name"], found[0]["count"]) == ("text", "", 2)
    assert found[-1]["role"] == "combo box" and found[-1]["input"]  # where a query is typed comes after the document
    assert not any(r["role"] == "label" and r["count"] > 1 for r in found)
    shown = render_results(found)
    assert "'pear banana apple'" in shown and "visible text (read source texts)" in shown and "'2 occurrences'" in shown
    assert "Fields you type into (reading one back returns the input, not a result): combo box 'Search for'" in shown
    spec = _replace_spec(None, None)
    # Two controls show results (the document and a label): which one the tool meant is not guessed.
    assert "text ''" in S.validate_spec(spec, {1}, [{"role": "", "name": "", "count": 9, "examples": []}, *found])
    one = [r for r in found if r["role"] != "label"]
    assert S.validate_spec(spec, {1}, [{"role": "", "name": "", "count": 9, "examples": []}, *one]) is None
    assert spec.steps[-1].role == "text"  # only the document: the read goes there, never to "visible text"
    # A search field typed into ten times, and once changed by keys the explorer meant for the document: an input.
    for i in range(10):
        await graph_store.add_edge("ed-results", "h4", "h4", {"kind": "type", "selector": {"role": "text", "name": "Find"}},
                                   f"f{i}", "type into text 'Find' -> x",
                                   {"changed": {"text:Find": {"from": f"w{i}", "to": f"w{i + 1}"}}}, "r")
    await graph_store.add_edge("ed-results", "h4", "h4", {"kind": "key", "keys": "ctrl+v"}, "f-key", "press ctrl+v -> x",
                               {"changed": {"text:Find": {"from": "w10", "to": "w10w10"}}}, "r")
    assert next(r for r in await result_targets("ed-results") if r["name"] == "Find")["input"]


@pytest.mark.db
async def test_a_sheet_cell_that_got_a_value_is_where_results_appear(db):
    from nightskill.agents import graph_store
    from nightskill.drivers.statehash import describe_effect, volatile_view
    from nightskill.drivers.base import Element, Snapshot
    from nightskill.generation.pipeline import render_results, result_targets

    def view(cells: dict[str, str | None]) -> dict[str, str]:
        els = [Element(id=f"e{i}", role="table cell", name=n, value=v, actions=["click"]) for i, (n, v) in enumerate(cells.items())]
        return volatile_view(Snapshot(app="calc", driver="atspi", screen=(1, 1), elements=els, texts=["Sum: 0"]))

    before = view({"A1": "5", "A2": "7", "A3": None})
    after = view({"A1": "5", "A2": "7", "A3": "12", "A4": None})
    effect = describe_effect(before, after)
    assert effect["changed"] == {"table cell:A3": {"from": None, "to": "12"}}  # an empty cell is not in the view
    for i in range(3):
        await graph_store.add_edge("calc-cells", "h1", "h1", {"kind": "type", "selector": {"role": "page tab", "name": "Sheet1"}},
                                   f"k{i}", "type '=A1+A2' into page tab 'Sheet1' -> x", effect, "r")
    found = await result_targets("calc-cells")
    assert (found[0]["role"], found[0]["count"], found[0]["input"]) == ("table cell", 3, False)
    shown = render_results(found)
    assert "a cell of the sheet (read source element, role 'table cell'" in shown and "A3 '' -> '12'" in shown


@pytest.mark.db
async def test_a_tool_whose_test_failed_is_fixed_from_the_test_output(db, tmp_path, monkeypatch):
    from contextlib import asynccontextmanager

    import nightskill.generation.pipeline as P
    from nightskill.agents import graph_store
    from nightskill.config import get_settings
    from nightskill.memory import l2
    from nightskill.memory.embeddings import embed_documents
    from nightskill.sandbox.pool import Slot

    monkeypatch.setattr(type(get_settings()), "outputs_dir", tmp_path, raising=False)
    vec = (await embed_documents(["Count occurrences in Find and Replace"]))[0]
    l2_id, _ = await l2.store_inference(l2.Inference(kind="procedure", title="Count occurrences", confidence=0.95, sources=[],
                                                     text="Type the term into Search for and read the occurrence count."),
                                        "texteditor", "run-gen", vec)
    await graph_store.add_edge("texteditor", "h1", "h1", {"kind": "type"}, "k1", "type 'apple' into text '' -> x",
                               {"changed": {"text:0.0.2.0": {"from": "", "to": "apple banana apple"}}}, "run-gen")

    def spec(name: str, steps: list, tests: list) -> dict:
        return {"name": name, "description": "Use it.", "returns": "text", "evidence": [l2_id], "steps": steps, "tests": tests,
                "params": [{"name": "text", "type": "string", "description": "t"}]}

    write = spec("texteditor_write_text", [{"op": "type", "role": "text", "name": "", "text": "{text}", "clear": True},
                                           {"op": "read", "source": "element"}],
                 [{"args": [{"name": "text", "value": "hello"}], "expect_contains": "hello"}])
    count_steps = [{"op": "type", "role": "combo box", "name": "Search for", "text": "{text}"}, {"op": "read", "source": "texts"}]
    no_setup = [{"args": [{"name": "text", "value": "apple"}], "expect_contains": "2 occurrences"}]
    with_setup = [{**no_setup[0], "setup": [{"tool": "texteditor_write_text", "args": [{"name": "text", "value": "apple banana apple"}]}]}]
    replace_all = spec("texteditor_replace_all", [{"op": "click", "role": "menu item", "name": "Find and Replace..."},
                                                  {"op": "type", "role": "combo box", "name": "Search for", "text": "{text}"},
                                                  {"op": "click", "role": "check box", "name": "Replace all in:"},
                                                  {"op": "click", "role": "push button", "name": "Replace All"},
                                                  {"op": "read", "source": "element", "role": "text", "name": ""}],
                       [{"args": [{"name": "text", "value": "apple"}], "expect_contains": "pear"}])
    prompts: list[str] = []

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        prompt = str(messages[-1].content)
        prompts.append(prompt)
        if len(prompts) == 1:  # leaves replace all out as "risky", like a cautious small model
            return None, S.CodegenOutput.model_validate({"tools": [write, spec("texteditor_count", count_steps, no_setup)],
                                                         "missing": ["replace all: risky, rewrites the whole document"]})
        if "Last time you left these out" in prompt:
            return None, S.CodegenOutput.model_validate({"tools": [replace_all], "missing": []})
        return None, S.CodegenOutput.model_validate({"tools": [spec("texteditor_count", count_steps, with_setup)]})

    runs: list[list[str] | None] = []

    async def fake_pytest(server_dir, url, timeout=900, on_test=None, only=None):  # noqa: ANN001, ARG001
        runs.append(only)
        code = (server_dir / "tests" / "test_texteditor_tools.py").read_text()
        has_setup = "apple banana apple" in code.split("def test_texteditor_count_1")[1]
        out = {"test_texteditor_count_1": {"passed": has_setup, "message": "" if has_setup else
                                           "AssertionError: got 'Search for: | 0 occurrences'"}}
        if only != ["texteditor_count"]:
            out["test_texteditor_write_text_1"] = {"passed": True, "message": ""}
            out["test_texteditor_replace_all_1"] = {"passed": True, "message": ""}
        return out

    class Pool:
        @asynccontextmanager
        async def acquire(self, **kw):  # noqa: ANN003, ARG002
            yield Slot(name="slot1", index=1, api_url="http://fake", vnc_url=""), None

    monkeypatch.setattr(P, "invoke", fake_invoke)
    monkeypatch.setattr(P, "run_pytest", fake_pytest)
    monkeypatch.setattr(P, "get_pool", lambda: Pool())
    result = await P.generate_for_run("run-gen", "texteditor", e2e=False)

    assert {t["name"]: t["status"] for t in result["tools"]} == {
        "texteditor_write_text": "verified", "texteditor_count": "verified", "texteditor_replace_all": "verified"}, result["tools"]
    assert result["fixed_by_test"] == ["texteditor_count"]
    assert runs[:2] == [None, ["texteditor_count"]]  # then every tool that passed, a second time
    assert [sorted(r or []) for r in runs[2:]] == [["texteditor_count", "texteditor_replace_all", "texteditor_write_text"]]
    assert "replace all: risky" in prompts[1] and result["missing"] == []  # the second look built what was left out
    more = [p for p in prompts if "These tools are built already" in p]
    assert more and "texteditor_write_text(text)" in more[0]  # one "more tools" round, which brought nothing new
    fix_prompt = next(p for p in prompts if "Only produce specs for these tools" in p)
    assert "got 'Search for: | 0 occurrences'" in fix_prompt and "fresh, empty app" in fix_prompt
    assert "text '' (read source element), changed 1 times by other actions" in fix_prompt  # where results appear
    assert "may call in `setup` (exact names): texteditor_write_text(text)" in fix_prompt


@pytest.mark.db
async def test_a_tool_verified_on_a_setup_tool_that_then_failed_does_not_break_the_next_round(db, tmp_path, monkeypatch):
    # A Calc run: "bold formula" passed on top of "enter formula", whose own test failed and whose fix was rejected.
    # The next round's server must leave "bold formula" out, not stop the whole run.
    from contextlib import asynccontextmanager

    import nightskill.generation.pipeline as P
    from nightskill.memory import l2
    from nightskill.memory.embeddings import embed_documents
    from nightskill.sandbox.pool import Slot

    monkeypatch.setattr(type(P.R.get_settings()), "outputs_dir", tmp_path, raising=False)
    vec = (await embed_documents(["Write a formula into a cell"]))[0]
    l2_id, _ = await l2.store_inference(l2.Inference(kind="procedure", title="Formula", confidence=0.95, sources=[],
                                                     text="Type the formula into the cell and press Enter."),
                                        "gnumeric", "run-lost", vec)

    def spec(name: str, text: str, setup: list | None = None, field: str = "Cell", button: str = "") -> dict:
        test = {"args": [{"name": "text", "value": "=21*2"}], "expect_contains": "Sum of the column: 42"}
        if setup:
            test["setup"] = setup
        return {"name": name, "description": "Use it.", "returns": "text", "evidence": [l2_id],
                "params": [{"name": "text", "type": "string", "description": "t"}],
                "steps": [{"op": "type", "role": "text", "name": field, "text": text},
                          *([{"op": "click", "role": "push button", "name": button}] if button else []),
                          {"op": "read", "source": "texts"}],
                "tests": [test]}

    enter = spec("gnumeric_enter_formula", "{text}")
    bold = spec("gnumeric_bold_formula", "{text}", [{"tool": "gnumeric_enter_formula", "args": [{"name": "text", "value": "=1"}]}],
                "Name Box", "Bold")
    other = spec("gnumeric_clear", "{text}", field="Find", button="Clear")
    calls: list[str] = []

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        prompt = str(messages[-1].content)
        calls.append(prompt)
        if "AssertionError: got ''" in prompt:  # the fix of enter formula is rejected, clear is fixed
            return None, S.CodegenOutput.model_validate({"tools": [spec("gnumeric_enter_formula", "{nope}"), other]})
        if len(calls) == 1:
            return None, S.CodegenOutput.model_validate({"tools": [enter, bold, other], "missing": []})
        return None, S.CodegenOutput.model_validate({"tools": [], "missing": []})

    runs: list[list[str] | None] = []

    async def fake_pytest(server_dir, url, timeout=900, on_test=None, only=None):  # noqa: ANN001, ARG001
        runs.append(only)
        if only:
            return {"test_gnumeric_clear_1": {"passed": True, "message": ""}}
        return {"test_gnumeric_enter_formula_1": {"passed": False, "message": "AssertionError: got ''"},
                "test_gnumeric_bold_formula_1": {"passed": True, "message": ""},
                "test_gnumeric_clear_1": {"passed": False, "message": "AssertionError: got ''"}}

    class Pool:
        @asynccontextmanager
        async def acquire(self, **kw):  # noqa: ANN003, ARG002
            yield Slot(name="slot1", index=1, api_url="http://fake", vnc_url=""), None

    monkeypatch.setattr(P, "invoke", fake_invoke)
    monkeypatch.setattr(P, "run_pytest", fake_pytest)
    monkeypatch.setattr(P, "get_pool", lambda: Pool())
    result = await P.generate_for_run("run-lost", "gnumeric", e2e=False)

    status = {t["name"]: t["status"] for t in result["tools"]}
    assert status == {"gnumeric_enter_formula": "failed", "gnumeric_bold_formula": "failed", "gnumeric_clear": "verified"}
    assert runs == [None, ["gnumeric_clear"], ["gnumeric_clear"]]  # the last one is its second pass


@pytest.mark.db
async def test_tools_an_earlier_generation_made_are_retired(db):
    from sqlalchemy import select

    from nightskill.api.main import app_skills
    from nightskill.db.engine import get_engine
    from nightskill.db.tables import skills
    from nightskill.generation.pipeline import _save_skill_rows

    old, new = _replace_spec(None, None), _replace_spec(None, None)
    old.name, new.name = "ed_find_count", "ed_count"
    await _save_skill_rows("ed", "r1", [old], {"ed_find_count": "failed"}, {})
    await _save_skill_rows("ed", "r2", [new], {"ed_count": "verified"}, {}, retire_others=True)
    async with get_engine().connect() as conn:
        rows = dict((await conn.execute(select(skills.c.name, skills.c.status).where(skills.c.app == "ed"))).all())
    assert rows == {"ed_find_count": "retired", "ed_count": "verified"}
    assert [r["name"] for r in await app_skills("ed")] == ["ed_count"]  # the Learned page shows what ships
    assert len(await app_skills("ed", retired=True)) == 2


def test_a_read_of_the_search_field_the_tool_typed_into_goes_to_the_visible_text():
    spec = S.ToolSpec.model_validate({
        "name": "texteditor_count", "description": "Use to count.", "returns": "text",
        "params": [{"name": "search", "type": "string", "description": "s"}],
        "steps": [{"op": "type", "role": "combo box", "name": "Search for", "text": "{search}"},
                  {"op": "read", "role": "combo box", "name": "Search for", "source": "element"}],
        "tests": [{"args": [{"name": "search", "value": "apple"}], "expect_contains": "2 occurrences"}], "evidence": [1]})
    text_only = [{"role": "text", "name": "", "count": 3, "examples": []}]
    # Nothing shows results as visible text: a count tool reading its own query reads the one result control.
    assert S.validate_spec(spec, {1}, text_only) is None and (spec.steps[-1].role, spec.steps[-1].name) == ("text", "")
    spec.steps[-1].role, spec.steps[-1].name = "combo box", "Search for"
    with_status = [*text_only, {"role": "", "name": "", "count": 2, "examples": ["'2 occurrences'"]}]
    assert S.validate_spec(spec, {1}, with_status) is None
    assert (spec.steps[-1].source, spec.steps[-1].role) == ("texts", None)


def test_a_shortened_setup_tool_name_is_mapped_to_the_shipped_tool():
    write = S.ToolSpec.model_validate({
        "name": "ed_write_text", "description": "Use to write.", "returns": "nothing",
        "params": [{"name": "text", "type": "string", "description": "t"}],
        "steps": [{"op": "type", "role": "text", "name": "", "text": "{text}"}],
        "tests": [{"args": [{"name": "text", "value": "hi"}]}], "evidence": [1]})
    spec = _replace_spec("text", "")
    spec.tests[0].setup = [S.SetupCall.model_validate({"tool": "ed_write", "args": [{"name": "text", "value": "apple"}]})]
    assert S.setup_problem(spec, {"ed_write_text": write}) is None
    assert spec.tests[0].setup[0].tool == "ed_write_text"
    spec.tests[0].setup[0].tool = "ed_paste"
    assert "not a verified tool" in S.setup_problem(spec, {"ed_write_text": write})


def test_two_tools_with_the_same_steps_are_one_tool():
    a = _replace_spec("text", "")
    b = S.ToolSpec.model_validate({**a.model_dump(), "name": "texteditor_replace_text",
                                   "params": [{"name": "find", "type": "string", "description": "s"},
                                              {"name": "to", "type": "string", "description": "r"}]})
    for st in b.steps:
        st.text = {"{search}": "{find}", "{repl}": "{to}"}.get(st.text, st.text)
    assert S.same_steps(a) == S.same_steps(b)  # parameter names do not make it another tool
    b.steps[-1].source = "texts"
    assert S.same_steps(a) != S.same_steps(b)


def test_a_test_that_only_expects_a_clicked_label_proves_nothing():
    spec = S.ToolSpec.model_validate({
        "name": "r_read_explanation", "description": "Use to read.", "returns": "text", "params": [],
        "steps": [{"op": "click", "role": "button", "name": "Explanation"}, {"op": "read", "source": "texts"}],
        "tests": [{"args": [], "expect_contains": "Explanation"}], "evidence": [1]})
    assert "the label of a control the tool clicks" in S.validate_spec(spec, {1})
    spec.tests[0].expect_contains = "matches a digit"
    assert S.validate_spec(spec, {1}) is None
    spec.tests[0].expect_contains = "i"  # a flag letter is somewhere on any page
    assert "in all the visible text" in S.validate_spec(spec, {1})


@pytest.mark.db
async def test_a_tool_whose_setup_tool_was_rejected_does_not_break_the_run(db, tmp_path, monkeypatch):
    from contextlib import asynccontextmanager

    import nightskill.generation.pipeline as P
    from nightskill.config import get_settings
    from nightskill.memory import l2
    from nightskill.memory.embeddings import embed_documents
    from nightskill.sandbox.pool import Slot

    monkeypatch.setattr(type(get_settings()), "outputs_dir", tmp_path, raising=False)
    vec = (await embed_documents(["Toggle a flag"]))[0]
    l2_id, _ = await l2.store_inference(l2.Inference(kind="procedure", title="Flags", confidence=0.95, sources=[],
                                                     text="Click the flag button, then read the pattern."), "texteditor", "run-gen", vec)
    base = {"description": "Use it.", "returns": "text", "params": [], "evidence": [l2_id]}
    # The flag tool has no test (rejected, and so is its retry); the flavor tool sets up with it.
    flag = {**base, "name": "texteditor_toggle_flag", "steps": [{"op": "click", "role": "push button", "name": "g"},
                                                                {"op": "read", "source": "texts"}],
            "tests": []}  # no test case: rejected whatever the database holds
    flavor = {**base, "name": "texteditor_switch_flavor", "steps": [{"op": "click", "role": "push button", "name": "Python"},
                                                                    {"op": "read", "source": "texts"}],
              "tests": [{"args": [], "setup": [{"tool": "texteditor_toggle_flag", "args": []}], "expect_contains": "re.compile"}]}

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        return None, S.CodegenOutput.model_validate({"tools": [flag, flavor]})

    async def fake_pytest(server_dir, url, timeout=900, on_test=None, only=None):  # noqa: ANN001, ARG001
        return {}

    class Pool:
        @asynccontextmanager
        async def acquire(self, **kw):  # noqa: ANN003, ARG002
            yield Slot(name="slot1", index=1, api_url="http://fake", vnc_url=""), None

    monkeypatch.setattr(P, "invoke", fake_invoke)
    monkeypatch.setattr(P, "run_pytest", fake_pytest)
    monkeypatch.setattr(P, "get_pool", lambda: Pool())
    result = await P.generate_for_run("run-gen", "texteditor", e2e=False)  # used to raise "not in this server"
    status = {t["name"]: (t["status"], t["reason"]) for t in result["tools"]}
    assert status["texteditor_switch_flavor"][0] == "failed"
    assert "texteditor_toggle_flag" in status["texteditor_switch_flavor"][1]  # rejected, with the reason


def test_picking_an_option_by_name_needs_no_setup_but_acting_on_an_item_does():
    def tool(name: str) -> S.ToolSpec:
        return S.ToolSpec.model_validate({
            "name": "r_pick", "description": "Use it.", "returns": "text",
            "params": [{"name": "x", "type": "string", "description": "x"}],
            "steps": [{"op": "click", "role": "button", "name": "Flavor"}, {"op": "click", "role": "button", "name": name},
                      {"op": "read", "source": "texts"}],
            "tests": [{"args": [{"name": "x", "value": "Python"}], "expect_contains": "Python"}], "evidence": [1]})

    assert S.setup_problem(tool("{x}"), {}) is None  # a menu entry the app always has
    assert "acts on an existing item" in S.setup_problem(tool("Delete {x}"), {})


def test_a_tool_that_makes_the_item_it_acts_on_needs_no_setup():
    """"Add a task and mark it as done" as one tool was rejected, and with it every tool whose test used it."""
    def tool(field: str, *then: dict[str, str]) -> S.ToolSpec:
        return S.ToolSpec.model_validate({
            "name": "todo_add_done", "description": "Adds a task and ticks it.", "returns": "text",
            "params": [{"name": "title", "type": "string", "description": "x"}],
            "steps": [{"op": "type", "role": "textbox", "name": field, "text": "{title}"}, *then,
                      {"op": "click", "role": "checkbox", "name": "Mark {title} as done"}, {"op": "read", "source": "texts"}],
            "tests": [{"args": [{"name": "title", "value": "Buy milk"}], "expect_contains": "Buy milk"}], "evidence": [1]})

    add, enter = {"op": "click", "role": "button", "name": "Add"}, {"op": "key", "keys": "Return"}
    assert S.setup_problem(tool("New task title", add), {}) is None
    assert S.setup_problem(tool("New task title", enter), {}) is None
    for looked_up in (tool("Search tasks", enter), tool("Ara", enter), tool("New task title")):  # it makes nothing
        assert "acts on an existing item" in S.setup_problem(looked_up, {})


def _web_spec(steps, returns="the result", description="Use to do it.", params=("pattern", "text", "replacement")):
    import re

    used = {p for st in steps for p in re.findall(r"\{(\w+)\}", st.get("text") or st.get("name") or "")}
    params = tuple(p for p in params if p in used) or params[:1]  # a spec declares the parameters its steps use
    return S.ToolSpec.model_validate({
        "name": "regex101_tool", "description": description, "returns": returns,
        "params": [{"name": p, "type": "string", "description": p} for p in params],
        "steps": steps, "tests": [{"args": [{"name": params[0], "value": "x"}], "expect_contains": "abc"}], "evidence": [1]})


def test_a_tool_never_returns_its_own_input_as_a_result():
    results = [{"role": "", "name": "", "count": 9, "examples": []},
               {"role": "textbox", "name": "Substitution result", "count": 1, "typed": 0, "input": False, "examples": []},
               {"role": "textbox", "name": "Replacement", "count": 3, "typed": 3, "input": True, "examples": []}]
    typing = [{"op": "type", "role": "textbox", "name": n, "text": "{%s}" % p, "clear": True}
              for n, p in (("Regular expression", "pattern"), ("Test String", "text"), ("Replacement", "replacement"))]
    # Three fields typed, the last one read back: the tool returns its input. The reason names the result field.
    substitute = _web_spec([*typing, {"op": "read", "source": "element", "role": "textbox", "name": "Replacement"}])
    assert S.validate_spec(substitute, {1}, results) is None  # one control shows results: the read goes there
    assert substitute.steps[-1].name == "Substitution result"
    two = [*results, {"role": "textbox", "name": "Extraction result", "count": 1, "typed": 0, "input": False, "examples": []}]
    substitute = _web_spec([*typing, {"op": "read", "source": "element", "role": "textbox", "name": "Replacement"}])
    reason = S.validate_spec(substitute, {1}, two)  # two of them: not guessed, the model is told which exist
    assert "reads back textbox 'Replacement'" in reason and "textbox 'Substitution result' (source element)" in reason
    ok = _web_spec([*typing, {"op": "read", "source": "element", "role": "textbox", "name": "Substitution result"}])
    assert S.validate_spec(ok, {1}, results) is None
    # One field typed and read back: fine for a tool that writes text, not for one that promises a count.
    find = [{"op": "type", "role": "textbox", "name": "Find in text", "text": "{pattern}"},
            {"op": "read", "source": "element", "role": "textbox", "name": "Find in text"}]
    assert "says it returns 'the match counter'" in S.validate_spec(_web_spec(find, returns="the match counter"), {1}, two)
    counter = _web_spec(find, returns="the match counter")
    counter.tests[0].expect_contains = "1 of 2 matches"
    assert S.validate_spec(counter, {1}, [results[0]]) is None and counter.steps[-1].source == "texts"  # shown as text
    assert S.validate_spec(_web_spec(find, returns="the text in the box after typing"), {1}, results) is None
    # Other actions also changed the pattern and text boxes, so they count as outputs too; this tool typed into
    # them, which leaves one control for its result.
    shared = [*results, {"role": "textbox", "name": "Test String", "count": 4, "typed": 2, "input": False, "examples": []}]
    substitute = _web_spec([*typing, {"op": "read", "source": "element", "role": "textbox", "name": "Replacement"}])
    assert S.validate_spec(substitute, {1}, shared) is None and substitute.steps[-1].name == "Substitution result"
    # A tool that fills a new row's fields reads one back: that is what it made, not an echo.
    row = [{"op": "type", "role": "textbox", "name": "Description", "text": "{pattern}"},
           {"op": "type", "role": "textbox", "name": "Test string", "text": "{text}"},
           {"op": "read", "source": "element", "role": "textbox", "name": "Description"}]
    assert S.validate_spec(_web_spec(row, returns="the new unit test's description", description="Add a unit test."), {1}, two) is None


def test_a_control_that_shows_its_value_can_confirm_a_choice():
    steps = [{"op": "click", "role": "button", "name": "Flavor: PCRE2 (PHP)"}, {"op": "click", "role": "button", "name": "{flavor}"},
             {"op": "read", "source": "element", "role": "button", "name": "Flavor: {flavor}"}]
    spec = _web_spec(steps, params=("flavor",))
    spec.tests[0].expect_contains = "Flavor: x"
    assert S.validate_spec(spec, {1}, []) is None and spec.steps[-1].name == "Flavor: {flavor}"
    shown = _web_spec([*steps[:2], {"op": "read", "source": "element", "role": "button", "name": "Flavor: PCRE2 (PHP)"}],
                      params=("flavor",))
    shown.tests[0].expect_contains = "Flavor: x"
    assert S.validate_spec(shown, {1}, []) is None  # found by its label when it runs, whatever it shows then
    plain = _web_spec([steps[0], {"op": "read", "source": "element", "role": "button", "name": "Copy"}], params=("flavor",))
    assert "returns its label" in S.validate_spec(plain, {1}, [])


def test_a_fix_under_a_new_name_still_fixes_the_tool():
    from nightskill.generation.pipeline import answers_to

    a, b = _web_spec([{"op": "read", "source": "texts"}]), _web_spec([{"op": "read", "source": "texts"}])
    a.name, b.name = "regex101_substitute", "regex101_test_pattern"
    fixed = answers_to([a, b], ["regex101_substitute_preview", "regex101_test_pattern"])
    assert sorted(t.name for t in fixed) == ["regex101_substitute_preview", "regex101_test_pattern"]
    assert answers_to([], ["x"]) == []


def test_a_fix_keeps_the_evidence_of_the_tool_it_fixes():
    from nightskill.generation.pipeline import answers_to

    old, fix = _web_spec([{"op": "read", "source": "texts"}]), _web_spec([{"op": "read", "source": "texts"}])
    old.name = fix.name = "writer_write_text"
    old.evidence, old.capability, fix.evidence = [3, 11], 7, []
    (kept,) = answers_to([fix], ["writer_write_text"], [old])
    assert kept.evidence == [3, 11] and kept.capability == 7
    assert "evidence" not in (S.validate_spec(kept, {11}, []) or "")


def _crate_tools():
    def tool(name, steps, args):
        return S.ToolSpec.model_validate({
            "name": name, "description": "Use to read a crate.", "returns": "text",
            "params": [{"name": "crate", "type": "string", "description": "crate"}],
            "steps": steps, "tests": [{"args": args, "expect_contains": "serde"}], "evidence": [1]})
    nav = [{"op": "type", "role": "textbox", "name": "Search", "param": "crate"}, {"op": "key", "keys": "Return"},
           {"op": "click", "role": "link", "name": "Open {crate}"}]
    args = [{"name": "crate", "value": "serde"}]
    summary = tool("crates_summary", nav + [{"op": "read", "source": "texts"}], args)
    deps = tool("crates_deps", nav + [{"op": "click", "role": "tab", "name": "Dependencies"},
                                      {"op": "read", "source": "texts"}], args)
    return summary, deps


def test_a_read_only_tool_may_act_on_data_the_app_already_holds():
    summary, _ = _crate_tools()
    assert "empty app" in S.setup_problem(summary, {})
    assert S.setup_problem(summary, {}, lambda v: v == "serde") is None
    assert "empty app" in S.setup_problem(summary, {}, lambda v: False)


def test_tools_may_share_search_and_open_steps():
    summary, deps = _crate_tools()
    assert S.repeats_other_tool(deps, {"crates_summary": summary}) is None
    assert not S.creates_data(summary)


async def test_a_control_not_found_gets_the_explored_route_to_it(monkeypatch):
    from nightskill.agents import graph_store
    from nightskill.generation import pipeline as P

    states = [{"hash": "home", "elements": ["e1 link 'Code'"]}, {"hash": "code", "elements": ["e2 link 'Repository'"]}]
    edges = [{"from_hash": "home", "to_hash": "code", "description": "click link 'Code' -> opened 'Code'",
              "dangerous": False, "action": {}, "effect": {}}]

    async def all_states(app):
        return states

    async def all_edges(app):
        return edges

    monkeypatch.setattr(graph_store, "all_states", all_states)
    monkeypatch.setattr(graph_store, "all_edges", all_edges)
    assert await P.route_to("x", "link", "Repository") == ["click link 'Code'"]
    assert await P.route_to("x", "link", "Code") == []
    assert await P.route_to("x", "link", "Wiki") is None
    ran = {"test_t_1": {"passed": False, "message": "click failed: element not found in the current page: link 'Repository'; "
                                                    "similar controls here: link 'Code'"}}
    hints = await P.route_hints("x", ran)
    assert "click link 'Code'" in hints["link 'Repository'"]
    spec = S.ToolSpec.model_validate({"name": "t", "description": "Use to list.", "returns": "x", "params": [],
                                      "steps": [{"op": "click", "role": "link", "name": "Repository"}],
                                      "tests": [{"args": [], "expect_contains": "a"}], "evidence": [1]})
    assert "click link 'Code'" in P._test_fix_notes([spec], ran, [], [], hints)


def test_expecting_data_the_app_already_holds_needs_no_setup():
    add, _ = _todo_tools()
    listing = S.ToolSpec.model_validate({
        "name": "todo_list", "description": "Use to list.", "returns": "items", "params": [],
        "steps": [{"op": "read", "source": "items"}],
        "tests": [{"args": [], "expect_contains": "Test task 1"}], "evidence": [1]})
    assert "empty app" in S.setup_problem(listing, {"todo_add": add})
    assert S.setup_problem(listing, {"todo_add": add}, lambda v: v == "test task 1") is None


def test_a_tool_may_open_a_page_of_the_app_by_its_path(monkeypatch):
    from nightskill.runtime import ns_runtime

    spec = S.ToolSpec.model_validate({
        "name": "docs_read_module", "description": "Use to read a module page.", "returns": "text",
        "params": [{"name": "module", "type": "string", "description": "module"}],
        "steps": [{"op": "navigate", "text": "/docs/api/{module}.html"}, {"op": "read", "source": "texts"}],
        "tests": [{"args": [{"name": "module", "value": "fs"}], "expect_contains": "readFile"}], "evidence": [1]})
    assert S.validate_spec(spec, {1}) is None
    assert not S.creates_data(spec)
    away = spec.model_copy(deep=True)
    away.steps[0].text = "https://example.com/{module}"
    assert "never another site" in S.validate_spec(away, {1})
    sent = []
    monkeypatch.setattr(ns_runtime, "_act", lambda a: sent.append(a) or {"ok": True})
    monkeypatch.setattr(ns_runtime, "_read", lambda step, params: "readFile", raising=False)
    ns_runtime.run_steps([spec.steps[0].model_dump()], {"module": "fs"})
    assert sent == [{"kind": "navigate", "text": "/docs/api/fs.html"}]


def test_search_then_open_the_entry_is_not_creating_data():
    spec = S.ToolSpec.model_validate({
        "name": "hk_synopsis", "description": "Use to read a package.", "returns": "text",
        "params": [{"name": "package", "type": "string", "description": "package"}],
        "steps": [{"op": "type", "role": "textbox", "name": "q", "text": "{package}"}, {"op": "key", "keys": "Return"},
                  {"op": "click", "role": "link", "name": "{package}"}, {"op": "read", "source": "texts"}],
        "tests": [{"args": [{"name": "package", "value": "aeson"}], "expect_contains": "JSON"}], "evidence": [1]})
    assert not S.creates_data(spec)
    add, _ = _todo_tools()
    assert S.creates_data(add)


@pytest.mark.db
async def test_more_rounds_build_tools_beyond_the_wanted_ones_up_to_the_cap(db, tmp_path, monkeypatch):
    """After the wanted capabilities, codegen is asked for other tools the knowledge supports. Copies of a tool
    under another name are dropped, the cap holds, and every call shares one cached system prompt."""
    from contextlib import asynccontextmanager

    import nightskill.generation.pipeline as P
    from nightskill.config import get_settings
    from nightskill.memory import l2
    from nightskill.memory.embeddings import embed_documents
    from nightskill.sandbox.pool import Slot

    capped = get_settings().model_copy(update={"gen_max_tools": 3, "gen_expand_rounds": 3, "outputs_dir": tmp_path})
    monkeypatch.setattr(P.R, "get_settings", lambda: capped)  # no server shipped by another test comes back
    from nightskill.db.engine import get_engine
    from nightskill.db.tables import skills

    async with get_engine().begin() as conn:  # nor tools another test verified in the shared database
        await conn.execute(skills.delete().where(skills.c.app == "texteditor"))
    vec = (await embed_documents(["Write and undo in the editor"]))[0]
    l2_id, _ = await l2.store_inference(l2.Inference(kind="procedure", title="Write and undo", confidence=0.95, sources=[],
                                                     text="Type into the document; Edit > Undo takes the last edit back."),
                                        "texteditor", "run-more", vec)

    def tool(name: str, steps: list, param: bool = True) -> S.ToolSpec:
        setup = [] if param else [{"tool": "texteditor_write_text", "args": [{"name": "text", "value": "hello"}]}]
        return S.ToolSpec.model_validate({
            "name": name, "description": f"Use to {name}.", "returns": "text", "evidence": [l2_id], "steps": steps,
            "params": [{"name": "text", "type": "string", "description": "t"}] if param else [],
            "tests": [{"args": [{"name": "text", "value": "hello"}] if param else [], "expect_contains": "hello",
                       "setup": setup}]})

    write = tool("texteditor_write_text", [{"op": "type", "role": "text", "name": "", "text": "{text}", "clear": True},
                                           {"op": "read", "source": "element", "role": "text", "name": ""}])
    copy = tool("texteditor_type_text", [{"op": "type", "role": "text", "name": "", "text": "{x}", "clear": True},
                                         {"op": "read", "source": "element", "role": "text", "name": ""}])
    copy.steps[0].text = "{text}"
    read = tool("texteditor_read_text", [{"op": "read", "source": "element", "role": "text", "name": ""}], param=False)
    undo = tool("texteditor_undo", [{"op": "key", "keys": "ctrl+z"}, {"op": "read", "source": "element", "role": "text", "name": ""}],
                param=False)
    calls: list[tuple[str, str]] = []

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        calls.append((str(messages[0].content), str(messages[-1].content)))
        if len(calls) == 1:
            return None, S.CodegenOutput.model_validate({"tools": [write]})
        if len(calls) == 2:  # the copy of write is dropped quietly, then the cap of 3 leaves room for two more
            return None, S.CodegenOutput.model_validate({"tools": [copy, read, undo]})
        return None, S.CodegenOutput.model_validate({"tools": []})

    async def fake_pytest(server_dir, url, timeout=900, on_test=None, only=None):  # noqa: ANN001, ARG001
        code = (server_dir / "tests" / "test_texteditor_tools.py").read_text()
        return {n: {"passed": True, "message": ""} for n in
                ("test_texteditor_write_text_1", "test_texteditor_read_text_1", "test_texteditor_undo_1") if f"def {n}" in code}

    class Pool:
        @asynccontextmanager
        async def acquire(self, **kw):  # noqa: ANN003, ARG002
            yield Slot(name="slot1", index=1, api_url="http://fake", vnc_url=""), None

    monkeypatch.setattr(P, "invoke", fake_invoke)
    monkeypatch.setattr(P, "run_pytest", fake_pytest)
    monkeypatch.setattr(P, "get_pool", lambda: Pool())
    monkeypatch.setattr(P, "get_settings", lambda: capped)
    result = await P.generate_for_run("run-more", "texteditor", e2e=False)

    verified = sorted(t["name"] for t in result["tools"] if t["status"] == "verified")
    assert verified == ["texteditor_read_text", "texteditor_undo", "texteditor_write_text"]
    assert "texteditor_type_text" not in {t["name"] for t in result["tools"]}
    assert len(calls) == 2  # the cap was reached: no third round
    assert "These tools are built already" in calls[1][1] and "texteditor_write_text(text)" in calls[1][1]
    assert len({system for system, _ in calls}) == 1 and "Write and undo" in calls[0][0]  # one cached context


async def test_tools_verified_by_an_earlier_run_are_tested_again_and_kept(db, tmp_path, monkeypatch):
    from contextlib import asynccontextmanager

    import nightskill.generation.pipeline as P
    from nightskill.config import get_settings
    from nightskill.db.engine import get_engine
    from nightskill.db.tables import skills
    from nightskill.memory import l2
    from nightskill.memory.embeddings import embed_documents
    from nightskill.sandbox.pool import Slot

    settings = get_settings().model_copy(update={"gen_max_tools": 4, "gen_expand_rounds": 0, "outputs_dir": tmp_path})
    monkeypatch.setattr(P.R, "get_settings", lambda: settings)
    monkeypatch.setattr(P, "get_settings", lambda: settings)
    vec = (await embed_documents(["Write in the editor"]))[0]
    l2_id, _ = await l2.store_inference(l2.Inference(kind="procedure", title="Write", confidence=0.95, sources=[],
                                                     text="Type into the document."), "texteditor", "night-2", vec)
    read = {"op": "read", "source": "element", "role": "text", "name": ""}
    write = S.ToolSpec.model_validate({
        "name": "texteditor_write_text", "description": "Use to write.", "returns": "text", "evidence": [l2_id],
        "params": [{"name": "text", "type": "string", "description": "t"}],
        "steps": [{"op": "type", "role": "text", "name": "", "text": "{text}", "clear": True}, read],
        "tests": [{"args": [{"name": "text", "value": "hello"}], "expect_contains": "hello"}]})
    undo = S.ToolSpec.model_validate({
        "name": "texteditor_undo", "description": "Use to undo.", "returns": "text", "evidence": [999],
        "steps": [{"op": "key", "keys": "ctrl+z"}, read],
        "tests": [{"args": [], "expect_contains": "hello",
                   "setup": [{"tool": "texteditor_write_text", "args": [{"name": "text", "value": "hello"}]}]}]})
    async with get_engine().begin() as conn:  # verified on the first night, with evidence this night does not have
        await conn.execute(skills.delete().where(skills.c.app == "texteditor"))
        await conn.execute(skills.insert().values(app="texteditor", name=undo.name, description=undo.description,
                                                  spec=undo.model_dump(), status="verified", run_id="night-1", source_l2=[]))
    tested: list[str] = []

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        return None, S.CodegenOutput.model_validate({"tools": [write] if "texteditor_write_text" not in str(messages[-1].content) else []})

    async def fake_pytest(server_dir, url, timeout=900, on_test=None, only=None):  # noqa: ANN001, ARG001
        code = (server_dir / "tests" / "test_texteditor_tools.py").read_text()
        names = [n for n in ("test_texteditor_write_text_1", "test_texteditor_undo_1") if f"def {n}" in code]
        tested.extend(names)
        return {n: {"passed": True, "message": ""} for n in names}

    class Pool:
        @asynccontextmanager
        async def acquire(self, **kw):  # noqa: ANN003, ARG002
            yield Slot(name="slot1", index=1, api_url="http://fake", vnc_url=""), None

    monkeypatch.setattr(P, "invoke", fake_invoke)
    monkeypatch.setattr(P, "run_pytest", fake_pytest)
    monkeypatch.setattr(P, "get_pool", lambda: Pool())
    result = await P.generate_for_run("night-2", "texteditor", e2e=False)
    assert "test_texteditor_undo_1" in tested  # tested again, not shipped on trust
    assert sorted(t["name"] for t in result["tools"] if t["status"] == "verified") == ["texteditor_undo",
                                                                                        "texteditor_write_text"]


@pytest.mark.db
@pytest.mark.parametrize("kind", ["desktop", "web"])
async def test_a_tool_is_verified_only_when_its_test_passes_twice(db, tmp_path, monkeypatch, kind):
    """Each time on a fresh start of the app. A site has no fresh copy: its tests run once, on the site itself."""
    from contextlib import asynccontextmanager

    import nightskill.generation.pipeline as P
    from nightskill.config import get_settings
    from nightskill.memory import l2
    from nightskill.memory.embeddings import embed_documents
    from nightskill.sandbox.pool import Slot

    monkeypatch.setattr(type(get_settings()), "outputs_dir", tmp_path, raising=False)
    app = f"twice{kind}"
    vec = (await embed_documents(["Text"]))[0]
    l2_id, _ = await l2.store_inference(l2.Inference(kind="fact", title="Text", confidence=0.95, sources=[], text="t"),
                                        app, "run-twice", vec)
    tools = [{"name": f"{app}_{n}", "description": f"Writes, the {n} one.", "returns": "text", "evidence": [l2_id],
              "params": [{"name": "text", "type": "string", "description": "t"}],
              "steps": [{"op": "type", "role": "text", "name": n, "text": "{text}"}, {"op": "read", "source": "texts"}],
              "tests": [{"args": [{"name": "text", "value": "hello"}], "expect_contains": "hello"}]} for n in ("steady", "lucky")]
    runs: list[list[str] | None] = []

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        return None, S.CodegenOutput.model_validate({"tools": tools})

    async def fake_pytest(server_dir, url, timeout=900, on_test=None, only=None):  # noqa: ANN001, ARG001
        runs.append(only)
        lucky = {"passed": len(runs) == 1, "message": "" if len(runs) == 1 else "AssertionError: got ''"}
        return {f"test_{app}_steady_1": {"passed": True, "message": ""}, f"test_{app}_lucky_1": lucky}

    async def caps(*a, **kw):  # noqa: ANN002, ANN003
        return []

    class Pool:
        @asynccontextmanager
        async def acquire(self, **kw):  # noqa: ANN003, ARG002
            yield Slot(name="slot1", index=1, api_url="http://fake", vnc_url=""), None

    async def no_login(*a):  # noqa: ANN002
        return {"status": "not_needed"}

    monkeypatch.setattr(P, "invoke", fake_invoke)
    monkeypatch.setattr(P, "run_pytest", fake_pytest)
    monkeypatch.setattr(P, "get_pool", lambda: Pool())
    monkeypatch.setattr(P, "grounding_problem", lambda *a: None)
    monkeypatch.setattr(P, "refresh_login", no_login)
    monkeypatch.setattr(P.capcat, "update_catalog", caps)
    monkeypatch.setattr(P.capcat, "capabilities", caps)
    monkeypatch.setattr(P, "get_app", lambda name: {"name": name, "title": "Twice", "kind": kind, "url": "http://localhost",
                                                    "goal": "", "tool_hint": ""})
    result = await P.generate_for_run("run-twice", app, e2e=False)
    got = {t["name"]: (t["status"], t["reason"] or "") for t in result["tools"]}
    assert got[f"{app}_steady"][0] == "verified"
    if kind == "web":
        assert got[f"{app}_lucky"][0] == "verified" and len(runs) == 1
    else:
        assert got[f"{app}_lucky"][0] == "failed" and "failed the second time: AssertionError: got ''" in got[f"{app}_lucky"][1]
        assert len(runs) == 2 and sorted(runs[1]) == [f"{app}_lucky", f"{app}_steady"]


def test_a_parameter_no_step_uses_is_rejected():
    spec = S.ToolSpec.model_validate({
        "name": "calculator_percent", "description": "Use to take a percent.", "returns": "display",
        "params": [{"name": "a", "type": "string", "description": "number"}],
        "steps": [{"op": "click", "role": "push button", "name": "2"}, {"op": "click", "role": "push button", "name": "%"},
                  {"op": "read", "source": "text0"}],
        "tests": [{"args": [{"name": "a", "value": "20"}], "expect_contains": "0.2"}], "evidence": [1]})
    assert "never used" in S.validate_spec(spec, {1})
    spec.steps[0] = S.Step(op="click_each_char", role="push button", param="a")
    assert S.validate_spec(spec, {1}) is None


def test_the_end_to_end_check_ignores_how_the_agent_formats_the_value() -> None:
    from nightskill.generation.testing import answer_matches

    assert answer_matches("New (", "Per-status order totals:\n- New: 3\n- Paid: 2")
    assert answer_matches("42", "The result is 42.")
    assert answer_matches("Hello world", "The document reads: hello world!")
    assert not answer_matches("4", "the answer is 42")


def test_the_app_graph_file_writes_each_control_once():
    import json

    from nightskill.generation.pipeline import graph_json

    bar = ["button 'Save'", "button 'Open'"]
    graph = {"app": "w", "states": [{"id": "a", "elements": bar + ["text 'Document'"]}, {"id": "b", "elements": bar}],
             "edges": [{"from": "a", "to": "b", "action": {"kind": "click"}}]}
    out = graph_json(graph)
    back = json.loads(out)
    assert back["elements"] == bar + ["text 'Document'"] and back["states"][1]["elements"] == [0, 1]
    assert [back["elements"][i] for i in back["states"][0]["elements"]] == graph["states"][0]["elements"]
    assert len(out.splitlines()) == 13  # one screen, transition or control per line


# A lookup that ignores its input ---------------------------------------------------------------------------------

ORDERS = ["e31 listitem 'Paid'", "e32 link 'Paid' href=/admin/crm/order/?status__exact=paid",
          "e33 link 'Shipped' href=/admin/crm/order/?status__exact=shipped",
          "e34 link 'All' href=/admin/crm/order/", "e40 link 'Order 3' href=/admin/crm/order/3/change/",
          "e41 link 'Order 8' href=/admin/crm/order/8/change/",
          "e52 combobox 'New Paid Shipped' value='New' #id_status options=New | Paid | Shipped in 'row 8'"]


def lookup(name: str, steps: list[S.Step], param: str, value: str, expect: str) -> S.ToolSpec:
    return S.ToolSpec(name=name, description="look up", params=[S.Param(name=param, type="string", description="")],
                      steps=steps, returns="rows", evidence=[1],
                      tests=[S.TestCase(args=[S.ArgValue(name=param, value=value)], expect_contains=expect)])


def test_a_lookup_test_gets_another_input_the_app_showed_next_to_it() -> None:
    from nightskill.generation.pipeline import option_siblings

    siblings = option_siblings([ORDERS])
    assert siblings("Shipped") == ["Paid", "New"]  # the filter link next to it, then the list box's other entries
    assert siblings("Order 3") == ["Order 8"]  # the same page for another record
    assert "All" not in siblings("Shipped")  # a link to another page is not another option
    by_status = lookup("crm_filter_orders", [S.Step(op="click", role="link", name="Orders"),
                                             S.Step(op="click", role="link", name="{status}"),
                                             S.Step(op="read", source="rows")], "status", "Shipped", "Shipped")
    S.add_contrast(by_status, siblings)
    assert by_status.tests[0].contrast == [S.ArgValue(name="status", value="Paid")]
    search = lookup("crm_search", [S.Step(op="type", role="textbox", name="", text="{name}"),
                                   S.Step(op="click", role="button", name="Search"),
                                   S.Step(op="read", source="rows")], "name", "Ada Lovelace", "Ada Lovelace")
    S.add_contrast(search, siblings)
    assert search.tests[0].contrast == [S.ArgValue(name="name", value=S.NO_MATCH)]  # a query that matches nothing
    unseen = lookup("crm_filter_city", by_status.steps[:1] + [S.Step(op="click", role="link", name="{city}"),
                                                               S.Step(op="read", source="rows")], "city", "Oslo", "x")
    S.add_contrast(unseen, siblings)
    assert unseen.tests[0].contrast is None  # no other option was seen: nothing is made up
    # GIMP's Scale Image typed a width: text there would not convert to the number argument (the run crashed)
    width = lookup("gimp_scale", [S.Step(op="type", role="spin button", name="Width", text="{width}"),
                                  S.Step(op="read", source="window")], "width", "400", "400")
    width.params[0].type = "integer"
    S.add_contrast(width, siblings)
    assert width.tests[0].contrast is None


def test_a_subject_gets_another_subject_not_the_ticket_number_beside_it() -> None:
    from nightskill.generation.pipeline import option_siblings

    rows = ["e10 link '809857' href=tickets.php?id=1", "e11 link 'Cannot log in to the portal' href=tickets.php?id=1",
            "e12 link '311402' href=tickets.php?id=2", "e13 link 'Invoice shows the wrong total' href=tickets.php?id=2"]
    siblings = option_siblings([rows])
    assert siblings("Cannot log in to the portal") == ["Invoice shows the wrong total"]
    assert siblings("809857") == ["311402"]


def test_a_tool_that_changes_the_app_gets_no_second_input() -> None:
    change = lookup("crm_change_status", [S.Step(op="click", role="link", name="{status}"),
                                          S.Step(op="click", role="button", name="Save"),
                                          S.Step(op="read", source="page")], "status", "Paid", "changed")
    S.add_contrast(change, lambda v: ["New"])
    assert change.tests[0].contrast is None  # calling it twice would change the app twice
    change.steps[1] = S.Step(op="click", role="button", name="_save")  # a Django admin's Save button
    S.add_contrast(change, lambda v: ["New"])
    assert change.tests[0].contrast is None
    calc = multiply()
    S.add_contrast(calc, lambda v: ["1"])
    assert calc.tests[0].contrast is None


def test_the_model_cannot_write_the_second_input() -> None:
    schema = json.dumps(S.CodegenOutput.model_json_schema())
    assert "contrast" not in schema


async def test_the_generated_test_calls_a_lookup_again_with_the_other_input(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(R, "out_dir", lambda name: tmp_path)
    tool = lookup("crm_filter_orders", [S.Step(op="click", role="link", name="{status}"), S.Step(op="read", source="rows")],
                  "status", "Shipped", "Shipped")
    S.add_contrast(tool, lambda v: ["Paid"])
    d = R.render_server({"name": "crm", "title": "CRM", "kind": "web", "url": "http://crm/"}, [tool], run_id="r")
    test = (d / "tests" / "test_crm_tools.py").read_text()
    compile(test, "t.py", "exec")
    assert "{'status': 'Paid'}" in test and "ignores its input" in test
    assert json.loads((d / "tool_specs.json").read_text())["crm_filter_orders"]["tests"][0]["contrast"]



def test_a_filter_test_must_not_return_records_of_the_other_option(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(R, "out_dir", lambda name: tmp_path)
    tool = lookup("crm_filter_orders", [S.Step(op="click", role="link", name="{status}"), S.Step(op="read", source="rows")],
                  "status", "Shipped", "Shipped")
    S.add_contrast(tool, lambda v: ["New"])
    assert tool.tests[0].options == ["Shipped", "New"]
    search = lookup("crm_search", [S.Step(op="type", role="textbox", name="", text="{q}"),
                                   S.Step(op="click", role="button", name="Search"), S.Step(op="read", source="rows")],
                    "q", "Ada", "Ada")
    S.add_contrast(search, lambda v: [])
    assert search.tests[0].options is None  # a query that matches nothing names no records to keep out
    d = R.render_server({"name": "crm", "title": "CRM", "kind": "web", "url": "http://crm/"}, [tool], run_id="r")
    src = (d / "tests" / "test_crm_tools.py").read_text()
    assert "shows records of another option" in src
    ns: dict = {}
    exec(compile(src.split("\nimport pytest")[0] + "\n" + src[src.index("def records("):src.index("def check(")], "t", "exec"), ns)  # noqa: S102
    leaked = ns["leaked"]
    shipped = {"id": "7", "customer": "Tim", "status": "Shipped"}
    new = {"id": "8", "customer": "Ada", "status": "New"}
    assert leaked(json.dumps([shipped, new]), "Shipped", "New") == [new]  # a New order in the Shipped answer
    assert leaked([shipped], "Shipped", "New") == []
    assert leaked(json.dumps({"rows": [shipped, new]}), "shipped", "new") == [new]
    assert leaked(json.dumps([new]), "Shipped", "New") == []  # no record says Shipped: nothing to compare with
    assert leaked("Order 7 Shipped, Order 8 New", "Shipped", "New") == []  # plain text: no records, no claim
    assert json.loads((d / "tool_specs.json").read_text())["crm_filter_orders"]["tests"][0]["options"] == ["Shipped", "New"]


async def test_a_failing_second_input_check_says_why_instead_of_crashing(tmp_path, monkeypatch) -> None:
    """The arguments are a dict: written into an f-string they once read as a format spec (ValueError)."""
    monkeypatch.setattr(R, "out_dir", lambda name: tmp_path)
    tool = lookup("crm_search", [S.Step(op="type", role="textbox", name="", text="{q}"),
                                 S.Step(op="click", role="button", name="Search"), S.Step(op="read", source="rows")],
                  "q", "Ada", "Ada")
    S.add_contrast(tool, lambda v: [])
    d = R.render_server({"name": "crm", "title": "CRM", "kind": "web", "url": "http://crm/"}, [tool], run_id="r")
    src = (d / "tests" / "test_crm_tools.py").read_text()

    class Answer:
        data = '[{"name": "Ada Lovelace"}]'  # the same answer for any query: the tool ignores it

    class FakeClient:
        def __init__(self, *a): ...
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def call_tool(self, name, args): return Answer()

    import types
    ns: dict = {"__name__": "gen", "__file__": str(d / "tests" / "gen.py")}
    code = src.replace("import ns_runtime as rt  # noqa: E402", "").replace("import server  # noqa: E402", "")
    exec(compile(code, "gen.py", "exec"), ns)  # noqa: S102
    ns["Client"] = FakeClient
    ns["rt"] = types.SimpleNamespace(reset_app=lambda app: None, read_before=lambda *a: None, everywhere=dict, shown_note=lambda *a: "")
    ns["server"] = types.SimpleNamespace(APP={}, mcp=None, SPECS={"crm_search": {}})
    with pytest.raises(AssertionError, match="ignores its input: called with {'q': 'zzqx no such entry'}"):
        await ns["test_crm_search_1"]()


def test_a_name_typed_into_search_and_then_clicked_gets_another_real_name() -> None:
    """EspoCRM: search an account, then open it from the results. A query that matches nothing left nothing to
    click, and the tool failed its test instead of answering differently."""
    tool = lookup("espocrm_open_account", [S.Step(op="click", role="link", name="Accounts"),
                                           S.Step(op="type", role="textbox", name="Search", text="{account_name}"),
                                           S.Step(op="click", role="link", name="{account_name}"),
                                           S.Step(op="read", source="fields")], "account_name", "Woodgrove Bank", "Woodgrove")
    assert S.lookup_params(tool) == {"account_name": "option"}
    S.add_contrast(tool, lambda v: ["Proseware Media"])
    assert tool.tests[0].contrast == [S.ArgValue(name="account_name", value="Proseware Media")]


def test_opening_a_page_by_fixed_links_is_not_asked_to_change_what_it_reads() -> None:
    """osTicket opens on its open ticket queue: Tickets > Open reads the same list, and that is right."""
    queue = lookup("osticket_list_open", [S.Step(op="click", role="link", name="Tickets"),
                                          S.Step(op="click", role="link", name="Open"), S.Step(op="read", source="rows")],
                   "x", "y", "z")
    assert not R.acts(queue)
    opened = lookup("crm_open", [S.Step(op="click", role="link", name="{name}"), S.Step(op="read", source="fields")],
                    "name", "Ada", "Ada")
    pressed = lookup("calc_sqrt", [S.Step(op="click", role="button", name="sqrt"), S.Step(op="read", source="text0")],
                     "x", "9", "3")
    typed = lookup("crm_search", [S.Step(op="type", role="textbox", name="q", text="{q}"), S.Step(op="read", source="rows")],
                   "q", "Ada", "Ada")
    assert R.acts(opened) and R.acts(pressed) and R.acts(typed)


async def test_tools_carry_mcp_hints_from_what_they_do(tmp_path, monkeypatch):
    add, delete = _todo_tools()
    search = S.ToolSpec.model_validate({
        "name": "todo_search", "description": "Use to find tasks.", "returns": "items",
        "params": [{"name": "query", "type": "string", "description": "words"}],
        "steps": [{"op": "type", "role": "search box", "name": "Search", "text": "{query}"}, {"op": "read", "source": "items"}],
        "tests": [{"args": [{"name": "query", "value": "milk"}]}], "evidence": [1],
    })
    # A DELETE behind a harmless button: the tool's name still says it removes something.
    remove = S.ToolSpec.model_validate({
        "name": "crm_remove_contact", "description": "Use to drop a contact.", "returns": "page",
        "params": [{"name": "name", "type": "string", "description": "contact"}],
        "steps": [{"op": "click", "role": "link", "name": "{name}"}, {"op": "click", "role": "button", "name": "Yes, I'm sure"},
                  {"op": "read", "source": "page"}],
        "tests": [{"args": [{"name": "name", "value": "Ada"}]}], "evidence": [1],
    })
    # A control exploration flagged and never clicked, under a name no pattern knows.
    archive = S.ToolSpec.model_validate({
        "name": "crm_tidy", "description": "Use to tidy the list.", "returns": "page",
        "steps": [{"op": "click", "role": "button", "name": "Tidy up"}, {"op": "read", "source": "page"}],
        "tests": [{"args": []}], "evidence": [1],
    })
    flagged = {("button", "Tidy up")}
    for t in (add, delete, search, remove, archive):
        S.annotate(t, flagged)
    assert (search.read_only, search.destructive) == (True, False)
    assert (add.read_only, add.destructive) == (False, False)
    assert delete.destructive and "Delete {title}" in delete.destructive_why
    assert remove.destructive and "remove_contact" in remove.destructive_why
    assert archive.destructive and "flagged" in archive.destructive_why
    assert S._named("Delete {title}", "Delete Buy milk") and not S._named("Delete {title}", "Edit Buy milk")

    # Seen in a real run: "Delete {title}" is a single delete, not the flagged "Delete all", and ticking a task's
    # checkbox changes the app, so it is not read-only.
    one = S.annotate(_todo_tools()[1], {("button", "Delete all")})
    assert "Delete {title}" in one.destructive_why and "Delete all" not in one.destructive_why
    tick = S.ToolSpec.model_validate({
        "name": "todo_complete", "description": "Use to mark a task done.", "returns": "items",
        "params": [{"name": "title", "type": "string", "description": "title"}],
        "steps": [{"op": "click", "role": "link", "name": "All"}, {"op": "click", "role": "checkbox", "name": "Mark {title} as done"},
                  {"op": "read", "source": "items"}],
        "tests": [{"args": [{"name": "title", "value": "a"}]}], "evidence": [1],
    })
    assert S.annotate(tick).read_only is False and not tick.destructive
    archive_one = tick.model_copy(update={"steps": [S.Step(op="click", role="button", name="Archive {title}")]})
    assert S.annotate(archive_one).read_only is False
    show = tick.model_copy(update={"steps": [S.Step(op="click", role="button", name="Show details"),
                                             S.Step(op="read", source="page")]})
    assert S.annotate(show).read_only is False  # it is still called todo_complete, and the name counts
    show.name = "todo_show_details"
    assert S.annotate(show).read_only is True

    # A tool whose test saw rows disappear stays destructive when it is annotated again.
    add.destructive, add.destructive_why = True, "its test saw 1 row(s) disappear"
    S.annotate(add, flagged)
    assert add.destructive and not add.read_only

    app = {"name": "todo", "title": "Todo", "kind": "web", "url": "http://todoapp/"}
    add, delete = _todo_tools()
    d = R.render_server(app, [S.annotate(add), S.annotate(delete), search], run_id="run-gen")
    spec = importlib.util.spec_from_file_location("gen_todo_server", d / "server.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    async with Client(mod.mcp) as client:
        hints = {t.name: t.model_dump(by_alias=True, mode="json")["annotations"] for t in await client.list_tools()}
    assert hints["todo_delete"]["destructiveHint"] is True and hints["todo_delete"]["readOnlyHint"] is False
    assert hints["todo_add"]["destructiveHint"] is False
    assert hints["todo_search"]["readOnlyHint"] is True
    assert "Call it when the user asked for it" in (d / "server.py").read_text().split("def todo_delete")[1]
    # The delete tool's test is not watched (it is known destructive); the add tool's is.
    code = (d / "tests" / "test_todo_tools.py").read_text()
    assert "rows_now" in code.split("async def test_todo_add_1")[1].split("async def")[0]
    assert "rows_now" not in code.split("async def test_todo_delete_1")[1]


def test_rows_that_disappear_mark_the_tool(tmp_path, monkeypatch):
    from nightskill.generation.testing import effects_file, removed_rows
    from nightskill.runtime import ns_runtime as rt

    server_dir = tmp_path
    (server_dir / "tests").mkdir()
    monkeypatch.setenv("NIGHTSKILL_EFFECTS_FILE", str(effects_file(server_dir)))
    assert not rt.note_removed("t_edit", ("Tasks", ["a", "b"]), ("Tasks", ["a", "c"]))  # an edit
    assert not rt.note_removed("t_open", ("Tasks", ["a", "b"]), ("Task a", ["x"]))  # another screen
    assert rt.note_removed("t_clear", ("Tasks", ["a", "b"]), ("Tasks", ["a"]))
    found = removed_rows(server_dir)
    assert list(found) == ["t_clear"] and "1 row(s)" in found["t_clear"]
    assert removed_rows(server_dir) == {}  # read once


def test_a_tool_may_only_name_controls_the_exploration_saw():
    seen = S.seen_controls(["e1 menu 'Format'", "e2 menu item 'Character...'", "e3 push button 'OK'",
                            "e4 radio button '90 degrees'", "e5 radio button '270 degrees'", "e6 text 'Document' [editable]"])

    def tool(steps, args=(), setup=()):
        return S.ToolSpec.model_validate({
            "name": "w_rotate", "description": "Use to rotate.", "returns": "the document",
            "params": [{"name": "angle", "type": "string", "description": "angle"}],
            "steps": steps, "evidence": [1],
            "tests": [{"args": [{"name": "angle", "value": v} for v in args], "setup": list(setup)}]})

    route = [{"op": "click", "role": "menu", "name": "Format"}, {"op": "click", "role": "menu item", "name": "Character..."},
             {"op": "click", "role": "radio button", "name": "{angle}"}, {"op": "click", "role": "push button", "name": "OK"},
             {"op": "read", "source": "element", "role": "text", "name": "Document"}]
    assert S.grounding_problem(tool(route, ["90 degrees"]), seen) is None
    # A made up control, with the close names the screens showed.
    bad = tool([{**route[1], "name": "Characters"}, *route[2:]], ["90 degrees"])
    assert "never saw a menu item named 'Characters'" in S.grounding_problem(bad, seen) and "Character..." in S.grounding_problem(bad, seen)
    # The right name with the wrong role.
    assert "seen as menu" in S.grounding_problem(tool([{"op": "click", "role": "push button", "name": "Format"}], ["90 degrees"]), seen)
    # A test value that names no control: the click would find nothing, whatever the tool does.
    assert "no radio button with that name" in S.grounding_problem(tool(route, ["45 degrees"]), seen)
    # A setup that creates what the argument names is fine.
    assert S.grounding_problem(tool(route, ["45 degrees"], [{"tool": "w_add", "args": []}]), seen) is None


def test_web_element_lines_with_hints_after_the_name_count_as_seen():
    """A web screen line carries flags, #id, href= and in '...' after the name: the control is still seen."""
    from nightskill.agents.catalog import parse_line
    from nightskill.drivers.base import Element, parse_short

    lines = ["e1 textbox 'New task title' [focused,editable] #new-todo placeholder=What needs to be done? in 'new-form'",
             "e3 link 'All' href=/#/", "e6 cell in 'row 1'", "e7 menu item \"Don't save\""]
    seen = S.seen_controls(lines)
    assert seen["textbox"] == {"New task title"} and seen["link"] == {"All"}
    assert seen["cell"] == {""} and seen["menu item"] == {"Don't save"}
    assert parse_line(lines[0]) == ("textbox", "New task title")
    el = Element(id="e4", role="push button", name="It's 'x'", states=["focused"], attrs={"context": "form", "href": "/a"})
    assert parse_short(el.short())[:2] == ("push button", "It's 'x'")
    spec = S.ToolSpec.model_validate({
        "name": "todo_add", "description": "Use to add a task.", "returns": "the list",
        "params": [{"name": "title", "type": "string", "description": "title"}],
        "steps": [{"op": "type", "role": "textbox", "name": "New task title", "text": "{title}"},
                  {"op": "click", "role": "link", "name": "All"}], "evidence": [1]})
    assert S.grounding_problem(spec, seen) is None


def test_a_formula_typed_into_a_cell_is_read_from_that_cell():
    spec = _cell_tool([{"op": "key", "keys": "Escape"}, {"op": "click", "role": "table cell", "name": "{cell}"},
                       {"op": "type", "role": "table cell", "name": "{cell}", "text": "{formula}", "clear": True},
                       {"op": "key", "keys": "Return"}, {"op": "read", "source": "element", "role": "table cell", "name": "{cell}"}],
                      params=("cell", "formula"),
                      tests=[{"args": [{"name": "cell", "value": "C1"}, {"name": "formula", "value": "=2+3"}],
                              "expect_contains": "5"}])
    spec.returns = "the calculated result of the formula in the cell"
    assert S.validate_spec(spec, {1}, CELLS) is None
    assert [st.op for st in spec.steps] == ["key", "click", "type", "read"]  # no Return: typing ended the edit


def test_a_state_read_without_a_control_reads_the_toggle_just_clicked():
    spec = _align({"op": "read", "source": "state"})
    spec.steps[1].state = "on"
    spec.tests[0].expect_contains = "checked"
    assert S.validate_spec(spec, {1}, []) is None
    assert (spec.steps[-1].role, spec.steps[-1].name) == ("push button", "Align Center")
    assert (spec.tests[0].expect_equals, spec.tests[0].expect_contains) == ("checked", None)


def test_a_test_may_click_any_cell_a_parameter_names():
    spec = _cell_tool([{"op": "click", "role": "table cell", "name": "{cell}"},
                       {"op": "read", "source": "element", "role": "table cell", "name": "{cell}"}], params=("cell",),
                      tests=[{"args": [{"name": "cell", "value": "B2"}], "expect_contains": "42"}])
    seen = {"table cell": {"A1", "B1"}}
    assert S.grounding_problem(spec, seen) is None
    spec.tests[0].args[0].value = "Total"
    assert "no table cell with that name was seen" in S.grounding_problem(spec, seen)


def test_a_control_line_with_a_value_names_the_control_alone():
    # A field that holds a value was read as named "Decimal' value='1", so a tool that types into Decimal was refused
    # as using a control the exploration never saw.
    lines = ["e111 text 'Decimal' value='1' [editable]", "e5 push button 'Undo' [insensitive]", "e6 push button [focused]",
             "e7 link \"Don't\" href=/x", "e8 textbox 'Search' #q placeholder=Find", "e9 table cell 'A1' value='5'",
             "e92 push button 'Align Center' [focused,checked]"]
    seen = S.seen_controls(lines)
    assert seen["text"] == {"Decimal"} and seen["push button"] == {"Undo", "", "Align Center"}
    assert seen["link"] == {"Don't"} and seen["textbox"] == {"Search"} and seen["table cell"] == {"A1"}
    assert S.seen_toggles(lines) == {("push button", "Align Center")}
    assert S.parse_element_line("e151 text 'For_mula:' value='=SUM()' [focused,editable]") == (
        "text", "For_mula:", {"focused", "editable"})


@pytest.mark.db
async def test_a_catalog_capability_left_out_is_asked_for_again(db, tmp_path, monkeypatch):
    from contextlib import asynccontextmanager

    import nightskill.generation.pipeline as P
    from nightskill.config import get_settings
    from nightskill.memory import l2
    from nightskill.memory.embeddings import embed_documents
    from nightskill.sandbox.pool import Slot

    monkeypatch.setattr(type(get_settings()), "outputs_dir", tmp_path, raising=False)
    vec = (await embed_documents(["Freeze panes"]))[0]
    l2_id, _ = await l2.store_inference(l2.Inference(kind="fact", title="Freeze panes", confidence=0.95, sources=[],
                                                     text="The Freeze Panes button freezes rows."), "sheetapp", "run-cat", vec)
    cap = {"id": 7, "title": "Freeze panes", "description": "Freeze the rows above the cursor.", "params": [],
           "path": [{"op": "click", "role": "push button", "name": "Freeze Panes"}], "controls": [],
           "effect": "no visible change", "tries": 0, "tool": None}

    async def no_update(*a, **kw):  # noqa: ANN002, ANN003
        return {}

    async def caps(app, **kw):  # noqa: ANN001, ANN003
        return [dict(cap)]

    async def copies(app):  # noqa: ANN001
        return {}

    freeze = {"name": "sheetapp_freeze_panes", "description": "Use it.", "returns": "state", "evidence": [l2_id], "capability": 7,
              "steps": [{"op": "click", "role": "push button", "name": "Freeze Panes"}, {"op": "read", "source": "texts"}],
              "tests": [{"args": [], "expect_contains": "Freeze panes are on"}]}
    prompts: list[str] = []

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        prompt = str(messages[-1].content)
        prompts.append(prompt)
        if "You were given the capabilities below before" in prompt:
            return None, S.CodegenOutput.model_validate({"tools": [freeze]})
        if "Set `capability` to its id" in prompt:  # a cautious model leaves it out
            return None, S.CodegenOutput.model_validate({"tools": [], "missing": ["C#7 Freeze panes: no visible effect seen"]})
        return None, S.CodegenOutput.model_validate({"tools": [], "missing": []})

    async def fake_pytest(server_dir, url, timeout=900, on_test=None, only=None):  # noqa: ANN001, ARG001
        return {"test_sheetapp_freeze_panes_1": {"passed": True, "message": ""}}

    class Pool:
        @asynccontextmanager
        async def acquire(self, **kw):  # noqa: ANN003, ARG002
            yield Slot(name="slot1", index=1, api_url="http://fake", vnc_url=""), None

    async def mark(*a):  # noqa: ANN002
        return None

    monkeypatch.setattr(P, "invoke", fake_invoke)
    monkeypatch.setattr(P, "run_pytest", fake_pytest)
    monkeypatch.setattr(P, "get_pool", lambda: Pool())
    monkeypatch.setattr(P.capcat, "update_catalog", no_update)
    monkeypatch.setattr(P.capcat, "capabilities", caps)
    monkeypatch.setattr(P.capcat, "copies", copies)
    monkeypatch.setattr(P.capcat, "mark_tool", mark)
    monkeypatch.setattr(P, "get_app", lambda name: {"name": name, "title": "Sheet", "kind": "desktop", "goal": "", "tool_hint": ""})
    result = await P.generate_for_run("run-cat", "sheetapp", e2e=False)

    assert {t["name"]: t["status"] for t in result["tools"]} == {"sheetapp_freeze_panes": "verified"}
    again = next(p for p in prompts if "You were given the capabilities below before" in p)
    assert "C#7 Freeze panes: no visible effect seen" in again and "C#7 Freeze panes" in again.split("saying:")[1]
    assert result["missing"] == []  # the catalog's answers do not overwrite what is missing of the wanted capabilities


def test_a_toggle_tool_without_a_test_gets_one():
    # What codegen wrote for Calc's alignment: no test, because it saw no effect to expect.
    spec = _align({"op": "read", "source": "element", "role": "push button", "name": "Align Center"})
    spec.tests = []
    assert S.validate_spec(spec, {1}, []) is None
    assert [(c.args, c.expect_equals) for c in spec.tests] == [([], "checked")]
    # A tool with arguments needs a test with values: that is not made up.
    spec = _align({"op": "read", "source": "window"})
    spec.tests, spec.params = [], [S.Param(name="cell", type="string", description="c")]
    S.validate_spec(spec, {1}, [])
    assert spec.tests == []


def test_a_button_that_stays_unchecked_is_left_a_plain_click():
    # Calc's Freeze Panes reports no checked state: after its test read 'unchecked', the fix is not made a toggle again.
    spec = _align({"op": "read", "source": "window"})
    spec.steps[1].state = "on"
    stateless = {("push button", "Align Center")}
    assert S.validate_spec(spec, {1}, [], stateless=stateless) is None
    assert spec.steps[1].state is None and spec.steps[-1].source == "window"
    assert spec.tests[0].expect_contains == "LibreOffice Calc"


def test_a_tool_that_only_clicks_seen_controls_needs_no_evidence():
    # Underline was on the toolbar next to Bold, but no recorded path clicked it.
    spec = _align({"op": "read", "source": "state", "role": "push button", "name": "Align Center"})
    spec.evidence = []
    assert S.validate_spec(spec, {1}, []) == "no supporting evidence from confident knowledge"
    spec = _align({"op": "read", "source": "state", "role": "push button", "name": "Align Center"})
    spec.evidence = []
    assert S.validate_spec(spec, {1}, [], seen={"push button": {"Align Center"}}) is None
    # A control nobody saw still needs evidence.
    spec = _align({"op": "read", "source": "state", "role": "push button", "name": "Align Center"})
    spec.evidence = []
    assert S.validate_spec(spec, {1}, [], seen={"push button": {"Bold"}}) is not None


def test_a_test_that_reads_the_same_value_says_the_control_may_do_something_else(tmp_path):
    spec = S.ToolSpec.model_validate({
        "name": "calc_clear", "description": "Use to clear a cell.", "returns": "the cell",
        "evidence": [1], "params": [{"name": "cell", "type": "string", "description": "c"}],
        "steps": [{"op": "click", "role": "table cell", "name": "{cell}"}, {"op": "click", "role": "push button", "name": "Clear"},
                  {"op": "read", "source": "element", "role": "table cell", "name": "{cell}"}],
        "tests": [{"args": [{"name": "cell", "value": "B2"}], "expect_equals": ""}]})
    d = R.render_server({"name": "calc", "title": "Calc", "kind": "desktop"}, [spec], run_id="r", root=tmp_path)
    code = (d / "tests" / "test_calc_tools.py").read_text()
    compile(code, "t.py", "exec")
    assert "may do something" in code


def test_a_control_named_with_the_wrong_role_gets_the_one_it_was_seen_with():
    spec = _align({"op": "read", "source": "state", "role": "toggle button", "name": "Align Center"})
    spec.steps[1].role = "toggle button"
    assert S.validate_spec(spec, {1}, [], seen={"push button": {"Align Center"}}) is None
    assert spec.steps[1].role == spec.steps[-1].role == "push button"


def test_a_state_on_a_read_or_a_finish_button_is_dropped():
    # What codegen wrote for Bold, and for a chart wizard's Finish.
    spec = _align({"op": "read", "source": "state", "role": "push button", "name": "Align Center", "state": "on"})
    assert S.validate_spec(spec, {1}, []) is None
    assert spec.steps[-1].state is None
    spec = _align({"op": "read", "source": "window"})
    spec.steps[1].name, spec.steps[1].state = "Finish", "on"
    assert S.validate_spec(spec, {1}, []) is None
    assert spec.steps[1].state is None and spec.steps[-1].source == "window"


def test_the_button_that_confirms_a_dialog_is_no_toggle():
    """GIMP's Image > Scale Image... then Scale: the tool read the window title (it shows the new size), and it was
    turned into a read of the Scale button's state, which is gone once the dialog closes."""
    spec = S.ToolSpec.model_validate({
        "name": "gimp_scale_image", "description": "Use to scale the image.", "returns": "window title",
        "evidence": [1], "params": [{"name": "width", "type": "string", "description": "new width"}],
        "steps": [{"op": "click", "role": "menu", "name": "Image"},
                  {"op": "click", "role": "menu item", "name": "Scale Image..."},
                  {"op": "type", "role": "spin button", "name": "Width", "text": "{width}"},
                  {"op": "click", "role": "push button", "name": "Resample"},
                  {"op": "read", "source": "window"}],
        "tests": [{"args": [{"name": "width", "value": "400"}], "expect_contains": "400x"}]})
    assert S.validate_spec(spec, {1}, [], toggles=set()) is None
    assert spec.steps[3].state is None and spec.steps[-1].source == "window"
    assert S.NOT_A_TOGGLE.search("Scale") and S.NOT_A_TOGGLE.search("Export") and not S.NOT_A_TOGGLE.search("Bold")


def test_a_setup_named_with_another_word_finds_the_shipped_tool():
    """GIMP: flip, rotate and scale were set up with gimp_create_image and export with gimp_create_blank_image,
    while the tool codegen made is gimp_new_image: none of the four was tested."""
    new = S.ToolSpec.model_validate({
        "name": "gimp_new_image", "description": "Use to create a blank image.", "returns": "window title",
        "evidence": [1], "steps": [{"op": "key", "keys": "ctrl+n"}, {"op": "click", "role": "push button", "name": "OK"},
                                   {"op": "read", "source": "window"}],
        "tests": [{"args": [], "expect_contains": "1920x1080"}]})
    flip = S.ToolSpec.model_validate({
        "name": "gimp_flip_horizontal", "description": "Use to flip the image.", "returns": "window title",
        "evidence": [1], "steps": [{"op": "click", "role": "menu item", "name": "Flip Horizontally"},
                                   {"op": "read", "source": "window"}],
        "tests": [{"args": [], "setup": [{"tool": "gimp_create_blank_image", "args": []}], "expect_contains": "GIMP"}]})
    assert S.setup_problem(flip, {"gimp_new_image": new}) is None
    assert flip.tests[0].setup[0].tool == "gimp_new_image"
    flip.tests[0].setup[0].tool = "gimp_open_image"
    assert "not a verified tool" in S.setup_problem(flip, {"gimp_new_image": new})


def test_tool_names_of_an_app_named_like_a_number_are_python_names() -> None:
    from nightskill.generation.pipeline import tool_prefix
    from nightskill.generation.specs import clean_name

    assert tool_prefix("127-0-0-1") == "app_127_0_0_1"
    assert tool_prefix("gimp-2-10") == "gimp_2_10"
    assert clean_name("Read last message", tool_prefix("127-0-0-1")).isidentifier()


def test_a_server_whose_tools_all_failed_does_not_ship(tmp_path) -> None:
    from nightskill.generation import render as R

    d = tmp_path / "mcp_server"
    (d / "tests").mkdir(parents=True)
    (d / "history").mkdir()
    for f in ("tool_specs.json", "server.py", "tests/test_app_tools.py", "history/tool_specs-1.json", "ns_runtime.py"):
        (d / f).write_text("{}")
    R.unship(d)
    assert sorted(p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file()) == [
        "history/tool_specs-1.json", "ns_runtime.py"]


def _chat_spec(name: str, steps: list[dict], confidence: float = 0.8, **kw) -> S.ToolSpec:
    return S.ToolSpec.model_validate({
        "name": name, "description": "Use it.", "returns": "text", "evidence": [1], "confidence": confidence,
        "params": [{"name": "text", "type": "string", "description": "t"}], "steps": steps,
        "tests": [{"args": [{"name": "text", "value": "hi"}], "expect_contains": "hi"}], **kw})


def test_a_tool_that_reaches_other_people_or_changes_the_account_acts_for_real(monkeypatch):
    monkeypatch.delenv("NIGHTSKILL_ACCOUNT_MODE", raising=False)
    msg = {"op": "type", "role": "entry", "name": "Message", "text": "{text}"}
    send = _chat_spec("chat_send", [msg, {"op": "click", "role": "push button", "name": "Send"}])
    assert "presses 'Send' (send)" in S.acts_for_real(send)
    enter = _chat_spec("chat_send_enter", [msg, {"op": "key", "keys": "Return"}])
    assert "presses Enter in 'Message'" in S.acts_for_real(enter)
    newline = _chat_spec("chat_send_line", [{**msg, "text": "{text}\n"}])
    assert "line break" in S.acts_for_real(newline)
    post = _chat_spec("feed_post", [{"op": "click", "role": "button", "name": "Post"}])
    assert S.acts_for_real(post)
    # Nothing leaves the app: a search, a layout command, a sort, a local delete outside an account.
    search = _chat_spec("chat_search", [{"op": "type", "role": "entry", "name": "Search", "text": "{text}"},
                                        {"op": "key", "keys": "Return"}])
    forward = _chat_spec("draw_forward", [{"op": "click", "role": "menu item", "name": "Bring Forward"}])
    order = _chat_spec("sheet_sort", [{"op": "click", "role": "push button", "name": "Sort order"}])
    delete = _chat_spec("notes_delete", [{"op": "click", "role": "push button", "name": "Delete"}])
    assert [S.acts_for_real(t) for t in (search, forward, order, delete)] == [None] * 4
    monkeypatch.setenv("NIGHTSKILL_ACCOUNT_MODE", "1")  # in your own account a Delete is for real
    assert "changes your account" in S.acts_for_real(delete)
    assert S.acts_for_real(search) is None


def test_a_tool_that_acts_for_real_is_marked_destructive_and_says_it_was_not_tested():
    send = _chat_spec("chat_send", [{"op": "click", "role": "push button", "name": "Send"}], confidence=0.9)
    S.mark_untested(send, "presses 'Send' (send), which reaches other people")
    S.mark_untested(send, "presses 'Send' (send), which reaches other people")
    assert send.untested and send.destructive and send.read_only is False
    assert send.description.count(S.UNTESTED_NOTE) == 1 and "confidence 0.90" in send.description
    assert S.mcp_annotations(send)["destructiveHint"] is True


def test_the_server_never_runs_the_test_of_a_tool_that_acts_for_real(tmp_path):
    send = S.mark_untested(_chat_spec("chat_send", [{"op": "click", "role": "push button", "name": "Send"}]), "sends")
    read = _chat_spec("chat_read", [{"op": "read", "source": "texts"}])
    after_send = read.model_copy(deep=True)
    after_send.name = "chat_read_after_send"
    after_send.tests[0].setup = [S.SetupCall(tool="chat_send", args=[S.ArgValue(name="text", value="hi")])]
    d = R.render_server({"name": "chat", "title": "Chat", "kind": "web", "url": "http://x"}, [send, read, after_send],
                        "r1", root=tmp_path)
    code = (d / "tests" / "test_chat_tools.py").read_text()
    assert "def test_chat_read_1" in code and "chat_send_1" not in code and "after_send" not in code
    assert "chat_send" in json.loads((d / "tool_specs.json").read_text())  # the tool itself ships


def test_the_explorer_never_presses_send_even_when_the_objective_asks_to_send():
    from nightskill.agents.subagent import _is_dangerous
    from nightskill.drivers.base import Element

    send = Element(id="e1", role="button", name="Send")
    quit_ = Element(id="e2", role="button", name="Quit")
    assert _is_dangerous(send, "send a message to Ada")
    assert not _is_dangerous(quit_, "learn how to quit the app")  # local, so the objective may ask for it


@pytest.mark.db
async def test_a_send_tool_ships_untested_when_its_confidence_is_high(db, monkeypatch):
    from contextlib import asynccontextmanager

    import nightskill.generation.pipeline as P
    from nightskill.config import get_settings
    from nightskill.memory import l2
    from nightskill.memory.embeddings import embed_documents
    from nightskill.sandbox.pool import Slot

    monkeypatch.delenv("NIGHTSKILL_ACCOUNT_MODE", raising=False)
    vec = (await embed_documents(["Send a message in a chat"]))[0]
    l2_id, _ = await l2.store_inference(l2.Inference(kind="procedure", title="Send a message", confidence=0.95, sources=[],
                                                     text="Type into Message, then press Send."), "todo", "run-out", vec)

    def spec(name: str, steps: list, confidence: float, why: str = "") -> dict:
        return {"name": name, "description": "Use it.", "returns": "text", "evidence": [l2_id], "steps": steps,
                "confidence": confidence, "confidence_why": why,
                "params": [{"name": "text", "type": "string", "description": "t"}] if len(steps) > 1 else [],
                "tests": [{"args": [{"name": "text", "value": "hi"}] if len(steps) > 1 else [],
                           "expect_contains": "1 open task: hi"}]}

    msg = {"op": "type", "role": "entry", "name": "Message", "text": "{text}"}
    tools = [spec("todo_read", [{"op": "read", "source": "texts"}], 0.9),
             spec("todo_send", [msg, {"op": "click", "role": "push button", "name": "Send"}, {"op": "read", "source": "texts"}],
                  0.9, "Message and Send seen on the chat screen; Send never pressed"),
             spec("todo_post", [msg, {"op": "click", "role": "push button", "name": "Post"}, {"op": "read", "source": "texts"}],
                  0.5, "Post was never seen, guessed")]
    calls: list[str] = []

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        calls.append(str(messages[-1].content))
        out = {"tools": tools, "missing": []} if len(calls) == 1 else {"tools": [], "missing": []}
        return None, S.CodegenOutput.model_validate(out)

    ran: list[str] = []

    async def fake_pytest(server_dir, url, timeout=900, on_test=None, only=None):  # noqa: ANN001, ARG001
        code = (server_dir / "tests" / "test_todo_tools.py").read_text()
        ran.append(code)
        return {"test_todo_read_1": {"passed": True, "message": ""}}

    class Pool:
        @asynccontextmanager
        async def acquire(self, **kw):  # noqa: ANN003, ARG002
            yield Slot(name="slot1", index=1, api_url="http://fake", vnc_url=""), None

    monkeypatch.setattr(P, "invoke", fake_invoke)
    monkeypatch.setattr(P, "run_pytest", fake_pytest)
    monkeypatch.setattr(P, "get_pool", lambda: Pool())
    result = await P.generate_for_run("run-out", "todo", e2e=False)

    mine = {"todo_read", "todo_send", "todo_post"}  # other tests leave their todo tools behind
    by = {t["name"]: t for t in result["tools"] if t["name"] in mine}
    assert {n: t["status"] for n, t in by.items()} == {"todo_read": "verified", "todo_send": "untested", "todo_post": "failed"}
    assert by["todo_send"]["confidence"] == 0.9 and "presses 'Send'" in by["todo_send"]["untested"]
    assert "below 0.8" in by["todo_post"]["reason"] and "Post was never seen" in by["todo_post"]["reason"]
    assert ran and all("todo_send" not in code and "todo_post" not in code for code in ran)  # nothing was sent
    shipped = json.loads((get_settings().outputs_dir / "todo" / "mcp_server" / "tool_specs.json").read_text())
    assert set(shipped) & mine == {"todo_read", "todo_send"} and shipped["todo_send"]["destructive"] is True
    assert "Not tested, since it acts for real" in shipped["todo_send"]["description"]
    reports = "\n".join(p.read_text() for p in (get_settings().outputs_dir / "todo").rglob("*.md"))
    assert "Shipped without a test" in reports and "todo_send" in reports


def _filter_spec(options: list[str] | None, value: str = "Active") -> S.ToolSpec:
    return S.ToolSpec.model_validate({
        "name": "todo_filter", "description": "Show the tasks of one filter.", "returns": "rows", "evidence": [1],
        "params": [{"name": "status", "type": "string", "description": "the filter", "options": options}],
        "steps": [{"op": "click", "role": "link", "name": "{status}"}, {"op": "read", "source": "items"}],
        "tests": [{"args": [{"name": "status", "value": value}], "expect_contains": "buy milk"}]})


def test_options_stay_only_when_the_exploration_saw_every_one():
    seen = {"link": {"All", "Active", "Completed"}, "button": {"Add"}}
    spec = _filter_spec(["All", "Active", "Completed"])
    S.ground_options(spec, seen)
    assert spec.params[0].options == ["All", "Active", "Completed"]
    invented = _filter_spec(["All", "Active", "Done"])  # "Done" was never on a screen
    S.ground_options(invented, seen)
    assert invented.params[0].options is None
    off = _filter_spec(["All", "Active", "Completed"], value="Bogus")  # the test uses a value outside the set
    S.ground_options(off, seen)
    assert off.params[0].options is None
    typed = _filter_spec(["All", "Active", "Completed"])
    typed.steps[0] = S.Step(op="type", role="entry", name="Search", text="{status}")  # free text, not a pick
    S.ground_options(typed, seen)
    assert typed.params[0].options is None


async def test_an_argument_with_options_is_an_enum_and_a_wrong_value_never_reaches_the_app(tmp_path, monkeypatch):
    app = {"name": "todo", "title": "Tasks", "kind": "web", "url": "http://todoapp/"}
    d = R.render_server(app, [_filter_spec(["All", "Active", "Completed"])], run_id="r-enum", root=tmp_path)
    spec = importlib.util.spec_from_file_location("gen_enum_server", d / "server.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["gen_enum_server"] = mod
    spec.loader.exec_module(mod)
    called: list[dict] = []
    monkeypatch.setattr(mod.rt, "run_tool", lambda app, s, args: called.append(args) or "[]")
    async with Client(mod.mcp) as client:
        tool = (await client.list_tools())[0]
        assert tool.input_schema["properties"]["status"]["enum"] == ["All", "Active", "Completed"]
        res = await client.call_tool("todo_filter", {"status": "Bogus"}, raise_on_error=False)
        assert res.is_error and "Active" in res.content[0].text and "nightskill repair" not in res.content[0].text
        await client.call_tool("todo_filter", {"status": "Active"})
    assert called == [{"status": "Active"}]


def test_claude_code_with_its_own_config_folder_gets_the_skills_there(tmp_path, monkeypatch):
    """CLAUDE_CONFIG_DIR moves Claude Code's whole home (a second account, a clean profile): the skills, the check
    that it is installed and the MCP settings file follow it."""
    from nightskill.generation import install as inst

    R.render_skills(APP, [multiply()], {"calculator_multiply": "verified"}, "run-gen", [])
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    cfg = tmp_path / "claudecfg"
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(cfg))
    with pytest.raises(FileNotFoundError, match="claudecfg"):
        inst.install("calculator")  # no ~/.claude is fine; the config folder itself must be there
    cfg.mkdir()
    inst.install("calculator")
    assert (cfg / "skills" / "calculator-multiply" / "SKILL.md").exists()
    assert not (tmp_path / "home" / ".claude").exists()
    server = tmp_path / "out" / "calculator" / "mcp_server" / "server.py"
    (cfg / ".claude.json").write_text(json.dumps({"mcpServers": {"nightskill-calculator": {"args": [str(server)]}}}))
    assert server.parent in inst.registered_servers()
    assert inst.skills_dir("codex") == tmp_path / "home" / ".agents" / "skills"  # other agents keep their folders


@pytest.mark.db
async def test_a_test_that_failed_in_the_setup_tool_runs_again_once_that_tool_is_fixed(db, tmp_path, monkeypatch):
    # GIMP: 17 tools set up their tests with open_image, whose first version failed and was then fixed. Their own
    # steps never ran, so they wait for the fix instead of going to codegen, and run again with it unchanged.
    from contextlib import asynccontextmanager

    import nightskill.generation.pipeline as P
    from nightskill.memory import l2
    from nightskill.memory.embeddings import embed_documents
    from nightskill.sandbox.pool import Slot

    monkeypatch.setattr(type(P.R.get_settings()), "outputs_dir", tmp_path, raising=False)
    vec = (await embed_documents(["Open an image and rotate it"]))[0]
    l2_id, _ = await l2.store_inference(l2.Inference(kind="procedure", title="Open", confidence=0.95, sources=[],
                                                     text="File > Open, type the path, Return; Image > Rotate."),
                                        "abiword", "run-wait", vec)

    def spec(name: str, field: str, setup: list | None = None) -> dict:
        test = {"args": [{"name": "path", "value": "/tmp/photo.png"}], "expect_contains": "photo"}
        if setup:
            test["setup"] = setup
        return {"name": name, "description": "Use it.", "returns": "text", "evidence": [l2_id],
                "params": [{"name": "path", "type": "string", "description": "p"}],
                "steps": [{"op": "type", "role": "text", "name": field, "text": "{path}"}, {"op": "read", "source": "window"}],
                "tests": [test]}

    opener = spec("abiword_open_image", "Location")
    rotate = spec("abiword_rotate", "Angle", [{"tool": "abiword_open_image", "args": [{"name": "path", "value": "/tmp/photo.png"}]}])
    prompts: list[str] = []

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        prompts.append(str(messages[-1].content))
        if len(prompts) == 1:
            return None, S.CodegenOutput.model_validate({"tools": [opener, rotate], "missing": []})
        if "Only produce specs for these tools" in prompts[-1]:
            return None, S.CodegenOutput.model_validate({"tools": [spec("abiword_open_image", "Location")]})
        return None, S.CodegenOutput.model_validate({"tools": [], "missing": []})

    runs: list[list[str] | None] = []

    async def fake_pytest(server_dir, url, timeout=900, on_test=None, only=None):  # noqa: ANN001, ARG001
        runs.append(only)
        if only:  # the fixed open_image, and rotate on top of it
            return {f"test_{n}_1": {"passed": True, "message": ""} for n in only}
        return {"test_abiword_open_image_1": {"passed": False, "message": "ToolError: Error calling tool 'abiword_open_image': "
                                                                         "click failed: element not found"},
                "test_abiword_rotate_1": {"passed": False, "message": "fastmcp.exceptions.ToolError: Error calling tool "
                                                                   "'abiword_open_image': click failed: element not found"}}

    class Pool:
        @asynccontextmanager
        async def acquire(self, **kw):  # noqa: ANN003, ARG002
            yield Slot(name="slot1", index=1, api_url="http://fake", vnc_url=""), None

    monkeypatch.setattr(P, "invoke", fake_invoke)
    monkeypatch.setattr(P, "run_pytest", fake_pytest)
    monkeypatch.setattr(P, "get_pool", lambda: Pool())
    result = await P.generate_for_run("run-wait", "abiword", e2e=False)

    assert {t["name"]: t["status"] for t in result["tools"]} == {"abiword_open_image": "verified", "abiword_rotate": "verified"}
    assert runs[0] is None and [sorted(r or []) for r in runs[1:]] == [["abiword_open_image", "abiword_rotate"]] * 2  # fixed, then a second pass
    fix = next(p for p in prompts if "Only produce specs for these tools" in p)
    assert "abiword_open_image" in fix.split("\n")[0] or "these tools: abiword_open_image" in fix
    assert "these tools: abiword_open_image, abiword_rotate" not in fix  # rotate itself has nothing to fix
    assert P.blocked_by("Error calling tool 'abiword_open_image': x", "abiword_rotate", {"abiword_open_image"}) == "abiword_open_image"
    assert P.blocked_by("Error calling tool 'abiword_rotate': x", "abiword_rotate", {"abiword_open_image"}) is None


@pytest.mark.db
async def test_a_test_whose_setup_tool_fails_again_after_its_fix_gets_a_setup_without_it(db, tmp_path, monkeypatch):
    # OpenRocket: every test set up with open_design, which never worked (the design was open at the start anyway).
    # The four tools that waited for it never ran. Once its fix fails too, their tests are rewritten without it.
    from contextlib import asynccontextmanager

    import nightskill.generation.pipeline as P
    from nightskill.memory import l2
    from nightskill.memory.embeddings import embed_documents
    from nightskill.sandbox.pool import Slot

    monkeypatch.setattr(type(P.R.get_settings()), "outputs_dir", tmp_path, raising=False)
    vec = (await embed_documents(["Open a design and run its simulations"]))[0]
    l2_id, _ = await l2.store_inference(l2.Inference(kind="procedure", title="Run", confidence=0.95, sources=[],
                                                     text="ctrl+o opens a design; Run simulations runs them."),
                                        "homebank", "run-blocked", vec)

    def spec(name: str, setup: list | None = None) -> dict:
        button = "Open" if name.endswith("open_design") else "Run simulations"
        test = {"args": [], "expect_contains": "apogee"}
        if setup:
            test["setup"] = setup
        return {"name": name, "description": "Use it.", "returns": "text", "evidence": [l2_id], "params": [],
                "steps": [{"op": "click", "role": "push button", "name": button}, {"op": "read", "source": "window"}],
                "tests": [test]}

    opener = spec("homebank_open_design")
    runner = spec("homebank_run", [{"tool": "homebank_open_design", "args": []}])
    prompts: list[str] = []

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        prompts.append(str(messages[-1].content))
        if len(prompts) == 1:
            return None, S.CodegenOutput.model_validate({"tools": [opener, runner], "missing": []})
        if "Only produce specs for these tools" in prompts[-1]:
            fixed = [spec("homebank_open_design")]
            if "homebank_run" in prompts[-1].split("\n")[0] or "these tools: homebank_open_design, homebank_run" in prompts[-1]:
                fixed.append(spec("homebank_run"))  # its test now needs no setup: the design is open at the start
            return None, S.CodegenOutput.model_validate({"tools": fixed})
        return None, S.CodegenOutput.model_validate({"tools": [], "missing": []})

    runs: list[list[str] | None] = []
    setup_error = ("fastmcp.exceptions.ToolError: Error calling tool 'homebank_open_design': every step ran, but the "
                   "window 'Error opening file' is still open")

    async def fake_pytest(server_dir, url, timeout=900, on_test=None, only=None):  # noqa: ANN001, ARG001
        runs.append(only)
        import re
        from pathlib import Path

        tests = "".join(f.read_text() for f in Path(server_dir).rglob("test_*.py"))
        run_test = tests[tests.find("def test_homebank_run_1"):]
        uses_opener = re.search(r'call_tool\("homebank_open_design".*# setup', run_test.split("async def test_", 2)[1]
                                if run_test.count("async def test_") > 1 else run_test) is not None
        out = {"test_homebank_open_design_1": {"passed": False, "message": "AssertionError: 'Error opening file'"}}
        out["test_homebank_run_1"] = ({"passed": False, "message": setup_error} if uses_opener
                                       else {"passed": True, "message": ""})
        return {k: v for k, v in out.items() if only is None or any(k.startswith(f"test_{n}_") for n in only)}

    class Pool:
        @asynccontextmanager
        async def acquire(self, **kw):  # noqa: ANN003, ARG002
            yield Slot(name="slot1", index=1, api_url="http://fake", vnc_url=""), None

    monkeypatch.setattr(P, "invoke", fake_invoke)
    monkeypatch.setattr(P, "run_pytest", fake_pytest)
    monkeypatch.setattr(P, "get_pool", lambda: Pool())
    result = await P.generate_for_run("run-blocked", "homebank", e2e=False)

    assert {t["name"]: t["status"] for t in result["tools"]} == {"homebank_open_design": "failed", "homebank_run": "verified"}
    fixes = [p for p in prompts if "Only produce specs for these tools" in p]
    assert len(fixes) == 2
    assert "Its own steps never ran" not in fixes[0]  # the first round only fixes open_design; run waits for it
    assert "Its own steps never ran: its test's setup call to homebank_open_design failed" in fixes[1]


def test_a_test_that_read_the_same_before_and_after_is_told_to_pick_another_item():
    import nightskill.generation.pipeline as P

    spec = S.ToolSpec.model_validate({"name": "app_open", "description": "Use to open a file.", "returns": "title",
                                      "params": [{"name": "path", "type": "string", "description": "p"}],
                                      "steps": [{"op": "type", "role": "text", "name": "File Name:", "text": "{path}"}],
                                      "tests": [{"args": [{"name": "path", "value": "a.ork"}], "expect_contains": "a"}],
                                      "evidence": [1]})
    ran = {"test_app_open_1": {"passed": False, "message": "AssertionError: inconclusive: the tool read 'a (a.ork)', "
                                                           "the same as before it acted"}}
    notes = P._test_fix_notes([spec], ran, [], [])
    assert "another item than the one open at the start" in notes
    assert "another item" not in P._test_fix_notes([spec], {"test_app_open_1": {"passed": False, "message": "x"}}, [], [])


def test_a_repair_round_report_keeps_the_first_rounds_failures_tests_and_e2e():
    import nightskill.generation.pipeline as P

    # The GIMP run: round one tested 36 tools, 5 failed, the Claude Code test passed. The repair round could not
    # rebuild any of the 5, and its report said "Nothing was skipped", "No tests ran" and "no verified tool".
    previous = {
        "tools": [{"name": "gimp_open_image", "status": "verified", "reason": ""},
                  {"name": "gimp_select_rectangle", "status": "failed", "reason": "its test failed: got 'unchecked'"},
                  {"name": "gimp_reset_options", "status": "failed", "reason": "its test failed"}],
        "tests": {"test_gimp_open_image_1": {"passed": True, "message": ""},
                  "test_gimp_select_rectangle_1": {"passed": False, "message": "AssertionError"},
                  "test_gimp_reset_options_1": {"passed": False, "message": "AssertionError"}},
        "e2e": {"status": "passed", "task": "Open the photo", "expected": "800x500", "answer": "800x500"},
    }
    this_round = [{"name": "gimp_open_image", "status": "verified", "reason": ""},
                  {"name": "gimp_reset_options", "status": "verified", "reason": ""}]  # repaired
    tools, tests, e2e = P.merge_previous(previous, this_round, {"test_gimp_reset_options_1": {"passed": True, "message": ""}},
                                         {"status": "skipped", "reason": "no new tool to test"})
    assert {t["name"]: t["status"] for t in tools} == {
        "gimp_open_image": "verified", "gimp_reset_options": "verified", "gimp_select_rectangle": "failed"}
    assert tests["test_gimp_reset_options_1"]["passed"] and not tests["test_gimp_select_rectangle_1"]["passed"]
    assert e2e["status"] == "passed"
    # Without an earlier round nothing changes.
    assert P.merge_previous(None, this_round, {}, {"status": "skipped"}) == (this_round, {}, {"status": "skipped"})


def test_a_tool_may_name_a_control_whose_name_the_screens_cut_short():
    long = "Hexadecimal color notation as used in HTML and CSS.  This entry also accepts CSS color names."
    shown = long[:S.CUT_NAME]
    spec = S.ToolSpec.model_validate({
        "name": "gimp_set_color", "description": "Use to set the color.", "returns": "value", "evidence": [1],
        "params": [{"name": "hex", "type": "string", "description": "v"}],
        "steps": [{"op": "type", "role": "text", "name": long[:80], "text": "{hex}"}],
        "tests": [{"args": [{"name": "hex", "value": "1E90FF"}], "expect_contains": "1E90FF"}]})
    assert S.grounding_problem(spec, {"text": {shown}}) is None
    assert spec.steps[0].name == shown  # as the screens show it: the driver finds the control by that start
    spec.steps[0].name = "Hexadecimal notation"
    assert "never saw a text named" in S.grounding_problem(spec, {"text": {shown}})


# What codegen sees before it writes a test, and what a failed test tells it -------------------------------------


def _design_tools() -> tuple[S.ToolSpec, S.ToolSpec]:
    """OpenRocket's shape: a tool that only reads the open design's name, and one that opens a design."""
    name = S.ToolSpec.model_validate({
        "name": "rocket_design_name", "description": "Use to read the name of the open design.", "returns": "the name",
        "evidence": [1], "steps": [{"op": "read", "source": "element", "role": "text", "name": "Design name"}],
        "tests": [{"args": [], "expect_contains": "Untitled"}]})
    opener = S.ToolSpec.model_validate({
        "name": "rocket_open_design", "description": "Use to open a design file.", "returns": "the window title",
        "evidence": [1], "params": [{"name": "path", "type": "string", "description": "the file"}],
        "steps": [{"op": "click", "role": "menu", "name": "File"}, {"op": "click", "role": "menu item", "name": "Open..."},
                  {"op": "type", "role": "text", "name": "File Name:", "text": "{path}"},
                  {"op": "click", "role": "push button", "name": "Open"}, {"op": "read", "source": "window"}],
        "tests": [{"args": [{"name": "path", "value": "/tmp/samples/apogee.ork"}], "expect_contains": "OpenRocket",
                   "check": {"tool": "rocket_design_name", "args": [], "expect_contains": "Apogee"}}]})
    return name, opener


def test_a_check_must_call_a_shipped_tool_that_only_reads():
    name, opener = _design_tools()
    assert S.reads_only(name) and not S.reads_only(opener)
    assert S.setup_problem(opener, {"rocket_design_name": name}) is None
    assert "not a verified tool" in S.setup_problem(opener, {})
    assert "changes the app" in S.setup_problem(opener, {"rocket_design_name": opener.model_copy(update={"name": "x"})})
    selfish = opener.model_copy(deep=True)
    selfish.tests[0].check.tool = "rocket_open_design"
    assert "cannot check a tool with itself" in S.setup_problem(selfish, {"rocket_design_name": name})
    short = opener.model_copy(deep=True)
    short.tests[0].check.tool = "rocket_design"  # a shortened name of the shipped tool
    assert S.setup_problem(short, {"rocket_design_name": name}) is None and short.tests[0].check.tool == "rocket_design_name"
    assert S.called_by_tests(opener) == {"rocket_design_name"}
    # Specs written before checks existed still load, with no check.
    old = S.ToolSpec.model_validate({k: v for k, v in multiply().model_dump().items()})
    assert old.tests[0].check is None and S.called_by_tests(old) == set()


def test_tools_that_only_read_come_first():
    name, opener = _design_tools()
    assert [t.name for t in S.reads_first([opener, name])] == ["rocket_design_name", "rocket_open_design"]
    import nightskill.generation.pipeline as P

    listed = P.describe_tools([opener, name])
    assert listed.index("rocket_design_name() [only reads]") < listed.index("rocket_open_design(path)")


async def test_a_test_checks_the_effect_with_a_read_tool_after_the_tool_acted(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "out_dir", lambda name: tmp_path)
    name, opener = _design_tools()
    d = R.render_server({"name": "rocket", "title": "OpenRocket", "kind": "desktop"}, [name, opener], run_id="r")
    src = (d / "tests" / "test_rocket_tools.py").read_text()
    compile(src, "t.py", "exec")
    shown = {"name": "Untitled", "open": "OpenRocket"}

    class Answer:
        def __init__(self, text: str) -> None:
            self.data, self.content = text, []

    class FakeClient:
        def __init__(self, *a): ...
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False

        async def call_tool(self, tool, args):
            if tool == "rocket_design_name":
                if shown["name"] is None:
                    raise RuntimeError("Error calling tool 'rocket_design_name': element not found")
                return Answer(shown["name"])
            shown["name"] = shown.pop("after", shown["name"])
            return Answer(shown["open"])

    import types
    ns: dict = {"__name__": "gen", "__file__": str(d / "tests" / "gen.py")}
    code = src.replace("import ns_runtime as rt  # noqa: E402", "").replace("import server  # noqa: E402", "")
    exec(compile(code, "gen.py", "exec"), ns)  # noqa: S102
    ns["Client"] = FakeClient
    from nightskill.runtime import ns_runtime

    ns["rt"] = types.SimpleNamespace(reset_app=lambda app: None, read_before=lambda *a: "OpenRocket", everywhere=dict, shown_note=lambda *a: "",
                                     rows_now=lambda: None, note_removed=lambda *a: False,
                                     CHECK_FAILED=ns_runtime.CHECK_FAILED)
    ns["server"] = types.SimpleNamespace(APP={}, mcp=None, SPECS={"rocket_open_design": {}})
    # The window title reads the same before and after: without the check this test was inconclusive.
    shown.update(name="Untitled", after="Apogee rocket")
    await ns["test_rocket_open_design_1"]()
    shown.update(name="Untitled", after="Untitled")
    with pytest.raises(AssertionError, match="the check with rocket_design_name after the tool returned 'Untitled'"):
        await ns["test_rocket_open_design_1"]()
    shown.update(name="Apogee rocket", after="Apogee rocket")  # open at the start already: proves nothing
    with pytest.raises(AssertionError, match="inconclusive: rocket_design_name already returned 'Apogee rocket'"):
        await ns["test_rocket_open_design_1"]()
    shown.update(name="Untitled", after=None)  # what the check reads is gone after the tool acted
    with pytest.raises(AssertionError, match=ns_runtime.CHECK_FAILED):
        await ns["test_rocket_open_design_1"]()
    with pytest.raises(ValueError, match="sets up or checks with"):
        R.render_server({"name": "rocket", "title": "OpenRocket", "kind": "desktop"}, [opener], run_id="r")


def test_a_failed_check_call_is_the_tools_own_failure_not_a_blocked_setup():
    import nightskill.generation.pipeline as P
    from nightskill.runtime.ns_runtime import CHECK_FAILED

    names = {"rocket_design_name", "rocket_open_design"}
    reason = f"AssertionError: {CHECK_FAILED}: Error calling tool 'rocket_design_name': element not found"
    assert P.blocked_by(reason, "rocket_open_design", names) is None
    assert P.blocked_by("Error calling tool 'rocket_design_name': x", "rocket_open_design", names) == "rocket_design_name"


def test_the_fix_notes_offer_the_verified_read_tools_as_checks():
    import nightskill.generation.pipeline as P

    name, opener = _design_tools()
    ran = {"test_rocket_open_design_1": {"passed": False, "message": "AssertionError: inconclusive"}}
    notes = P._test_fix_notes([opener], ran, [], [opener.model_copy(update={"name": "rocket_save"}), name])
    assert "may call in `setup` (exact names): rocket_design_name(), rocket_save(path)" in notes
    assert "end with `check`: a call to one of the verified tools that only read (rocket_design_name)" in notes
    assert "check rocket_design_name() holds 'Apogee'" in notes
    assert "end with `check`" not in P._test_fix_notes([opener], ran, [], [])


class _App:
    """A fake sandbox daemon for the runtime: windows that open and close, and controls by role and name."""

    def __init__(self, on_click: dict[str, str], elements: list[dict]) -> None:
        self.windows, self.on_click, self.elements = ["OpenRocket"], on_click, elements

    def __enter__(self): return self
    def __exit__(self, *a): return False

    def get(self, path):
        snap = {"window_title": self.windows[-1], "windows": list(self.windows), "texts": [],
                "elements": self.elements}
        return types_ns(raise_for_status=lambda: None, json=lambda: snap)

    def post(self, path, json):
        sel = json.get("selector") or {}
        if json.get("kind") == "key" and json.get("keys") == "Escape" and len(self.windows) > 1:
            self.windows.pop()
        elif sel and not any(e["role"] == sel["role"] and e["name"] == sel["name"] for e in self.elements):
            return types_ns(raise_for_status=lambda: None, json=lambda: {"ok": False, "error": "element not found"})
        elif sel.get("name") in self.on_click:
            self.windows.append(self.on_click[sel["name"]])
        return types_ns(raise_for_status=lambda: None, json=lambda: {"ok": True})


def types_ns(**kw):
    import types

    return types.SimpleNamespace(**kw)


def _traced(monkeypatch, tmp_path, app: _App, spec: S.ToolSpec, params: dict) -> list[dict]:
    from nightskill.generation.testing import step_traces
    from nightskill.runtime import ns_runtime as rt

    (tmp_path / "tests").mkdir(exist_ok=True)
    monkeypatch.setenv("NIGHTSKILL_TRACE_FILE", str(tmp_path / "tests" / "trace.jsonl"))
    for var in ("NIGHTSKILL_STEP_DELAY", "NIGHTSKILL_FIND_WAIT", "NIGHTSKILL_READ_SETTLE"):
        monkeypatch.setenv(var, "0")
    monkeypatch.setenv("NIGHTSKILL_POLICY", "off")
    monkeypatch.setattr(rt, "WINDOW_WAIT", 0)
    monkeypatch.setattr(rt, "launch", lambda app, force=False: None)
    monkeypatch.setattr(rt.time, "sleep", lambda s: None)
    monkeypatch.setattr(rt, "_client", lambda: app)
    with pytest.raises(rt.ToolError):
        rt.run_tool({"name": "rocket"}, spec.model_dump(), params)
    traces = step_traces(tmp_path)
    assert not (tmp_path / "tests" / "trace.jsonl").exists()  # read once: the next round reads its own calls
    assert len(traces) == 1 and next(iter(traces)).startswith("test_the_runtime_traces_")  # by the test that called
    return next(iter(traces.values()))


def test_the_runtime_traces_the_step_after_which_a_dialog_stayed_open(monkeypatch, tmp_path):
    import nightskill.generation.pipeline as P

    _, opener = _design_tools()
    els = [{"role": r, "name": n} for r, n in (("menu", "File"), ("menu item", "Open..."), ("text", "File Name:"),
                                               ("push button", "Open"))]
    app = _App({"Open": "Error opening file"}, els)
    calls = _traced(monkeypatch, tmp_path, app, opener, {"path": "/tmp/samples/apogee.ork"})
    assert [c["tool"] for c in calls] == ["rocket_open_design"] and "is still open" in calls[0]["error"]
    assert [st["ran"] for st in calls[0]["steps"]] == [True] * 5
    assert P.diagnose(P.own_calls("rocket_open_design", {"test_rocket_open_design_1": calls})) == (
        "step 4 (click push button 'Open') ran; then a window 'Error opening file' was open")


def test_the_runtime_traces_the_step_whose_control_was_not_on_the_screen(monkeypatch, tmp_path):
    import nightskill.generation.pipeline as P

    _, opener = _design_tools()
    els = [{"role": r, "name": n} for r, n in (("menu", "File"), ("menu item", "Open..."), ("text", "Name"),
                                               ("text", "Search"), ("push button", "Open"))]
    calls = _traced(monkeypatch, tmp_path, _App({}, els), opener, {"path": "/tmp/samples/apogee.ork"})
    assert P.diagnose(calls) == ("step 3: no text named 'File Name:' on the screen; the screen had text 'Name', "
                                 "text 'Search'")
    # No trace (the app was not reachable, or an older runtime): no diagnosis, nothing breaks.
    assert P.diagnose([]) == "" and P.own_calls("rocket_open_design", {}) == []
    from nightskill.generation.testing import step_traces

    assert step_traces(tmp_path / "nowhere") == {}


def test_a_tool_call_outside_a_generated_test_writes_no_trace(monkeypatch, tmp_path):
    from nightskill.runtime import ns_runtime as rt

    monkeypatch.delenv("NIGHTSKILL_TRACE_FILE", raising=False)
    monkeypatch.setenv("NIGHTSKILL_POLICY", "off")
    monkeypatch.setattr(rt, "launch", lambda app, force=False: None)
    monkeypatch.setattr(rt.time, "sleep", lambda s: None)
    monkeypatch.setattr(rt, "WINDOW_WAIT", 0)
    monkeypatch.setattr(rt, "_client", lambda: _App({}, [{"role": "text", "name": "Design name"}]))
    name, _ = _design_tools()
    assert rt.run_tool({"name": "rocket"}, name.model_dump(), {}) == "Design name"
    assert rt._trace is None and not list(tmp_path.iterdir())


@pytest.mark.db
async def test_codegen_sees_the_first_screen_and_what_the_failed_steps_did(db, tmp_path, monkeypatch):
    # OpenRocket: open_design's test opened the design that was open at launch already, and read the same title
    # before and after. Codegen now sees what a fresh copy shows, and a failed test says which step went wrong.
    from contextlib import asynccontextmanager

    import nightskill.generation.pipeline as P
    from nightskill.agents import graph_store
    from nightskill.config import get_settings
    from nightskill.memory import l2
    from nightskill.memory.embeddings import embed_documents
    from nightskill.sandbox.pool import Slot

    app = "rocket"
    monkeypatch.setattr(type(get_settings()), "outputs_dir", tmp_path, raising=False)
    monkeypatch.setattr(P, "get_app", lambda n: {"name": app, "title": "OpenRocket", "kind": "desktop", "launch": "x"})
    vec = (await embed_documents(["Open a design from a file"]))[0]
    l2_id, _ = await l2.store_inference(l2.Inference(kind="procedure", title="Open", confidence=0.95, sources=[],
                                                     text="File > Open..., type the path into File Name:, Open."),
                                        app, "run-first", vec)
    start = ["e1 menu 'File'", "e2 text 'Design name'", "e3 push button 'Open'", "e4 menu item 'Open...'",
             "e5 text 'File Name:'"]
    await graph_store.upsert_state(app, "hstart", window="OpenRocket - A simple model rocket", elements=start,
                                   run_id="run-first", screenshot=None)
    for _ in range(3):  # a dialog seen more often than the first screen is still not where tests start
        await graph_store.upsert_state(app, "hdialog", window="Open Rocket Design", elements=["e9 push button 'Cancel'"],
                                       run_id="run-first", screenshot=None)
    await graph_store.add_edge(app, "hstart", "hdialog", {"kind": "click"}, "k1", "click menu item 'Open...' -> dialog",
                               {}, "run-first")
    snaps = get_settings().runs_dir / "run-first" / "snapshots"
    snaps.mkdir(parents=True, exist_ok=True)
    (snaps / "hstart.json").write_text(json.dumps({"texts": ["A simple model rocket", "Stability: 1.2 cal"]}))

    name, opener = _design_tools()
    name.evidence = opener.evidence = [l2_id]
    plain = opener.model_copy(deep=True)
    plain.tests[0].check = None
    systems: list[str] = []
    prompts: list[str] = []

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        systems.append(str(messages[0].content))
        prompts.append(str(messages[-1].content))
        if len(prompts) == 1:  # the opener first, as the model often answers
            return None, S.CodegenOutput.model_validate({"tools": [plain.model_dump(), name.model_dump()], "missing": []})
        if "Only produce specs for these tools" in prompts[-1]:
            return None, S.CodegenOutput.model_validate({"tools": [opener.model_dump()]})
        return None, S.CodegenOutput.model_validate({"tools": [], "missing": []})

    orders: list[list[str]] = []

    async def fake_pytest(server_dir, url, timeout=900, on_test=None, only=None):  # noqa: ANN001, ARG001
        import re

        code = (server_dir / "tests" / f"test_{app}_tools.py").read_text()
        orders.append(re.findall(r"async def test_(\w+)_\d+", code))
        if only:
            return {f"test_{n}_1": {"passed": True, "message": ""} for n in only}
        trace = {"tool": "rocket_open_design", "test": "test_rocket_open_design_1", "error": "", "done": 5,
                 "steps": [{"n": n, "step": s, "ran": True} for n, s in enumerate(
                     ["click menu 'File'", "click menu item 'Open...'", "type text 'File Name:'",
                      "click push button 'Open'", "read window"], start=1)],
                 "seen": [{"after": 0, "window": "OpenRocket - A simple model rocket", "windows": ["OpenRocket"]},
                          {"after": 4, "window": "Error opening file", "windows": ["OpenRocket", "Error opening file"]}]}
        (server_dir / "tests" / "trace.jsonl").write_text(json.dumps(trace) + "\n")
        return {"test_rocket_design_name_1": {"passed": True, "message": ""},
                "test_rocket_open_design_1": {"passed": False, "message": "AssertionError: inconclusive: the tool read "
                                                                          "'OpenRocket', the same as before it acted"}}

    class Pool:
        @asynccontextmanager
        async def acquire(self, **kw):  # noqa: ANN003, ARG002
            yield Slot(name="slot1", index=1, api_url="http://fake", vnc_url=""), None

    monkeypatch.setattr(P, "invoke", fake_invoke)
    monkeypatch.setattr(P, "run_pytest", fake_pytest)
    monkeypatch.setattr(P, "get_pool", lambda: Pool())
    result = await P.generate_for_run("run-first", app, e2e=False)

    assert {t["name"]: t["status"] for t in result["tools"]} == {"rocket_design_name": "verified",
                                                                 "rocket_open_design": "verified"}
    fix = next(i for i, p in enumerate(prompts) if "Only produce specs for these tools" in p)
    for system in (systems[0], systems[fix]):  # the first generation and the test fix both see it
        first = system.split("which shows this before any tool runs:\n")[1].split("\nSo a test must change")[0]
        assert "- window 'OpenRocket - A simple model rocket'" in first
        assert "'A simple model rocket' | 'Stability: 1.2 cal'" in first
        assert "menu 'File'; text 'Design name'; push button 'Open'" in first
        assert "e1 " not in first and "Open Rocket Design" not in first
    assert "needs a `setup` only for what is not on it already" in systems[0]
    assert ("What its steps did in the app: step 4 (click push button 'Open') ran; then a window 'Error opening "
            "file' was open.") in prompts[fix]
    assert "end with `check`: a call to one of the verified tools that only read (rocket_design_name)" in prompts[fix]
    assert orders[0] == ["rocket_design_name", "rocket_open_design"]  # the read tool is verified first
    assert P.describe_screen("w", [], []) == "- window 'w'"


def test_the_codegen_answer_s_schema_has_no_nulls_and_stays_small():
    """A provider compiles the schema to a grammar and refuses a large one: every codegen call of a run failed."""
    from nightskill.generation.specs import CodegenOutput, Step, ToolSpec

    schema = CodegenOutput.model_json_schema()
    assert '"null"' not in json.dumps(schema)
    step = schema["$defs"]["Step"]
    assert step["properties"]["role"]["type"] == "string" and "role" not in step.get("required", [])
    assert "form" in step["properties"]["source"]["enum"]
    assert "when" not in step["properties"]
    assert not {"optional", "default"} & set(schema["$defs"]["Param"]["properties"])
    assert Step(op="click", role=None).role is None  # Python may still say None
    assert ToolSpec.model_validate(ToolSpec(name="a", description="", steps=[], returns="").model_dump()).untested is None


def test_a_tool_is_not_blamed_for_the_test_of_a_tool_whose_name_starts_with_its_own() -> None:
    from nightskill.generation.pipeline import is_test_of, own_calls

    assert is_test_of("crm_read_order", "test_crm_read_order_1") and is_test_of("crm_read_order", "test_crm_read_order_12")
    assert not is_test_of("crm_read_order", "test_crm_read_order_customer_1")
    traces = {"test_crm_read_order_customer_1": [{"tool": "crm_read_order", "error": "x"}], "test_crm_read_order_1": [{"tool": "crm_read_order"}]}
    assert own_calls("crm_read_order", traces) == [{"tool": "crm_read_order"}]


def test_the_fix_of_a_tool_is_told_what_opens_the_form_whose_field_it_missed():
    from nightskill.agents.forms import Form
    from nightskill.generation.pipeline import diagnose

    form = Form.model_validate({"row_role": "table row", "row": "Coffee table", "window": "Modify furniture", "opener": {
        "role": "table row", "name": "Coffee table", "op": "double_click"}, "fields": [
            {"key": "Price", "label": "Price", "role": "spin button"}]})
    calls = [{"error": "x", "seen": [], "steps": [{"n": 5, "step": "key ctrl+e", "ran": True}, {
        "n": 6, "step": "type spin button 'Price:'", "ran": False, "missing": {"role": "spin button", "name": "Price:"}}]}]
    told = diagnose(calls, [form])
    assert "'Modify furniture', which opened with a double click on the table row" in told and "is selected" in told
    assert "Modify furniture" not in diagnose(calls) and "no spin button named 'Price:'" in diagnose(calls)


def test_a_tool_that_deletes_is_not_called_twice(tmp_path):
    """What it was told to delete is gone after the first call: a second one failed the tools that worked."""
    def spec(name: str, button: str) -> S.ToolSpec:
        return S.ToolSpec(name=name, description="Acts on a row of the list and returns the rows.", returns="The rows",
                          params=[{"name": "item", "type": "string", "description": "The row"}],
                          steps=[S.Step(op="click", role="table row", name="{item}"), S.Step(op="click", role="push button", name=button),
                                 S.Step(op="read", source="rows")],
                          tests=[S.TestCase(args=[{"name": "item", "value": "Sofa"}], expect_contains="Lamp")])
    S.annotate(delete := spec("calculator_delete_row", "Delete"))
    S.annotate(mark := spec("calculator_mark_row", "Mark"))
    assert delete.destructive and not mark.destructive
    src = (R.render_server(APP, [delete, mark], run_id="r", root=tmp_path) / "tests" / "test_calculator_tools.py").read_text()
    first, second = src.split("async def test_calculator_mark_row", 1)
    assert "not repeatable" not in first.split("async def test_calculator_delete_row")[1] and "not repeatable" in second


async def test_a_repair_run_knows_the_forms_of_the_run_that_surveyed(db):
    from sqlalchemy import insert

    from nightskill.db.tables import runs
    from nightskill.generation import pipeline as P

    async with P.get_engine().begin() as conn:
        for rid, settings in (("r1", {"survey": {"forms": [{"window": "Modify furniture"}]}}), ("r2", {"repair": {"t": "x"}})):
            await conn.execute(insert(runs).values(id=rid, app="home", budget_usd=1, settings=settings))
    assert (await P.last_survey("home"))["forms"][0]["window"] == "Modify furniture"
    assert await P.last_survey("other") == {}


async def test_a_tool_named_for_repair_brings_why_its_test_failed(db):
    from sqlalchemy import insert

    from nightskill.db.tables import skills
    from nightskill.generation import pipeline as P

    async with P.get_engine().begin() as conn:
        await conn.execute(insert(skills).values(app="home-notes", name="home_add", spec={"steps": []}, status="failed",
                                                 reason="click failed: element not found", description=""))
    assert "element not found" in await P._failure_notes("home-notes", ["home_add"], {"home_add": R.NO_REASON})
    assert "a new error" in await P._failure_notes("home-notes", ["home_add"], {"home_add": "a new error"})


async def test_a_button_of_a_question_the_test_met_counts_as_seen(db):
    from nightskill.generation import pipeline as P

    error = "every step ran, but the window 'Save' is still open, with the buttons 'Overwrite', 'Cancel': the app did not finish"
    spec = S.ToolSpec(name="home_save_as", description="Saves the home under a new name.", returns="The window title", params=[],
                      steps=[S.Step(op="click", role="push button", name="Save"),
                             S.Step(op="click", role="push button", name="Overwrite", optional=True), S.Step(op="read", source="window")],
                      tests=[S.TestCase(args=[], expect_contains="home")])
    seen = {"push button": {"Save", "Cancel"}}
    assert "never saw a push button named 'Overwrite'" in (S.grounding_problem(spec, seen) or "")
    P.saw_buttons(seen, "click failed: element not found")
    assert seen == {"push button": {"Save", "Cancel"}}
    P.saw_buttons(seen, error)
    assert S.grounding_problem(spec, seen) is None
    nothing: dict = {}
    P.saw_buttons(nothing, error)
    assert nothing == {}  # an app without recorded screens: nothing is refused there


def test_a_row_is_named_by_its_first_cell_in_a_test_too():
    def spec(item: str) -> S.ToolSpec:
        return S.ToolSpec(name="home_delete", description="Deletes a row.", returns="The rows",
                          params=[{"name": "item", "type": "string", "description": "The row"}],
                          steps=[S.Step(op="click", role="table row", name="{item}"), S.Step(op="read", source="rows")],
                          tests=[S.TestCase(args=[{"name": "item", "value": item}], expect_contains="Door")])
    seen = {"table row": {"Armchair 120", "Door 430"}}
    assert S.grounding_problem(spec("Armchair"), seen) is None
    assert "no table row with that name" in (S.grounding_problem(spec("Arm"), seen) or "")


@pytest.mark.parametrize("third_try", [True, False])
async def test_a_task_you_asked_for_is_not_given_up_quietly(db, tmp_path, monkeypatch, third_try):
    """Its tool failed the checks twice: it is asked for once more, another way, and a task that still has no tool is named
    at the end. Before, `learn -t "delete a task"` ended without that tool and without a word about it."""
    from contextlib import asynccontextmanager
    from pathlib import Path

    import nightskill.generation.pipeline as P
    from nightskill.config import get_settings
    from nightskill.memory import l2
    from nightskill.memory.embeddings import embed_documents
    from nightskill.sandbox.pool import Slot

    monkeypatch.setattr(type(get_settings()), "outputs_dir", tmp_path, raising=False)
    app = f"listapp{int(third_try)}"  # tools that an earlier run verified come back: each case has its own app
    vec = (await embed_documents(["Tasks"]))[0]
    l2_id, _ = await l2.store_inference(l2.Inference(kind="fact", title="Tasks", confidence=0.95, sources=[],
                                                     text="Add makes a task, Delete removes it."), app, "run-ask", vec)

    async def caps(*a, **kw):  # noqa: ANN002, ANN003
        return []

    async def settings(run_id):  # noqa: ANN001
        return {"targets": ["add a task", "delete a task"]}

    title = [{"name": "title", "type": "string", "description": "the task"}]
    test = {"args": [{"name": "title", "value": "Test task 1"}], "expect_contains": "Test task 1"}
    read = {"op": "read", "source": "texts"}
    add = {"name": f"{app}_add_task", "description": f"Adds a task. Pass its title to {app}_delete_task.",
           "returns": "the page", "evidence": [l2_id], "params": title,
           "steps": [{"op": "type", "role": "text", "name": "New", "text": "{title}"}, {"op": "key", "keys": "Return"}, read],
           "tests": [test]}
    delete = {**add, "name": f"{app}_delete_task", "description": "Deletes a task.",
              "steps": [{"op": "click", "role": "push button", "name": "Delete {title}"}, read]}
    good = {**delete, "tests": [{**test, "setup": [{"tool": f"{app}_add_task", "args": test["args"]}]}]}
    prompts: list[str] = []

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        prompts.append(str(messages[-1].content))
        if "no tool does them yet" in prompts[-1]:
            return None, S.CodegenOutput.model_validate({"tools": [good] if third_try else []})
        return None, S.CodegenOutput.model_validate({"tools": [add, delete]})

    async def fake_pytest(server_dir, url, timeout=900, on_test=None, only=None):  # noqa: ANN001, ARG001
        return {f"test_{n}_1": {"passed": True, "message": ""} for n in (f"{app}_add_task", f"{app}_delete_task")}

    class Pool:
        @asynccontextmanager
        async def acquire(self, **kw):  # noqa: ANN003, ARG002
            yield Slot(name="slot1", index=1, api_url="http://fake", vnc_url=""), None

    monkeypatch.setattr(P, "invoke", fake_invoke)
    monkeypatch.setattr(P, "run_pytest", fake_pytest)
    monkeypatch.setattr(P, "get_pool", lambda: Pool())
    monkeypatch.setattr(P, "_run_settings", settings)
    monkeypatch.setattr(P, "grounding_problem", lambda *a: None)
    monkeypatch.setattr(P.capcat, "update_catalog", caps)
    monkeypatch.setattr(P.capcat, "capabilities", caps)
    monkeypatch.setattr(P, "get_app", lambda name: {"name": name, "title": "List", "kind": "desktop", "goal": "", "tool_hint": ""})
    result = await P.generate_for_run("run-ask", app, e2e=False)

    asked = [p for p in prompts if "no tool does them yet" in p]
    assert len(asked) == 1 and "- delete a task" in asked[0] and "- add a task" not in asked[0]
    assert f"{app}_delete_task: its test acts on an existing item" in asked[0]  # why the first two did not do
    status = {t["name"]: t["status"] for t in result["tools"]}
    assert status == {f"{app}_add_task": "verified", f"{app}_delete_task": "verified" if third_try else "failed"}
    assert [x["task"] for x in result["not_learned"]] == ([] if third_try else ["delete a task"])
    assert ("there is no tool for them yet" in Path(result["report"]).read_text()) is not third_try


@pytest.mark.parametrize("expect,source", [("checked", "state"), ("Mark x", "element")])
def test_a_test_that_expects_a_tick_reads_the_tick(expect, source) -> None:
    from nightskill.generation.specs import validate_spec

    spec = S.ToolSpec.model_validate({
        "name": "todo_add_and_mark_done", "description": "d", "returns": "r", "evidence": [1],
        "params": [{"name": "title", "type": "string", "description": "t"}],
        "steps": [{"op": "type", "role": "textbox", "name": "New", "text": "{title}"}, {"op": "key", "keys": "Return"},
                  {"op": "click", "role": "checkbox", "name": "Mark {title} as done"},
                  {"op": "read", "source": "element", "role": "checkbox", "name": "Mark {title} as done"}],
        "tests": [{"args": [{"name": "title", "value": "x"}], "expect_equals": expect}]})
    assert not validate_spec(spec, {1})
    assert spec.steps[-1].source == source


def _box(name: str) -> dict[str, str]:
    return {"op": "type", "role": "textbox", "name": name, "text": "{contact}"}


def _chat_tool(name: str, *steps: dict[str, str]) -> S.ToolSpec:
    return S.ToolSpec.model_validate({
        "name": name, "description": "d", "returns": "r", "params": [{"name": "contact", "type": "string", "description": "who"}],
        "steps": [*steps, {"op": "read", "source": "items"}], "tests": []})


@pytest.mark.parametrize("box", ["Aratın veya yeni sohbet başlatın", "Kontakte suchen", "Search chats"])
def test_a_search_box_is_one_in_every_language(box) -> None:
    """A search only filtered the list: it was taken for a tool that stores and deletes, and reading a chat, which starts
    with the same search, was refused."""
    find = S.annotate(_chat_tool("chat_find_contact", _box(box)))
    read = _chat_tool("chat_read_messages", _box(box), {"op": "click", "role": "button", "name": "{contact}"})
    assert find.read_only and not find.destructive
    assert S.repeats_other_tool(read, {find.name: find}) is None
    add = _chat_tool("chat_add", _box("New contact"))
    assert S.repeats_other_tool(_chat_tool("chat_mark", _box("New contact"), {"op": "key", "keys": "Return"}), {add.name: add})


def test_a_filter_by_name_does_not_delete_and_never_presses_the_flagged_button() -> None:
    spec = S.annotate(_chat_tool("chat_list", {"op": "click", "role": "button", "name": "{contact}"}), {("button", "Send file")})
    assert not spec.destructive and spec.never == ["Send file"]


def test_emptying_the_search_box_is_not_an_act() -> None:
    from nightskill.generation.render import acts

    assert not acts(_chat_tool("chat_list", {**_box("Search chats"), "text": ""}))
    assert acts(_chat_tool("chat_find", _box("Search chats")))


def test_the_one_row_a_search_leaves_is_read() -> None:
    from nightskill.runtime import ns_runtime as rt

    row = {"role": "button", "name": "Kargo", "path": "div1/div0", "attrs": {"detail": "Dün"}}
    other = {"role": "listitem", "name": "Send file", "path": "div2/div0", "attrs": {}}
    assert rt._items({"platform": "web", "elements": [row, other]}) == ["Kargo", "Send file"]


@pytest.mark.parametrize("shipped,failed,lost", [
    ("send_message", "read_messages", ["read the messages of a contact"]),
    ("list_messages", "read_messages", []),  # it reads them: the description says so
])
def test_a_task_a_near_tool_does_not_do_is_named(shipped, failed, lost) -> None:
    from nightskill.generation.pipeline import not_learned

    texts = {"send_message": "Sends a text message to a contact.", "read_messages": "Reads the messages of a contact.",
             "list_messages": "Read the messages of a contact, newest last."}
    tasks = ["send a message to a contact", "read the messages of a contact"]
    app = {"name": "chat", "title": "Chat", "targets": [*tasks, "find a contact by name", "list the recent chats"]}
    tools = [{"name": f"chat_{shipped}", "description": texts[shipped], "status": "verified"},
             {"name": f"chat_{failed}", "description": texts[failed], "status": "failed", "reason": "no"}]
    assert [x["task"] for x in not_learned(tasks[1:], app, tools)] == lost


def test_a_tool_built_again_under_a_fuller_name_is_not_missing() -> None:
    from nightskill.generation.pipeline import not_learned

    app = {"name": "game", "title": "Game", "targets": ["set the boost of our team", "read the squad"]}
    failed = {"name": "game_set_boost", "description": "Set the boost of our team by its name.", "status": "failed", "reason": "no"}
    again = {"name": "game_set_team_boost", "description": "Set the team boost.", "status": "verified"}
    squad = {"name": "game_read_squad", "description": "Read the squad.", "status": "verified"}
    assert not_learned(app["targets"], app, [squad, again, failed]) == []
    assert [x["tool"] for x in not_learned(app["targets"], app, [squad, failed])] == ["game_set_boost"]


@pytest.mark.parametrize("name,expect,state", [("t_mark_done", "checked", "on"), ("t_reopen", "unchecked", "off"),
                                               ("t_toggle", "checked", None)])
def test_a_tool_that_ticks_a_box_does_not_untick_it_the_second_time(name, expect, state):
    from nightskill.generation.specs import ToolSpec, validate_spec

    spec = ToolSpec.model_validate({
        "name": name, "description": "d", "returns": "r", "params": [{"name": "title", "type": "string", "description": "t"}],
        "steps": [{"op": "click", "role": "checkbox", "name": "Mark {title} as done"},
                  {"op": "read", "source": "element", "role": "checkbox", "name": "Mark {title} as done"}],
        "tests": [{"args": [{"name": "title", "value": "Buy milk"}], "expect_contains": expect}]})
    spec.evidence = [1]
    assert validate_spec(spec, {1}) is None
    assert spec.steps[0].state == state and spec.steps[1].source == "state"


def _layout(expected: str, **more) -> S.ToolSpec:  # noqa: ANN003
    return S.ToolSpec.model_validate({
        "name": "pdf_set_layout", "description": "Use to set the layout.", "returns": "text", "params": [],
        "steps": [{"op": "click", "role": "push button", "name": "Layout"}, {"op": "read", "source": "texts"}],
        "tests": [{"args": [], "expect_contains": expected}], "evidence": [1], **more})


async def _run_rendered(tmp_path, monkeypatch, spec, screens):  # noqa: ANN001, ANN202
    """Renders the tool's test and runs it against a tool that answers with these screens, the first one before it acts."""
    import importlib.util

    from nightskill.config import get_settings
    from nightskill.generation import render as R

    monkeypatch.setattr(type(get_settings()), "outputs_dir", tmp_path, raising=False)
    app = {"name": "pdf", "title": "PDF", "kind": "desktop", "launch": "x"}
    d = R.render_server(app, [spec], "r1")
    text = (d / "tests" / "test_pdf_tools.py").read_text()
    left = list(screens)
    from nightskill.runtime import ns_runtime as runtime

    rt = SimpleNamespace(newly_said=runtime.newly_said, picture=lambda: b"", picture_note=lambda blank: runtime.PICTURE_CHANGED,
                         reset_app=lambda app: None, read_before=lambda *a: left.pop(0), rows_now=lambda: None, note_removed=lambda *a: None,
                         refused_twice=lambda *a: False, REFUSED="refused", everywhere=dict, shown_note=lambda *a: "")

    class Client:
        def __init__(self, mcp) -> None: ...  # noqa: ANN001
        async def __aenter__(self): return self  # noqa: ANN204
        async def __aexit__(self, *a): ...  # noqa: ANN002, ANN204
        async def call_tool(self, name, args): return SimpleNamespace(data=left.pop(0), content=[])  # noqa: ANN001, ANN201

    monkeypatch.setitem(sys.modules, "ns_runtime", rt)
    monkeypatch.setitem(sys.modules, "server", SimpleNamespace(APP={}, SPECS={spec.name: {}}, mcp=None))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("made", loader=None))
    module.__file__ = str(d / "tests" / "test_pdf_tools.py")
    exec(compile(text, "made", "exec"), module.__dict__)  # noqa: S102
    module.Client = Client
    await getattr(module, f"test_{spec.name}_1")()


async def test_a_test_whose_words_were_on_the_screen_before_proves_nothing(tmp_path, monkeypatch):
    spec = _layout("of 3")
    S.expect_new_words(spec)
    with pytest.raises(AssertionError, match="not new"):
        await _run_rendered(tmp_path, monkeypatch, spec, ["1 of 3 | (7.1, 0.2)", "1 of 3 | (0.4, 0.1)", "1 of 3"])
    spec = _layout("Facing")
    S.expect_new_words(spec)
    await _run_rendered(tmp_path, monkeypatch, spec, ["1 of 3", "1 of 3 | Facing", "1 of 3 | Facing"])


def test_words_of_a_lookup_or_a_setup_may_have_been_there():
    spec = _layout("milk")
    spec.tests[0].contrast = []
    spec.tests[0].setup = [S.SetupCall.model_validate({"tool": "pdf_add", "args": []})]
    S.expect_new_words(spec)
    assert not spec.tests[0].fresh


async def test_a_tool_whose_every_call_acts_again_has_to_act_again(tmp_path, monkeypatch):
    turned = _layout("95.2%", again=True)
    S.expect_new_words(turned)
    await _run_rendered(tmp_path, monkeypatch, turned, ["134.6%", "95.2%", "134.6%"])
    with pytest.raises(AssertionError, match="act once more"):
        await _run_rendered(tmp_path, monkeypatch, turned, ["134.6%", "95.2%", "95.2%"])
    with pytest.raises(AssertionError, match="not repeatable"):  # a tool that says nothing of it is held to its first answer
        await _run_rendered(tmp_path, monkeypatch, _layout("95.2%"), ["134.6%", "95.2%", "134.6%"])


def test_a_read_that_names_a_button_reads_the_field_the_tool_filled_in_last():
    spec = S.ToolSpec.model_validate({
        "name": "pdf_go_to_page", "description": "Use to go to a page.", "returns": "text",
        "params": [{"name": "page", "type": "string", "description": "p"}],
        "steps": [{"op": "type", "role": "text", "name": "Page Number", "text": "{page}"}, {"op": "key", "keys": "Return"},
                  {"op": "read", "source": "element", "role": "push button", "name": "Page Number"}],
        "tests": [{"args": [{"name": "page", "value": "2"}], "expect_equals": "2"}], "evidence": [1]})
    zoom = [{"role": "text", "name": "Zoom To", "count": 9, "examples": []}]
    assert S.validate_spec(spec, {1}, zoom, desktop=True) is None
    assert (spec.steps[-1].role, spec.steps[-1].name) == ("text", "Page Number")


def _reader(steps: list[dict], expect: str, args: list[dict] | None = None) -> S.ToolSpec:
    return S.ToolSpec.model_validate({"name": "ed_do", "description": "Use to do it.", "returns": "text", "params": [], "steps": steps,
                                      "tests": [{"args": args or [], "expect_contains": expect}], "evidence": [1]})


def test_the_chosen_menu_item_is_read_by_its_mark_and_not_by_its_name():
    choose = [{"op": "click", "role": "menu", "name": "Boost"}, {"op": "click", "role": "radio menu item", "name": "{mode}"}, {"op": "read", "source": "texts"}]
    spec = _reader(choose, "Anti", [{"name": "mode", "value": "Anti"}])
    assert S.fix_reads(spec) is None
    assert (spec.steps[-1].source, spec.steps[-1].role, spec.steps[-1].name) == ("state", "radio menu item", "{mode}")
    assert spec.tests[0].expect_contains == "checked"
    other = _reader(choose, "Team boost is on", [{"name": "mode", "value": "Anti"}])  # a text the app shows then
    assert S.fix_reads(other) is None and other.steps[-1].source == "texts"


def test_a_tool_reads_the_field_it_filled_in():
    steps = [{"op": "type", "role": "text", "name": "Page Number", "text": "{page}"}, {"op": "key", "keys": "Return"},
             {"op": "read", "source": "element", "role": "text", "name": "Zoom To"}]
    spec = _reader(steps, "2", [{"name": "page", "value": "2"}])
    assert S.fix_reads(spec) is None and spec.steps[-1].name == "Page Number"
    result = _reader(steps, "7 pages", [{"name": "page", "value": "2"}])  # another field shows the result
    assert S.fix_reads(result) is None and result.steps[-1].name == "Zoom To"


def test_what_a_dialog_said_is_returned_and_not_the_window_behind_it():
    dialog = [{"op": "click", "role": "label", "name": "Properties"}, {"op": "read", "source": "form"}]
    spec = _reader([*dialog, {"op": "click", "role": "push button", "name": "Close"}, {"op": "read", "source": "texts"}], "Author")
    assert S.fix_reads(spec) is None
    assert [st.op for st in spec.steps] == ["click", "read", "click"]
    two = _reader([*dialog, {"op": "click", "role": "push button", "name": "Next"}, {"op": "read", "source": "texts"}], "Author")
    assert "reads twice" in (S.fix_reads(two) or "")


def test_the_title_of_a_file_a_tool_opens_needs_no_other_tool():
    find = _reader([{"op": "read", "source": "texts"}], "Invoice 2041", [{"name": "word", "value": "invoice"}])
    find.name = "ed_find"
    opened = _reader([{"op": "key", "keys": "ctrl+o"}, {"op": "read", "source": "window"}], "invoice.pdf - Viewer",
                     [{"name": "path", "value": "/tmp/samples/invoice.pdf"}])
    assert S.setup_problem(opened, {"ed_find": find}) is None
    other = _reader([{"op": "read", "source": "window"}], "invoice.pdf - Viewer")
    assert "only exists after another tool" in (S.setup_problem(other, {"ed_find": find}) or "")


def test_two_values_do_not_go_into_one_field():
    fee = {"op": "type", "role": "spin button", "name": "", "text": "{fee}"}
    wage = {"op": "type", "role": "spin button", "name": "", "text": "{wage}"}
    touch = {"op": "double_click", "role": "spin button", "name": ""}
    read = {"op": "read", "source": "texts"}
    assert "one field" in (S.writes_over(_reader([touch, fee, touch, wage, read], "Offer")) or "")
    assert "one field" in (S.validate_spec(_reader([touch, fee, touch, wage, read], "Offer"), {1}, [], desktop=True) or "")
    assert S.writes_over(_reader([fee, {"op": "key", "keys": "Tab"}, wage, read], "Offer")) is None
    assert S.writes_over(_reader([fee, {**wage, "name": "Wage"}, read], "Offer")) is None
    add = {"op": "click", "role": "push button", "name": "Add"}
    assert S.writes_over(_reader([fee, add, wage, add, read], "Offer")) is None  # two entries, each stored


def test_what_a_test_expects_is_new_when_its_row_changed():
    from nightskill.runtime.ns_runtime import newly_said

    before = '[{"name": "Ann", "pos": "D"}, {"name": "Cid", "pos": "D"}, {"name": "Dan", "pos": "D"}, {"name": "Bob", "pos": "D"}]'
    after = '[{"name": "Bob", "pos": "D"}, {"name": "Cid", "pos": "D"}, {"name": "Dan", "pos": "D"}, {"name": "Ann", "pos": "D"}]'
    assert newly_said(before, after, "Bob") and newly_said(before, after, "Ann")
    assert not newly_said(before, after, "Cid")  # it stayed where it was
    assert not newly_said("Pages | 8 in | of 3 | 134%", "Pages | 8 in | of 3 | 90%", "of 3")
    saved = "Vault\nSaved /tmp/a.html: 3,272 bytes, written just now (checked by nightskill)."
    assert newly_said("Vault", saved, "Vault")  # the export wrote its file: the window looks as it did, and that is fine
    assert not newly_said(saved, saved, "Vault")
    assert newly_said("Week | 9 | Rank | 10", "Week | 10 | Rank | 10", "Week | 10")
    assert not newly_said("Week | 9 | Rank | 10", "Week | 9 | Rank | 10", "Rank | 10")
    assert newly_said("nothing", "done", "done")


def test_the_choices_of_an_open_menu_are_among_the_texts(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    monkeypatch.setenv("NIGHTSKILL_READ_SETTLE", "0")
    monkeypatch.setattr(rt, "snapshot", lambda: {"texts": ["Rank"], "elements": [
        {"role": "menu", "name": "Style"}, {"role": "radio menu item", "name": "Attack", "states": ["checked"]},
        {"role": "radio menu item", "name": "Defend", "states": []}]})
    assert rt._read({"op": "read", "source": "texts"}, {}) == "Rank\nAttack: on | Defend"


def test_an_advertisement_that_offers_to_stay_away_only_tells(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    shown = {"texts": ["New version with more features"], "elements": [
        {"role": "push button", "name": "OK", "window": "News"}, {"role": "check box", "name": "Don't show again", "window": "News"}]}
    monkeypatch.setattr(rt, "snapshot", lambda: shown)
    assert rt.only_tells("News")
    shown["texts"] = ["The file could not be saved"]
    assert not rt.only_tells("News")
    shown["texts"], shown["elements"][1]["name"] = ["Page range"], "All pages"
    assert not rt.only_tells("News")


def test_the_menu_is_not_opened_again_by_the_steps_of_a_tool():
    item = {"role": "radio menu item", "name": "{style}"}
    way = [{"op": "key", "keys": "alt+t"}, {"op": "wait"}, {"op": "click", "role": "menu", "name": "Playing style"}]
    spec = _reader([*way, {"op": "click", **item, "state": "on"}, *way, {"op": "wait"}, {"op": "read", "source": "state", **item}],
                   "checked", [{"name": "style", "value": "Attack"}])
    assert S.fix_reads(spec) is None
    assert [st.op for st in spec.steps] == ["key", "wait", "click", "click", "read"] and spec.steps[3].state is None


def test_a_tool_that_sets_a_field_and_reads_nothing_reads_the_field():
    spec = _reader([{"op": "type", "role": "text", "name": "Page Number", "text": "{page}"}, {"op": "key", "keys": "Return"}], "2",
                   [{"name": "page", "value": "2"}])
    assert S.fix_reads(spec) is None
    assert (spec.steps[-1].op, spec.steps[-1].source, spec.steps[-1].name) == ("read", "element", "Page Number")


def test_a_turned_page_is_tested_by_its_picture():
    spec = _reader([{"op": "click", "role": "push button", "name": "Right"}, {"op": "read", "source": "drawn"}], "Invoice 2041")
    S.expect_new_words(spec)
    assert spec.tests[0].fresh and not spec.tests[0].drawn  # an OCR text may be what a tool is about
    spec.again = True
    S.expect_new_words(spec)
    assert spec.tests[0].drawn and spec.tests[0].expect_contains is None and not spec.tests[0].fresh


def test_a_mark_that_never_showed_is_not_read_again():
    spec = _reader([{"op": "click", "role": "menu item", "name": "Facing"}, {"op": "read", "source": "state", "role": "menu item", "name": "Facing"}], "checked")
    why = S.validate_spec(spec, {1}, [], stateless={("menu item", "Facing")}, desktop=True)
    assert "no checked state" in (why or "")


def test_a_layout_nobody_can_read_is_tested_by_its_picture():
    item = {"op": "click", "role": "menu item", "name": "{layout}"}
    spec = _reader([{"op": "click", "role": "push button", "name": "Layout"}, item, {"op": "read", "source": "texts"}], "of 3",
                   [{"name": "layout", "value": "Facing"}])
    spec.params = [S.Param(name="layout", type="string", description="d")]
    S.expect_new_words(spec)
    assert S.test_by_picture(spec)
    assert spec.tests[0].drawn and not spec.tests[0].fresh and spec.tests[0].expect_contains is None
    assert not S.test_by_picture(spec)  # once: it did not change the picture either
    typed = _reader([{"op": "type", "role": "text", "name": "Zoom", "text": "{zoom}"}, {"op": "read", "source": "texts"}], "of 3")
    assert not S.test_by_picture(typed)


def test_the_mark_is_read_from_the_chosen_entry_and_not_from_its_menu():
    choose = [{"op": "double_click", "role": "menu", "name": "Team"}, {"op": "click", "role": "menu", "name": "Boost"},
              {"op": "click", "role": "radio menu item", "name": "{mode}"}, {"op": "double_click", "role": "menu", "name": "Team"},
              {"op": "click", "role": "menu", "name": "Boost"}, {"op": "read", "source": "state", "role": "menu", "name": "Boost"}]
    spec = _reader(choose, "checked", [{"name": "mode", "value": "Anti"}])
    assert S.fix_reads(spec) is None
    assert (spec.steps[-1].role, spec.steps[-1].name) == ("radio menu item", "{mode}")
    assert [st.name for st in spec.steps] == ["Team", "Boost", "{mode}", "{mode}"]


def test_the_fields_behind_a_dialog_are_no_answer(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    zoom = {"role": "text", "name": "Zoom To", "value": "150%", "window": "invoice.pdf"}
    close = {"role": "push button", "name": "Close", "window": "Document Properties"}
    snap = {"window_title": "Document Properties", "elements": [zoom, close], "texts": ["Number of Pages:", "3"]}
    monkeypatch.setattr(rt, "snapshot", lambda: snap)
    monkeypatch.setenv("NIGHTSKILL_READ_SETTLE", "0")
    assert "Number of Pages:" in rt._read({"op": "read", "source": "fields"}, {})
    snap = {**snap, "window_title": "invoice.pdf"}
    assert rt._read({"op": "read", "source": "fields"}, {}) == '{"Zoom To": "150%"}'


def test_a_tool_that_reads_does_not_do_a_task_that_acts() -> None:
    from nightskill.generation.pipeline import without_tool

    task, other = "play the next week and read the result of our match", "read our next opponent and the results so far"
    app = {"name": "game", "title": "Game", "targets": [task, other, "swap two players", "read the squad"]}
    reads = {"name": "game_read_next_opponent", "description": "Read the next opponent, the next match and the results of the week."}
    assert without_tool([task, other], app, [reads]) == [task]
    plays = {"name": "game_play_week", "description": "Play the next week and read the result of our match."}
    assert without_tool([task, other], app, [reads, plays]) == []


def test_a_tool_is_marked_only_on_the_capability_it_does() -> None:
    from nightskill.generation.pipeline import uses_route

    swap = _reader([{"op": "click", "role": "table row", "name": "{first}"}, {"op": "click", "role": "table row", "name": "{second}"}], "x")
    week = {"title": "Play the next week", "path": [{"op": "click", "role": "push button", "name": "Begin a new week (Space)"}]}
    row = {"title": "Swap two players", "path": [{"op": "click", "role": "table row", "name": "15 Ladislao Akam"}]}
    assert not uses_route(swap, week) and uses_route(swap, row) and uses_route(swap, None)


def test_a_number_that_was_typed_is_read_from_its_field():
    steps = [{"op": "type", "role": "text", "name": "Page Number", "text": "{page}"}, {"op": "key", "keys": "Return"}, {"op": "read", "source": "texts"}]
    spec = _reader(steps, "2 of 3", [{"name": "page", "value": "2"}])
    assert S.read_own_number(spec)
    assert (spec.steps[-1].source, spec.steps[-1].name, spec.tests[0].expect_equals) == ("element", "Page Number", "2")
    assert not S.read_own_number(spec)  # once
    found = _reader([{"op": "type", "role": "text", "name": "Find", "text": "{word}"}, {"op": "read", "source": "texts"}], "1 result for total",
                    [{"name": "word", "value": "total"}])
    assert not S.read_own_number(found)


def test_the_place_of_the_mouse_is_no_result():
    assert S.POINTER.fullmatch("(7.99, 0.07)") and not S.POINTER.fullmatch("95.2%") and not S.POINTER.fullmatch("1,250.00")


def test_the_heading_of_a_column_does_not_prove_a_change() -> None:
    from nightskill.generation.pipeline import expects_a_heading

    tables = [[{"columns": ["Name", "Contract"], "rows": [["Luke Rainerio", "2.7"]]}]]
    app = {"name": "game", "kind": "desktop"}
    steps = [{"op": "click", "role": "menu item", "name": "Remove from transfer list"}, {"op": "read", "source": "rows"}]
    spec = _reader(steps, "Contract")
    spec.name = "game_remove_from_transfer_list"
    assert "heading of a column" in (expects_a_heading(spec, app, tables) or "")
    spec.tests[0].expect_contains = "2.7"
    assert expects_a_heading(spec, app, tables) is None
    spec.name, spec.tests[0].expect_contains = "game_read_squad", "Contract"
    assert expects_a_heading(spec, app, tables) is None


def test_the_same_answer_in_other_words_is_the_same_answer():
    steps = [{"op": "click", "role": "push button", "name": "OK"}, {"op": "read", "source": "texts"}]
    said = 'AssertionError: not repeatable: called again right after the first call it returned "Game\\nYour offer has been updated. | Manager | 1"'
    spec = _reader(steps, "Your offer will be considered next week.")
    assert S.words_of_both(spec, said) and spec.tests[0].expect_contains == "Your offer" and spec.tests[0].fresh
    assert not S.words_of_both(spec, said)  # nothing shorter to try
    calc = _reader(steps, "2+2=4")
    assert not S.words_of_both(calc, "AssertionError: not repeatable: called again right after the first call it returned '2+22+2=26'")


def test_a_page_number_that_is_not_new_on_the_screen_is_read_from_its_field():
    steps = [{"op": "type", "role": "text", "name": "Page Number", "text": "{page}"}, {"op": "key", "keys": "Return"}, {"op": "read", "source": "texts"}]
    spec = _reader(steps, "of 3", [{"name": "page", "value": "2"}])
    assert not S.read_own_number(spec, "AssertionError: got 'something'")
    assert S.read_own_number(spec, "AssertionError: not new: what the test expects was on the screen before")
    assert (spec.steps[-1].source, spec.tests[0].expect_equals) == ("element", "2")


def test_the_button_that_opens_a_menu_does_not_tell_which_entry_was_chosen():
    steps = [{"op": "click", "role": "push button", "name": "Layout"}, {"op": "click", "role": "menu item", "name": "{layout}"},
             {"op": "click", "role": "push button", "name": "Layout"}, {"op": "read", "source": "state", "role": "push button", "name": "Layout"}]
    spec = _reader(steps, "checked", [{"name": "layout", "value": "Facing"}])
    spec.params = [S.Param(name="layout", type="string", description="d")]
    S.leave_the_opener(spec)
    assert [st.name for st in spec.steps] == ["Layout", "{layout}", None] and spec.steps[-1].source == "texts" and spec.tests[0].drawn


def test_a_near_tool_does_not_hide_a_task_nobody_built_a_tool_for() -> None:
    from nightskill.generation.pipeline import without_tool

    boost, style = "set the boost of our own team by its name: On or Off", "set the playing style of our own team by its name: Defend or Attack"
    market, put = "read the transfer list", "put a player of ours on the transfer list by name"
    app = {"name": "game", "title": "Game", "targets": [boost, style, market, put]}
    tools = [{"name": "game_set_playing_style", "description": "Sets the playing style of our own team by its name."},
             {"name": "game_put_on_transfer_list", "description": "Puts a player of ours on the transfer list by name."}]
    assert without_tool(app["targets"], app, tools, strict=True) == [boost, market]
    tools += [{"name": "game_set_boost", "description": "Sets the boost of our own team."}, {"name": "game_read_transfer_list", "description": "Reads the transfer list."}]
    assert without_tool(app["targets"], app, tools, strict=True) == []


def test_a_page_number_is_not_looked_for_in_the_zoom_field():
    steps = [{"op": "type", "role": "text", "name": "Page Number", "text": "{page}"}, {"op": "key", "keys": "Return"},
             {"op": "read", "source": "element", "role": "text", "name": "Zoom To"}]
    spec = _reader(steps, None, [{"name": "page", "value": "2"}])
    spec.tests[0].expect_equals = "2"
    assert S.read_own_number(spec, "AssertionError: got '134.6%'")
    assert (spec.steps[-1].name, spec.tests[0].expect_equals) == ("Page Number", "2")
    assert not S.read_own_number(spec, "AssertionError: got '134.6%'")


def test_an_entry_without_a_mark_has_no_state_to_read():
    steps = [{"op": "click", "role": "push button", "name": "Layout"}, {"op": "click", "role": "menu item", "name": "{layout}"},
             {"op": "read", "source": "state", "role": "menu item", "name": "{layout}"}]
    spec = _reader(steps, "checked", [{"name": "layout", "value": "Facing"}])
    spec.params = [S.Param(name="layout", type="string", description="d")]
    S.leave_the_opener(spec)
    assert spec.steps[-1].source == "texts" and spec.tests[0].drawn


def test_a_window_that_cannot_be_read_a_second_time_is_left_open():
    steps = [{"op": "key", "keys": "Escape"}, {"op": "click", "role": "push button", "name": "Advanced Search"},
             {"op": "type", "role": "text", "name": "Word", "text": "{word}"}, {"op": "click", "role": "push button", "name": "Search"},
             {"op": "read", "source": "texts"}, {"op": "click", "role": "push button", "name": "Close"}]
    spec = _reader(steps, "1 Text", [{"name": "word", "value": "Total"}])
    assert not S.leave_open(spec, "AssertionError: got ''")
    assert S.leave_open(spec, "ToolError: type failed: element not found in the current screen")
    assert [st.name for st in spec.steps] == ["Advanced Search", "Word", "Search", None] and spec.leaves_open
    assert not S.leave_open(spec, "ToolError: type failed: element not found in the current screen")


def test_a_window_that_covers_its_own_button_is_open_already(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    monkeypatch.setenv("NIGHTSKILL_STEP_DELAY", "0")
    screen = {"elements": [{"role": "text", "name": "Word", "window": "Search"}], "texts": ["1 found"], "windows": ["App", "Search"]}
    typed = []

    def act(action, **_):
        if action["kind"] == "click":
            raise rt.ToolError("click failed: element not found in the current screen")
        typed.append(action["text"])
        return {"ok": True}

    monkeypatch.setattr(rt, "snapshot", lambda: screen)
    monkeypatch.setattr(rt, "_act", act)
    opener = {"op": "click", "role": "push button", "name": "Advanced Search"}
    word = {"op": "type", "role": "text", "name": "Word", "text": "{word}"}
    rt.run_steps([opener, word], {"word": "Total"})
    assert typed == ["Total"]
    with pytest.raises(rt.ToolError):  # a button after the field is no opener: its click is missed
        rt.run_steps([word, opener, word], {"word": "Total"})
    screen["elements"] = []
    with pytest.raises(rt.ToolError):
        rt.run_steps([opener, word], {"word": "Total"})


@pytest.mark.parametrize("button,waits", [("Next Occurrence", False), ("Next", True), ("Next >", True), ("_Next", True), ("Close", False)])
def test_a_search_window_does_not_wait_like_a_wizard(monkeypatch, button, waits):
    from nightskill.runtime import ns_runtime as rt

    monkeypatch.setattr(rt, "snapshot", lambda: {"elements": [{"role": "text", "name": "Word", "window": "Search"},
                                                              {"role": "push button", "name": button, "window": "Search"}]})
    assert rt.sets_at_once("Search") is not waits


def test_a_window_that_stays_open_is_not_closed_after_the_call(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    closed = []
    monkeypatch.setattr(rt, "left_open", lambda before: "Search")
    monkeypatch.setattr(rt, "WINDOW_WAIT", 0)
    monkeypatch.setattr(rt, "is_a_document", lambda window: False)
    monkeypatch.setattr(rt, "sets_at_once", lambda window: True)
    monkeypatch.setattr(rt, "close_opened", lambda before: closed.append(1) or True)
    monkeypatch.setattr(rt, "_said", lambda window, spec: "")
    spec = {"steps": [{"op": "click", "name": "Find"}, {"op": "read", "source": "texts"}]}
    assert rt.check_done({**spec, "leaves_open": True}, ([], ""), {}) is False and not closed
    assert rt.check_done(spec, ([], ""), {}) is False and closed


def test_the_title_of_the_window_is_no_effect_of_a_tool(monkeypatch):
    from nightskill.runtime import ns_runtime as rt

    monkeypatch.setattr(rt, "launch", lambda app: None)
    monkeypatch.setattr(rt, "_read", lambda step, params: "of 3")
    monkeypatch.setattr(rt, "with_window", lambda out: f"invoice.pdf\n{out}")
    spec = {"steps": [{"op": "read", "source": "texts"}]}
    assert not rt.newly_said(rt.read_before({"kind": "desktop"}, spec, {}), "invoice.pdf\nof 3", "invoice.pdf")
    assert rt.read_before({"kind": "web"}, spec, {}) == "of 3"


def test_the_examples_of_a_task_do_not_make_it_a_missing_one() -> None:
    from nightskill.generation.pipeline import without_tool

    theme = "switch the theme by its name, for example Github, Newsprint, Night, Pixyll or Whitey"
    app = {"name": "typora", "title": "Typora", "targets": [theme, "count the words of the document"]}
    tools = [{"name": "typora_switch_theme", "description": "Switches Typora to a named theme and returns 'checked' when it is on."}]
    for strict in (False, True):
        assert without_tool(app["targets"], app, tools, strict=strict) == ["count the words of the document"]
