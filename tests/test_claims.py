"""The descriptions of the tools that act promise only what their tests saw (generation/claims.py)."""

import asyncio

from nightskill.generation import claims as C
from nightskill.generation.specs import ToolSpec


def _tool(name, description):
    return ToolSpec.model_validate({"name": name, "description": description, "returns": "the rows", "params": [],
                                    "steps": [{"op": "key", "keys": "alt+t"}, {"op": "click", "role": "menu item", "name": "Rearrange team"},
                                              {"op": "read", "source": "rows"}], "tests": [{"args": [], "expect_contains": "x"}]})


def test_a_promise_nothing_showed_is_taken_out(monkeypatch):
    arrange = _tool("g_arrange", "Puts our players in their best line-up.")
    swap = _tool("g_swap", "Swaps two players.")
    traces = {"test_g_arrange_1": [{"tool": "g_swap", "changed": "x"},
                                   {"tool": "g_arrange", "changed": "4: Name Bo -> Ann", "said": [["Week 3"], ["Week 3", "Boost changed to OFF."]]}]}
    asked = []

    async def model(ctx, messages, schema):
        asked.append(messages[-1].content)
        return None, C.Claims(tools=[C.Claim(tool="g_arrange", verdict="fix", description="Runs the command Rearrange team."),
                                     C.Claim(tool="g_swap", verdict="ok", description="ignored"), C.Claim(tool="g_other", verdict="fix", description="x")])

    monkeypatch.setattr(C, "invoke", model)
    assert asyncio.run(C.only_what_holds("Game", [arrange, swap], traces)) == ["g_arrange"]
    assert (arrange.description, arrange.returns, swap.description) == ("Runs the command Rearrange team.", "the rows", "Swaps two players.")
    assert "4: Name Bo -> Ann" in asked[0] and "Boost changed to OFF." in asked[0] and "click menu item Rearrange team" in asked[0]
    assert "changed in its test: not noted" in asked[0]  # g_swap has no trace of its own test


def test_no_tool_that_acts_needs_no_model():
    assert asyncio.run(C.only_what_holds("Game", [], {})) == []
