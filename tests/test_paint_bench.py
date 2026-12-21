"""The paint race of scripts/bench/gimp.py: Claude Code's stream read into numbers, the rule check, the screen server."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BENCH = Path(__file__).resolve().parents[1] / "scripts" / "bench"
sys.path.insert(0, str(BENCH))
gimp = pytest.importorskip("gimp")
screen = pytest.importorskip("screen_mcp")


def test_both_arms_get_the_same_claude_code_settings_but_their_own_server(tmp_path):
    a, c = gimp.claude_args("A", tmp_path / "a.json"), gimp.claude_args("C", tmp_path / "c.json")
    assert a[a.index("--model") + 1] == c[c.index("--model") + 1]
    assert a[a.index("--allowedTools") + 1] == "mcp__gimp" and c[c.index("--allowedTools") + 1] == "mcp__screen"
    for args in (a, c):
        assert args[args.index("--tools") + 1] == "" and "--strict-mcp-config" in args
        assert {"Bash", "Write", "Edit", "WebFetch", "WebSearch"} <= set(args)
    assert gimp.mcp_config("C", ":90", 0, tmp_path)["mcpServers"]["screen"]["env"] == {"SCREEN_DISPLAY": ":90"}
    assert "NIGHTSKILL_SANDBOX_URL" in gimp.mcp_config("A", "", 7600, tmp_path)["mcpServers"]["gimp"]["env"]


def test_the_stream_counts_model_calls_once_and_every_tool_call():
    events = []
    s = gimp.Stream("C", lambda kind, d: events.append(kind))
    usage = {"input_tokens": 10, "output_tokens": 100, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
    msg = {"id": "m1", "usage": usage, "content": [{"type": "tool_use", "id": "t1", "name": "mcp__screen__key",
                                                     "input": {"text": "ctrl+v"}}]}
    s.line({"type": "assistant", "message": msg})
    s.line({"type": "assistant", "message": {**msg, "content": [{"type": "tool_use", "id": "t2",
                                                                  "name": "mcp__screen__screenshot", "input": {}}]}})
    s.line({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "OK"}]}})
    s.line({"type": "result", "subtype": "success", "num_turns": 3, "total_cost_usd": 0.5, "result": "done"})
    n = s.numbers()
    assert (n["model_calls"], n["tool_calls"], n["turns"], n["cost"]) == (1, 2, 3, 0.5)
    assert events == ["model", "call", "call", "result"]
    assert gimp.violations("C", s.calls, set(), {}) == ["pressed ctrl+v"]


def test_a_forbidden_window_or_tool_makes_a_run_invalid():
    assert gimp.violations("A", [{"name": "gimp_2_10_apply_blur", "input": {}}], {"Gaussian Blur"},
                           {"gimp_2_10_apply_blur": "uses the Filters menu"}) == \
        ["window 'Gaussian Blur' opened", "called gimp_2_10_apply_blur (uses the Filters menu)"]
    assert gimp.violations("A", [{"name": "gimp_2_10_paint", "input": {"points": "1,2 3,4"}}],
                           {"Export Image as PNG"}, {}) == []


def test_one_hour_cache_writes_cost_twice_the_input():
    u = {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 1_000_000,
         "cache_creation": {"ephemeral_1h_input_tokens": 1_000_000}}
    price = gimp.bench.PRICES.get(gimp.bench.MODEL, gimp.bench.PRICE)["input"]
    assert gimp.usage_cost(u) == pytest.approx(2 * price)


def test_the_screen_server_names_keys_as_xdotool_does():
    assert screen.keysym("ctrl+Enter") == "ctrl+Return"
    assert screen.keysym("shift+ctrl+e") == "shift+ctrl+e"
    assert screen.keysym("esc") == "Escape"
