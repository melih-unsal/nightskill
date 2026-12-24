"""Telegram: messages read by long polling, allowed people, and the report of a run, against a local Bot API."""

from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from typer.testing import CliRunner

from nightskill import chat as C
from nightskill import heal as H
from nightskill import notify as N
from nightskill.cli import app as cli

TOKEN = "123456:very-secret_part"


class BotApi:
    """The Bot API of one bot: hands out `updates` as Telegram does and keeps what was sent."""

    def __init__(self) -> None:
        self.updates: list[dict] = []
        self.sent: list[tuple[str, dict]] = []
        self.asked: list[dict] = []
        self.answers: dict[str, list[tuple[int, dict]]] = {}  # method -> what it says next instead of ok
        api = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                raw = self.rfile.read(int(self.headers["Content-Length"]))
                _, bot, method = self.path.split("/")
                form = "multipart" in self.headers["Content-Type"]
                body = {"form": raw} if form else json.loads(raw)
                code, out = 200, {"ok": True, "result": {}}
                if bot != f"bot{TOKEN}":
                    code, out = 401, {"ok": False, "error_code": 401, "description": "Unauthorized"}
                elif api.answers.get(method):
                    code, out = api.answers[method].pop(0)
                elif method == "getUpdates":
                    api.asked.append(body)
                    api.updates = [u for u in api.updates if u["update_id"] >= body.get("offset", 0)]
                    out["result"] = api.updates
                else:
                    api.sent.append((method, body))
                data = json.dumps(out).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def write(self, n: int, text: str, who: int = 7, chat: str = "private", ago: float = 0) -> None:
        self.updates.append({"update_id": n, "message": {
            "from": {"id": who, "is_bot": False}, "chat": {"id": who if chat == "private" else -5, "type": chat},
            "date": int(time.time() - ago), "text": text}})

    def texts(self) -> list[str]:
        return [b["text"] for m, b in self.sent if m == "sendMessage"]


@pytest.fixture
def api(monkeypatch):
    a = BotApi()
    monkeypatch.setenv("NIGHTSKILL_TELEGRAM_API_URL", a.url)
    monkeypatch.setenv("NIGHTSKILL_TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("NIGHTSKILL_TELEGRAM_ALLOWED_USERS", "7")
    yield a
    a.server.shutdown()
    a.server.server_close()


@pytest.fixture
def bot(tmp_path):
    b = C.Bot(api="http://api.test", notes=tmp_path / "chat_runs.json")
    b.got = []

    async def handle(text, reply, who=""):
        b.got.append((text, who))
        return f"did {text}"

    b.handle = handle
    return b


def run(coro):
    return asyncio.run(coro)


def test_a_message_is_answered_and_never_asked_for_again(api, bot) -> None:
    api.write(10, "add milk")
    t = C.Telegram(bot, inline=True)
    assert run(t.once())
    assert bot.got == [("add milk", "telegram 7")] and api.texts() == ["did add milk"]
    assert api.asked[0]["allowed_updates"] == ["message"] and "offset" not in api.asked[0]
    assert run(t.once()) and api.asked[1]["offset"] == 11 and len(bot.got) == 1


def test_a_message_is_not_acted_on_twice_after_a_restart(api, bot) -> None:
    api.write(10, "add milk")
    run(C.Telegram(bot, inline=True).once())
    run(C.Telegram(bot, inline=True).once())  # started again before Telegram heard that 10 is done
    assert len(bot.got) == 1 and len(api.texts()) == 1


def test_a_late_message_is_not_acted_on(api, bot) -> None:
    api.write(1, "delete everything", ago=C.LATE_S + 60)
    run(C.Telegram(bot, inline=True).once())
    assert bot.got == [] and "arrived late" in api.texts()[0]


def test_nobody_is_allowed_by_default(api, bot, monkeypatch) -> None:
    api.write(1, "tools", who=8)
    run(C.Telegram(bot, inline=True).once())
    assert bot.got == [] and "NIGHTSKILL_TELEGRAM_ALLOWED_USERS=8" in api.texts()[0]
    monkeypatch.setenv("NIGHTSKILL_TELEGRAM_ALLOWED_USERS", "")
    assert not C.allowed("telegram", "7") and not C.allowed("telegram", "")


def test_groups_and_what_is_not_text_are_left_alone(api, bot) -> None:
    api.write(1, "tools", chat="supergroup")
    api.updates += [{"update_id": 2, "message": {"from": {"id": 7}, "chat": {"id": 7, "type": "private"}, "photo": []}},
                    {"update_id": 3, "edited_message": {"text": "x"}}]
    run(C.Telegram(bot, inline=True).once())
    assert bot.got == [] and api.sent == []


def test_what_is_wrong_is_said_once_and_the_token_never(api, bot, monkeypatch, caplog) -> None:
    caplog.set_level(logging.DEBUG)
    for name in ("httpx", "httpcore"):  # put back afterwards by monkeypatch
        monkeypatch.setattr(logging.getLogger(name), "level", logging.DEBUG)
    t = C.Telegram(bot, inline=True)
    api.answers["getUpdates"] = [(409, {"ok": False, "description": "Conflict: terminated by other getUpdates request"})] * 2
    assert not run(t.once()) and not run(t.once())
    assert caplog.text.count("another program reads this bot's messages") == 1
    api.write(1, "tools")
    run(t.once())
    assert api.texts() == ["did tools"]
    monkeypatch.setenv("NIGHTSKILL_TELEGRAM_API_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(C.asyncio, "sleep", lambda s, real=asyncio.sleep: real(0))
    assert not run(C.telegram_send("7", "hi"))
    assert "secret" not in caplog.text and "123456" not in caplog.text


def test_the_token_is_checked(api, monkeypatch) -> None:
    assert run(C.check_token("telegram")) == "" and api.sent == [("getMe", {})]
    monkeypatch.setenv("NIGHTSKILL_TELEGRAM_BOT_TOKEN", "123456:other")
    assert "@BotFather" in run(C.check_token("telegram"))
    monkeypatch.setenv("NIGHTSKILL_TELEGRAM_BOT_TOKEN", "123/../x")
    assert "not a bot token" in run(C.check_token("telegram"))


def test_too_many_messages_waits_as_long_as_telegram_says(api, monkeypatch) -> None:
    waits = []
    monkeypatch.setattr(C.asyncio, "sleep", lambda s, real=asyncio.sleep: (waits.append(s), real(0))[1])
    api.answers["sendMessage"] = [(429, {"ok": False, "parameters": {"retry_after": 3}})]
    assert run(C.telegram_send("7", "hi")) and api.texts() == ["hi"] and waits == [3]


def test_the_commands_the_bot_starts_do_not_get_the_token(api) -> None:
    assert not [k for k in C.child_env() if "TELEGRAM" in k]


def test_telegram_alone_opens_no_port(api, monkeypatch) -> None:
    served = []

    async def serve(bot=None):
        served.append(True)

    monkeypatch.setattr(C, "serve_telegram", serve)
    monkeypatch.setattr(C, "create_app", lambda *a: pytest.fail("a web server for Telegram alone"))
    for var in ("NIGHTSKILL_SLACK_SIGNING_SECRET", "NIGHTSKILL_WHATSAPP_APP_SECRET"):
        monkeypatch.delenv(var, raising=False)
    res = CliRunner().invoke(cli, ["chat", "serve"])
    assert res.exit_code == 0 and served and "telegram: answers 7" in res.output, res.output


# The report of a run


def _specs(d: Path) -> Path:
    (d / "mcp_server").mkdir(parents=True)
    (d / "mcp_server" / "tool_specs.json").write_text(json.dumps({
        "todo_done": {"name": "todo_done", "tests": [{"args": [{"name": "title", "value": "x"}], "setup": [{"tool": "todo_add"}]}]},
        "todo_add": {"name": "todo_add", "tests": [{"args": [{"name": "title", "value": "Buy milk"}], "setup": []}]}}))
    return d


def test_a_learning_run_ends_with_a_report_and_its_last_picture(api, monkeypatch, tmp_path) -> None:
    from nightskill import lite

    out = _specs(tmp_path / "todo")
    shot = tmp_path / "shot.png"
    shot.write_bytes(b"PNGDATA")
    monkeypatch.setattr(N, "last_screenshot", lambda run_id: str(shot))
    monkeypatch.setattr(lite, "run_lite", lambda *a, **k: {
        "run_id": "r1", "app": "todo", "status": "done", "seconds": 130, "cost_usd": 0.0312, "error": None,
        "verified": ["todo_done", "todo_add"], "failed": {"todo_sort": "click failed:\n element not found"}, "outputs": str(out)})
    res = CliRunner().invoke(cli, ["learn", "todo", "--lite", "--no-browser", "--notify", "telegram"])
    assert res.exit_code == 0 and "Report sent in Telegram." in res.output, res.output
    assert api.texts() == ['todo: learning done in 2 min\n2 verified tools: todo_done, todo_add\n1 failed:\n'
                           '- todo_sort: click failed: element not found\nCost: $0.03\nTry: run todo_add title="Buy milk"']
    method, body = api.sent[1]
    assert method == "sendPhoto" and b"PNGDATA" in body["form"] and b'name="photo"' in body["form"]


def test_a_run_that_cannot_start_is_reported(api, monkeypatch) -> None:
    from nightskill import lite

    def no(*a, **k):
        raise lite.LiteError("no model key", "run nightskill init")

    monkeypatch.setattr(lite, "run_lite", no)
    res = CliRunner().invoke(cli, ["learn", "todo", "--lite", "--notify", "telegram"])
    assert res.exit_code != 0 and api.texts() == ["todo: learning did not start\nError: no model key"]


def test_notify_is_checked_before_the_run(monkeypatch) -> None:
    from nightskill import lite

    monkeypatch.setattr(lite, "run_lite", lambda *a, **k: pytest.fail("started without a bot"))
    monkeypatch.delenv("NIGHTSKILL_TELEGRAM_BOT_TOKEN", raising=False)
    res = CliRunner().invoke(cli, ["learn", "todo", "--lite", "--notify", "telegram"])
    assert res.exit_code == 2 and "@BotFather" in res.output
    monkeypatch.setenv("NIGHTSKILL_TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("NIGHTSKILL_TELEGRAM_ALLOWED_USERS", "")
    assert "NIGHTSKILL_TELEGRAM_ALLOWED_USERS" in CliRunner().invoke(cli, ["heal", "todo", "--notify", "telegram"]).output
    assert "does not know 'mail'" in CliRunner().invoke(cli, ["learn", "todo", "--lite", "--notify", "mail"]).output


@pytest.fixture
def healed(api, monkeypatch, tmp_path):
    """`heal todo` with these results of the tests, and a repair that fixes only todo_add."""
    from nightskill import lite, safety

    out = _specs(tmp_path / "todo")
    monkeypatch.setattr(safety, "server_dir", lambda app: out / "mcp_server")
    monkeypatch.setattr("nightskill.generation.render.failures", lambda app: {})
    monkeypatch.setattr(lite, "start_slot", lambda *a, **k: (None, None, "a browser"))
    monkeypatch.setattr(lite, "ensure_chromium", lambda c: None)
    monkeypatch.setattr(lite, "run_lite", lambda *a, **k: {
        "run_id": "r1", "app": "todo", "status": "done", "cost_usd": 0.004, "verified": ["todo_add"], "outputs": str(out),
        "failed": {}, "error": None})

    def heal(working, failing, *more, error=""):
        monkeypatch.setattr(H, "check", lambda d, url: {"ok": not failing, "working": working, "failing": failing, "untested": [],
                                                        "blocked": [], "tests": 2, "error": error, "seconds": 1, "app": "todo"})
        return CliRunner().invoke(cli, ["heal", "todo", "--lite", "--notify", "telegram", *more])

    return heal


def test_heal_writes_nothing_when_all_is_well(api, healed) -> None:
    res = healed(["todo_add"], {})
    assert res.exit_code == 0 and api.sent == [], res.output


def test_heal_tells_what_broke_and_what_was_repaired(api, healed) -> None:
    healed([], {"todo_add": "element not found", "todo_done": "click failed"})
    assert api.texts() == ['todo: repaired 1 of 2 broken tools\nRepaired: todo_add\n1 failed:\n- todo_done: click failed\n'
                           'Cost: $0.0040\nTry: run todo_add title="Buy milk"']
    healed(["todo_add"], {"todo_done": "click failed"}, "--check-only")
    assert api.texts()[1] == "todo: 1 of 2 tools are broken\n1 failed:\n- todo_done: click failed"


def test_heal_tells_when_it_could_not_test(api, healed) -> None:
    healed([], {}, error="ConnectError: connection refused")
    assert api.texts()[0].startswith("todo: its tools could not be tested\nError: the tests of todo did not run")


def test_the_schedule_passes_it_on(api, healed, monkeypatch, tmp_path) -> None:
    env = tmp_path / ".env"
    monkeypatch.setenv("NIGHTSKILL_ENV_FILE", str(env))
    res = CliRunner().invoke(cli, ["schedule", "todo", "--lite", "--notify", "telegram", "--print"])
    assert "--notify telegram" in res.output and "not in your .env file" in res.output.replace("\n", " ")
    env.write_text(f"NIGHTSKILL_TELEGRAM_BOT_TOKEN={TOKEN}\nNIGHTSKILL_TELEGRAM_ALLOWED_USERS=7\n")
    res = CliRunner().invoke(cli, ["schedule", "todo", "--lite", "--notify", "telegram", "--print"])
    assert "warning" not in res.output and "secret" not in res.output


def test_the_last_picture_of_a_run(monkeypatch, tmp_path) -> None:
    from nightskill.config import get_settings

    monkeypatch.setattr(type(get_settings()), "runs_dir", tmp_path, raising=False)
    assert N.last_screenshot("r1") is None
    (tmp_path / "r1" / "shots").mkdir(parents=True)
    for n in ("a", "b"):
        (tmp_path / "r1" / "shots" / f"{n}.png").write_bytes(b"x")
        time.sleep(0.01)
    assert N.last_screenshot("r1").endswith("b.png")
