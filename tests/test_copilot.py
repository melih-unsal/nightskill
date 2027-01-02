"""The copilot: what it takes from sessions, what it writes into the settings of Claude Code, and that it takes back just that."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from nightskill import copilot as C
from nightskill import copilot_find as F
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
    for name in ("HOME", "USERPROFILE"):  # no test sees the other agents of this computer
        monkeypatch.setenv(name, str(tmp_path / "home"))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    monkeypatch.setattr("nightskill.watch.claude_command", lambda: "")  # no test asks a model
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


# Where a request belongs ------------------------------------------------------------------------------------------


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "shop"
    (root / "src").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "src/price.py").write_text("import os\n\n\nclass Basket:\n    def total(self):\n        return 1\n\n    @property\n    def discount_rate(self):\n        # a voucher lowers the price\n        return self.voucher.rate\n\n\ndef unrelated():\n    return os\n")
    (root / "src/mail.ts").write_text("export async function sendInvoice(to: string) {\n  const text = invoiceText(to)\n  return post(text)\n}\n\nconst later = (x: number) => {\n  return x\n}\n")
    (root / "tests/test_price.py").write_text("def test_voucher_discount():\n    assert True\n")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    return root


def test_the_place_of_a_request_is_found_from_its_words(project, tmp_path):
    known, whole = F.index(str(project), str(tmp_path / "kept"))
    assert whole and [u[:3] for u in known["src/price.py"][2]] == [("Basket", 4, 11), ("Basket.total", 5, 6), ("Basket.discount_rate", 8, 11), ("unrelated", 14, 15)]
    assert [u[:3] for u in known["src/mail.ts"][2]] == [("sendInvoice", 1, 5), ("later", 6, 9)]
    said = F.hint("The voucher should not lower `discount_rate` below zero", str(project), str(tmp_path / "kept"))
    assert said.split("\n")[1] == "- src/price.py:8-11 Basket.discount_rate" and "tests/test_price.py" in said and "11\t        return self.voucher.rate" in said
    assert F.hint("commit this please", str(project), str(tmp_path / "kept")) == ""
    (project / "src/cart.py").write_text((project / "src/price.py").read_text())
    said = F.hint("The voucher should not lower the discount", str(project), str(tmp_path / "kept"))
    assert "not sure" in said and "src/price.py:8-11" in said and "src/cart.py:8-11" in said and "self.voucher" not in said  # two places fit: no code of either
    (project / "src/cart.py").unlink()
    (project / "src/price.py").write_text("def rounding():\n    pass\n")  # what changed is read again
    assert [u[0] for u in F.index(str(project), str(tmp_path / "kept"))[0]["src/price.py"][2]] == ["rounding"]


def test_what_the_small_model_says_is_shown_with_the_code_of_the_project_only(project):
    (project.parent / "other.py").write_text("private = 1\n")
    said = F.brief(*F.agreed(["The cause is the rate\n1. src/price.py:8-11 change this\n../other.py:1-1 outside\nsrc/none.py:1-2 no such file"], str(project)), str(project))
    assert "9\t    def discount_rate(self):" in said and not any(x in said for x in ("private = 1", "cause", "change this"))
    assert F.brief(*F.agreed(["I do not know"], str(project)), str(project)) == "" == F.brief(*F.agreed(["", ""], str(project)), str(project))


def test_code_goes_along_only_for_a_place_that_both_searches_name(project):
    both = F.brief(*F.agreed(["src/price.py:8-11 rate\nsrc/mail.ts:1-4 sends", "src/price.py:9-11 the rate\nsrc/price.py:14-15 other"], str(project)), str(project))
    code, _, names = both.partition("Less certain")
    assert "def discount_rate" in code and "sendInvoice" not in code and "unrelated" not in code
    assert names.split("\n")[1:] == ["- src/mail.ts:1-4 sendInvoice", "- src/price.py:14-15 unrelated"]
    apart = F.brief(*F.agreed(["src/price.py:8-11 rate", "src/mail.ts:1-4 sends"], str(project)), str(project))  # no two agree: no code at all
    assert apart.startswith("Less certain") and "def discount_rate" not in apart
    assert "def discount_rate" in F.brief(*F.agreed(["src/price.py:8-11 rate", ""], str(project)), str(project))  # one did not come back


def asks(state: Path, project: Path, prompt: str, session: str = "s1", **more: str) -> str:
    event = {"hook_event_name": "UserPromptSubmit", "session_id": session, "cwd": str(project / "src"), "prompt": prompt, **more}
    ran = subprocess.run([sys.executable, "-I", "-S", H.__file__, str(state)], input=json.dumps(event), capture_output=True, text=True, timeout=60, env={"PATH": "/usr/bin:/bin"} if sys.platform != "win32" else None)
    assert ran.returncode == 0 and not ran.stderr
    return json.loads(ran.stdout)["hookSpecificOutput"]["additionalContext"] if ran.stdout else ""


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in for claude is a script")
def test_the_hook_sends_the_small_model_ahead_of_a_larger_one_only(project, tmp_path):
    claude, settings = tmp_path / "claude", tmp_path / "settings.json"
    answer = {"result": "src/price.py:8-11 the rate", "total_cost_usd": 0.002, "modelUsage": {"h": {"inputTokens": 5, "outputTokens": 7}}}
    claude.write_text(f"#!{sys.executable}\nimport json, sys\njson.dump([sys.argv[1:], sys.stdin.read()], open({str(tmp_path / 'asked.json')!r}, 'w'))\nprint({json.dumps(answer)!r})\n")
    claude.chmod(0o755)
    settings.write_text('{"model": "haiku"}')
    (tmp_path / "state").mkdir()
    state = tmp_path / "state/state.json"
    state.write_text(json.dumps({"settings": str(settings), "words": {}, "away": {}, "find": True, "ahead": {"claude": str(claude), "ask": "Go ahead."}}))
    ask = "The voucher should not lower `discount_rate` below zero"
    assert asks(state, project, ask).startswith("Found in this project") and not (tmp_path / "asked.json").exists()
    assert asks(state, project, ask) == ""  # once for a place in a session
    settings.write_text('{"model": "opus"}')  # it is cheaper without
    assert asks(state, project, ask, "s1b").startswith("Found in this project") and not (tmp_path / "asked.json").exists()
    settings.write_text('{"model": "sonnet"}')
    said = asks(state, project, ask, "s2")
    args, text = json.loads((tmp_path / "asked.json").read_text())
    assert said.startswith("Places in the code") and "def discount_rate" in said and text.startswith("Go ahead.\n\n" + ask)
    assert args[args.index("--tools") + 1] == "Read,Grep,Glob" and "disableAllHooks" in args[-1] and "haiku" in args
    row = json.loads((tmp_path / "state/ahead.jsonl").read_text())
    assert row["usd"] == 0.002 and row["tokens"] == 12
    twin = json.loads(state.read_text())
    state.write_text(json.dumps({**twin, "ahead": {**twin["ahead"], "twin": "Look beside it."}}))
    asked = f"open({str(tmp_path / 'asked')!r} + str('Look beside' in text), 'w').write(text)"
    claude.write_text(f"#!{sys.executable}\nimport sys\ntext = sys.stdin.read()\n{asked}\nprint({json.dumps(answer)!r})\n")
    assert asks(state, project, ask, "s2b").startswith("Places in the code")
    assert "Basket.total 5-6" in (tmp_path / "askedTrue").read_text() and "What is in these" not in (tmp_path / "askedFalse").read_text()
    row = json.loads((tmp_path / "state/ahead.jsonl").read_text().split("\n")[1])
    assert row["usd"] == 0.004 and row["tokens"] == 24 and row["named"] == ["src/price.py"]
    state.write_text(json.dumps({**json.loads(state.read_text()), "quiet": [H.root_of(str(project))]}))
    assert asks(state, project, ask, "s2c") == "Less certain, so only where they are (nightskill):\n- src/price.py:8-11 Basket, Basket.discount_rate"
    past = tmp_path / "past.jsonl"
    past.write_text('{"message": {"model":"claude-haiku-5-5"}}\n')  # what answers in this session says more than the settings
    assert asks(state, project, ask, "s3", transcript_path=str(past)).startswith("Found in this project")
    settings.write_text("{}")  # the default of the plan: the session before says which model that is
    (tmp_path / "before").mkdir()
    (tmp_path / "before/a.jsonl").write_text('{"message": {"model":"claude-opus-5-6"}}\n')
    first = {"transcript_path": str(tmp_path / "before/b.jsonl")}
    assert asks(state, project, ask, "s3b", **first).startswith("Found in this project")
    (tmp_path / "before/a.jsonl").write_text('{"message": {"model":"claude-sonnet-5-6"}}\n')
    assert asks(state, project, ask, "s3c", **first).startswith("Less certain")
    claude.write_text("#!/bin/sh\nexit 1\n")
    assert asks(state, project, ask, "s4").startswith("Found in this project")
    assert asks(state, project, "/compact the voucher discount rate price", "s5") == ""


def test_the_small_model_can_be_kept_from_going_ahead(home, monkeypatch):
    monkeypatch.setattr("nightskill.watch.claude_command", lambda: "/usr/bin/claude")
    C.on()
    assert C.state()["ahead"]["claude"] == "/usr/bin/claude" and C.status()["ahead"] == {"on": True, "times": 0, "usd": 0, "seconds": 0}
    assert C._settings()["hooks"]["UserPromptSubmit"][0]["hooks"][0]["timeout"] > H.AHEAD
    C.do({"what": "no-ahead"})
    C.on()
    assert not C.status()["ahead"]["on"]
    (C.folder() / "ahead.jsonl").write_text(json.dumps({"at": time.time(), "usd": 0.002, "seconds": 9.0, "tokens": 5}) + "\nbroken\n")
    C.do({"what": "ahead"})
    assert C.status()["ahead"] == {"on": True, "times": 1, "usd": 0.002, "seconds": 9.0}


def test_earlier_changes_lead_to_the_place(project, tmp_path):
    """A function that says nothing of the words of a request is found from a commit that used them."""
    def git(*a: str) -> None:
        subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@example.com", *a], cwd=project, check=True, capture_output=True)

    (project / "src/zeta.py").write_text("def quux(a):\n    b = a\n    return b\n\n\ndef other(a):\n    return a\n")
    git("add", "-A")
    git("commit", "-qm", "start")
    (project / "src/zeta.py").write_text("def quux(a):\n    b = a or 0\n    return b\n\n\ndef other(a):\n    return a\n")
    git("commit", "-qam", "Invoices of a tenant without a currency")
    F.remember(str(project), str(tmp_path / "state"))
    past = F.earlier(str(project), str(tmp_path / "state"))
    assert (("src/zeta.py", "quux") in past[0][1]) and past[0][2] == ["src/zeta.py"]
    unit, file, _ = F.recall({"invoice", "tenant", "currency"}, past)
    assert max(unit, key=unit.get) == ("src/zeta.py", "quux") and file["src/zeta.py"] > 0
    known, _ = F.index(str(project), str(tmp_path / "state"))
    asked = "The tenant currency is lost when a return has no value"
    assert F.rank(asked, known, past)[0][2] == "quux" or F.rank(asked, known, past)[1][2] == "quux"


def test_what_the_person_had_to_correct_becomes_a_note_from_one_session(tmp_path):
    f = session(tmp_path, "a", [("Edit", {"file_path": "/p/a.py"}, "ok", False)])
    lines = f.read_text().splitlines()
    said = [{"type": "assistant", "message": {"id": "z", "model": "claude-opus-5-6", "content": [{"type": "text", "text": "Done."}], "usage": {}}},
            {"type": "user", "message": {"content": "No, every change needs a line in CHANGES.rst"}}, {"type": "user", "message": {"content": "<command-name>/clear</command-name>"}}]
    f.write_text("\n".join([*lines, *map(json.dumps, said)]) + "\n")
    a, b = C.read(f), C.read(session(tmp_path, "b", [("Edit", {"file_path": "/p/b.py"}, "ok", False)]))
    assert a.later == ["No, every change needs a line in CHANGES.rst"] and "The person said later: No, every change" in C.digest([a])
    line = {"text": "Each change gets a line in CHANGES.rst", "sessions": [1]}
    assert C.proven(C.Notes(lines=[C.Line(**line, corrected=True)]), [a]) == ["Each change gets a line in CHANGES.rst"]
    assert C.proven(C.Notes(lines=[C.Line(**line)]), [a]) == C.proven(C.Notes(lines=[C.Line(**line, corrected=True)]), [b]) == []


def test_your_own_number_comes_from_the_sessions_alone(tmp_path):
    steps = [("Grep", {"pattern": "x"}, "a.py", False), ("Bash", {"command": "cd /p && grep -rn x ."}, "", False), ("Edit", {"file_path": "/p/a.py"}, "ok", False), ("Bash", {"command": "pytest"}, "1 passed", False)]
    got = C.check([s := C.read(session(tmp_path, "a", steps))], (24_000, 12_000))
    assert got["sessions"] == 1 and got["requests"] == len(s.calls) and got["searching"] == 0.5 and "Workflow" in got["tools"]
    assert got["tool_tokens"] == 12_000 * len(s.calls) and got["could"] == got["tool_usd"] + got["cache_usd"]
    assert C.check([], None)["usd"] == 0


def test_the_page_says_how_many_earlier_changes_are_remembered(tmp_path, monkeypatch):
    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    root = tmp_path / "shop"
    F.keep_asked(str(root), str(C.folder()), [("Round the price up", ["price.py"]), ("Say hi", [])])
    C._save({"on": True, "projects": {str(root): {"notes": [], "sessions": ["a", "b"]}}})
    assert [(p["name"], p["remembers"]) for p in C.status()["projects"]] == [("shop", 1)]


def test_a_file_that_a_command_changed_counts_as_changed(project):
    (project / "src/note.py").write_text("")
    root = str(project)
    price, note = os.path.realpath(project / "src/price.py"), os.path.realpath(project / "src/note.py")
    assert C.written("sed -i 's/a/b/' src/price.py && cat src/note.py", root) == {price}
    assert C.written("cd src && python3 - <<'E'\np='note.py'\nopen(p, 'w').write('x')\nE", root) == {note}
    assert C.written("sed -n 1,20p src/price.py; grep -rn total src/note.py", root) == set()


def test_the_copilot_keeps_quiet_in_a_project_where_it_was_wrong(project, tmp_path, monkeypatch):
    """What was named is compared with what was changed. Code goes along again when the places are right again."""
    sessions = []
    for n in range(12):
        sessions.append(C.read(session(tmp_path, f"s{n}", [("Edit", {"file_path": str(project / "src/price.py")}, "ok", False)], cwd=str(project))))
    root = H.root_of(str(project))
    wrong = [{"session": f"s{n}", "named": ["src/mail.ts"]} for n in range(8)]
    right = [{"session": f"s{n}", "named": ["src/price.py", "src/mail.ts"]} for n in range(8)]
    assert C.outcomes(wrong, sessions) == {root: [False] * 8} and C.unsure([False] * 8) and not C.unsure([False] * 7)
    assert not C.unsure(C.outcomes(wrong + right, sessions)[root])
    monkeypatch.setattr(C, "past", lambda days=0: sessions)
    monkeypatch.setattr(C, "went", lambda days=0: [{"at": 0, "usd": 0, "seconds": 1, **x} for x in right + wrong[:2]])
    assert C.status()["right"] == {"of": 10, "times": 8}
    assert C.outcomes([{"session": "s1", "named": []}, {"session": "gone", "named": ["a.py"]}], sessions) == {}
