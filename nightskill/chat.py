"""Talk to nightskill from Slack, WhatsApp or Telegram: use the learned tools, start runs, heal and test apps.

    nightskill chat serve                 the webhook server (Slack events and slash command, WhatsApp Cloud API); Telegram is asked
                                          for new messages, so it needs no public address
    nightskill chat try "learn todo 0.5"  the same in the terminal, without a platform

In a DM, after @nightskill in a channel, or after /nightskill: what you want done, in your own words (assistant.py
picks the learned tool), or one of these commands:

    tools [APP]           the learned tools
    run TOOL NAME=VALUE   call one tool, without a model
    learn APP [BUDGET] [TASK]  start a run, for one task or the whole app; you get a message when it is done
    runs | status RUN     the latest runs, or one run
    heal APP              test the tools of APP and repair the broken ones
    qa URL                look for bugs in a web app
    hub | search WORDS    the apps in the hub
    help

Only the people you allow can use it (NIGHTSKILL_SLACK_ALLOWED_USERS, NIGHTSKILL_WHATSAPP_ALLOWED_NUMBERS,
NIGHTSKILL_TELEGRAM_ALLOWED_USERS): an empty list allows nobody. Each webhook is checked against the platform's
signature before anything runs.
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
import secrets
import shlex
import subprocess
import sys
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

Send = Callable[[str], Awaitable[None]]

HELP = """Say what you want done in your own words and I use the tools I learned, or use one of the nightskill commands:
tools [APP]  what I have learned
run TOOL NAME=VALUE  call one tool as it is
learn APP [BUDGET] [TASK]  start a run, for one task or the whole app (you get a message when it is done)
runs  |  status RUN  the latest runs, or one run
heal APP  test the tools of APP and repair the broken ones
qa URL  look for bugs in a web app
hub  |  search WORDS  apps already learned
help"""

SLACK_API = "https://slack.com/api"
GRAPH_API = "https://graph.facebook.com/v21.0"
TELEGRAM_API = "https://api.telegram.org"
ALLOWED = {"slack": "NIGHTSKILL_SLACK_ALLOWED_USERS", "whatsapp": "NIGHTSKILL_WHATSAPP_ALLOWED_NUMBERS",
           "telegram": "NIGHTSKILL_TELEGRAM_ALLOWED_USERS"}
NOTHING_LEARNED = "No app is learned on this computer yet: learn APP, or nightskill install APP for one from the hub."
TALK_S = 1800.0  # a message within this time may refer to the ones before it
LATE_S = 900.0  # a message that arrives later than this is not acted on
BEAT_S = 15.0  # a command that prints nothing is still noted as running this often


def _api_url() -> str:
    from nightskill.config import get_settings

    return (env("NIGHTSKILL_API_URL") or get_settings().api_url).rstrip("/")


def _runs_file() -> Path:
    from nightskill.config import get_settings

    return Path(get_settings().data_dir) / "chat_runs.json"


BOT_SETTINGS = ("NIGHTSKILL_SLACK_", "NIGHTSKILL_WHATSAPP_", "NIGHTSKILL_TELEGRAM_")


def child_env(**more: str) -> dict[str, str]:
    """The environment of a command the bot starts: nobody is there to answer, and the bot's tokens stay here."""
    mine = {k: v for k, v in os.environ.items() if not k.startswith(BOT_SETTINGS)}
    return {**mine, "NIGHTSKILL_NO_BROWSER": "1", "NIGHTSKILL_NO_ASK": "1", "COLUMNS": "100", "NO_COLOR": "1", **more}


def env(name: str) -> str:
    return os.environ.get(name, "").strip()


def allowed_users(platform: str) -> list[str]:
    return [u.strip().lstrip("+") for u in env(ALLOWED[platform]).split(",") if u.strip()]


def allowed(platform: str, user: str) -> bool:
    users = allowed_users(platform)
    return bool(user) and ("*" in users or user.lstrip("+") in users)


def late_answer(text: str) -> str:
    return f"Your message '{text[:80]}' arrived late, so I did nothing. Send it again if you still want it."


def not_allowed(platform: str, user: str) -> str:
    return f"You are not allowed to use this nightskill. The owner can add you: {ALLOWED[platform]}={user}"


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


def plain(text: str) -> str:
    """A message as it was typed: Slack sends a link as <https://x.y|x.y>, a mention as <@U1> and & as &amp;."""
    t = re.sub(r"<@[A-Z0-9]+(?:\|[^>]*)?>", "", text or "")
    t = re.sub(r"<((?:https?://|mailto:)[^|>]+)(?:\|[^>]*)?>", r"\1", t).replace("mailto:", "")
    return t.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&").strip()


# the commands ----------------------------------------------------------------------------------------------------


@dataclass
class Bot:
    """The commands, whatever the platform. `api` is the nightskill API, `run_cli` runs a nightskill command in the
    background (heal, qa) and returns its output."""

    api: str = field(default_factory=lambda: _api_url())
    watched: dict[str, Send] = field(default_factory=dict)  # run id -> where to say it is done
    last_status: dict[str, str] = field(default_factory=dict)
    tasks: set[asyncio.Task] = field(default_factory=set)
    talks: dict[str, tuple[float, list[str]]] = field(default_factory=dict)  # who -> last time, the last messages
    turn: asyncio.Lock = field(default_factory=asyncio.Lock)  # the apps are used by one request at a time
    notes: Path = field(default_factory=lambda: _runs_file())  # the runs of this computer, without the API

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

    async def run_cli(self, *args: str, timeout: float | None = 3600, said: Callable[[str], None] | None = None,
                      **more_env: str) -> tuple[int, str]:
        """Runs a nightskill command. `said` gets each line it prints, and "" now and then while it prints none."""
        proc = await asyncio.create_subprocess_exec(sys.executable, "-P", "-m", "nightskill", *args, stdin=subprocess.DEVNULL,
                                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, limit=1 << 20,
                                                    env=child_env(**more_env))
        lines: list[str] = []

        async def read() -> None:
            async for raw in proc.stdout:
                lines.append(raw.decode(errors="ignore"))
                if said:
                    said(lines[-1].strip())

        reader, end = asyncio.ensure_future(read()), time.monotonic() + (timeout or float("inf"))
        while not (await asyncio.wait({reader}, timeout=min(BEAT_S, max(0.0, end - time.monotonic()))))[0]:
            if time.monotonic() >= end:
                proc.kill()
                await proc.wait()
                reader.cancel()
                return 1, f"nightskill {' '.join(args)} took longer than {timeout:.0f}s and was stopped"
            if said:
                said("")
        await proc.wait()
        return proc.returncode or 0, "".join(lines)

    async def slot_up(self) -> bool:
        """Whether the sandbox of the Docker stack runs here; without it heal starts a browser of its own."""
        try:
            async with httpx.AsyncClient(timeout=2) as c:
                return (await c.get("http://localhost:7001/health")).status_code == 200
        except httpx.HTTPError:
            return False

    def background(self, coro: Awaitable[None]) -> None:
        task = asyncio.ensure_future(coro)
        self.tasks.add(task)
        task.add_done_callback(self._ended)

    def _ended(self, task: asyncio.Task) -> None:
        self.tasks.discard(task)
        if not task.cancelled() and task.exception():
            logging.getLogger("uvicorn.error").error("an answer failed", exc_info=task.exception())

    async def handle(self, text: str, reply: Send, who: str = "") -> str:
        """The answer to one message. Long jobs answer now that they started, then `reply` when they are done. `who`
        is the conversation a request in words may refer back to."""
        words = plain(text).split()
        if not words:
            return HELP
        cmd, args = words[0].lower().lstrip("/"), words[1:]
        try:
            if cmd in ("help", "?", "start") and not args:
                return HELP
            if cmd == "learn":
                return await self.learn(args, reply)
            if cmd == "runs" and not args:
                return await self.runs()
            if cmd == "status" and len(args) < 2:
                return await self.status(args[0]) if args else await self.runs()
            if cmd == "heal" and len(args) == 1:
                lite = [] if await self.slot_up() else ["--lite", "--no-browser"]
                return self.job(["heal", args[0], *lite], f"Healing {args[0]}: testing its tools now.", reply)
            if cmd == "qa" and len(args) == 1:
                return self.job(["qa", args[0], "--fail-on", "never"], f"Testing {args[0]} for bugs.", reply)
            if cmd == "hub" and not args:
                return self.hub()
            if cmd == "search" and args:
                return self.hub(" ".join(args))
            if cmd == "tools" and len(args) < 2:
                return self.tools(args[0] if args else "")
            if cmd == "run" and args and "_" in args[0]:
                return await self.run_tool(plain(text).split(None, 1)[1])
            return await self.ask(plain(text), reply, who)
        except httpx.HTTPError:
            return f"The nightskill API at {self.api} does not answer. Start it (docker compose up), then try again."
        except Exception as exc:  # noqa: BLE001  (a chat answer, never a crash of the server)
            return f"That did not work: {exc}"

    # the learned tools ------------------------------------------------------------------------------------------

    def tools(self, app: str = "") -> str:
        from nightskill.assistant import learned_tools

        apps: dict[str, list[str]] = {}
        for t in learned_tools().values():
            apps.setdefault(t.folder.parent.name, []).append(t.line())
        if app:
            return "\n".join(apps.get(app) or [f"There is no learned app {app} here. tools lists them."])
        return "\n".join(f"{name}  {len(lines)} tools" for name, lines in apps.items()) + "\n\ntools APP lists the tools of one." \
            if apps else NOTHING_LEARNED

    async def run_tool(self, line: str) -> str:
        """`run TOOL NAME=VALUE ...`: the call as it is written, and what it returned."""
        from nightskill import assistant as A

        try:
            name, *pairs = shlex.split(line)
        except ValueError as exc:
            return f"I cannot read that: {exc}. Put a value with spaces in quotes: title=\"Buy milk\""
        tool = A.learned_tools().get(name)
        if tool is None:
            return f"There is no tool {name} here. tools lists them."
        if wrong := [p for p in pairs if "=" not in p]:
            return f"{wrong[0]!r} has no name. It is {tool.line()}"
        try:
            params = A.arguments(tool, dict(p.split("=", 1) for p in pairs))
        except A.BadArguments as exc:
            return str(exc)
        async with self.turn:
            out = await A.call(tool, params, child_env())
        if "error" in out:
            return f"That did not work: {out['error']}"
        return "\n".join(str(out[k]) for k in ("warning", "explanation", "result") if out.get(k)) or "Done."

    async def ask(self, text: str, reply: Send, who: str) -> str:
        """A request in the user's own words: the learned tools do it."""
        from nightskill import assistant as A

        if not A.learned_tools():
            return f"I do not know '{text.split()[0]}'. {NOTHING_LEARNED}\n\n{HELP}"
        at, before = self.talks.get(who, (0.0, []))
        job = A.Job(text, before=before if who and time.time() - at < TALK_S else [])
        async with self.turn:
            out = await A.work(job, A.learned_tools(), reply, child_env())
        if who:
            self.talks[who] = (time.time(), [*job.before, f"user: {job.text}", *(f"tool: {d[:600]}" for d in job.done[-2:]),
                                             f"you: {out}"][-12:])
        return out

    async def learn(self, args: list[str], reply: Send) -> str:
        if not args:
            return "Which app? learn APP [BUDGET] [TASK], for example: learn todo 0.5 add a task"
        body: dict[str, Any] = {"app": args[0]}
        task = args[1:]
        if task and re.fullmatch(r"\$?\d+(\.\d+)?", task[0]):
            body["budget_usd"] = float(task.pop(0).lstrip("$"))
        elif len(task) == 1:
            return f"'{task[0]}' is not a budget: learn {args[0]} 0.5"
        if task:
            body["targets"] = [" ".join(task)]
        try:
            run = await self._api("POST", "/api/runs", json=body)
        except httpx.ConnectError:
            if env("NIGHTSKILL_API_URL"):
                raise  # an API you named is down: not a run on another computer than you meant
            return self.learn_here(args[0], body.get("budget_usd"), reply, body.get("targets"))
        self.watched[run["id"]] = reply
        self.last_status[run["id"]] = run.get("status", "pending")
        return f"Started run {run['id']} for {args[0]} (budget ${run.get('budget_usd', 0):.2f}). I will tell you when it is done."

    def learn_here(self, app: str, budget: float | None, reply: Send, targets: list[str] | None = None) -> str:
        """`learn --lite` in the background: no Docker and no API to start first."""
        if any(r["status"] == "running" for r in self.local_runs()):
            return "One app is being learned already (runs shows it). Ask again when it is done."
        run = {"id": f"{re.sub(r'[^a-z0-9]+', '-', app.lower()).strip('-')[:30]}-{secrets.token_hex(2)}", "app": app,
               "status": "running", "cost_usd": 0.0, "budget_usd": budget, "started": time.time()}
        self.note(run)

        async def go() -> None:
            def said(line: str) -> None:
                self.note({**run, "now": line[:200] or run.get("now", "")})
                run["now"] = line[:200] or run.get("now", "")

            more = ["--budget", str(budget)] if budget is not None else []
            more += [x for t in targets or [] for x in ("-t", t)]
            code, out = await self.run_cli("learn", app, "--lite", "--no-browser", "--no-progress", *more, timeout=None,
                                           said=said, COLUMNS="2000")
            run.pop("now", None)
            run.update(lite_result(code, out))
            self.note(run)
            await reply(describe_run(run))

        self.background(go())
        spend = f" (budget ${budget:.2f})" if budget is not None else ""
        return f"Started run {run['id']} for {app}{spend} on this computer, without Docker. I will tell you when it is done."

    def note(self, run: dict[str, Any]) -> None:
        kept = [r for r in self._noted() if r["id"] != run["id"]]
        self.notes.parent.mkdir(parents=True, exist_ok=True)
        new = self.notes.with_suffix(".new")
        new.write_text(json.dumps([{**run, "seen": time.time()}, *kept][:20], indent=2))
        new.replace(self.notes)

    def _noted(self) -> list[dict[str, Any]]:
        try:
            return json.loads(self.notes.read_text())
        except (OSError, ValueError):
            return []

    def local_runs(self) -> list[dict[str, Any]]:
        """The runs the bot started without the API. One nobody has heard of for a while ended with its server."""
        return [{**r, "status": "stopped", "error": "the chat server ended during the run: learn it again to go on"}
                if r["status"] == "running" and time.time() - r.get("seen", 0) > 4 * BEAT_S else r for r in self._noted()]

    async def runs(self) -> str:
        rows = self.local_runs()
        try:
            rows = await self._api("GET", "/api/runs", params={"limit": 8}) + rows
        except httpx.ConnectError:
            if env("NIGHTSKILL_API_URL"):
                raise
        if not rows:
            return "No run yet. Start one: learn APP"
        return "\n".join(f"{r['id']}  {r['app']}  {r['status']}  ${float(r.get('cost_usd') or 0):.2f}" for r in rows[:8])

    async def status(self, run_id: str) -> str:
        if mine := next((r for r in self.local_runs() if r["id"] == run_id), None):
            return describe_run(mine)
        try:
            return describe_run(await self._api("GET", f"/api/runs/{run_id}"))
        except httpx.ConnectError:
            if env("NIGHTSKILL_API_URL"):
                raise
            return f"There is no run {run_id}. runs lists the latest ones."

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

    # what happens without a message: runs finishing ---------------------------------------------------------------

    async def poll(self) -> None:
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


def lite_result(code: int, out: str) -> dict[str, Any]:
    """How a `learn --lite` ended, from what it printed, as the API tells it."""
    m = re.search(r"^(\w+) in [\d.]+ min, cost \$([\d.]+?)\. \d+ verified tools(?:: (.+)|\.)?$", out, re.M)
    if m is None:
        return {"status": "failed", "error": "\n".join(summarize_output("learn", code, out).splitlines()[1:][-6:])}
    res: dict[str, Any] = {"status": m[1], "cost_usd": float(m[2]), "summary": {
        "tools": [{"name": n.strip(), "status": "verified"} for n in (m[3] or "").split(",") if n.strip()]}}
    if untested := re.search(r"ship untested, .*?: (.+)$", out, re.M):
        res["untested"] = untested[1].strip()
    if error := re.search(r"^error: (.+)$", out, re.M):
        res["error"] = error[1]
    return res


def describe_run(r: dict[str, Any]) -> str:
    s = r.get("summary") or {}
    tools = [t["name"] for t in s.get("tools") or [] if isinstance(t, dict) and t.get("status") == "verified"]
    line = f"Run {r['id']} ({r.get('app')}): {r.get('status')}, ${float(r.get('cost_usd') or 0):.2f}"
    if isinstance(tools, list) and tools:
        line += f", {len(tools)} verified tools: {', '.join(map(str, tools[:6]))}"
    if r.get("untested"):
        line += f"\nThey act for real and were not tested: {r['untested'][:300]}"
    if r.get("now"):
        line += f"\nNow: {r['now']}"
    if r.get("error"):
        line += f"\n{str(r['error'])[:600]}"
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


# Telegram


async def telegram_call(method: str, body: dict[str, Any], timeout: float = 15,
                        photo: bytes | None = None) -> tuple[int, dict[str, Any]]:
    """One call of the Bot API. The token is a part of the address there, so the HTTP client must not log addresses."""
    token = env("NIGHTSKILL_TELEGRAM_BOT_TOKEN")
    if not re.fullmatch(r"\d+:[\w-]+", token):
        return 401, {"description": "NIGHTSKILL_TELEGRAM_BOT_TOKEN is not a bot token" if token else
                     "NIGHTSKILL_TELEGRAM_BOT_TOKEN is not set"}
    for name in ("httpx", "httpcore"):
        if logging.getLogger(name).getEffectiveLevel() < logging.WARNING:
            logging.getLogger(name).setLevel(logging.WARNING)
    base = (env("NIGHTSKILL_TELEGRAM_API_URL") or TELEGRAM_API).rstrip("/")
    return await _post(f"{base}/bot{token}/{method}", "", body, timeout, ("photo", photo) if photo else None)


async def telegram_send(chat_id: str, text: str, photo: bytes | None = None) -> bool:
    """A message, and a screenshot under it if there is one."""
    code, data = await telegram_call("sendMessage", {"chat_id": chat_id, "text": text[:4000],
                                                     "link_preview_options": {"is_disabled": True}})
    if code == 200 and photo:
        code, data = await telegram_call("sendPhoto", {"chat_id": chat_id}, 60, photo)
    return code == 200 or not_sent("telegram", telegram_problem(code, data))


def telegram_messages(updates: list[dict[str, Any]]) -> list[tuple[int, str, str, str, float]]:
    """(update id, who, chat, text, when it was sent) of the text messages people wrote to the bot itself. Groups are
    left out: everybody there would read the answers."""
    out = []
    for u in updates:
        m = u.get("message") or {}
        who, chat = m.get("from") or {}, m.get("chat") or {}
        if m.get("text") and who.get("id") and not who.get("is_bot") and chat.get("type") == "private":
            out.append((u["update_id"], str(who["id"]), str(chat["id"]), m["text"], float(m.get("date") or 0)))
    return out


class Telegram:
    """Asks Telegram for new messages and answers them: no public address and no open port."""

    WAIT_S = 50  # how long Telegram holds a question open while nobody writes

    def __init__(self, bot: Bot, inline: bool = False) -> None:
        self.bot, self.inline = bot, inline
        self.file = bot.notes.with_name("chat_telegram.json")
        self.next: int | None = None
        self.problem = ""
        try:
            self.seen: list[int] = json.loads(self.file.read_text())
        except (OSError, ValueError):
            self.seen = []

    def new(self, update_id: int) -> bool:
        """Whether this message was not acted on yet, also not before a restart. Noted on disk before anything runs."""
        if update_id in self.seen:
            return False
        self.seen = [*self.seen, update_id][-200:]
        self.file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".new")
        tmp.write_text(json.dumps(self.seen))
        tmp.replace(self.file)
        return True

    async def once(self) -> bool:
        """Waits for messages and answers them. False when Telegram could not be asked."""
        body: dict[str, Any] = {"timeout": self.WAIT_S, "allowed_updates": ["message"]}
        if self.next is not None:
            body["offset"] = self.next  # the ones before it are done, Telegram forgets them
        code, data = await telegram_call("getUpdates", body, self.WAIT_S + 15)
        if code != 200 or not data.get("ok"):
            problem = telegram_problem(code, data)
            if problem != self.problem:  # said once, not at every try
                logging.getLogger("uvicorn.error").error("telegram: no messages can be read: %s", problem)
            self.problem = problem
            return False
        self.problem = ""
        updates = data.get("result") or []
        if updates:
            self.next = max(u["update_id"] for u in updates) + 1
        for update_id, who, chat, text, at in telegram_messages(updates):
            if not self.new(update_id):
                continue
            if self.inline:
                await self.answer(who, chat, text, at)
            else:
                self.bot.background(self.answer(who, chat, text, at))
        return True

    async def answer(self, who: str, chat: str, text: str, at: float) -> None:
        async def reply(msg: str) -> None:
            await telegram_send(chat, msg)

        if not allowed("telegram", who):
            await reply(not_allowed("telegram", who))
        elif time.time() - at > LATE_S:
            await reply(late_answer(text))
        else:
            await reply(await self.bot.handle(text, reply, f"telegram {who}"))

    async def forever(self) -> None:
        pause = 1.0
        while True:
            try:
                ok = await self.once()
            except Exception:  # noqa: BLE001  (one odd message must not end the bot)
                logging.getLogger("uvicorn.error").exception("reading the Telegram messages failed")
                ok = False
            pause = 1.0 if ok else min(pause * 2, 60.0)
            if not ok:
                await asyncio.sleep(pause)


async def watch_runs(bot: Bot, poll_seconds: float = 5.0) -> None:
    """Tells people when the runs they started are done."""
    while True:
        try:
            await bot.poll()
        except Exception:  # noqa: BLE001
            logging.getLogger("uvicorn.error").exception("looking for finished runs failed")
        await asyncio.sleep(poll_seconds)


async def serve_telegram(bot: Bot | None = None) -> None:
    """The bot when only Telegram is set up: no web server at all."""
    bot = bot or Bot()
    await asyncio.gather(watch_runs(bot), Telegram(bot).forever())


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


TELEGRAM_FIXES = {
    401: "copy the token @BotFather gave you again to NIGHTSKILL_TELEGRAM_BOT_TOKEN",
    403: "open the bot in Telegram and press Start: a bot cannot write first",
    404: "copy the token @BotFather gave you again to NIGHTSKILL_TELEGRAM_BOT_TOKEN",
    409: "another program reads this bot's messages, or it has a webhook: stop the other one, or make a bot for nightskill",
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


def telegram_problem(code: int, data: dict[str, Any]) -> str:
    said = str(data.get("description") or data.get("error") or f"HTTP {code}")[:200]
    fix = TELEGRAM_FIXES.get(code, "")
    if code == 400 and "chat not found" in said:
        fix = TELEGRAM_FIXES[403]
    return f"{said} ({fix})" if fix else said


async def _post(url: str, token: str, body: dict[str, Any] | None, timeout: float = 15,
                file: tuple[str, bytes] | None = None) -> tuple[int, dict[str, Any]]:
    """(status, answer) of a call to a platform. It is made once more when it did not get through or came too fast.
    Without a body it only reads. `file` (field name, PNG) is sent along with the body as a form."""
    head = {"Authorization": f"Bearer {token}"} if token else {}
    for last in (False, True):
        try:
            async with httpx.AsyncClient(timeout=timeout) as c:
                if body is None:
                    r = await c.get(url, headers=head)
                elif file:
                    r = await c.post(url, data=body, headers=head, files={file[0]: ("screen.png", file[1], "image/png")})
                else:
                    r = await c.post(url, json=body, headers=head)
        except httpx.HTTPError as exc:
            if last or not isinstance(exc, httpx.ConnectError):  # after a timeout it may have arrived: not twice
                return 0, {"error": f"{type(exc).__name__}: no answer from {httpx.URL(url).host}"}
            await asyncio.sleep(1)
            continue
        try:
            data = r.json()
        except ValueError:
            data = {}
        data = data if isinstance(data, dict) else {}
        if r.status_code == 429 and not last:
            wait = r.headers.get("Retry-After") or str((data.get("parameters") or {}).get("retry_after", ""))
            await asyncio.sleep(min(int(wait) if wait.isdigit() else 1, 10))
            continue
        return r.status_code, data
    return 0, {}


async def check_token(platform: str) -> str:
    """Asks the platform whether its token works, without sending anything: "" or what is wrong."""
    if platform == "telegram":
        code, data = await telegram_call("getMe", {})
        return "" if code == 200 and data.get("ok") else telegram_problem(code, data)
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


def whatsapp_messages(payload: dict[str, Any]) -> list[tuple[str, str, str, float]]:
    """(from, text, id, when it was sent or 0) of the text messages in a WhatsApp Cloud API webhook."""
    out = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            for m in (change.get("value") or {}).get("messages") or []:
                if m.get("type") == "text" and m.get("from"):
                    sent = str(m.get("timestamp") or "")
                    out.append((m["from"], (m.get("text") or {}).get("body", ""), m.get("id") or "",
                                float(sent) if sent.isdigit() else 0.0))
    return out


# the server -----------------------------------------------------------------------------------------------------


def create_app(bot: Bot | None = None, poll_seconds: float = 5.0, inline: bool = False) -> Any:
    """The webhook server. `inline` answers before the webhook returns (tests); platforms want a fast 200, so the
    server answers in the background."""
    from contextlib import asynccontextmanager
    from urllib.parse import parse_qs

    from fastapi import FastAPI, Request, Response

    bot = bot or Bot()

    @asynccontextmanager
    async def lifespan(_: Any):
        tasks = [asyncio.create_task(watch_runs(bot, poll_seconds))] if poll_seconds > 0 else []
        if tasks and "telegram" in configured():
            tasks.append(asyncio.create_task(Telegram(bot).forever()))
        yield
        for task in tasks:
            task.cancel()

    app = FastAPI(title="nightskill chat", lifespan=lifespan)
    app.state.bot = bot
    seen: set[str] = set()  # Slack retries an event it thinks was not answered in time

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {"ok": True, "slack": bool(env("NIGHTSKILL_SLACK_SIGNING_SECRET")),
                "whatsapp": bool(env("NIGHTSKILL_WHATSAPP_APP_SECRET")),
                "telegram": bool(env("NIGHTSKILL_TELEGRAM_BOT_TOKEN"))}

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
        talk = channel if ev.get("channel_type") == "im" else thread  # what a message can refer back to

        async def reply(text: str) -> None:
            await slack_post(channel, text, thread)

        async def answer() -> None:
            if not allowed("slack", user):
                await reply(not_allowed("slack", user))
                return
            await reply(await bot.handle(ev.get("text", ""), reply, f"slack {user} {talk}"))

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
            url, asked = form.get("response_url", ""), time.time()

            async def reply(msg: str) -> None:
                # Only you see an answer there, also where the bot is not in the channel. Slack takes it for 30 minutes.
                if url.startswith("https://hooks.slack.com/") and time.time() - asked < 1700:
                    if (await _post(url, "", {"response_type": "ephemeral", "text": msg[:3900]}))[0] == 200:
                        return
                await slack_post(channel, msg)

            doing = asyncio.ensure_future(bot.handle(form.get("text", ""), reply, f"slack {user} {channel}"))
            if (await asyncio.wait({doing}, timeout=2.0))[0]:
                text = doing.result()
            else:  # Slack waits 3 seconds
                async def later() -> None:
                    await reply(await doing)

                bot.background(later())
                text = "Working on it."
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
        for sender, text, mid, at in whatsapp_messages(data):
            if mid and mid in seen:  # Meta sends a webhook again when it saw no answer
                continue
            seen.add(mid)
            late = bool(at) and time.time() - at > LATE_S

            async def reply(msg: str, to: str = sender) -> None:
                await whatsapp_send(to, msg)

            async def answer(text: str = text, sender: str = sender, reply: Send = reply, late: bool = late) -> None:
                if not allowed("whatsapp", sender):
                    await reply(not_allowed("whatsapp", sender))
                    return
                if late:
                    await reply(late_answer(text))
                    return
                await reply(await bot.handle(text, reply, f"whatsapp {sender}"))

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
    if env("NIGHTSKILL_TELEGRAM_BOT_TOKEN"):
        out.append("telegram")
    return out
