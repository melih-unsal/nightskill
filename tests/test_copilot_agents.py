"""The copilot beside Codex, Gemini CLI and Cursor. What their events and sessions look like was taken from the real programs (Codex 0.180.0, Gemini CLI 0.74.1,
Cursor 2026.12.29), each talking to a stand-in for the model on the same computer."""

# ruff: noqa: F811 - the fixtures come from test_copilot.py

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from nightskill import copilot as C
from nightskill import copilot_agents as A
from nightskill import copilot_hook as H
from tests.test_copilot import home, project, session  # noqa: F401

PLACE = "src/prices.py:1-3 total of the prices"


def rows(f: Path, *lines: dict) -> Path:
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("\n".join(json.dumps(x) for x in lines))
    return f


def codex_session(home: Path, cwd: str, asked: str = "Fix the price", name: str = "1", more: dict | None = None) -> Path:
    def done(**item) -> dict:
        return {"type": "event_msg", "payload": {"type": "item_completed", "item": item}}

    used = {"type": "token_usage_record", "timestamp": "2027-01-01T10:00:02Z", "payload": {"response_id": "r", "model": "gpt-6.2-sol",
            "usage": {"input_tokens": 1000, "cached_input_tokens": 400, "cache_write_input_tokens": 100, "output_tokens": 10}}}
    return rows(home / "home/.codex/sessions/2027/01/01" / f"rollout-2027-01-01T10-00-00-{name}.jsonl",
                {"type": "session_meta", "payload": {"id": f"codex-{name}", "timestamp": "2027-01-01T10:00:00Z", "cwd": cwd, "source": "exec", **(more or {})}},
                {"type": "turn_context", "payload": {"cwd": cwd, "model": "gpt-6.2-sol"}},
                done(type="UserMessage", content=[{"type": "text", "text": asked}]), used,
                done(type="CommandExecution", command=["/bin/bash", "-lc", "pytest -q"], status="failed", aggregated_output="1 failed", exit_code=1), used,
                done(type="FileChange", changes={f"{cwd}/src/prices.py": {"type": "update"}}, status="completed", stdout="Success"), used,
                done(type="AgentMessage", content=[{"type": "Text", "text": "Done."}]))


def gemini_session(home: Path, cwd: str) -> Path:
    f = home / "home/.gemini/tmp/p/chats/session-2027-01-01T10-00-abcd1234.jsonl"
    f.parent.mkdir(parents=True)
    (f.parent.parent / ".project_root").write_text(cwd)
    tokens = {"input": 1000, "output": 10, "cached": 400, "thoughts": 5, "tool": 0, "total": 1015}
    failed = {"id": "c", "name": "run_shell_command", "args": {"command": "pytest -q"}, "status": "success", "result": [{"functionResponse": {"response": {"output": "Output: 1 failed\nExit Code: 1\n"}}}]}
    edited = {"id": "d", "name": "replace", "args": {"file_path": "src/prices.py", "old_string": "a", "new_string": "b"}, "status": "success", "result": []}
    first = {"id": "2", "type": "gemini", "timestamp": "2027-01-01T10:00:01Z", "content": "", "tokens": tokens, "model": "gemini-3.1-pro-preview"}
    return rows(f, {"sessionId": "abcd1234-full", "kind": "main"},
                {"id": "0", "type": "user", "timestamp": "2027-01-01T10:00:00Z", "content": [{"text": "<session_context>\nThis is the Gemini CLI.</session_context>"}]},
                {"id": "1", "type": "user", "timestamp": "2027-01-01T10:00:00Z", "content": [{"text": "Fix the price"}, {"text": "<hook_context>notes</hook_context>"}]},
                first, first | {"toolCalls": [failed, edited]}, {"$set": {"lastUpdated": "x"}},
                {"id": "3", "type": "gemini", "timestamp": "2027-01-01T10:00:03Z", "content": "Done.", "tokens": tokens, "model": "gemini-3.1-pro-preview"})


def test_a_session_of_each_agent_reads_like_one_of_claude_code(home):
    s = A.read_codex(codex_session(home, "/p"))
    assert (s.agent, s.id, s.cwd, s.asked, s.answer, s.model) == ("codex", "codex-1", "/p", "Fix the price", "Done.", "gpt-6.2-sol")
    assert [(name, given, bad) for name, given, _, bad in s.steps] == [("Bash", {"command": "pytest -q"}, True), ("Edit", {"file_path": "/p/src/prices.py"}, False)]
    assert len(s.calls) == 3 and s.first == 1000 and C.spent(next(iter(s.calls.values())), s.model) == (1010, pytest.approx((500 * 2 + 400 * 0.1 + 100 * 2.5 + 10 * 10) / 1e6))
    s = A.read_gemini(gemini_session(home, "/p"))
    assert (s.agent, s.id, s.cwd, s.asked, s.answer) == ("gemini", "abcd1234-full", "/p", "Fix the price", "Done.")
    assert [(name, bad) for name, _, _, bad in s.steps] == [("Bash", True), ("Edit", False)] and s.steps[1][1]["file_path"] == os.path.join("/p", "src/prices.py")
    assert len(s.calls) == 2 and C.spent(next(iter(s.calls.values())), s.model) == (1015, pytest.approx((600 * 2 + 400 * 0.2 + 15 * 12) / 1e6))


def test_sessions_of_all_agents_are_learned_from_and_only_those_of_claude_code_say_what_to_put_away(home):
    codex_session(home, "/p")
    codex_session(home, "/p", name="2", more={"source": {"subagent": "review"}})  # a helper
    codex_session(home, "/p", name="3", asked="You go ahead of a better model. It will do the request below.")
    gemini_session(home, "/p")
    (claude := home / "claude/projects/p").mkdir(parents=True)
    session(claude, "a", [("Bash", {"command": "ls"}, "x", False)])
    past = C.past()
    assert sorted(x.agent for x in past) == ["claude", "codex", "gemini"]
    assert [x.agent for x in C.of_claude(past)] == ["claude"] and C.unused(past, 2) == {"tools": [], "skills": []}
    got = C.saved({"spans": [{"from": 0, "before": 100, "after": 40}]}, past)
    assert {x["agent"]: x["not_sent"] for x in got["sessions"]} == {"claude": 120, "codex": 0, "gemini": 0}
    assert C.check(past)["sessions"] == 3


@pytest.mark.parametrize("agent", list(A.HOOKS))
def test_off_takes_back_just_the_hook(home, agent):
    f = A._file(agent)
    f.parent.mkdir(parents=True)
    C.on()
    assert A.connected(agent) and not C.settings_file().exists()  # Claude Code is not on this computer
    C.off()
    assert not f.exists()
    event = next(iter(A.HOOKS[agent][1]))
    yours = {"theme": "dark", "hooks": {event: [{"command": "echo mine"}], "other": []}}
    f.write_text(json.dumps(yours))
    C.on()
    C.on()
    assert len(json.loads(f.read_text())["hooks"][event]) == 2
    C.off()
    assert {k: v for k, v in json.loads(f.read_text()).items() if k != "version"} == yours


def test_a_file_that_cannot_be_read_is_left_alone_and_the_others_still_work(home):
    for agent in ("codex", "gemini"):
        A._file(agent).parent.mkdir(parents=True)
    A._file("gemini").write_text('{"a": 1, // mine\n}')
    said: list[str] = []
    C.on(said.append)
    assert A.connected("codex") and A._file("gemini").read_text() == '{"a": 1, // mine\n}'
    assert any("nothing was changed in it" in x for x in said) and [x["on"] for x in C.agents()] == [True, False]


def small_model(folder: Path, agent: str) -> str:
    """A program that answers like the small model of this agent."""
    out = ([{"type": "item.completed", "item": {"type": "agent_message", "text": PLACE}}, {"type": "turn.completed", "usage": {"input_tokens": 1000, "cached_input_tokens": 400, "output_tokens": 10}}]
           if agent == "codex" else [{"response": PLACE, "stats": {"models": {"gemini-3.5-flash-lite": {"tokens": {"prompt": 1000, "cached": 400, "candidates": 10, "thoughts": 0}}}}}])
    f = folder / f"fake-{agent}"
    f.write_text(f"#!{sys.executable}\nimport sys\nsys.stdin.read()\nprint({chr(10).join(map(json.dumps, out))!r})\n")
    f.chmod(0o755)
    return str(f)


def run(state: Path, agent: str, event: dict) -> dict:
    ran = subprocess.run([sys.executable, "-I", "-S", H.__file__, str(state), agent], input=json.dumps(event), capture_output=True, text=True, timeout=30)
    assert ran.returncode == 0 and not ran.stderr
    return json.loads(ran.stdout or "{}")


@pytest.mark.skipif(os.name == "nt", reason="the stand-in for the model is a script with a shebang")
@pytest.mark.parametrize(("agent", "begins", "asks"), [("codex", "SessionStart", "UserPromptSubmit"), ("gemini", "SessionStart", "BeforeAgent"), ("cursor", "sessionStart", "beforeSubmitPrompt")])
def test_each_agent_is_told_the_notes_and_the_place(project, tmp_path, agent, begins, asks):
    (project / "src").mkdir(exist_ok=True)
    (project / "src/prices.py").write_text("def total_of_prices(prices):\n    wrong = sum(prices)\n    return wrong\n")
    subprocess.run(["git", "-C", str(project), "add", "-A"], check=True)
    state = tmp_path / "s" / "state.json"
    state.parent.mkdir()
    ahead = {"ask": "You go ahead of a better model. Say where.", "twin": "You go ahead of a better model. Twice."}
    state.write_text(json.dumps({"settings": "none", "words": {"Agent": "agent"}, "away": {"tools": ["Agent"]}, "find": True, "projects": {str(project): {"told": "Run pytest -q"}},
                                 "ahead": ahead | ({agent: small_model(tmp_path, agent)} if agent != "cursor" else {})}))
    where = {"workspace_roots": [str(project)], "conversation_id": "s1"} if agent == "cursor" else {"cwd": str(project)}

    def text(event: dict) -> str:
        said = run(state, agent, event | where | {"session_id": "s1"})
        return said.get("additional_context", "") if agent == "cursor" else (said.get("hookSpecificOutput") or {}).get("additionalContext", "")

    assert text({"hook_event_name": begins, "source": "startup"}) == "Run pytest -q" and (state.parent / f"heard-{agent}").exists()
    before = "<hook_context>Run pytest -q</hook_context>\n\n" if agent == "gemini" else ""
    larger = {"codex": {"model": "gpt-6.2-sol"}, "cursor": {"model": "gpt-5"}, "gemini": {}}[agent]
    got = text({"hook_event_name": asks, "prompt": before + "the total of prices is wrong, ask an agent", **larger})
    assert "src/prices.py" in got
    if agent != "cursor":
        row = json.loads((state.parent / "ahead.jsonl").read_text())
        assert "wrong = sum(prices)" in got and row["named"] == ["src/prices.py"] and row["tokens"] == 2020 and 0 < row["usd"] < 0.001
    assert json.loads(state.read_text())["away"] == {"tools": ["Agent"]}  # a setting of Claude Code, and this is another agent
    assert text({"hook_event_name": asks, "prompt": before + ahead["ask"] + "\n\nthe total of prices is wrong", **larger}) == ""  # the search of the small model itself


def test_the_small_model_is_not_sent_ahead_of_itself(project, tmp_path):
    state = {"settings": "none", "ahead": {"codex": "/nowhere", "ask": "x"}}
    assert "luna" in H.model_of(state, {"model": "gpt-6-luna"}, "codex")
    assert H.model_of(state, {"transcript_path": None}, "gemini") == ""
    f = rows(tmp_path / "t.jsonl", {"model": "gemini-3.1-pro-preview"}, {"model": "gemini-3.5-flash-lite"})
    assert H.SMALL["gemini"][1] in H.model_of(state, {"transcript_path": str(f)}, "gemini")


def test_codex_keeps_the_login_that_is_in_its_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    assert "--ignore-user-config" in H.agent_command("codex", "codex")
    (tmp_path / "config.toml").write_text('model_provider = "mine"\n')
    command = H.agent_command("codex", "codex")
    assert "--ignore-user-config" not in command and command[command.index("-s") + 1] == "read-only" and A.home("codex") == tmp_path


@pytest.mark.skipif(os.name == "nt", reason="the stand-in for the model is a script with a shebang")
async def test_notes_are_written_without_claude_code(home, tmp_path, monkeypatch):
    from nightskill.models.router import get_router
    from nightskill.watch import Reader

    f = tmp_path / "codex"
    answer = json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": '```json\n{"lines": [{"text": "x", "sessions": [1, 2]}]}\n```'}})
    f.write_text(f"#!{sys.executable}\nimport sys\nassert 'JSON object' in sys.stdin.read()\nprint({answer!r})\n")
    f.chmod(0o755)
    monkeypatch.setattr(type(get_router()), "enabled_providers", lambda self: [])
    monkeypatch.setattr(A, "small", lambda: {"codex": str(f)})
    reader = Reader()
    assert (await reader("Write notes.", "SESSION 1", C.Notes)).lines[0].sessions == [1, 2]
    f.write_text(f"#!{sys.executable}\nprint('no')\n")
    assert await reader("Write notes.", "SESSION 1", C.Notes) is None


def test_what_was_named_is_found_again_by_the_id_of_the_session(home):
    (root := home / "code").mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    codex_session(home, str(root.resolve()))
    past = C.past()
    got = C.outcomes([{"at": time.time(), "session": "codex-1", "named": ["src/prices.py"]}], past)
    assert list(got.values()) == [[True]]
