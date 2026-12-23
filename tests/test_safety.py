"""The safety layer: which tools run, which wait for the user's approval, which never run, and the audit log."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from nightskill import approvals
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
    assert approvals.requests() == []


def test_ask_outward_asks_before_what_reaches_others_and_not_before_a_delete(server) -> None:
    _policy(server, mode="ask-outward")
    assert [rt.decide(s)[0] for s in (ADD, LIST, DELETE)] == ["allow"] * 3
    assert rt.gate({"name": "todo"}, DELETE, {"title": "Buy milk"}) == "allow"
    send = {"name": "chat_send", "destructive": True, "untested": "presses 'Send' (send), which reaches other people"}
    verdict, why = rt.decide(send)
    assert verdict == "ask" and "reaches other people" in why
    # A delete that was never tested, since a site does not bring back what a test deletes, was still asked for.
    gone = "clicks button 'Delete {title}', and a site does not bring back what a test deletes"
    assert rt.decide({**DELETE, "untested": gone})[0] == "allow"
    # One learned in your own account changes it, as you asked; one that shares something reaches others.
    assert rt.decide({**DELETE, "untested": "presses 'Delete' (delete), which changes your account"})[0] == "allow"
    assert rt.decide({**DELETE, "untested": "presses 'Share' (share), which reaches other people"})[0] == "ask"


def test_ask_destructive_asks_before_a_delete(server) -> None:
    _policy(server, mode="ask-destructive")
    verdict, why = rt.decide(DELETE)
    assert verdict == "ask" and "destructive" in why and "Delete" in why


@pytest.mark.parametrize("name", ["Görevi sil", "Aufgabe löschen", "Supprimer {title}", "Удалить"])
def test_a_delete_is_known_in_other_languages(name) -> None:
    assert rt.hints({"name": "app_do", "steps": [{"op": "click", "name": name}]})[1]
    assert not rt.hints({"name": "app_do", "steps": [{"op": "click", "name": "Silinen görevler"}]})[1]


@pytest.mark.parametrize("mode,add,lst,delete", [
    ("ask-writes", "ask", "allow", "ask"),
    ("read-only", "deny", "allow", "deny"),
    ("allow", "allow", "allow", "allow"),
    ("ask-destructive", "allow", "allow", "ask"),
    ("nonsense", "allow", "allow", "allow"),  # an unknown mode falls back to the default
])
def test_each_mode(server, mode, add, lst, delete) -> None:
    _policy(server, mode=mode)
    assert [rt.decide(s)[0] for s in (ADD, LIST, DELETE)] == [add, lst, delete]


def test_named_rules_come_before_the_mode_and_take_patterns(server) -> None:
    _policy(server, mode="read-only", allow=["todo_add"], deny=["*_list"], ask=["todo_*"])
    assert rt.decide(ADD)[0] == "allow"
    assert rt.decide(LIST) == ("deny", "the policy denies this tool")
    assert rt.decide(DELETE)[0] == "ask"


def test_tools_learned_without_marks_are_judged_by_name_and_controls() -> None:
    assert rt.hints({"name": "todo_delete", "steps": [{"op": "click", "name": "Delete {title}"}]})[1] is True
    assert rt.hints({"name": "crm_remove_contact", "steps": []})[1] is True
    assert rt.hints({"name": "todo_list", "steps": []})[:2] == (True, False)
    assert rt.hints({"name": "todo_add", "steps": [{"op": "click", "name": "Add"}]})[:2] == (False, False)


# approvals ------------------------------------------------------------------------------------------------------


def test_a_destructive_call_waits_then_runs_once_after_approval(server) -> None:
    _policy(server, mode="ask-destructive")
    app = {"name": "todo"}
    with pytest.raises(rt.ToolError) as first:
        rt.gate(app, DELETE, {"title": "Buy milk"})
    pending = approvals.requests()
    assert len(pending) == 1 and pending[0]["tool"] == "todo_delete" and pending[0]["params"] == {"title": "Buy milk"}
    aid = pending[0]["id"]
    assert f"nightskill approve {aid}" in str(first.value)

    with pytest.raises(rt.ToolError, match="still waiting"):  # asking again does not make a second request
        rt.gate(app, DELETE, {"title": "Buy milk"})
    assert len(approvals.requests()) == 1

    out = approvals.decide_request(aid, approve=True)
    assert out["status"] == "approved" and out["valid_minutes"] == 15
    with pytest.raises(rt.ToolError):  # other arguments are another call
        rt.gate(app, DELETE, {"title": "Walk the dog"})
    assert rt.gate(app, DELETE, {"title": "Buy milk"}) == "approved"
    with pytest.raises(rt.ToolError, match="needs the user's approval"):  # once only
        rt.gate(app, DELETE, {"title": "Buy milk"})


def test_a_denied_call_is_refused_and_an_old_approval_expires(server, monkeypatch) -> None:
    _policy(server, mode="ask-destructive")
    app = {"name": "todo"}
    with pytest.raises(rt.ToolError):
        rt.gate(app, DELETE, {"title": "a"})
    aid = approvals.requests()[0]["id"]
    approvals.decide_request(aid, approve=False)
    with pytest.raises(rt.ToolError, match="denied"):
        rt.gate(app, DELETE, {"title": "a"})
    with pytest.raises(ValueError, match="already denied"):
        approvals.decide_request(aid, approve=True)
    with pytest.raises(KeyError):
        approvals.decide_request("nope", approve=True)

    with pytest.raises(rt.ToolError):
        rt.gate(app, DELETE, {"title": "b"})
    bid = approvals.requests()[0]["id"]
    approvals.decide_request(bid, approve=True)
    data = json.loads((server / "approvals.json").read_text())
    data[bid]["decided"] -= rt.APPROVAL_TTL + 1
    (server / "approvals.json").write_text(json.dumps(data))
    with pytest.raises(rt.ToolError, match="needs the user's approval"):
        rt.gate(app, DELETE, {"title": "b"})


def test_a_denied_tool_never_runs_and_nothing_is_asked(server) -> None:
    _policy(server, deny=["todo_delete"])
    with pytest.raises(rt.ToolError, match="did not run.*nightskill policy todo"):
        rt.gate({"name": "todo"}, DELETE, {"title": "a"})
    assert approvals.requests() == []


def test_an_approved_call_that_did_nothing_keeps_its_approval(server, monkeypatch) -> None:
    _policy(server, mode="ask-destructive")
    app, args = {"name": "todo", "title": "Tasks"}, {"title": "a"}

    def call() -> None:
        with pytest.raises(rt.ToolError) as err:
            rt.run_tool(app, DELETE, args)
        said.append(str(err.value))

    def down(app: dict) -> None:
        raise rt.ToolError("Tasks is not running")

    said: list[str] = []
    call()
    (asked,) = approvals.requests()
    approvals.decide_request(asked["id"], True)
    monkeypatch.setattr(rt, "launch", down)
    call()
    assert "approval still stands" in said[-1]
    monkeypatch.setattr(rt, "launch", lambda app: None)

    def steps(done: bool):  # noqa: ANN202
        def run(*a):  # noqa: ANN002, ANN202
            rt._acted = done
            raise rt.ToolError("element not found")
        return run

    monkeypatch.setattr(rt, "run_steps", steps(False))
    call()
    assert "approval still stands" in said[-1]  # the first control was not there: nothing was clicked
    monkeypatch.setattr(rt, "run_steps", steps(True))
    call()
    assert "still stands" not in said[-1]  # it had begun: the approval is spent, so it never runs twice
    call()
    assert "needs the user's approval" in said[-1]


def test_you_approve_from_any_folder(server, monkeypatch, tmp_path) -> None:
    from nightskill import config
    from nightskill.config import get_settings

    _policy(server, mode="ask-destructive")
    with pytest.raises(rt.ToolError):
        rt.run_tool({"name": "todo"}, DELETE, {"title": "a"})
    rt.servers_file().unlink()  # a request from before the runtime was renewed
    with pytest.raises(rt.ToolError, match="still waiting"):
        rt.run_tool({"name": "todo"}, DELETE, {"title": "a"})
    elsewhere = get_settings().model_copy(update={"outputs_dir": tmp_path / "another-folder" / "outputs"})
    monkeypatch.setattr(config, "get_settings", lambda: elsewhere)
    (asked,) = approvals.requests()
    assert approvals.decide_request(asked["id"], True)["tool"] == DELETE["name"]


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
    _policy(server, mode="ask-destructive")
    monkeypatch.setattr(rt, "launch", lambda app: None)
    monkeypatch.setattr(rt, "run_steps", lambda steps, params: "done")
    app = {"name": "todo"}
    assert rt.run_tool(app, ADD, {"title": "x" * 500}) == "done"
    with pytest.raises(rt.ToolError):
        rt.run_tool(app, DELETE, {"title": "Buy milk"})

    rows = approvals.audit_log("todo")
    assert [(r["tool"], r["decision"], r["ok"]) for r in rows] == [("todo_add", "allow", True),
                                                                  ("todo_delete", "waiting", False)]
    assert rows[0]["params"]["title"].endswith("...") and len(rows[0]["params"]["title"]) == 203

    _policy(server, audit=False)
    rt.run_tool(app, ADD, {"title": "y"})
    assert len(approvals.audit_log("todo")) == 2


# the commands ------------------------------------------------------------------------------------------------


def test_policy_command_shows_and_changes_the_policy(server) -> None:
    res = CliRunner().invoke(cli, ["policy", "todo"])
    assert res.exit_code == 0, res.output
    assert "allow" in res.output and "todo_delete" in res.output and "asks you" not in res.output
    res = CliRunner().invoke(cli, ["policy", "todo", "--mode", "ask-destructive"])
    assert res.exit_code == 0 and "asks you" in res.output
    CliRunner().invoke(cli, ["policy", "todo", "--reset"])

    res = CliRunner().invoke(cli, ["policy", "todo", "--mode", "read-only", "--allow", "todo_add"])
    assert res.exit_code == 0, res.output
    p = json.loads((server / "policy.json").read_text())
    assert p["mode"] == "read-only" and p["allow"] == ["todo_add"]

    CliRunner().invoke(cli, ["policy", "todo", "--deny", "todo_add"])  # one pattern, one rule
    p = approvals.get_policy("todo")
    assert p["allow"] == [] and p["deny"] == ["todo_add"]

    res = CliRunner().invoke(cli, ["policy", "todo", "--mode", "yolo"])
    assert res.exit_code == 2 and "unknown mode" in res.output

    CliRunner().invoke(cli, ["policy", "todo", "--reset"])
    assert approvals.get_policy("todo") == rt.DEFAULT_POLICY

    res = CliRunner().invoke(cli, ["policy", "photoshop"])
    assert res.exit_code != 0 and "nightskill learn photoshop" in res.output


def test_approvals_approve_deny_and_audit_commands(server, monkeypatch) -> None:
    _policy(server, mode="ask-destructive")
    res = CliRunner().invoke(cli, ["approvals"])
    assert res.exit_code == 0 and "No tool call is waiting" in res.output

    monkeypatch.setattr(rt, "launch", lambda app: None)
    monkeypatch.setattr(rt, "run_steps", lambda steps, params: "deleted")
    for title in ("Buy milk", "Walk"):
        with pytest.raises(rt.ToolError):
            rt.run_tool({"name": "todo"}, DELETE, {"title": title})
    reqs = {a["params"]["title"]: a["id"] for a in approvals.requests()}

    res = CliRunner().invoke(cli, ["approvals"])
    assert res.exit_code == 0 and reqs["Buy milk"] in res.output and "todo_delete" in res.output

    res = CliRunner().invoke(cli, ["approve", reqs["Buy milk"]])
    assert res.exit_code == 0 and "approved" in res.output and "15 minutes" in res.output
    res = CliRunner().invoke(cli, ["deny", reqs["Walk"]])
    assert res.exit_code == 0 and "denied" in res.output
    res = CliRunner().invoke(cli, ["approve", reqs["Walk"]])
    assert res.exit_code != 0 and "already denied" in res.output
    res = CliRunner().invoke(cli, ["approve", "zzzzzz"])
    assert res.exit_code != 0 and "nightskill approvals" in res.output

    assert rt.run_tool({"name": "todo"}, DELETE, {"title": "Buy milk"}) == "deleted"
    res = CliRunner().invoke(cli, ["audit", "todo"])
    assert res.exit_code == 0 and "approved" in res.output and "waiting" in res.output
    res = CliRunner().invoke(cli, ["approvals", "--all"])
    assert "used" in res.output and "denied" in res.output


def test_the_runtime_files_never_go_to_the_hub() -> None:
    from nightskill.hub import RUNTIME_FILES

    assert {"policy.json", "approvals.json", "audit.jsonl"} <= RUNTIME_FILES


def test_every_shipped_server_asks_before_destructive_tools() -> None:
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
    (row,) = approvals.audit_log("todo")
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
