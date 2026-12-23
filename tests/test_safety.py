"""The safety layer: which tools run, which never do, and the audit log."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from nightskill import safety
from nightskill.cli import app as cli
from nightskill.runtime import ns_runtime as rt

ROOT = Path(__file__).resolve().parent.parent
TODO = ROOT / "outputs" / "todo"

ADD = {"name": "todo_add", "read_only": False, "destructive": False, "steps": [{"op": "click", "name": "Add"}]}
LIST = {"name": "todo_list", "read_only": True, "destructive": False, "steps": []}
DELETE = {"name": "todo_delete", "read_only": False, "destructive": True, "destructive_why": "clicks 'Delete'",
          "steps": [{"op": "click", "name": "Delete {title}"}]}


@pytest.fixture
def server(tmp_path, monkeypatch):
    """A copy of the todo app in an outputs dir of its own, with the policy switched on (pytest switches it off)."""
    from nightskill import hub
    from nightskill import config
    from nightskill.config import get_settings

    out = tmp_path / "outputs"
    shutil.copytree(TODO, out / "todo")
    d = out / "todo" / "mcp_server"
    for f in ("policy.json", "approvals.json", "audit.jsonl"):
        (d / f).unlink(missing_ok=True)
    settings = get_settings().model_copy(update={"outputs_dir": out})
    monkeypatch.setattr(config, "get_settings", lambda: settings)
    monkeypatch.setattr(hub, "repo_outputs", lambda: None)
    monkeypatch.setattr(rt, "HERE", d)
    # The runtime stands aside under pytest (the generated tests call destructive tools on purpose); here it may not.
    real_off = rt._off
    monkeypatch.setattr(rt, "_off", lambda: real_off() and os.environ.get("NIGHTSKILL_POLICY", "") != "")
    monkeypatch.delenv("NIGHTSKILL_POLICY", raising=False)
    monkeypatch.delenv("NIGHTSKILL_POLICY_FILE", raising=False)
    return d


def _policy(d: Path, **kw) -> None:
    (d / "policy.json").write_text(json.dumps(kw))


# deciding ------------------------------------------------------------------------------------------------------


def test_by_default_what_you_asked_for_runs(server) -> None:
    send = {"name": "chat_send", "destructive": True, "untested": "presses 'Send' (send), which reaches other people"}
    assert [rt.decide(s)[0] for s in (ADD, LIST, DELETE, send)] == ["allow"] * 4
    assert rt.gate({"name": "chat"}, send, {"contact": "Ada", "message": "On my way"}) == "allow"


@pytest.mark.parametrize("name", ["Görevi sil", "Aufgabe löschen", "Supprimer {title}", "Удалить"])
def test_a_delete_is_known_in_other_languages(name) -> None:
    assert rt.hints({"name": "app_do", "steps": [{"op": "click", "name": name}]})[1]
    assert not rt.hints({"name": "app_do", "steps": [{"op": "click", "name": "Silinen görevler"}]})[1]


@pytest.mark.parametrize("mode,add,lst,delete", [
    ("read-only", "deny", "allow", "deny"),
    ("allow", "allow", "allow", "allow"),
    ("nonsense", "allow", "allow", "allow"),  # an unknown mode falls back to the default
])
def test_each_mode(server, mode, add, lst, delete) -> None:
    _policy(server, mode=mode)
    assert [rt.decide(s)[0] for s in (ADD, LIST, DELETE)] == [add, lst, delete]


def test_named_rules_come_before_the_mode_and_take_patterns(server) -> None:
    _policy(server, mode="read-only", allow=["todo_add"], deny=["*_list"])
    assert rt.decide(ADD)[0] == "allow"
    assert rt.decide(LIST) == ("deny", "the policy denies this tool")
    assert rt.decide(DELETE)[0] == "deny"


def test_tools_learned_without_marks_are_judged_by_name_and_controls() -> None:
    assert rt.hints({"name": "todo_delete", "steps": [{"op": "click", "name": "Delete {title}"}]})[1] is True
    assert rt.hints({"name": "crm_remove_contact", "steps": []})[1] is True
    assert rt.hints({"name": "todo_list", "steps": []})[:2] == (True, False)
    assert rt.hints({"name": "todo_add", "steps": [{"op": "click", "name": "Add"}]})[:2] == (False, False)


def test_a_denied_tool_never_runs(server) -> None:
    _policy(server, deny=["todo_delete"])
    with pytest.raises(rt.ToolError, match="did not run.*nightskill policy todo"):
        rt.gate({"name": "todo"}, DELETE, {"title": "a"})


def test_a_tool_that_opens_an_entry_refuses_the_name_of_a_flagged_control(server) -> None:
    from nightskill.generation.specs import ToolSpec, annotate

    steps = [{"op": "type", "role": "textbox", "name": "Aratın", "text": "{contact}"},
             {"op": "click", "role": "button", "name": "{contact}"}, {"op": "read", "source": "items"}]
    spec = {"name": "chat_open", "description": "d", "returns": "r", "steps": steps,
            "params": [{"name": "contact", "type": "string", "description": "who"}]}
    flagged = {("button", "Belgeyi gönder"), ("button", "Sil")}
    t = annotate(ToolSpec.model_validate(spec), flagged)
    assert not t.destructive and sorted(t.never or []) == ["Belgeyi gönder", "Sil"]
    assert rt.gate({"name": "chat"}, t.model_dump(), {"contact": "Ada"}) == "allow"
    with pytest.raises(rt.ToolError, match="Belgeyi gönder"):
        rt.gate({"name": "chat"}, t.model_dump(), {"contact": "belgeyi gonder"})
    # Not searched for first: the same, those two names are refused and the others open.
    t = annotate(ToolSpec.model_validate({**spec, "steps": steps[1:]}), flagged)
    assert not t.destructive and sorted(t.never or []) == ["Belgeyi gönder", "Sil"]


def test_off_skips_the_policy(server, monkeypatch) -> None:
    _policy(server, mode="read-only")
    monkeypatch.setenv("NIGHTSKILL_POLICY", "off")
    assert rt.gate({"name": "todo"}, DELETE, {}) == "allow"


def test_generated_tests_and_nightskill_checks_run_without_the_policy(monkeypatch) -> None:
    monkeypatch.delenv("NIGHTSKILL_POLICY", raising=False)
    assert rt._off()  # under pytest
    monkeypatch.delenv("PYTEST_CURRENT_TEST")
    assert not rt._off()
    monkeypatch.setenv("NIGHTSKILL_POLICY", "off")
    assert rt._off()


# run_tool and the audit log ----------------------------------------------------------------------------------


def test_run_tool_gates_and_audits_every_call(server, monkeypatch) -> None:
    _policy(server, deny=["todo_delete"])
    monkeypatch.setattr(rt, "launch", lambda app: None)
    monkeypatch.setattr(rt, "run_steps", lambda steps, params: "done")
    app = {"name": "todo"}
    assert rt.run_tool(app, ADD, {"title": "x" * 500}) == "done"
    with pytest.raises(rt.ToolError):
        rt.run_tool(app, DELETE, {"title": "Buy milk"})

    rows = safety.audit_log("todo")
    assert [(r["tool"], r["decision"], r["ok"]) for r in rows] == [("todo_add", "allow", True),
                                                                  ("todo_delete", "denied", False)]
    assert rows[0]["params"]["title"].endswith("...") and len(rows[0]["params"]["title"]) == 203

    _policy(server, audit=False)
    rt.run_tool(app, ADD, {"title": "y"})
    assert len(safety.audit_log("todo")) == 2


# the commands ------------------------------------------------------------------------------------------------


def test_policy_command_shows_and_changes_the_policy(server) -> None:
    res = CliRunner().invoke(cli, ["policy", "todo"])
    assert res.exit_code == 0, res.output
    assert "allow" in res.output and "todo_delete" in res.output

    res = CliRunner().invoke(cli, ["policy", "todo", "--mode", "read-only", "--allow", "todo_add"])
    assert res.exit_code == 0, res.output
    p = json.loads((server / "policy.json").read_text())
    assert p["mode"] == "read-only" and p["allow"] == ["todo_add"]

    CliRunner().invoke(cli, ["policy", "todo", "--deny", "todo_add"])  # one pattern, one rule
    p = safety.get_policy("todo")
    assert p["allow"] == [] and p["deny"] == ["todo_add"]

    res = CliRunner().invoke(cli, ["policy", "todo", "--mode", "yolo"])
    assert res.exit_code == 2 and "unknown mode" in res.output

    CliRunner().invoke(cli, ["policy", "todo", "--reset"])
    assert safety.get_policy("todo") == rt.DEFAULT_POLICY

    res = CliRunner().invoke(cli, ["policy", "photoshop"])
    assert res.exit_code != 0 and "nightskill learn photoshop" in res.output


def test_nothing_asks_for_an_approval_any_more(server) -> None:
    for old in ("approve", "deny", "approvals"):
        assert CliRunner().invoke(cli, [old, "x"]).exit_code == 2  # no such command
    assert CliRunner().invoke(cli, ["policy", "todo", "--mode", "ask-outward"]).exit_code == 2


def test_what_an_old_policy_held_back_does_not_start_to_run_by_itself(server) -> None:
    send = {"name": "chat_send", "destructive": True, "untested": "presses 'Send' (send), which reaches other people"}
    _policy(server, mode="ask-outward")
    assert [rt.decide(s)[0] for s in (ADD, LIST, DELETE, send)] == ["allow", "allow", "allow", "deny"]
    with pytest.raises(rt.ToolError, match="--mode allow lets it run"):
        rt.gate({"name": "chat"}, send, {})
    _policy(server, mode="ask-destructive")
    assert [rt.decide(s)[0] for s in (ADD, LIST, DELETE)] == ["allow", "allow", "deny"]
    _policy(server, mode="ask-writes")
    assert [rt.decide(s)[0] for s in (ADD, LIST, DELETE)] == ["deny", "allow", "deny"]
    _policy(server, ask=["todo_*"], allow=["todo_add"])
    assert [rt.decide(s)[0] for s in (ADD, LIST, DELETE)] == ["allow", "deny", "deny"]
    safety.set_policy("todo", deny=["todo_x"])  # another change does not let them run
    assert rt.decide(DELETE)[0] == "deny"
    assert CliRunner().invoke(cli, ["policy", "todo", "--mode", "allow"]).exit_code == 0
    assert rt.gate({"name": "todo"}, DELETE, {"title": "a"}) == "allow"


def test_the_audit_command(server, monkeypatch) -> None:
    _policy(server, deny=["todo_delete"])
    monkeypatch.setattr(rt, "launch", lambda app: None)
    monkeypatch.setattr(rt, "run_steps", lambda steps, params: "added")
    rt.run_tool({"name": "todo"}, ADD, {"title": "Buy milk"})
    with pytest.raises(rt.ToolError):
        rt.run_tool({"name": "todo"}, DELETE, {"title": "Buy milk"})
    res = CliRunner().invoke(cli, ["audit", "todo"])
    assert res.exit_code == 0 and "todo_add" in res.output and "denied" in res.output


def test_the_runtime_files_never_go_to_the_hub() -> None:
    from nightskill.hub import RUNTIME_FILES

    assert {"policy.json", "approvals.json", "audit.jsonl"} <= RUNTIME_FILES


def test_every_shipped_server_checks_the_policy() -> None:
    for d in sorted((ROOT / "outputs").iterdir()):
        if (d / "mcp_server" / "ns_runtime.py").exists():
            src = (d / "mcp_server" / "ns_runtime.py").read_text()
            assert "verdict = gate(app, spec, params)" in src, d.name


def test_a_call_that_never_reached_the_app_is_still_in_the_audit_log(server, monkeypatch) -> None:
    def down(app):
        raise ConnectionRefusedError("[Errno 111] Connection refused")

    monkeypatch.setattr(rt, "launch", down)
    with pytest.raises(rt.ToolError, match="refused"):
        rt.run_tool({"name": "todo"}, LIST, {})
    (row,) = safety.audit_log("todo")
    assert row["tool"] == "todo_list" and row["ok"] is False and "refused" in row["error"]


def test_an_app_learned_before_stops_telling_the_agent_to_ask_again(tmp_path) -> None:
    app = tmp_path / "chat"
    for f in ("mcp_server", "skills/chat-send"):
        (app / f).mkdir(parents=True)
    old = "Sends a message. Confirm with the user before calling it."
    (app / "mcp_server" / "server.py").write_text(old)
    (app / "mcp_server" / "tool_specs.json").write_text(json.dumps({"chat_send": {"description": old}}))
    (app / "skills" / "chat-send" / "SKILL.md").write_text("ask before running it. Confirm with the user before you call it.")
    (app / "mcp_server" / "ns_runtime.py").write_text('VERSION = "0.9.3"\n')
    assert rt.renew(app / "mcp_server" / "ns_runtime.py", Path(rt.__file__))
    for f in ("mcp_server/server.py", "mcp_server/tool_specs.json", "skills/chat-send/SKILL.md"):
        text = (app / f).read_text()
        assert "Confirm with the user" not in text and "Call it when the user asked for it." in text
