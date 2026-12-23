"""Talk to nightskill from Slack or WhatsApp: start runs, follow them, approve tool calls, heal and test apps.

    nightskill chat serve                 the webhook server (Slack events and slash command, WhatsApp Cloud API)
    nightskill chat try "approvals"       the same commands in the terminal, without a platform

Commands (in a DM, after @nightskill in a channel, or after /nightskill):

    learn APP [BUDGET]    start a run; you get a message when it is done
    runs | status RUN     the latest runs, or one run
    approvals             tool calls waiting for an approval
    approve ID | deny ID  answer one
    heal APP              test the tools of APP and repair the broken ones
    qa URL                look for bugs in a web app
    hub | search WORDS    the apps in the hub
    help

Only the people you allow can use it (NIGHTSKILL_SLACK_ALLOWED_USERS, NIGHTSKILL_WHATSAPP_ALLOWED_NUMBERS): an
empty list allows nobody. Each request is checked against the platform's signature before anything runs.
"""

# No `from __future__ import annotations` here: FastAPI reads the handlers' annotations at runtime, and it is
# imported inside create_app() so that the rest of nightskill works without the server extra.
import asyncio
import hashlib
import hmac
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

import httpx

Send = Callable[[str], Awaitable[None]]

HELP = """nightskill commands:
learn APP [BUDGET]  start a run (you get a message when it is done)
runs  |  status RUN  the latest runs, or one run
approvals  |  approve ID  |  deny ID  tool calls waiting for you
heal APP  test the tools of APP and repair the broken ones
qa URL  look for bugs in a web app
hub  |  search WORDS  apps already learned
help"""

SLACK_API = "https://slack.com/api"
GRAPH_API = "https://graph.facebook.com/v21.0"


def _api_url() -> str:
    from nightskill.config import get_settings

    return (env("NIGHTSKILL_API_URL") or get_settings().api_url).rstrip("/")


def env(name: str) -> str:
    return os.environ.get(name, "").strip()


def allowed(platform: str, user: str) -> bool:
    raw = env("NIGHTSKILL_SLACK_ALLOWED_USERS" if platform == "slack" else "NIGHTSKILL_WHATSAPP_ALLOWED_NUMBERS")
    users = {u.strip().lstrip("+") for u in raw.split(",") if u.strip()}
    return "*" in users or user.lstrip("+") in users


def not_allowed(platform: str, user: str) -> str:
    var = "NIGHTSKILL_SLACK_ALLOWED_USERS" if platform == "slack" else "NIGHTSKILL_WHATSAPP_ALLOWED_NUMBERS"
    return f"You are not allowed to use this nightskill. The owner can add you: {var}={user}"


# signatures ----------------------------------------------------------------------------------------------------


def slack_signature_ok(body: bytes, timestamp: str, signature: str, secret: str | None = None,
                       now: float | None = None) -> bool:
    """Slack's v0 signature: HMAC-SHA256 of "v0:timestamp:body" with the signing secret, at most 5 minutes old."""
    secret = secret if secret is not None else env("NIGHTSKILL_SLACK_SIGNING_SECRET")
    if not secret or not timestamp or not signature:
        return False
    try:
        if abs((now or time.time()) - int(timestamp)) > 300:
            return False
    except ValueError:
        return False
    mac = hmac.new(secret.encode(), b"v0:" + timestamp.encode() + b":" + body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(f"v0={mac}", signature)


def whatsapp_signature_ok(body: bytes, signature: str, secret: str | None = None) -> bool:
    """Meta's X-Hub-Signature-256: "sha256=" + HMAC-SHA256 of the body with the app secret."""
    secret = secret if secret is not None else env("NIGHTSKILL_WHATSAPP_APP_SECRET")
    if not secret or not signature:
        return False
    mac = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(f"sha256={mac}", signature)


# the commands ----------------------------------------------------------------------------------------------------


@dataclass
class Bot:
    """The commands, whatever the platform. `api` is the nightskill API, `run_cli` runs a nightskill command in the
    background (heal, qa) and returns its output."""

    api: str = field(default_factory=lambda: _api_url())
    watched: dict[str, Send] = field(default_factory=dict)  # run id -> where to say it is done
    last_status: dict[str, str] = field(default_factory=dict)
    told_approvals: set[str] = field(default_factory=set)
    tasks: set[asyncio.Task] = field(default_factory=set)

    async def _api(self, method: str, path: str, **kw: Any) -> Any:
        async with httpx.AsyncClient(base_url=self.api, timeout=30) as c:
            r = await c.request(method, path, **kw)
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail")
            except ValueError:
                detail = r.text
            raise RuntimeError(f"{detail or r.status_code}")
        return r.json()

    async def run_cli(self, *args: str, timeout: float = 3600) -> tuple[int, str]:
        exe = shutil.which("nightskill")
        cmd = [exe, *args] if exe else [sys.executable, "-m", "nightskill.cli", *args]
        proc = await asyncio.create_subprocess_exec(*cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                    env={**os.environ, "NIGHTSKILL_NO_BROWSER": "1", "COLUMNS": "100",
                                                         "NO_COLOR": "1"})
        try:
            out, _ = await asyncio.wait_for(proc.communicate(), timeout)
        except TimeoutError:
            proc.kill()
            return 1, f"nightskill {' '.join(args)} took longer than {timeout:.0f}s and was stopped"
        return proc.returncode or 0, out.decode(errors="ignore")

    def background(self, coro: Awaitable[None]) -> None:
        task = asyncio.ensure_future(coro)
        self.tasks.add(task)
        task.add_done_callback(self._ended)

    def _ended(self, task: asyncio.Task) -> None:
        self.tasks.discard(task)
        if not task.cancelled() and task.exception():
            logging.getLogger("uvicorn.error").error("an answer failed", exc_info=task.exception())

    async def handle(self, text: str, reply: Send) -> str:
        """The answer to one message. Long jobs answer now that they started, then `reply` when they are done."""
        words = re.sub(r"<@[A-Z0-9]+>", "", text or "").strip().split()
        if not words:
            return HELP
        cmd, args = words[0].lower().lstrip("/"), words[1:]
        try:
            if cmd in ("help", "?", "start"):
                return HELP
            if cmd == "learn":
                return await self.learn(args, reply)
            if cmd == "runs":
                return await self.runs()
            if cmd == "status":
                return await self.status(args[0]) if args else await self.runs()
            if cmd == "approvals":
                return self.approvals()
            if cmd in ("approve", "deny") and args:
                return self.decide(args[0], cmd == "approve")
            if cmd == "heal" and args:
                return self.job(["heal", args[0]], f"Healing {args[0]}: testing its tools now.", reply)
            if cmd == "qa" and args:
                return self.job(["qa", args[0], "--fail-on", "never"], f"Testing {args[0]} for bugs.", reply)
            if cmd == "hub":
                return self.hub()
            if cmd == "search" and args:
                return self.hub(" ".join(args))
        except httpx.HTTPError:
            return f"The nightskill API at {self.api} does not answer. Start it (docker compose up), then try again."
        except Exception as exc:  # noqa: BLE001  (a chat answer, never a crash of the server)
            return f"That did not work: {exc}"
        return f"I do not know '{cmd}'.\n\n{HELP}"

    async def learn(self, args: list[str], reply: Send) -> str:
        if not args:
            return "Which app? learn APP [BUDGET], for example: learn todo 0.5"
        body: dict[str, Any] = {"app": args[0]}
        if len(args) > 1:
            try:
                body["budget_usd"] = float(args[1].lstrip("$"))
            except ValueError:
                return f"'{args[1]}' is not a budget: learn {args[0]} 0.5"
        run = await self._api("POST", "/api/runs", json=body)
        self.watched[run["id"]] = reply
        self.last_status[run["id"]] = run.get("status", "pending")
        return f"Started run {run['id']} for {args[0]} (budget ${run.get('budget_usd', 0):.2f}). I will tell you when it is done."

    async def runs(self) -> str:
        rows = await self._api("GET", "/api/runs", params={"limit": 8})
        if not rows:
            return "No run yet. Start one: learn APP"
        return "\n".join(f"{r['id']}  {r['app']}  {r['status']}  ${float(r.get('cost_usd') or 0):.2f}" for r in rows)

    async def status(self, run_id: str) -> str:
        r = await self._api("GET", f"/api/runs/{run_id}")
        return describe_run(r)

    def approvals(self) -> str:
        from nightskill import approvals

        rows = approvals.requests()
        if not rows:
            return "No tool call is waiting for your approval."
        return "\n".join(approval_line(a) for a in rows[:10]) + "\n\nAnswer with: approve ID or deny ID"

    def decide(self, aid: str, approve: bool) -> str:
        from nightskill import approvals

        try:
            a = approvals.decide_request(aid, approve)
        except KeyError:
            return f"There is no request {aid}. approvals lists the waiting ones."
        except ValueError as exc:
            return str(exc)
        self.told_approvals.add(aid)
        if approve:
            return f"Approved {a['tool']}: it runs once when the agent calls it again within {a['valid_minutes']} minutes."
        return f"Denied {a['tool']}: the agent is told not to call it again."

    def job(self, args: list[str], started: str, reply: Send) -> str:
        async def run() -> None:
            code, out = await self.run_cli(*args)
            await reply(summarize_output(args[0], code, out))

        self.background(run())
        return started + " I will send the result."

    def hub(self, query: str = "") -> str:
        from nightskill import hub

        index = hub.load_index()
        if query:
            found = hub.search(query, index, limit=5)
            if not found:
                return f"Nothing in the hub matches '{query}'."
            return "\n".join(f"{m['app']['name']}: {', '.join(m['tools'][:4]) or m['app'].get('title', '')}"
                             for m in found) + "\n\nInstall on your machine: nightskill install APP"
        apps = index.get("apps") or []
        return "\n".join(f"{a['name']}  {a.get('tools_count', len(a.get('tools') or []))} tools  {a.get('title', '')}"
                         for a in apps[:20]) or "The hub is empty."

    # what happens without a message: runs finishing, new approval requests --------------------------------------

    async def poll(self, notify: Send | None) -> None:
        for run_id, reply in list(self.watched.items()):
            try:
                r = await self._api("GET", f"/api/runs/{run_id}")
            except Exception:  # noqa: BLE001
                continue
            if r.get("status") != self.last_status.get(run_id):
                self.last_status[run_id] = r.get("status", "")
                if r.get("status") in ("done", "failed", "stopped", "paused"):
                    await reply(describe_run(r))
                    if r.get("status") != "paused":
                        self.watched.pop(run_id, None)
        if notify is None:
            return
        from nightskill import approvals

        for a in approvals.requests():
            if a["id"] not in self.told_approvals:
                self.told_approvals.add(a["id"])
                await notify("An agent is waiting for your approval:\n" + approval_line(a)
                             + f"\nReply approve {a['id']} or deny {a['id']}")


def approval_line(a: dict[str, Any]) -> str:
    args = json.dumps(a.get("params") or {})[:120]
    return f"{a['id']}  {a.get('app')}  {a.get('tool')} {args}  ({a.get('why', '')[:80]})"


def describe_run(r: dict[str, Any]) -> str:
    s = r.get("summary") or {}
    tools = [t["name"] for t in s.get("tools") or [] if isinstance(t, dict) and t.get("status") == "verified"]
    line = f"Run {r['id']} ({r.get('app')}): {r.get('status')}, ${float(r.get('cost_usd') or 0):.2f}"
    if isinstance(tools, list) and tools:
        line += f", {len(tools)} verified tools: {', '.join(map(str, tools[:6]))}"
    if r.get("error"):
        line += f"\n{str(r['error'])[:300]}"
    if r.get("status") == "paused" and r.get("pause_reason"):
        line += f"\nPaused: {str(r['pause_reason'])[:300]}"
    return line


def summarize_output(command: str, code: int, out: str) -> str:
    """The last lines of a nightskill command, without the table borders, for a chat message."""
    lines = [ln.strip(" │┃|") for ln in out.splitlines()]
    lines = [ln for ln in lines if ln and not re.fullmatch(r"[\s━─┏┓┗┛┡┩└┘┌┐╇┼┳┻┯┷╋+=-]*", ln)
             and "generated_tests_ran" not in ln]
    head = f"{command}: {'done' if code == 0 else 'finished with problems'}"
    return head + "\n" + "\n".join(lines[-15:])[:3000]


# Slack --------------------------------------------------------------------------------------------------------


async def slack_post(channel: str, text: str, thread_ts: str | None = None) -> bool:
    token = env("NIGHTSKILL_SLACK_BOT_TOKEN")
    if not token:
        return not_sent("slack", "NIGHTSKILL_SLACK_BOT_TOKEN is not set")
    body: dict[str, Any] = {"channel": channel, "text": text[:3900]}
    if thread_ts:
        body["thread_ts"] = thread_ts
    code, data = await _post(f"{env('NIGHTSKILL_SLACK_API_URL') or SLACK_API}/chat.postMessage", token, body)
    if code == 200 and data.get("ok"):
        return True
    return not_sent("slack", slack_problem(code, data))  # Slack says no with a 200


async def whatsapp_send(to: str, text: str) -> bool:
    token, phone_id = env("NIGHTSKILL_WHATSAPP_TOKEN"), env("NIGHTSKILL_WHATSAPP_PHONE_NUMBER_ID")
    if not token or not phone_id:
        return not_sent("whatsapp", "NIGHTSKILL_WHATSAPP_TOKEN or NIGHTSKILL_WHATSAPP_PHONE_NUMBER_ID is not set")
    body = {"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text[:4000]}}
    code, data = await _post(f"{env('NIGHTSKILL_WHATSAPP_API_URL') or GRAPH_API}/{phone_id}/messages", token, body)
    return code == 200 or not_sent("whatsapp", whatsapp_problem(code, data))


# what went wrong ------------------------------------------------------------------------------------------------

SLACK_FIXES = {
    "invalid_auth": "copy the Bot User OAuth Token again to NIGHTSKILL_SLACK_BOT_TOKEN",
    "not_authed": "copy the Bot User OAuth Token again to NIGHTSKILL_SLACK_BOT_TOKEN",
    "token_revoked": "install the Slack app again and copy its new token to NIGHTSKILL_SLACK_BOT_TOKEN",
    "account_inactive": "install the Slack app again and copy its new token to NIGHTSKILL_SLACK_BOT_TOKEN",
    "not_in_channel": "invite the bot to the channel: /invite @nightskill",
    "channel_not_found": "invite the bot to the channel, and check the channel id",
}
WHATSAPP_FIXES = {
    190: "the token is wrong or has expired: put a new one in NIGHTSKILL_WHATSAPP_TOKEN (one of a system user does not expire)",
    131030: "a test number only writes to the numbers you added to its list, under WhatsApp, API Setup",
    131047: "WhatsApp lets a business write first only within 24 hours of the person's last message: write to the bot once",
}


def not_sent(platform: str, why: str) -> bool:
    """Says in the server's log that an answer did not arrive, and why. Always False."""
    logging.getLogger("uvicorn.error").error("%s: the message was not sent: %s", platform, why)
    return False


def slack_problem(code: int, data: dict[str, Any]) -> str:
    error = str(data.get("error") or f"HTTP {code}")
    fix = SLACK_FIXES.get(error, "")
    if error == "missing_scope":
        fix = f"add the scope {data.get('needed')} under OAuth & Permissions and install the app again"
    return f"{error} ({fix})" if fix else error


def whatsapp_problem(code: int, data: dict[str, Any]) -> str:
    err = data.get("error") if isinstance(data.get("error"), dict) else data
    fix = WHATSAPP_FIXES.get(err.get("code") or 0, "")
    said = str(err.get("message") or err.get("title") or data.get("error") or f"HTTP {code}")[:200]
    return f"{said} ({fix})" if fix else said


async def _post(url: str, token: str, body: dict[str, Any] | None) -> tuple[int, dict[str, Any]]:
    """(status, answer) of a call to a platform. It is made once more when it did not get through or came too fast.
    Without a body it only reads."""
    head = {"Authorization": f"Bearer {token}"}
    for last in (False, True):
        try:
            async with httpx.AsyncClient(timeout=15) as c:
                r = await (c.get(url, headers=head) if body is None else c.post(url, json=body, headers=head))
        except httpx.HTTPError as exc:
            if last or not isinstance(exc, httpx.ConnectError):  # after a timeout it may have arrived: not twice
                return 0, {"error": f"{type(exc).__name__}: no answer from {httpx.URL(url).host}"}
            await asyncio.sleep(1)
            continue
        if r.status_code == 429 and not last:
            wait = r.headers.get("Retry-After", "")
            await asyncio.sleep(min(int(wait) if wait.isdigit() else 1, 10))
            continue
        try:
            data = r.json()
        except ValueError:
            data = {}
        return r.status_code, data if isinstance(data, dict) else {}
    return 0, {}


async def check_token(platform: str) -> str:
    """Asks the platform whether its token works, without sending anything: "" or what is wrong."""
    if platform == "slack":
        code, data = await _post(f"{env('NIGHTSKILL_SLACK_API_URL') or SLACK_API}/auth.test",
                                 env("NIGHTSKILL_SLACK_BOT_TOKEN"), {})
        return "" if code == 200 and data.get("ok") else slack_problem(code, data)
    code, data = await _post(f"{env('NIGHTSKILL_WHATSAPP_API_URL') or GRAPH_API}/"
                             f"{env('NIGHTSKILL_WHATSAPP_PHONE_NUMBER_ID')}", env("NIGHTSKILL_WHATSAPP_TOKEN"), None)
    return "" if code == 200 else whatsapp_problem(code, data)


def whatsapp_failures(payload: dict[str, Any]) -> list[str]:
    """Why messages that WhatsApp first accepted did not arrive: it says so later, in a webhook of its own."""
    return [whatsapp_problem(0, err) for entry in payload.get("entry") or [] for change in entry.get("changes") or []
            for st in (change.get("value") or {}).get("statuses") or [] if st.get("status") == "failed"
            for err in st.get("errors") or [{"title": "failed"}]]


def whatsapp_messages(payload: dict[str, Any]) -> list[tuple[str, str]]:
    """(from, text) of the text messages in a WhatsApp Cloud API webhook."""
    out = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            for m in (change.get("value") or {}).get("messages") or []:
                if m.get("type") == "text" and m.get("from"):
                    out.append((m["from"], (m.get("text") or {}).get("body", "")))
    return out


# the server -----------------------------------------------------------------------------------------------------


def create_app(bot: Bot | None = None, poll_seconds: float = 5.0, inline: bool = False) -> Any:
    """The webhook server. `inline` answers before the webhook returns (tests); platforms want a fast 200, so the
    server answers in the background."""
    from contextlib import asynccontextmanager
    from urllib.parse import parse_qs

    from fastapi import FastAPI, Request, Response

    bot = bot or Bot()

    async def notify(text: str) -> None:
        if env("NIGHTSKILL_SLACK_NOTIFY_CHANNEL"):
            await slack_post(env("NIGHTSKILL_SLACK_NOTIFY_CHANNEL"), text)
        if env("NIGHTSKILL_WHATSAPP_NOTIFY_TO"):
            await whatsapp_send(env("NIGHTSKILL_WHATSAPP_NOTIFY_TO"), text)

    has_notify = bool(env("NIGHTSKILL_SLACK_NOTIFY_CHANNEL") or env("NIGHTSKILL_WHATSAPP_NOTIFY_TO"))

    @asynccontextmanager
    async def lifespan(_: Any):
        async def loop() -> None:
            while True:
                try:
                    await bot.poll(notify if has_notify else None)
                except Exception:  # noqa: BLE001
                    logging.getLogger("uvicorn.error").exception("looking for finished runs and approvals failed")
                await asyncio.sleep(poll_seconds)

        task = asyncio.create_task(loop()) if poll_seconds > 0 else None
        yield
        if task:
            task.cancel()

    app = FastAPI(title="nightskill chat", lifespan=lifespan)
    app.state.bot = bot
    seen: set[str] = set()  # Slack retries an event it thinks was not answered in time

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {"ok": True, "slack": bool(env("NIGHTSKILL_SLACK_SIGNING_SECRET")),
                "whatsapp": bool(env("NIGHTSKILL_WHATSAPP_APP_SECRET"))}

    @app.post("/slack/events")
    async def slack_events(request: Request) -> Response:
        body = await request.body()
        if not slack_signature_ok(body, request.headers.get("X-Slack-Request-Timestamp", ""),
                                  request.headers.get("X-Slack-Signature", "")):
            return Response("bad signature", status_code=401)
        data = json.loads(body or b"{}")
        if data.get("type") == "url_verification":
            return Response(json.dumps({"challenge": data.get("challenge")}), media_type="application/json")
        ev = data.get("event") or {}
        if data.get("event_id") in seen or ev.get("bot_id") or ev.get("subtype"):
            return Response("ok")
        seen.add(data.get("event_id", ""))
        # a mention anywhere, or any message in a DM; a channel message without a mention is not for the bot
        if ev.get("type") != "app_mention" and not (ev.get("type") == "message" and ev.get("channel_type") == "im"):
            return Response("ok")
        user, channel = ev.get("user", ""), ev.get("channel", "")
        thread = ev.get("thread_ts") or ev.get("ts")

        async def reply(text: str) -> None:
            await slack_post(channel, text, thread)

        async def answer() -> None:
            if not allowed("slack", user):
                await reply(not_allowed("slack", user))
                return
            await reply(await bot.handle(ev.get("text", ""), reply))

        if inline:
            await answer()
        else:
            bot.background(answer())  # Slack wants an answer within 3 seconds
        return Response("ok")

    @app.post("/slack/command")
    async def slack_command(request: Request) -> Response:
        body = await request.body()
        if not slack_signature_ok(body, request.headers.get("X-Slack-Request-Timestamp", ""),
                                  request.headers.get("X-Slack-Signature", "")):
            return Response("bad signature", status_code=401)
        form = {k: v[0] for k, v in parse_qs(body.decode()).items()}
        user, channel = form.get("user_id", ""), form.get("channel_id", "")
        if not allowed("slack", user):
            text = not_allowed("slack", user)
        else:
            async def reply(msg: str) -> None:
                await slack_post(channel, msg)

            text = await asyncio.wait_for(bot.handle(form.get("text", ""), reply), 2.5)
        return Response(json.dumps({"response_type": "ephemeral", "text": text}), media_type="application/json")

    @app.get("/whatsapp/webhook")
    async def whatsapp_verify(request: Request) -> Response:
        q = request.query_params
        token = env("NIGHTSKILL_WHATSAPP_VERIFY_TOKEN")
        if q.get("hub.mode") == "subscribe" and token and hmac.compare_digest(q.get("hub.verify_token", ""), token):
            return Response(q.get("hub.challenge", ""), media_type="text/plain")
        return Response("forbidden", status_code=403)

    @app.post("/whatsapp/webhook")
    async def whatsapp_message(request: Request) -> Response:
        body = await request.body()
        if not whatsapp_signature_ok(body, request.headers.get("X-Hub-Signature-256", "")):
            return Response("bad signature", status_code=401)
        data = json.loads(body or b"{}")
        for why in whatsapp_failures(data):
            not_sent("whatsapp", why)
        for sender, text in whatsapp_messages(data):
            async def reply(msg: str, to: str = sender) -> None:
                await whatsapp_send(to, msg)

            async def answer(text: str = text, sender: str = sender, reply: Send = reply) -> None:
                if not allowed("whatsapp", sender):
                    await reply(not_allowed("whatsapp", sender))
                    return
                await reply(await bot.handle(text, reply))

            if inline:
                await answer()
            else:
                bot.background(answer())
        return Response("ok")

    return app


def configured() -> list[str]:
    """Which platforms have what they need to answer."""
    out = []
    if env("NIGHTSKILL_SLACK_SIGNING_SECRET") and env("NIGHTSKILL_SLACK_BOT_TOKEN"):
        out.append("slack")
    if env("NIGHTSKILL_WHATSAPP_APP_SECRET") and env("NIGHTSKILL_WHATSAPP_TOKEN") and \
            env("NIGHTSKILL_WHATSAPP_PHONE_NUMBER_ID") and env("NIGHTSKILL_WHATSAPP_VERIFY_TOKEN"):
        out.append("whatsapp")
    return out
