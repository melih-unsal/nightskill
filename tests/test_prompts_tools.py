import re

from nightskill.agents import tools as T
from nightskill.prompts import prompt_version, render


def test_explorer_prompt_has_seven_few_shot_examples_and_tools():
    text = render("explorer", l0="- rule one", tools=T.render_tools(T.DEFAULT_TOOLS), account=False)
    assert len(re.findall(r"(?im)^#+\s*example\s+\d", text)) == 7
    assert "rule one" in text
    assert "click" in text and "%%" not in text


def test_every_prompt_is_a_versioned_file_that_parses():
    from jinja2 import meta

    from nightskill.prompts import PROMPTS_DIR, _env, _template

    names = ("explorer", "explorer_step", "group_summary", "orchestrator", "consolidator", "l0_promoter", "codegen", "vision")
    for name in names:
        path = PROMPTS_DIR / f"{name}.v1.md"
        assert path.exists(), path
        _template(name, "v1")
        assert meta.find_undeclared_variables(_env.parse(path.read_text())) is not None


def test_prompt_versions_are_selectable(monkeypatch):
    assert prompt_version("explorer") == "v1"
    monkeypatch.setenv("NIGHTSKILL_PROMPT_EXPLORER", "v9")
    assert prompt_version("explorer") == "v9"


def test_tool_validation_always_keeps_finish_and_backtrack():
    tools = T.validate(["click", "nonsense", "vision_click"])
    assert {"click", "finish", "backtrack", "vision_click"} <= set(tools)
    assert "nonsense" not in tools
    assert T.TOOLS["vision_click"].cost != "free"
    assert set(T.VISION_TOOLS) <= set(T.TOOLS)


def test_explorers_dismiss_what_an_earlier_session_left():
    """GIMP shows Image Recovery after every restart of a slot: pressing Recover reopened old images and cost a
    group its steps."""
    text = render("explorer", l0="", tools=T.render_tools(T.DEFAULT_TOOLS), account=False)
    assert "Image Recovery" in text and "without restoring" in text
