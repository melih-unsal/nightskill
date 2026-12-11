"""Specs -> FastMCP server + Agent Skills (no sandbox needed)."""

import importlib.util
import json
import sys

import pytest
from fastmcp import Client

from nightskill.generation import render as R
from nightskill.generation import specs as S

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
        assert [t.name for t in tools] == ["calculator_multiply"]
        assert set(tools[0].input_schema["properties"]) == {"a", "b"}
        res = await client.call_tool("calculator_multiply", {"a": 6, "b": 7})
    assert res.data == "42"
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
    await tmod.test_calculator_multiply_1()
    monkeypatch.setattr(mod.rt, "run_tool", lambda app, s, args: "41")
    with pytest.raises(AssertionError):
        await tmod.test_calculator_multiply_1()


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
    assert mcp_setup("calculator", "claude", server).startswith("claude mcp add nightskill-calculator -e NIGHTSKILL_SANDBOX_URL=")
    assert mcp_setup("calculator", "codex", server).endswith("-- python '/opt/my repo/outputs/calculator/mcp_server/server.py'")
    assert mcp_setup("calculator", "gemini", server).startswith("gemini mcp add -s user -e NIGHTSKILL_SANDBOX_URL=")
    copilot = mcp_setup("calculator", "copilot", server)
    assert copilot.startswith("# add to ~/.copilot/mcp-config.json") and '"type": "local"' in copilot
    for agent in AGENTS:
        cmds = host_commands("calculator", agent)
        assert cmds["nightskill"] == f"nightskill install-skills calculator --agent {agent}"
        assert AGENTS[agent]["dir"] in cmds["copy"] and '"$PWD/outputs/calculator/mcp_server/server.py"' in cmds["mcp"] + cmds["requirements"].replace("requirements.txt", "server.py")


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
                 only="t_count", app_prefix="t", failures="- t_count: steps [read texts] failed with: got 0 occurrences")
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
