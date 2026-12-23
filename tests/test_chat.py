"""Slack and WhatsApp: signed webhooks, allowed people, the commands, and messages when runs finish or a tool waits
for an approval."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import shutil
import time
from pathlib import Path
from urllib.parse import urlencode

import httpx
import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from nightskill import chat as C
from nightskill.cli import app as cli

ROOT = Path(__file__).resolve().parent.parent
SLACK_SECRET, WA_SECRET = "slack-secret", "wa-secret"


class FakeBot(C.Bot):
    """The real commands, with the nightskill API and the CLI stubbed."""

    def __init__(self) -> None:
        super().__init__(api="http://api.test")
        self.runs_ = {"r1": {"id": "r1", "app": "todo", "status": "running", "cost_usd": 0.01, "budget_usd": 0.5}}
        self.cli_calls: list[tuple[str, ...]] = []

    async def _api(self, method, path, **kw):
        if method == "POST" and path == "/api/runs":
            run = {"id": "r2", "app": kw["json"]["app"], "status": "pending", "cost_usd": 0.0,
                   "budget_usd": kw["json"].get("budget_usd", 1.0)}
            self.runs_["r2"] = run
            return run
        if path == "/api/runs":
            return list(self.runs_.values())
        return self.runs_[path.rsplit("/", 1)[1]]

    async def slot_up(self):
        return True

    async def run_cli(self, *args, timeout=3600, **kw):
        self.cli_calls.append(args)
        return 0, "┏━━━━┓\n│ todo_add │ works │\nAll 6 tested tools of todo work.\n"


def run(coro):
    return asyncio.run(coro)


# signatures and people ------------------------------------------------------------------------------------------


def _slack_headers(body: bytes, secret: str = SLACK_SECRET, ts: int | None = None) -> dict[str, str]:
    ts = ts or int(time.time())
    mac = hmac.new(secret.encode(), f"v0:{ts}:".encode() + body, hashlib.sha256).hexdigest()
    return {"X-Slack-Request-Timestamp": str(ts), "X-Slack-Signature": f"v0={mac}"}


def _wa_headers(body: bytes, secret: str = WA_SECRET) -> dict[str, str]:
    return {"X-Hub-Signature-256": "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()}


def test_slack_signatures() -> None:
    body = b'{"a":1}'
    h = _slack_headers(body)
    assert C.slack_signature_ok(body, h["X-Slack-Request-Timestamp"], h["X-Slack-Signature"], SLACK_SECRET)
    assert not C.slack_signature_ok(b'{"a":2}', h["X-Slack-Request-Timestamp"], h["X-Slack-Signature"], SLACK_SECRET)
    assert not C.slack_signature_ok(body, h["X-Slack-Request-Timestamp"], h["X-Slack-Signature"], "other")
    old = _slack_headers(body, ts=int(time.time()) - 600)  # a replay
    assert not C.slack_signature_ok(body, old["X-Slack-Request-Timestamp"], old["X-Slack-Signature"], SLACK_SECRET)
    assert not C.slack_signature_ok(body, h["X-Slack-Request-Timestamp"], h["X-Slack-Signature"], "")


def test_whatsapp_signatures() -> None:
    body = b'{"entry":[]}'
    assert C.whatsapp_signature_ok(body, _wa_headers(body)["X-Hub-Signature-256"], WA_SECRET)
    assert not C.whatsapp_signature_ok(body + b" ", _wa_headers(body)["X-Hub-Signature-256"], WA_SECRET)
    assert not C.whatsapp_signature_ok(body, "", WA_SECRET)


def test_only_allowed_people(monkeypatch) -> None:
    monkeypatch.delenv("NIGHTSKILL_SLACK_ALLOWED_USERS", raising=False)
    assert not C.allowed("slack", "U1")  # nobody until the owner says so
    monkeypatch.setenv("NIGHTSKILL_SLACK_ALLOWED_USERS", "U1, U2")
    assert C.allowed("slack", "U2") and not C.allowed("slack", "U3")
    monkeypatch.setenv("NIGHTSKILL_WHATSAPP_ALLOWED_NUMBERS", "+905551112233")
    assert C.allowed("whatsapp", "905551112233")
    assert "NIGHTSKILL_SLACK_ALLOWED_USERS=U3" in C.not_allowed("slack", "U3")


# the commands ---------------------------------------------------------------------------------------------------


def test_commands(monkeypatch) -> None:
    from nightskill import assistant

    monkeypatch.setattr(assistant, "learned_tools", lambda: {})
    bot = FakeBot()
    said: list[str] = []

    async def reply(text: str) -> None:
        said.append(text)

    assert run(bot.handle("help", reply)).startswith("Say what you want done")
    assert run(bot.handle("<@U0BOT> runs", reply)) == "r1  todo  running  $0.01"
    out = run(bot.handle("learn todo $0.4", reply))
    assert out.startswith("Started run r2 for todo (budget $0.40)") and "r2" in bot.watched
    assert "is not a budget" in run(bot.handle("learn todo lots", reply))
    assert run(bot.handle("status r1", reply)).startswith("Run r1 (todo): running")
    assert "I do not know 'dance'" in run(bot.handle("dance", reply))
    assert "word" in run(bot.handle("search word count", reply)) or "Nothing" in run(bot.handle("search word count", reply))


def test_heal_and_qa_answer_when_done() -> None:
    bot = FakeBot()
    said: list[str] = []

    async def reply(text: str) -> None:
        said.append(text)

    async def go() -> str:
        first = await bot.handle("heal todo", reply)
        await asyncio.gather(*bot.tasks)
        return first

    assert "Healing todo" in run(go())
    assert bot.cli_calls == [("heal", "todo")]
    assert said == ["heal: done\ntodo_add │ works\nAll 6 tested tools of todo work."]
    run(bot.handle("qa http://x.test/", reply))


class NoApi(FakeBot):
    """A computer without Docker: no API, no sandbox; `learn --lite` prints what it prints."""

    out = "Watching\n\ndone in 2.8 min, cost $0.0187. 2 verified tools: todo_add, todo_list\n" \
          "1 tools act for real (send, post, delete) and ship untested, their last step was never pressed: todo_send\n"
    code = 0

    async def _api(self, method, path, **kw):
        raise httpx.ConnectError("refused")

    async def slot_up(self):
        return False

    async def run_cli(self, *args, timeout=3600, said=None, **kw):
        self.cli_calls.append(args)
        if said:
            said("Exploring the first screen")
            said("")
        return self.code, self.out


@pytest.fixture
def no_api(tmp_path, monkeypatch):
    monkeypatch.delenv("NIGHTSKILL_API_URL", raising=False)
    bot = NoApi()
    bot.notes = tmp_path / "data" / "chat_runs.json"
    return bot


def _said(bot, *texts: str) -> list[str]:
    """What the bot answers to these messages, one after the other, with what it says when its jobs are done."""
    out: list[str] = []

    async def reply(text: str) -> None:
        out.append(text)

    async def go() -> None:
        for t in texts:
            out.append(await bot.handle(t, reply))
            while bot.tasks:
                await asyncio.gather(*bot.tasks)

    run(go())
    return out


def test_learning_without_docker(no_api) -> None:
    started, done, runs = _said(no_api, "learn todo 0.3", "runs")
    assert "on this computer, without Docker" in started and "(budget $0.30)" in started
    assert no_api.cli_calls == [("learn", "todo", "--lite", "--no-browser", "--no-progress", "--budget", "0.3")]
    _said(no_api, "learn todo 0.3 add a task", "learn todo add a task")
    assert no_api.cli_calls[1][5:] == ("--budget", "0.3", "-t", "add a task") and no_api.cli_calls[2][5:] == ("-t", "add a task")
    rid = runs.split()[0]
    assert done.startswith(f"Run {rid} (todo): done, $0.02, 2 verified tools: todo_add, todo_list")
    assert "not tested: todo_send" in done and runs == f"{rid}  todo  done  $0.02"
    again = NoApi()
    again.notes = no_api.notes  # the server was started again
    assert _said(again, f"status {rid}") == [done]
    assert "no run nope" in _said(again, "status nope")[0]


def test_a_run_without_docker_that_fails_says_why(no_api) -> None:
    no_api.code, no_api.out = 1, "error: no model provider is set up\nfix: put a key in .env\n"
    assert "put a key in .env" in _said(no_api, "learn todo")[1]
    no_api.out = "failed in 0.1 min, cost $0.0000. 0 verified tools.\nerror: the page did not open\n"
    assert _said(no_api, "learn todo")[1].endswith("(todo): failed, $0.00\nthe page did not open")


def test_one_run_at_a_time_and_one_that_was_cut_off(no_api) -> None:
    no_api.note({"id": "x-1", "app": "crm", "status": "running", "cost_usd": 0.0, "now": "Looking at the menu"})
    assert "already" in _said(no_api, "learn todo")[0]
    assert "Now: Looking at the menu" in _said(no_api, "status x-1")[0]
    old = json.loads(no_api.notes.read_text())
    old[0]["seen"] -= 3600
    no_api.notes.write_text(json.dumps(old))
    assert "stopped" in _said(no_api, "runs")[0]
    assert _said(no_api, "learn todo")[0].startswith("Started")


def test_an_api_you_named_is_not_replaced(no_api, monkeypatch) -> None:
    monkeypatch.setenv("NIGHTSKILL_API_URL", "http://server.test")
    assert "does not answer" in _said(no_api, "learn todo")[0] and no_api.cli_calls == []


def test_heal_without_docker(no_api) -> None:
    _said(no_api, "heal todo")
    assert no_api.cli_calls == [("heal", "todo", "--lite", "--no-browser")]


def test_a_command_really_runs_without_the_tokens(monkeypatch) -> None:
    monkeypatch.setenv("NIGHTSKILL_SLACK_BOT_TOKEN", "xoxb-secret")
    assert "NIGHTSKILL_SLACK_BOT_TOKEN" not in C.child_env()
    lines: list[str] = []
    code, out = run(C.Bot().run_cli("version", said=lines.append))
    assert code == 0 and out.strip() == lines[0]
    code, out = run(C.Bot().run_cli("version", timeout=0.01))
    assert code == 1 and "was stopped" in out


def test_links_as_slack_sends_them() -> None:
    assert C.plain("<@U0BOT> qa <https://x.test/a?b=1&amp;c=2|x.test>") == "qa https://x.test/a?b=1&c=2"
    assert C.plain("mail <mailto:a@x.test|a@x.test> &lt;3") == "mail a@x.test <3"


def test_approvals_from_chat(tmp_path, monkeypatch) -> None:
    from nightskill import approvals
    from nightskill.runtime import ns_runtime as rt

    d = tmp_path / "todo" / "mcp_server"
    shutil.copytree(ROOT / "outputs" / "todo" / "mcp_server", d, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(approvals, "server_dirs", lambda: [d])
    monkeypatch.setattr(rt, "HERE", d)
    monkeypatch.setattr(rt, "_off", lambda: False)
    (d / "policy.json").write_text('{"mode": "ask-destructive"}')
    spec = {"name": "todo_delete", "destructive": True, "destructive_why": "clicks 'Delete'", "steps": []}
    with pytest.raises(rt.ToolError):
        rt.gate({"name": "todo"}, spec, {"title": "Buy milk"})
    aid = approvals.requests()[0]["id"]

    bot = FakeBot()
    told: list[str] = []

    async def notify(text: str) -> None:
        told.append(text)

    run(bot.poll(notify))
    assert len(told) == 1 and f"approve {aid}" in told[0] and "todo_delete" in told[0]
    run(bot.poll(notify))
    assert len(told) == 1  # told once

    async def reply(text: str) -> None:
        pass

    assert aid in run(bot.handle("approvals", reply))
    assert run(bot.handle(f"approve {aid}", reply)).startswith("Approved todo_delete")
    assert "already approved" in run(bot.handle(f"deny {aid}", reply))
    assert "no request" in run(bot.handle("approve nope", reply))
    assert rt.gate({"name": "todo"}, spec, {"title": "Buy milk"}) == "approved"


def test_a_finished_run_is_announced_once() -> None:
    bot = FakeBot()
    said: list[str] = []

    async def reply(text: str) -> None:
        said.append(text)

    run(bot.handle("learn todo 0.5", reply))
    run(bot.poll(None))
    assert said == []
    bot.runs_["r2"].update(status="done", cost_usd=0.03,
                           summary={"tools": [{"name": "todo_add", "status": "verified"},
                                              {"name": "todo_x", "status": "failed"}]})
    run(bot.poll(None))
    assert said == ["Run r2 (todo): done, $0.03, 1 verified tools: todo_add"] and "r2" not in bot.watched
    run(bot.poll(None))
    assert len(said) == 1


# the webhooks ---------------------------------------------------------------------------------------------------


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setenv("NIGHTSKILL_SLACK_SIGNING_SECRET", SLACK_SECRET)
    monkeypatch.setenv("NIGHTSKILL_WHATSAPP_APP_SECRET", WA_SECRET)
    monkeypatch.setenv("NIGHTSKILL_WHATSAPP_VERIFY_TOKEN", "verify-me")
    monkeypatch.setenv("NIGHTSKILL_SLACK_ALLOWED_USERS", "U1")
    monkeypatch.setenv("NIGHTSKILL_WHATSAPP_ALLOWED_NUMBERS", "905551112233")
    sent: list[tuple[str, str, str]] = []

    async def slack_post(channel, text, thread_ts=None):
        sent.append(("slack", channel, text))

    async def whatsapp_send(to, text):
        sent.append(("whatsapp", to, text))

    from nightskill import assistant

    monkeypatch.setattr(assistant, "learned_tools", lambda: {})
    monkeypatch.setattr(C, "slack_post", slack_post)
    monkeypatch.setattr(C, "whatsapp_send", whatsapp_send)
    with TestClient(C.create_app(FakeBot(), poll_seconds=0, inline=True)) as client:
        yield client, sent


def test_slack_url_verification_and_bad_signatures(server) -> None:
    client, _ = server
    body = json.dumps({"type": "url_verification", "challenge": "abc"}).encode()
    r = client.post("/slack/events", content=body, headers=_slack_headers(body))
    assert r.json() == {"challenge": "abc"}
    r = client.post("/slack/events", content=body, headers=_slack_headers(body, secret="wrong"))
    assert r.status_code == 401


def test_slack_mentions_are_answered_in_the_thread(server) -> None:
    client, sent = server

    def event(user: str, text: str, eid: str) -> bytes:
        return json.dumps({"type": "event_callback", "event_id": eid, "event": {
            "type": "app_mention", "user": user, "text": text, "channel": "C1", "ts": "1.1"}}).encode()

    body = event("U1", "<@UBOT> runs", "E1")
    assert client.post("/slack/events", content=body, headers=_slack_headers(body)).status_code == 200
    client.post("/slack/events", content=body, headers=_slack_headers(body))  # Slack retries: answered once
    body = event("U9", "<@UBOT> runs", "E2")
    client.post("/slack/events", content=body, headers=_slack_headers(body))
    bot = json.dumps({"type": "event_callback", "event_id": "E3", "event": {
        "type": "message", "bot_id": "B1", "text": "runs", "channel": "C1"}}).encode()
    client.post("/slack/events", content=bot, headers=_slack_headers(bot))  # its own messages: ignored
    chatter = json.dumps({"type": "event_callback", "event_id": "E4", "event": {
        "type": "message", "channel_type": "channel", "user": "U1", "text": "runs", "channel": "C1"}}).encode()
    client.post("/slack/events", content=chatter, headers=_slack_headers(chatter))  # not addressed to the bot
    dm = json.dumps({"type": "event_callback", "event_id": "E5", "event": {
        "type": "message", "channel_type": "im", "user": "U1", "text": "runs", "channel": "D1", "ts": "2.1"}}).encode()
    client.post("/slack/events", content=dm, headers=_slack_headers(dm))
    assert sent == [("slack", "C1", "r1  todo  running  $0.01"),
                    ("slack", "C1", C.not_allowed("slack", "U9")),
                    ("slack", "D1", "r1  todo  running  $0.01")]


def test_a_slash_command_that_takes_longer_is_answered_later(monkeypatch, server) -> None:
    client, sent = server
    calls = _platform(monkeypatch, (200, {}))

    async def slow(text, reply, who=""):
        await asyncio.sleep(2.2)
        return "42"

    monkeypatch.setattr(client.app.state.bot, "handle", slow)

    def ask(url: str) -> str:
        body = urlencode({"user_id": "U1", "channel_id": "C1", "text": "how many", "response_url": url}).encode()
        return client.post("/slack/command", content=body, headers=_slack_headers(body)).json()["text"]

    assert ask("https://hooks.slack.com/commands/1") == ask("https://evil.test/") == "Working on it."
    end = time.time() + 5
    while time.time() < end and not (calls and sent):
        time.sleep(0.05)
    assert calls == ["POST /commands/1"] and sent == [("slack", "C1", "42")]


def test_a_whatsapp_message_is_acted_on_once_and_in_time(server) -> None:
    client, sent = server

    def post(mid: str, age: float) -> None:
        body = json.dumps({"entry": [{"changes": [{"value": {"messages": [
            {"id": mid, "timestamp": str(int(time.time() - age)), "from": "905551112233", "type": "text", "text": {"body": "runs"}}]}}]}]}).encode()
        client.post("/whatsapp/webhook", content=body, headers=_wa_headers(body))

    post("m1", 5)
    post("m1", 5)  # Meta sends it again
    post("m2", 7200)  # the server was off for two hours
    assert [t[:20] for _, _, t in sent] == ["r1  todo  running  $", "Your message 'runs' "]


def test_the_slash_command(server) -> None:
    client, _ = server
    body = urlencode({"user_id": "U1", "channel_id": "C1", "text": "learn todo 0.2"}).encode()
    r = client.post("/slack/command", content=body, headers={**_slack_headers(body),
                                                             "Content-Type": "application/x-www-form-urlencoded"})
    assert r.status_code == 200 and r.json()["text"].startswith("Started run r2 for todo (budget $0.20)")


def test_whatsapp_verify_and_messages(server) -> None:
    client, sent = server
    q = {"hub.mode": "subscribe", "hub.verify_token": "verify-me", "hub.challenge": "1234"}
    assert client.get("/whatsapp/webhook", params=q).text == "1234"
    assert client.get("/whatsapp/webhook", params={**q, "hub.verify_token": "no"}).status_code == 403

    def msg(sender: str, text: str) -> bytes:
        return json.dumps({"entry": [{"changes": [{"value": {"messages": [
            {"from": sender, "type": "text", "text": {"body": text}}]}}]}]}).encode()

    body = msg("905551112233", "status r1")
    assert client.post("/whatsapp/webhook", content=body, headers=_wa_headers(body)).status_code == 200
    body = msg("15550000000", "runs")
    client.post("/whatsapp/webhook", content=body, headers=_wa_headers(body))
    assert client.post("/whatsapp/webhook", content=body, headers=_wa_headers(body, "x")).status_code == 401
    assert sent[0] == ("whatsapp", "905551112233", "Run r1 (todo): running, $0.01")
    assert sent[1] == ("whatsapp", "15550000000", C.not_allowed("whatsapp", "15550000000"))
    assert len(sent) == 2


def test_the_real_senders_call_the_platform_apis(monkeypatch) -> None:
    calls = []

    class Client:
        def __init__(self, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, json, headers):
            calls.append((url, json, headers["Authorization"]))
            return httpx.Response(200, json={"ok": True})

    monkeypatch.setattr(httpx, "AsyncClient", Client)
    monkeypatch.setenv("NIGHTSKILL_SLACK_BOT_TOKEN", "xoxb-1")
    monkeypatch.setenv("NIGHTSKILL_WHATSAPP_TOKEN", "wa-1")
    monkeypatch.setenv("NIGHTSKILL_WHATSAPP_PHONE_NUMBER_ID", "123")
    run(C.slack_post("C1", "hi", "1.1"))
    run(C.whatsapp_send("905551112233", "hi"))
    assert calls[0] == ("https://slack.com/api/chat.postMessage", {"channel": "C1", "text": "hi", "thread_ts": "1.1"},
                        "Bearer xoxb-1")
    assert calls[1] == ("https://graph.facebook.com/v21.0/123/messages",
                        {"messaging_product": "whatsapp", "to": "905551112233", "type": "text", "text": {"body": "hi"}},
                        "Bearer wa-1")


def _platform(monkeypatch, *answers) -> list[str]:
    """Slack and Meta answer with these, one per call; an exception is raised. Returns the calls made."""
    real, left, calls = httpx.AsyncClient, list(answers), []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(f"{req.method} {req.url.path}")
        a = left.pop(0)
        if isinstance(a, Exception):
            raise a
        return httpx.Response(a[0], json=a[1], headers={"Retry-After": "0"})

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    for var, value in {"SLACK_BOT_TOKEN": "xoxb-secret", "WHATSAPP_TOKEN": "wa-secret", "WHATSAPP_PHONE_NUMBER_ID": "123"}.items():
        monkeypatch.setenv(f"NIGHTSKILL_{var}", value)
    return calls


def test_an_answer_that_does_not_arrive_is_logged_with_what_to_do(monkeypatch, caplog) -> None:
    _platform(monkeypatch, (200, {"ok": False, "error": "invalid_auth"}),
              (200, {"ok": False, "error": "missing_scope", "needed": "chat:write"}),
              (401, {"error": {"code": 190, "message": "Session has expired"}}))
    assert not run(C.slack_post("C1", "hi")) and "NIGHTSKILL_SLACK_BOT_TOKEN" in caplog.text
    assert not run(C.slack_post("C1", "hi")) and "add the scope chat:write" in caplog.text
    assert not run(C.whatsapp_send("905551112233", "hi")) and "Session has expired" in caplog.text
    assert "secret" not in caplog.text


def test_a_message_is_sent_again_only_when_it_did_not_arrive(monkeypatch, caplog) -> None:
    monkeypatch.setattr(C.asyncio, "sleep", lambda s, real=asyncio.sleep: real(0))
    calls = _platform(monkeypatch, httpx.ConnectError("x"), (200, {"ok": True}), (429, {}), (200, {"ok": True}),
                      httpx.ReadTimeout("x"))
    assert run(C.slack_post("C1", "hi")) and run(C.slack_post("C1", "hi")) and len(calls) == 4
    assert not run(C.slack_post("C1", "hi")) and len(calls) == 5  # it may have arrived
    assert "ReadTimeout" in caplog.text


def test_the_token_is_checked_without_sending(monkeypatch) -> None:
    calls = _platform(monkeypatch, (200, {"ok": True}), (200, {"id": "123"}), (200, {"ok": False, "error": "token_revoked"}))
    assert run(C.check_token("slack")) == "" and run(C.check_token("whatsapp")) == ""
    assert "install the Slack app again" in run(C.check_token("slack"))
    assert calls[:2] == ["POST /api/auth.test", "GET /v21.0/123"]


def test_whatsapp_says_later_that_a_message_did_not_arrive(server, caplog) -> None:
    client, sent = server
    body = json.dumps({"entry": [{"changes": [{"value": {"statuses": [
        {"status": "delivered"}, {"status": "failed", "errors": [{"code": 131047, "title": "Re-engagement message"}]}]}}]}]}).encode()
    assert client.post("/whatsapp/webhook", content=body, headers=_wa_headers(body)).status_code == 200
    assert "within 24 hours" in caplog.text and sent == []


def test_chat_commands_in_the_terminal(monkeypatch) -> None:
    res = CliRunner().invoke(cli, ["chat", "try", "help"])
    assert res.exit_code == 0 and "approve ID" in res.output
    for var in ("NIGHTSKILL_SLACK_SIGNING_SECRET", "NIGHTSKILL_SLACK_BOT_TOKEN", "NIGHTSKILL_WHATSAPP_APP_SECRET"):
        monkeypatch.delenv(var, raising=False)
    res = CliRunner().invoke(cli, ["chat", "serve"])
    assert res.exit_code != 0 and "neither Slack nor WhatsApp is set up" in res.output
