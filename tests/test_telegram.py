"""Telegram: messages read by long polling, allowed people, against a local Bot API."""

from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from typer.testing import CliRunner

from nightskill import chat as C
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
