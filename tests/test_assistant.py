"""The learned tools from a chat message: the model picks one, the app's own runtime runs it, approvals hold."""

from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from nightskill import approvals
from nightskill import assistant as A
from nightskill import chat as C
from nightskill.models import llm

ROOT = Path(__file__).resolve().parent.parent
# The app's runtime with its real policy and approvals; only the app itself is played.
RUNTIME = """
import json, pathlib
import real_runtime as real
real._off = lambda: False
HERE = pathlib.Path(__file__).parent
real.HERE, real._note_server = HERE, lambda: None
def call_tool(app, spec, params):
    real.gate(app, spec, params)
    if params.get("to") == "Nobody":
        raise real.ToolError("no chat with Nobody")
    with (HERE / "calls.txt").open("a") as f:
        f.write(json.dumps([spec["name"], params], ensure_ascii=False) + "\\n")
    print("noise of the runtime")
    return {"result": f"done with {params}"}
"""
SPECS = {
    "talk_send": {"name": "talk_send", "description": "Sends a message to a person.", "destructive": True, "destructive_why": "sends",
                  "params": [{"name": "to", "type": "string"}, {"name": "text", "type": "string"}], "steps": []},
    "talk_list": {"name": "talk_list", "description": "Lists the chats.", "steps": [], "params": [
        {"name": "limit", "type": "integer", "optional": True}, {"name": "kind", "type": "string", "options": ["All", "Unread"],
                                                                 "optional": True}]},
}


@pytest.fixture
def folder(tmp_path, monkeypatch) -> Path:
    d = tmp_path / "talk" / "mcp_server"
    d.mkdir(parents=True)
    shutil.copy(ROOT / "nightskill" / "runtime" / "ns_runtime.py", d / "real_runtime.py")
    (d / "ns_runtime.py").write_text(RUNTIME)
    (d / "server.py").write_text(f"APP = json.loads({json.dumps(json.dumps({'name': 'talk', 'title': 'Talk'}))})\n")
    (d / "tool_specs.json").write_text(json.dumps(SPECS))
    monkeypatch.setattr(approvals, "server_dirs", lambda: [d])
    return d


def calls(folder: Path) -> list:
    f = folder / "calls.txt"
    return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []


def model(monkeypatch, *moves) -> list[str]:
    """The model decides these, in order. Returns what it was asked."""
    left, asked = list(moves), []

    async def invoke(ctx, messages, **kw):
        assert ctx.role == "assistant" and "talk_send(to: string, text: string)" in messages[0].content
        asked.append(messages[1].content)
        return SimpleNamespace(response_metadata={"nightskill": {"cost_usd": 0.001}}), left.pop(0)

    monkeypatch.setattr(llm, "invoke", invoke)
    return asked


def use(tool: str, **args) -> A.Next:
    return A.Next(tool=tool, args=[A.Arg(name=k, value=v) for k, v in args.items()])


def talk(bot: C.Bot, *texts: str) -> list[str]:
    out: list[str] = []

    async def reply(text: str) -> None:
        out.append(text)

    async def go() -> None:
        for t in texts:
            if t.endswith("ID"):
                t = t.replace("ID", approvals.requests()[0]["id"])
            out.append(await bot.handle(t, reply, "me"))
            while bot.tasks:
                await asyncio.gather(*bot.tasks)

    asyncio.run(go())
    return out


def test_a_request_in_words_runs_the_tool(folder, monkeypatch) -> None:
    asked = model(monkeypatch, use("talk_send", to="Ada", text="yoldayım"), A.Next(answer="Ada'ya yazdım."), A.Next(answer="Bob?"))
    bot = C.Bot()
    assert talk(bot, "Ada'ya yoldayım yaz", "Bob'a da") == [
        'Running talk_send(to="Ada", text="yoldayım")', "Ada'ya yazdım.", "Bob?"]
    assert calls(folder) == [["talk_send", {"to": "Ada", "text": "yoldayım"}]]
    assert "done with" in asked[1]  # it saw the result
    assert "user: Ada'ya yoldayım yaz" in asked[2] and "you: Ada'ya yazdım." in asked[2]  # and remembers the talk


def test_an_approval_in_the_chat_goes_on_with_the_request(folder, monkeypatch) -> None:
    (folder / "policy.json").write_text('{"mode": "ask-destructive"}')
    model(monkeypatch, use("talk_send", to="Ada", text="hi"), A.Next(answer="Sent."))
    bot = C.Bot()
    said = talk(bot, "tell Ada hi", "approve ID")
    assert "waits for your approval" in said[1] and '"to": "Ada"' in said[1] and '"text": "hi"' in said[1]
    assert said[2:] == ["Approved talk_send. Running it now.", "Sent."]
    assert calls(folder) == [["talk_send", {"to": "Ada", "text": "hi"}]] and not bot.waiting


def test_a_denied_request_does_not_run(folder, monkeypatch) -> None:
    (folder / "policy.json").write_text('{"mode": "ask-destructive"}')
    model(monkeypatch, use("talk_send", to="Ada", text="hi"))
    assert talk(C.Bot(), "tell Ada hi", "deny ID")[-1] == "Denied talk_send: it does not run."
    assert calls(folder) == []


def test_an_approval_in_the_terminal_goes_on_too(folder, monkeypatch) -> None:
    (folder / "policy.json").write_text('{"mode": "ask-destructive"}')
    bot, said = C.Bot(), []

    async def reply(text: str) -> None:
        said.append(text)

    async def go() -> None:
        said.append(await bot.handle('run talk_send to=Ada text="on my way"', reply))
        approvals.decide_request(approvals.requests()[0]["id"], True)  # nightskill approve
        await bot.poll(None)
        await asyncio.gather(*bot.tasks)

    asyncio.run(go())
    assert said[1] == "done with {'to': 'Ada', 'text': 'on my way'}" and len(calls(folder)) == 1


def test_the_same_call_is_not_made_twice(folder, monkeypatch) -> None:
    same = use("talk_send", to="Ada", text="hi")
    asked = model(monkeypatch, same, same, A.Next(answer="Sent once."))
    assert talk(C.Bot(), "tell Ada hi")[-1] == "Sent once."
    assert len(calls(folder)) == 1 and "not called again" in asked[2]


def test_wrong_calls_are_told_to_the_model(folder, monkeypatch) -> None:
    asked = model(monkeypatch, use("talk_fly"), use("talk_send", to="Ada"), use("talk_list", limit="many"),
                  use("talk_send", to="Nobody", text="hi"), A.Next(answer="There is no Nobody."))
    assert talk(C.Bot(), "tell Nobody hi")[-1] == "There is no Nobody."
    assert "no such tool" in asked[1] and "needs text" in asked[2] and "type integer" in asked[3]
    assert "no chat with Nobody" in asked[4] and calls(folder) == []


def test_a_request_ends_at_its_limits(folder, monkeypatch) -> None:
    model(monkeypatch, *(use("talk_send", to="Ada", text=str(i)) for i in range(20)))
    assert talk(C.Bot(), "tell Ada everything")[-1].startswith("I stopped before this was finished.")
    assert len(calls(folder)) == A.MAX_CALLS
    monkeypatch.setenv("NIGHTSKILL_CHAT_MAX_USD", "0.002")
    model(monkeypatch, *(use("talk_list", limit=str(i)) for i in range(20)))
    talk(C.Bot(), "list")
    assert len(calls(folder)) == A.MAX_CALLS + 2


def test_a_tool_as_it_is_without_a_model(folder) -> None:
    out = talk(C.Bot(), "run talk_list limit=3 kind=unread", "run talk_list 3", "run talk_list kind=Old", "run talk_x",
               'run talk_send to="Ada', "run talk_send to=Nobody text=hi", "tools", "tools talk")
    assert out[0] == "done with {'limit': 3, 'kind': 'Unread'}"
    assert "'3' has no name" in out[1] and "one of: All, Unread" in out[2] and "no tool talk_x" in out[3]
    assert "quotes" in out[4] and out[5] == "That did not work: no chat with Nobody"
    assert out[6].startswith("talk  2 tools") and "talk_list(limit?: integer, kind?: All|Unread)" in out[7]


def test_a_tool_that_hangs_or_dies(folder, monkeypatch) -> None:
    (folder / "ns_runtime.py").write_text("import time\ntime.sleep(30)")
    monkeypatch.setattr(A, "CALL_S", 0.3)
    assert "took longer" in talk(C.Bot(), "run talk_list")[0]
    (folder / "ns_runtime.py").write_text("import os\nos._exit(3)")
    monkeypatch.setattr(A, "CALL_S", 20)
    assert "exit code 3" in talk(C.Bot(), "run talk_list")[0]


def test_nothing_learned(monkeypatch) -> None:
    monkeypatch.setattr(approvals, "server_dirs", lambda: [])
    assert "No app is learned on this computer yet" in talk(C.Bot(), "send Ada a message")[0]


def test_every_app_of_the_hub_can_be_read() -> None:
    from nightskill import export

    for d in sorted((ROOT / "outputs").iterdir()):
        if (d / "mcp_server" / "server.py").exists():
            app, specs = export.load(d)
            assert all(A.Tool(app, s, d / "mcp_server").line().startswith(s["name"] + "(") for s in specs)
