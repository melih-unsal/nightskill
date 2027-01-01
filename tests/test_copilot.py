"""The copilot: what it takes from sessions, what it writes into the settings of Claude Code, and that it takes back just that."""

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from nightskill import copilot as C
from nightskill import copilot_hook as H


def session(tmp_path: Path, name: str, steps: list[tuple[str, dict, str, bool]], asked: str = "Fix the parser", cwd: str = "/p", skills: str = "- verify: Use it\n- my:own: Mine") -> Path:
    rows = [{"type": "attachment", "attachment": {"type": "skill_listing", "content": skills}},
            {"type": "user", "cwd": cwd, "timestamp": "2027-01-01T10:00:00Z", "message": {"role": "user", "content": asked}}]
    for n, (tool, given, said, bad) in enumerate(steps):
        rows.append({"type": "assistant", "cwd": cwd, "message": {"id": f"m{n}", "model": "claude-haiku-5-5", "usage": {"input_tokens": 2, "cache_read_input_tokens": 20000 + n, "cache_creation_input_tokens": 10, "output_tokens": 5},
                     "content": [{"type": "tool_use", "id": f"t{n}", "name": tool, "input": given}]}})
        rows.append({"type": "user", "cwd": cwd, "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"t{n}", "content": said, "is_error": bad}]}})
    rows.append({"type": "assistant", "cwd": cwd, "message": {"id": "end", "model": "claude-haiku-5-5", "usage": {"input_tokens": 2, "output_tokens": 5}, "content": [{"type": "text", "text": "Done."}]}})
    f = tmp_path / f"{name}.jsonl"
    f.write_text("\n".join(json.dumps(r) for r in rows))
    return f


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    return tmp_path


def test_a_session_says_what_was_used(tmp_path):
    s = C.read(session(tmp_path, "a", [("Bash", {"command": "ls"}, "x", False), ("Task", {"prompt": "look"}, "y", False), ("Skill", {"skill": "verify"}, "z", False)]))
    assert [x[0] for x in s.steps] == ["Bash", "Agent", "Skill"] and s.skills == {"verify"} and s.offered == {"verify", "my:own"}
    assert s.first == 20012 and len(s.calls) == 4 and s.asked == "Fix the parser" and s.answer == "Done."


def test_only_what_nobody_used_is_put_away_and_only_after_enough_sessions(tmp_path):
    used = C.read(session(tmp_path, "a", [("Agent", {}, "", False), ("Skill", {"skill": "verify"}, "", False)]))
    other = C.read(session(tmp_path, "b", [("Bash", {"command": "ls"}, "", False)]))
    assert C.unused([used, other]) == {"tools": [], "skills": []}
    got = C.unused([used] + [other] * 9)
    assert "Agent" not in got["tools"] and "Workflow" in got["tools"] and got["skills"] == ["my:own"]
    assert not {"Bash", "Read", "Edit", "Write", "ToolSearch", "WebFetch", "AskUserQuestion"} & set(got["tools"])


def test_off_takes_back_just_what_was_added(home):
    f = home / "claude" / "settings.json"
    f.parent.mkdir()
    yours = {"model": "opus", "permissions": {"allow": ["Monitor", "Bash(ls:*)"], "deny": ["Workflow"]}, "skillOverrides": {"verify": "off"},
             "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "echo mine"}]}]}}
    f.write_text(json.dumps(yours))
    C.on()
    assert len(json.loads(f.read_text())["hooks"]["SessionStart"]) == 2
    C.on()
    assert len(json.loads(f.read_text())["hooks"]["SessionStart"]) == 2
    now, added = C.put_in(json.loads(f.read_text()), {"tools": ["Agent", "Workflow", "Monitor"], "skills": ["verify", "other"]}, hooks=False)
    assert added == {"tools": ["Agent"], "skills": ["other"]}
    f.write_text(json.dumps(now))
    C._save(C.state() | {"away": added})
    assert C.off() and json.loads(f.read_text()) == yours


def test_settings_that_cannot_be_read_are_left_alone(home):
    f = home / "claude" / "settings.json"
    f.parent.mkdir()
    f.write_text("{ not json")
    with pytest.raises(C.CopilotError):
        C.on()
    assert f.read_text() == "{ not json"


def test_nothing_is_put_away_when_a_try_sends_more(home, tmp_path, monkeypatch):
    sessions = [C.read(session(tmp_path, "b", [("Bash", {"command": "ls"}, "", False)]))] * 10
    C.on()
    monkeypatch.setattr(C, "first_request", lambda extra, model="haiku": 20000 if not extra else 24000)
    assert not C.put_away(sessions) and not C.state()["away"]["tools"]
    monkeypatch.setattr(C, "first_request", lambda extra, model="haiku": 20000 if not extra else 9000)
    assert C.put_away(sessions) and C.state()["after"] == 9000
    got = json.loads((home / "claude" / "settings.json").read_text())
    assert "Agent" in got["permissions"]["deny"] and got["skillOverrides"] == {"verify": "name-only", "my:own": "name-only"}


def event(home: Path, **what) -> str:
    ran = subprocess.run([sys.executable, "-I", "-S", H.__file__, str(C.state_file())], input=json.dumps(what), capture_output=True, text=True, timeout=20)
    assert ran.returncode == 0 and not ran.stderr
    return ran.stdout


def test_a_tool_comes_back_when_a_request_asks_for_it(home):
    C.on()
    now, added = C.put_in(C._settings(), {"tools": ["Agent", "Workflow"], "skills": []}, hooks=False)
    C.settings_file().write_text(json.dumps(now))
    C._save(C.state() | {"away": added})
    event(home, hook_event_name="UserPromptSubmit", prompt="Fix the parser")
    assert C.state()["away"]["tools"] == ["Agent", "Workflow"]
    event(home, hook_event_name="UserPromptSubmit", prompt="Look at the three folders with subagents")
    assert C.state()["away"]["tools"] == ["Workflow"] and C.state()["kept"] == ["Agent"] and C._settings()["permissions"]["deny"] == ["Workflow"]


def test_a_session_is_told_what_is_known_of_its_project(home, tmp_path):
    p = tmp_path / "project"
    (p / ".git").mkdir(parents=True)
    (p / "src").mkdir()
    C.on()
    C._save(C.state() | {"projects": {str(p.resolve()): {"told": "Tests: pytest -q"}}})
    said = json.loads(event(home, hook_event_name="SessionStart", source="startup", cwd=str(p / "src")))
    assert said["hookSpecificOutput"] == {"hookEventName": "SessionStart", "additionalContext": "Tests: pytest -q"}
    assert event(home, hook_event_name="SessionStart", source="resume", cwd=str(p)) == ""
    assert event(home, hook_event_name="SessionStart", source="startup", cwd=str(tmp_path)) == ""
    C.state_file().write_text("broken")
    assert event(home, hook_event_name="SessionStart", source="startup", cwd=str(p)) == ""


def test_a_worktree_is_the_same_project(tmp_path):
    p = tmp_path / "project"
    (p / ".git" / "worktrees" / "w").mkdir(parents=True)
    w = tmp_path / "w"
    w.mkdir()
    (w / ".git").write_text(f"gitdir: {p}/.git/worktrees/w\n")
    assert H.root_of(str(w)) == str(p.resolve())


def test_a_note_needs_proof(tmp_path):
    a = C.read(session(tmp_path, "a", [("Bash", {"command": "cd x && pytest -q tests/a.py"}, "ok", False), ("Bash", {"command": "make test"}, "no make", True)]))
    notes = C.Notes(lines=[C.Line(text="Run tests quickly", command="pytest -q", sessions=[1]), C.Line(text="Run make", command="make test", sessions=[1]),
                           C.Line(text="The parser is in two files", sessions=[1]), C.Line(text="The docs are made from the code", sessions=[1, 2])])
    assert C.proven(notes, [a, a]) == ["Run tests quickly: `pytest -q`", "The docs are made from the code"]


def test_only_what_was_not_sent_is_counted(tmp_path):
    s = C.read(session(tmp_path, "a", [("Bash", {"command": "ls"}, "x", False)] * 3))
    began = C.at(s.started)
    span = {"from": began - 5, "before": 20000, "after": 11000}
    got = C.saved({"on": True, "spans": [span]}, [s])
    assert got["not_sent"] == 9000 * 4 and got["usd_not_sent"] == round(36000 * 0.01 / 1e6, 6) and got["sessions"][0]["requests"] == 4
    assert C.saved({"on": True, "spans": [span | {"to": began - 1}]}, [s])["not_sent"] == 0
    assert C.saved({"on": True, "spans": [span | {"from": began + 1}]}, [s])["not_sent"] == 0


def test_prices_of_a_request():
    u = {"input_tokens": 1000, "output_tokens": 1000, "cache_read_input_tokens": 1000, "cache_creation_input_tokens": 2000, "cache_creation": {"ephemeral_1h_input_tokens": 1000}}
    assert C.spent(u, "claude-sonnet-5-6") == (5000, pytest.approx((2000 + 10000 + 100 + 2500 + 4000) / 1e6))
    assert C.spent(u, "someone-else") == (5000, 0.0)


def test_a_note_never_holds_a_secret(tmp_path):
    cmd = "API_KEY=abc123 pytest -q"
    a = C.read(session(tmp_path, "a", [("Bash", {"command": cmd}, "ok", False)]))
    assert C.proven(C.Notes(lines=[C.Line(text="Run the tests", command=cmd, sessions=[1])]), [a]) == []


def test_a_wrong_note_is_gone_and_stays_away(home):
    C.on()
    C._save(C.state() | {"projects": {"/p": {"notes": ["a", "b"], "told": "a b", "sessions": []}}})
    assert C.forget("/p", "a") and not C.forget("/p", "a") and not C.forget("/q", "b")
    p = C.state()["projects"]["/p"]
    assert p["notes"] == ["b"] and p["wrong"] == ["a"] and "- b" in p["told"] and "- a" not in p["told"]


def test_one_process_learns_at_a_time(home):
    with C.alone() as a, C.alone() as b:
        assert a and not b
    with C.alone() as again:
        assert again


def test_the_hook_of_the_app(home, monkeypatch, capsys):
    import io

    from nightskill.studio.__main__ import main

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("NIGHTSKILL_STUDIO_COMMAND", json.dumps(["/opt/night skill/engine", "mcp"]))
    C.on()
    command = C._settings()["hooks"]["SessionStart"][0]["hooks"][0]["command"]
    assert command == f'"/opt/night skill/engine" copilot-hook {C.state_file()}'
    C.on()
    assert len(C._settings()["hooks"]["SessionStart"]) == 1
    C._save(C.state() | {"projects": {str(home.resolve()): {"told": "Tests: pytest -q"}}})
    monkeypatch.setattr(sys, "argv", ["engine", "copilot-hook", str(C.state_file())])
    monkeypatch.setattr(sys, "stdin", type("In", (), {"buffer": io.BytesIO(json.dumps({"hook_event_name": "SessionStart", "source": "startup", "cwd": str(home)}).encode())})())
    main()
    assert "pytest -q" in capsys.readouterr().out
    assert C.off() and C._settings() == {}


def test_the_page_is_for_this_computer_only(home):
    import threading
    import urllib.error
    import urllib.request

    C.on()
    C._save(C.state() | {"projects": {"/p": {"notes": ["a"], "told": "", "sessions": []}}})
    server, address = C.page()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    none = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def get(url: str, data: bytes | None = None, **headers: str) -> bytes:
        return none.open(urllib.request.Request(url, data, headers), timeout=10).read()

    try:
        assert b"nightskill copilot" in get(address) and json.loads(get(address + "status"))["on"] is True
        for url, more in ((address.rsplit("/", 2)[0] + "/status", {}), (address + "status", {"Host": "evil.example"})):
            with pytest.raises(urllib.error.HTTPError):
                get(url, **more)
        with pytest.raises(urllib.error.HTTPError):  # a form of another page cannot send JSON
            get(address + "do", b'{"what": "off"}', **{"Content-Type": "text/plain"})
        get(address + "do", b'{"what": "forget", "project": "/p", "note": "a"}', **{"Content-Type": "application/json"})
        assert C.state()["projects"]["/p"]["notes"] == [] and C.state()["on"]
    finally:
        server.shutdown()
        server.server_close()


def test_a_session_that_begins_has_the_earlier_ones_looked_at(home):
    mark = home / "learned.txt"
    C.on()
    C._save(C.state() | {"learn": [sys.executable, "-c", f"open({str(mark)!r}, 'a').write('x')"]})
    for _ in range(2):
        event(home, hook_event_name="SessionStart", source="startup", cwd=str(home))
    for _ in range(100):
        if mark.exists() and mark.read_text():
            break
        time.sleep(0.05)
    time.sleep(0.2)
    assert mark.read_text() == "x"


async def test_learning_writes_the_notes_of_a_project_and_stops_at_its_budget(home, monkeypatch):
    p = home / "project"
    (p / ".git").mkdir(parents=True)
    folder = home / "claude" / "projects" / "x"
    folder.mkdir(parents=True)
    C.on()
    for n in range(2):
        session(folder, f"s{n}", [("Bash", {"command": "pytest -q"}, "ok", False)], cwd=str(p))

    class Reader:
        spent = type("S", (), {"usd": 0.0})()

        async def __call__(self, system, text, form):
            self.spent.usd += 0.2
            assert "pytest -q" in text and "{" not in system
            return C.Notes(lines=[C.Line(text="Tests", command="pytest -q", sessions=[1])])

    await C.update(Reader())
    got = C.state()["projects"][str(p.resolve())]
    assert got["notes"] == ["Tests: `pytest -q`"] and got["usd"] == 0.2 and "pytest -q" in got["told"]
    said: list[str] = []
    for n in range(2, 7):
        session(folder, f"s{n}", [("Bash", {"command": "pytest -q"}, "ok", False)], cwd=str(p))
    C._save(C.state() | {"spent": [[time.time(), 0.3]]})
    await C.update(Reader(), said.append)
    assert "spent" in said[-1] and len(C.state()["projects"][str(p.resolve())]["sessions"]) == 2


def test_lines_with_a_key_are_not_given_to_the_model(tmp_path):
    session(tmp_path, "k", [("Bash", {"command": "cat .env"}, "NAME=shop\nAPI_KEY=abc123\nPORT=1", False), ("Bash", {"command": "curl -H 'Authorization: Bearer abcdefgh123' x"}, "ok", False)])
    text = C.digest([C.read(next(tmp_path.glob("*.jsonl")))])
    assert "PORT=1" in text and "abc123" not in text and "abcdefgh123" not in text and "left out" in text


def talk(tmp_path: Path, name: str, start: str, pause: int, requests: int = 10) -> Path:
    """A session with a pause of so many seconds between its requests, written to the cache for an hour."""
    began, rows, size = C.at(start), [{"type": "user", "cwd": "/p", "timestamp": start, "message": {"role": "user", "content": "Fix it"}}], 20000
    for n in range(requests):
        when = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(began + n * pause))
        rows.append({"type": "assistant", "timestamp": when, "message": {"id": f"m{n}", "model": "claude-haiku-5-5", "content": [], "usage": {
            "input_tokens": 0, "output_tokens": 5, "cache_read_input_tokens": size if n else 0, "cache_creation_input_tokens": 1000 if n else size, "cache_creation": {"ephemeral_1h_input_tokens": 1000 if n else size}}}})
        size += 1000 if n else 0
    f = tmp_path / f"{name}.jsonl"
    f.write_text("\n".join(json.dumps(r) for r in rows))
    return f


def test_the_cache_is_kept_for_as_long_as_it_pays_off(home):
    C.on()
    fast = [C.read(talk(home, f"fast{n}", f"2027-01-{n + 1:02}T10:00:00Z", 20)) for n in range(10)]
    slow = [C.read(talk(home, f"slow{n}", f"2027-01-{n + 1:02}T10:00:00Z", 900)) for n in range(10)]
    # 20,000 and nine times 1,000 written, and the rest read
    read = sum(20000 + 1000 * n for n in range(9)) * 0.01
    assert C.cached(fast[:1], "1h") == pytest.approx((29000 * 0.2 + read) / 1e6) and C.cached(fast[:1], "5m") == pytest.approx((29000 * 0.125 + read) / 1e6)
    C.set_cache(fast[:9])
    assert "promptCacheTtl" not in C._settings()
    C.set_cache(slow)  # an hour is what they have, and it is right
    assert "promptCacheTtl" not in C._settings()
    C.set_cache(fast)
    assert C._settings()["promptCacheTtl"] == "5m" and C.state()["cache_less"] > 0.2
    C.set_cache(slow)  # the days changed
    assert C._settings()["promptCacheTtl"] == "1h"
    C.off()
    assert C._settings() == {}
    C.settings_file().write_text('{"promptCacheTtl": "1h"}')
    C.on()
    C.set_cache(fast)
    assert C._settings()["promptCacheTtl"] == "1h"
    C.off()
    assert C._settings() == {"promptCacheTtl": "1h"}
