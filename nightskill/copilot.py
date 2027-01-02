"""A copilot for Claude Code: it runs beside it, learns from its sessions, and makes the next ones cheaper.

A request of Claude Code is sent again with every step, so the bill is made of three things: what is sent each time, how many steps
there are, and what Claude writes. Short tool outputs change little of that. What nightskill does instead, all of it learned
from the sessions on this computer:

- Tools that no session ever used are put away. Their descriptions are sent with every step. Skills that were never used keep
  their name and lose their description.
- What Claude finds out again in each session of a project is written down once: how its tests run, what does not work here.
- Jobs that come back become one call (watch.py, project_job.py).

Nothing is between Claude Code and its model. Everything here is a setting or a hook of Claude Code, and `nightskill copilot off`
takes back exactly what was added. Codex, Gemini CLI and Cursor get the same hook and OpenClaw a plugin (copilot_agents.py), and share what was learned.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from nightskill import copilot_agents, copilot_find, copilot_hook
from nightskill.copilot_hook import write

# Built-in tools that a session can do without, with the words of a request that ask for them. Files, the shell, questions, plans,
# the web and the search for other tools always stay.
OPTIONAL = {
    "Agent": r"\b(sub-?agents?|agents?|in parallel|parallel)\b",
    "Workflow": r"\bworkflows?\b|\bultracode\b",
    "Monitor": r"\b(monitor|watch|wait (for|until))\b",
    "ScheduleWakeup": r"\b(loop|remind|wake|every \d+|later)\b",
    "ReportFindings": r"\breview\b",
    "SavePlugin": r"\bplugins?\b",
    "SendMessage": r"\b(agents?|sessions?|message)\b",
    "ListAgents": r"\b(agents?|sessions?)\b",
    "MarkChapter": r"\bchapters?\b",
    "PushNotification": r"\b(notif\w*|tell me when|phone)\b",
    "McpTaskCheck": r"\bbackground\b",
    "NotebookEdit": r"\b(notebook|jupyter|ipynb)\b",
    "RemoteTrigger": r"\b(trigger|schedule\w*|routine)\b",
}
SAME = {"Task": "Agent"}  # the name of a tool in some sessions, and the one that a setting knows
ENOUGH = 10  # sessions before anything is put away
TRIED = 8  # requests of a project before the small model can lose its say there
WRITES = re.compile(r"\bsed\s+(?:-\w+\s+)*-\w*i|\bperl\s+-\w*i|\.write(?:_text|_bytes|lines)?\(|\bopen\([^)]*['\"][wa]b?['\"]|\bgit apply\b|\bpatch\s+-p|\btee\b|>{1,2}\s*[\w./-]+\.\w+")


@dataclass
class Session:
    file: Path
    cwd: str = ""
    asked: str = ""
    started: str = ""
    steps: list[tuple[str, dict[str, Any], str, bool]] = field(default_factory=list)  # tool, input, output, went wrong
    skills: set[str] = field(default_factory=set)
    offered: set[str] = field(default_factory=set)  # skills that Claude was told about
    calls: dict[str, dict[str, int]] = field(default_factory=dict)  # message id: what it was billed for
    when: dict[str, str] = field(default_factory=dict)  # message id: its time
    first: int = 0  # tokens of the first request: what is sent with every step
    model: str = ""
    answer: str = ""
    later: list[str] = field(default_factory=list)  # what the person said after Claude had answered
    agent: str = "claude"
    id: str = ""

    def __post_init__(self) -> None:
        self.id = self.id or self.file.stem


def _text(content: Any) -> str:
    return content if isinstance(content, str) else "\n".join(x.get("text", "") for x in content or [] if isinstance(x, dict))


def read(file: Path) -> Session | None:
    """A session of Claude Code, without those of its helpers."""
    from nightskill.watch import entries

    s, open_ = Session(file), {}
    for e in entries(file, ("user", "assistant", "attachment")):
        if e.get("isSidechain"):
            continue
        s.cwd, s.started = s.cwd or e.get("cwd", ""), s.started or e.get("timestamp", "")
        m = e.get("message") or {}
        content = m.get("content")
        if e.get("type") == "attachment" and (a := e.get("attachment") or {}).get("type") == "skill_listing":
            s.offered |= set(re.findall(r"^- ([\w.-]+(?::[\w.-]+)*)", a.get("content") or "", re.M))
        if e.get("type") == "user":
            if isinstance(content, str) or (isinstance(content, list) and any(b.get("type") == "text" for b in content if isinstance(b, dict))):
                said = _text(content)
                if not e.get("isMeta") and not s.asked and not said.startswith("<"):
                    s.asked = said
                elif s.asked and s.answer and not e.get("isMeta") and not e.get("isCompactSummary") and not said.startswith("<") and len(said) < 2000:
                    s.later.append(said)
                s.skills |= set(re.findall(r"<command-name>/?([\w:.-]+)", said))
            for b in content if isinstance(content, list) else []:
                if b.get("type") == "tool_result" and b.get("tool_use_id") in open_:
                    name, given = open_.pop(b["tool_use_id"])
                    s.steps.append((name, given, _text(b.get("content"))[-2000:], bool(b.get("is_error"))))
        elif e.get("type") == "assistant" and m.get("model") != "<synthetic>":
            u = m.get("usage") or {}
            if m.get("id") not in s.calls and not s.calls:
                s.first = sum(u.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
            s.calls[m.get("id", "")], s.model = u, m.get("model", "")
            s.when.setdefault(m.get("id", ""), e.get("timestamp", ""))
            for b in content or []:
                if b.get("type") == "tool_use":
                    open_[b["id"]] = (SAME.get(b["name"], b["name"]), b.get("input") or {})
                    if b["name"] == "Skill":
                        s.skills.add(str((b.get("input") or {}).get("skill", "")))
                elif b.get("type") == "text":
                    s.answer = b["text"]
    return s if s.calls else None


# What is sent with every step ------------------------------------------------------------------------------------


def of_claude(sessions: Iterable[Session]) -> list[Session]:
    """What can be put away, and how long the cache holds, are settings of Claude Code only."""
    return [s for s in sessions if s.agent == "claude"]


def unused(sessions: Iterable[Session], enough: int = ENOUGH) -> dict[str, list[str]]:
    """Tools and skills that none of these sessions used. Nothing when there are too few sessions to say so."""
    sessions = of_claude(sessions)
    if len(sessions) < enough:
        return {"tools": [], "skills": []}
    used = Counter(name for s in sessions for name in {x[0] for x in s.steps})
    skills = {k for s in sessions for k in s.skills}
    offered = {k for s in sessions for k in s.offered}
    return {"tools": [t for t in OPTIONAL if not used[t]], "skills": sorted(offered - skills)}


def settings(away: dict[str, list[str]]) -> dict[str, Any]:
    """What is added to the settings of Claude Code."""
    out: dict[str, Any] = {}
    if away.get("tools"):
        out["permissions"] = {"deny": away["tools"]}
    if away.get("skills"):
        out["skillOverrides"] = {k: "name-only" for k in away["skills"]}
    return out


# What is found out again in each session ---------------------------------------------------------------------------

NOTES_CHARS = 1200
SECRET = re.compile(r"(?i)(pass(word|wd)?|secret|token|api_?key|credential|auth)\w*\s*[=:]\s*\S|bearer\s+\S{8}|\b(sk|ghp|gho|xox[bp]|glpat|AKIA)[-_]?\w{12}|://[^/\s:]+:[^@\s]+@")


class Line(BaseModel):
    text: str = Field(description="one fact in under 30 words, without a word about the past jobs")
    command: str = Field("", description="when the fact is how to run something: the command, as it was run in a session and worked")
    sessions: list[int] = Field(description="the numbers of the sessions that show it")
    corrected: bool = Field(False, description="true when the person had to say it after the agent had answered")


class Notes(BaseModel):
    lines: list[Line] = Field(description="at most 8, the most useful first. None when nothing holds for other jobs")


def _here(text: str, cwd: str) -> str:
    """Paths as they are seen from the project."""
    cwd = cwd.rstrip("/")
    return text.replace(cwd + "/", "").replace(cwd, ".") if cwd else text


def digest(sessions: list[Session], chars: int = 60_000) -> str:
    """The steps of these sessions, short: what was run, and how it went."""
    each, out = chars // max(1, len(sessions)), []
    for n, s in enumerate(sessions, 1):
        asked = "(left out)" if SECRET.search(s.asked[:400]) else s.asked[:400]
        rows = [f"SESSION {n}\nasked: {asked}"]
        for name, given, said, bad in s.steps:
            what = str(given.get("command") or " ".join(str(given.get(k, "")) for k in ("file_path", "pattern", "path")).strip())
            keep = 500 if bad or re.search(r"rror|not found|No module|FAILED|usage:", said[-1500:]) else 120
            row = f"{name}{' FAILED' if bad else ''}: {_here(what, s.cwd)[:400]}\n  -> {_here(said.strip()[-keep:], s.cwd)}"
            rows.append("\n".join("(left out: a password or a key)" if SECRET.search(x) else x for x in row.split("\n")))
        said = [f"The person said later: {'(left out)' if SECRET.search(x) else ' '.join(x.split())[:300]}" for x in s.later[:8]]
        out.append("\n".join([rows[0], *said, *rows[1:]])[:each])
    return "\n\n".join(out)


def proven(notes: Notes, sessions: list[Session]) -> list[str]:
    """The lines that the sessions show: a command has to have run there without an error, anything else has to be in two sessions."""
    ran = ["\n".join(str(g.get("command", "")) for name, g, _, bad in s.steps if name == "Bash" and not bad) for s in sessions]
    out: list[str] = []
    for line in notes.lines[:8]:
        text = " ".join(line.text.split())
        if not text or len(text) > 320 or SECRET.search(f"{text} {line.command}"):
            continue
        if line.command:
            if not any(line.command.strip() in r for r in ran):
                continue
            if line.command.strip() not in text:
                text = f"{text.rstrip('.')}: `{line.command.strip()}`"
        elif len(those := {n for n in line.sessions if 0 < n <= len(sessions)}) < (1 if line.corrected and any(sessions[n - 1].later for n in those) else 2):
            continue
        if sum(map(len, out)) + len(text) <= NOTES_CHARS:
            out.append(text)
    return out


async def learn_notes(sessions: list[Session], reader: Any, wrong: list[str] | None = None) -> list[str]:
    from nightskill.prompts import render

    if len(sessions) < 2:
        return []
    said = await reader(render("copilot_notes"), digest(sessions) + ("\n\nNOT TRUE, the person said so:\n" + "\n".join(wrong) if wrong else ""), Notes)
    return [x for x in proven(said, sessions) if x not in (wrong or [])] if said else []


def told(notes: list[str]) -> str:
    """What Claude is told when a session begins."""
    return "From earlier sessions in this project (nightskill). How things work here when you need them, not what is to be done:\n" + "\n".join(f"- {x}" for x in notes) if notes else ""


# In Claude Code ---------------------------------------------------------------------------------------------------

DAYS = 30  # of sessions that say what is used
SESSIONS = 200  # of them, at most
AGAIN = 7 * 86400  # then it looks again at what is used
BUDGET = 0.25  # dollars in a day, for the notes
WAITS = {"SessionStart": 10, "UserPromptSubmit": 60}  # the events of Claude Code that the hook is for, and how long it may take (copilot_hook.AHEAD)
NEW = 5  # so many new sessions in a project, and its notes are written again


class CopilotError(ValueError):
    pass


def folder() -> Path:
    """Beside the settings that it changes, so that the command, the app and the extension of an editor all see the same."""
    from nightskill.watch import claude_dir

    return claude_dir().resolve() / "nightskill"


def state_file() -> Path:
    return folder() / "state.json"


def state() -> dict[str, Any]:
    try:
        return json.loads(state_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(s: dict[str, Any]) -> None:
    folder().mkdir(parents=True, exist_ok=True)
    write(str(state_file()), s)


def settings_file() -> Path:
    from nightskill.watch import claude_dir

    return claude_dir() / "settings.json"


def _settings() -> dict[str, Any]:
    f = settings_file()
    if not f.exists():
        return {}
    try:
        got = json.loads(f.read_text(encoding="utf-8") or "{}")
        assert isinstance(got, dict)
        return got
    except (ValueError, AssertionError):
        raise CopilotError(f"{f} is not valid JSON, so nothing was changed in it") from None


def hook() -> list[str]:
    if getattr(sys, "frozen", False):  # the app: its program is moved by an update, and it says where it is (studio/connect.py)
        from nightskill.studio.connect import command

        return [*command()[:-1], "copilot-hook", str(state_file())]
    return [sys.executable, "-I", "-S", str(Path(copilot_hook.__file__).resolve()), str(state_file())]


def line() -> str:
    """The hook as one line. Claude Code runs it with bash, on Windows too, where \\ in a path would be lost."""
    return " ".join(f'"{x}"' if re.search(r"[^\w./:-]", x) else x for x in (y.replace("\\", "/") if os.name == "nt" else y for y in hook()))


def scout() -> dict[str, str] | None:
    """What the hook needs to send the small model ahead of a larger one. None when no agent here has one."""
    from nightskill.prompts import render
    from nightskill.watch import claude_command

    found = ({"claude": claude} if (claude := claude_command()) else {}) | copilot_agents.small() | ({"openclaw": "itself"} if copilot_agents.there("openclaw") else {})
    return found | {"ask": render("copilot_ahead"), "twin": render("copilot_twin")} if found else None


def learner() -> list[str]:
    if getattr(sys, "frozen", False):
        from nightskill.studio.connect import command

        return [*command()[:-1], "copilot-learn"]
    return [sys.executable, "-P", "-m", "nightskill", "copilot", "learn"]


async def learn() -> None:
    """What the hook starts. It says what it did in log.txt beside the state."""
    from nightskill.watch import Reader
    from nightskill.web_job import WebJobError

    def tell(line: str) -> None:
        print(f"{datetime.now():%Y-%m-%d %H:%M} {line}", flush=True)

    with contextlib.suppress(OSError):
        if (log := folder() / "log.txt").stat().st_size > 1_000_000:
            log.write_text("")
    try:
        await update(Reader(BUDGET), tell)
    except (WebJobError, OSError, ValueError) as exc:  # no claude command, no network: the next time
        tell(str(exc))


def _ours(entry: Any) -> bool:
    return any(re.search(r"copilot[_-]hook", str(h.get("command", ""))) for h in entry.get("hooks", [])) if isinstance(entry, dict) else False


def take_out(s: dict[str, Any], added: dict[str, Any]) -> dict[str, Any]:
    """The settings of Claude Code without what nightskill added. What you wrote there stays as it is."""
    s = json.loads(json.dumps(s))
    if deny := s.get("permissions", {}).get("deny"):
        left = [x for x in deny if x not in added.get("tools", [])]
        s["permissions"]["deny"] = left
        if not left:
            del s["permissions"]["deny"]
        if not s["permissions"]:
            del s["permissions"]
    for k in added.get("skills", []):
        if s.get("skillOverrides", {}).get(k) == "name-only":
            del s["skillOverrides"][k]
    if s.get("skillOverrides") == {}:
        del s["skillOverrides"]
    for event in list(s.get("hooks", {})):
        s["hooks"][event] = [x for x in s["hooks"][event] if not _ours(x)]
        if not s["hooks"][event]:
            del s["hooks"][event]
    if s.get("hooks") == {}:
        del s["hooks"]
    if added.get("cache") and s.get("promptCacheTtl") == added["cache"]:
        del s["promptCacheTtl"]
    return s


def put_in(s: dict[str, Any], away: dict[str, list[str]], hooks: bool = True) -> tuple[dict[str, Any], dict[str, list[str]]]:
    """The settings with what is put away, and what of it is new: what you had written there yourself is never taken out later."""
    s = json.loads(json.dumps(s))
    permissions = s.get("permissions", {})
    yours = {re.sub(r"\(.*", "", x) for k in ("allow", "ask") for x in permissions.get(k, [])}
    tools = [x for x in away.get("tools", []) if x not in permissions.get("deny", []) and x not in yours]
    skills = [x for x in away.get("skills", []) if x not in s.get("skillOverrides", {})]
    if tools:
        s.setdefault("permissions", {}).setdefault("deny", []).extend(tools)
    if skills:
        s.setdefault("skillOverrides", {}).update({k: "name-only" for k in skills})
    if hooks:
        for event, seconds in WAITS.items():
            s.setdefault("hooks", {}).setdefault(event, []).append({"hooks": [{"type": "command", "command": line(), "timeout": seconds}]})
    return s, {"tools": tools, "skills": skills}


def first_request(extra: dict[str, Any], model: str = "haiku") -> int:
    """The tokens of the shortest request there is: what Claude Code sends with every step on this computer."""
    from nightskill.watch import claude_command

    cmd = [claude_command() or "claude", "-p", "Say hi", "--model", model, "--output-format", "json", "--no-session-persistence", "--max-turns", "1", "--settings"]
    try:
        with tempfile.TemporaryDirectory() as d:
            (f := Path(d) / "settings.json").write_text(json.dumps(extra | {"disableAllHooks": True}))
            ran = subprocess.run([*cmd, str(f)], cwd=d, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        said = json.loads(ran.stdout)
        said = said[-1] if isinstance(said, list) else said
        u = said["usage"]
        return sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    except (OSError, ValueError, KeyError, IndexError, subprocess.TimeoutExpired) as exc:
        raise CopilotError(f"claude -p did not answer: {str(exc)[:200]}") from None


_read: dict[Path, tuple[Any, Session | None]] = {}


def past(days: float = DAYS) -> list[Session]:
    """The sessions of the last weeks, the oldest first."""
    from nightskill.watch import files

    since, out = time.time() - days * 86400, []
    every = [(f.stat().st_mtime, "claude", f) for f in files(since)] + copilot_agents.files(since)
    for changed, agent, f in sorted(every)[-SESSIONS:]:
        try:
            key = (f, changed)
            if (had := _read.get(f)) is None or had[0] != key:
                had = _read[f] = (key, copilot_agents.READ.get(agent, read)(f))
        except OSError:
            continue
        if had[1] and len(had[1].calls) > 1 and not had[1].asked.startswith("You go ahead of a better model."):  # a search of the small model itself
            out.append(had[1])
    return out


def agents() -> list[dict[str, Any]]:
    """The agents on this computer, whether nightskill is connected to each, and whether its hook did run there."""
    claude = settings_file().parent
    rows = [{"id": "claude", "name": "Claude Code", "on": connected(), "heard": True}] if (claude / "projects").exists() or settings_file().exists() else []
    return rows + [{"id": k, "name": copilot_agents.NAMES[k], "on": copilot_agents.connected(k), "heard": (folder() / f"heard-{k}").exists()} for k in copilot_agents.HOOKS if copilot_agents.there(k)]


def connected() -> bool:
    with contextlib.suppress(CopilotError):
        return any(_ours(x) for rows in _settings().get("hooks", {}).values() for x in rows)
    return False


@contextlib.contextmanager
def alone() -> Iterator[bool]:
    """One process learns at a time: the command, the app and each window of Claude Code may want to."""
    lock = folder() / "lock"
    folder().mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        if time.time() - lock.stat().st_mtime > 900:  # of a process that was stopped
            lock.unlink()
    try:
        os.close(os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        yield False
        return
    try:
        yield True
    finally:
        lock.unlink(missing_ok=True)


def on(tell: Callable[[str], None] = lambda _: None) -> dict[str, Any]:
    """Connects the agents that are on this computer. What is unused is put away at once when there are enough sessions, or later by itself."""
    others = [x["id"] for x in agents()]
    s = state()
    s |= {"on": True, "since": s.get("since") or time.time(), "settings": str(settings_file()), "words": OPTIONAL, "learn": learner(), "find": True, "ahead": None if s.get("ahead_off") else scout()}
    s.setdefault("away", {"tools": [], "skills": []})
    _save(s)
    if "claude" in others or not others:
        settings_file().parent.mkdir(parents=True, exist_ok=True)
        now, _ = put_in(take_out(_settings(), {}), {})
        write(str(settings_file()), now)
    for agent in [x for x in others if x != "claude"]:
        try:
            copilot_agents.connect(agent, line())
            tell(f"connected {copilot_agents.NAMES[agent]}")
        except (CopilotError, OSError) as exc:  # the others still work
            tell(str(exc))
    if len(sessions := of_claude(past())) >= ENOUGH and not any(s["away"].values()):
        with alone() as free:
            try:
                if free:
                    set_cache(sessions, tell)
                if free and not put_away(sessions, tell):
                    _save(state() | {"looked": time.time()})
            except CopilotError as exc:  # it is tried again after the next session
                tell(str(exc))
    return state()


def off() -> bool:
    """Takes back exactly what was added. What was learned stays, for the next time."""
    s = state()
    if settings_file().exists():
        write(str(settings_file()), take_out(_settings(), s.get("away", {}) | {"cache": s.get("cache")}))
    for agent in copilot_agents.HOOKS:
        with contextlib.suppress(CopilotError, OSError):
            copilot_agents.disconnect(agent)
            (folder() / f"heard-{agent}").unlink(missing_ok=True)
    was = bool(s.get("on"))
    if s:
        _save(s | {"on": False, "away": {"tools": [], "skills": []}, "cache": None, "spans": closed(s.get("spans", [])), "looked": 0})
    return was


def go_ahead(yes: bool) -> None:
    """Whether the small model looks into a request before a larger one begins."""
    _save(state() | {"ahead_off": not yes, "ahead": scout() if yes else None})


def went(days: float = DAYS) -> list[dict[str, Any]]:
    """The times that the small model went ahead (copilot_hook.ahead)."""
    try:
        lines = (folder() / "ahead.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    rows = []
    for line in lines:
        with contextlib.suppress(ValueError, KeyError):
            if (row := json.loads(line))["at"] > time.time() - days * 86400:
                rows.append(row)
    return rows


def put_away(sessions: list[Session], tell: Callable[[str], None] = lambda _: None, enough: int = ENOUGH) -> bool:
    """Puts away what these sessions never used, when a try shows that less is sent."""
    s = state()
    found = unused(sessions, enough)
    found["tools"] = [x for x in found["tools"] if x not in s.get("kept", [])]
    had = s.get("away", {"tools": [], "skills": []})
    clean = take_out(_settings(), had)
    new, added = put_in(clean, found)
    if not (added["tools"] or added["skills"]):
        return False
    before, after = first_request({}) if not (had["tools"] or had["skills"]) else s.get("before", 0), first_request(settings(added))
    if not before or after >= before:
        tell(f"nothing put away: {before:,} tokens with every step before, {after:,} after")
        return False
    write(str(settings_file()), new)
    _save(s | {"away": added, "before": before, "after": after, "looked": time.time(), "sessions": len(sessions),
               "spans": [*closed(s.get("spans", [])), {"from": time.time(), "before": before, "after": after}]})
    tell(f"put away {len(added['tools'])} tools and the descriptions of {len(added['skills'])} skills that {len(sessions)} sessions never used: "
         f"{before:,} tokens with every step before, {after:,} now")
    return True


# How long the cache holds. Writing for an hour costs 2 times the input, for five minutes 1.25 times. So an hour is worth it only for
# those who often come back after more than five minutes, and the sessions show who does.
HOLDS = {"5m": (300, 1.25), "1h": (3600, 2.0)}


def cached(sessions: list[Session], hold: str) -> float:
    """What the input of these sessions costs when the cache holds for so long, in dollars of the API."""
    seconds, write_price = HOLDS[hold]
    usd, before = 0.0, 0.0  # the time of the last request of any session
    for s in sorted(sessions, key=lambda x: x.started):
        if not (p := price(s.model)):
            continue
        size = last = 0.0
        for n, (k, u) in enumerate(s.calls.items()):
            new, read_ = sum(int(u.get(x) or 0) for x in ("input_tokens", "cache_creation_input_tokens")), int(u.get("cache_read_input_tokens") or 0)
            now = at(s.when.get(k, ""))
            known = (read_ if now - before <= seconds else 0) if n == 0 else min(size, new + read_) if now - last <= seconds else 0
            size, last, before = new + read_, now, max(before, now)
            usd += (known * p[2] + (size - known) * p[0] * write_price) / 1e6
    return usd


def set_cache(sessions: list[Session], tell: Callable[[str], None] = lambda _: None, enough: int = ENOUGH) -> None:
    """Lets Claude Code keep the cache for as long as it pays off in these sessions. What you set yourself stays."""
    s, now = state(), _settings()
    if len(sessions) < enough or ("promptCacheTtl" in now and now["promptCacheTtl"] != s.get("cache")):
        return
    kinds = Counter()
    for x in sessions[-enough:]:
        for u in x.calls.values():
            kinds.update({k: int((u.get("cache_creation") or {}).get(f"ephemeral_{k}_input_tokens") or 0) for k in HOLDS})
    if not any(kinds.values()):
        return
    used = s.get("cache") or kinds.most_common(1)[0][0]
    cost = {k: cached(sessions, k) for k in HOLDS}
    best = min(cost, key=lambda k: cost[k])
    if best == used or cost[best] > 0.97 * cost[used]:
        return
    write(str(settings_file()), now | {"promptCacheTtl": best})
    _save(s | {"cache": best, "cache_less": round(1 - cost[best] / cost[used], 3), "cache_sessions": len(sessions)})
    tell(f"the cache is kept for {'5 minutes' if best == '5m' else 'an hour'} now: {1 - cost[best] / cost[used]:.0%} less for the input of your last {len(sessions)} sessions")


async def update(reader: Any, tell: Callable[[str], None] = lambda _: None, now: bool = False) -> None:
    """After a session: what is unused, once a week, and the notes of projects with enough new sessions. Or both at once."""
    with alone() as free:
        if free and state().get("on"):
            await _update(reader, tell, now)


def asked_and_changed(sessions: list[Session]) -> list[tuple[str, list[str]]]:
    """Which files were changed for which request, for the memory of the finder (copilot_find.py)."""
    rows = []
    for x in sessions:
        top = os.path.realpath(copilot_hook.checkout_of(x.cwd) or x.cwd)
        paths = {os.path.realpath(p) for name, given, _, wrong in x.steps if name in ("Edit", "Write", "MultiEdit") and not wrong and (p := str(given.get("file_path", "")))}
        for name, given, _, wrong in x.steps:
            if name == "Bash" and not wrong:
                paths |= written(str(given.get("command", "")), x.cwd or top)
        rows.append((x.asked, sorted(os.path.relpath(p, top).replace(os.sep, "/") for p in paths if p.startswith(top + os.sep))))
    return rows


def written(command: str, cwd: str) -> set[str]:
    """The files that a command changes: Claude often edits with sed or a short script. Only files that are there, and none when it only reads."""
    found = set()
    for part in [command] if "<<" in command else re.split(r"&&|\|\||;|\n", command):
        if moved := re.match(r"\s*cd\s+([^\s;&|]+)", part):
            cwd = os.path.join(cwd, moved[1].strip("'\""))
        if WRITES.search(part):
            found |= {f for p in re.findall(r"[\w./-]*\w\.\w{1,5}\b", part) if os.path.isfile(f := os.path.realpath(os.path.join(cwd, p)))}
    return found


def outcomes(rows: list[dict[str, Any]], sessions: list[Session]) -> dict[str, list[bool]]:
    """For each project, the latest last: was one of the files that were named with their code then changed? Only sessions that changed code count."""
    of = {x.id: (copilot_hook.root_of(x.cwd), set(files)) for x, (_, files) in zip(sessions, asked_and_changed(sessions)) if x.cwd}
    out: dict[str, list[bool]] = {}
    for row in rows:
        root, files = of.get(str(row.get("session")), ("", set()))
        if row.get("named") and (files := {f for f in files if f.endswith(copilot_find.CODE) and not copilot_find.TEST.search(f)}):
            out.setdefault(root, []).append(bool(files & set(row["named"])))
    return out


def unsure(got: list[bool]) -> bool:
    """Whether the small model was wrong so often in this project that its code stays away for now. It goes on naming places, so it can win this back."""
    return len(got) >= TRIED and sum(got[-20:]) < len(got[-20:]) / 2


async def _update(reader: Any, tell: Callable[[str], None], now: bool) -> None:
    s, sessions = state(), await asyncio.to_thread(past)
    claude = of_claude(sessions)
    came_back = any(s["away"].values()) and not any("to" not in x for x in s.get("spans", []))  # what is sent now has to be counted again
    if claude and (now or came_back or time.time() - s.get("looked", 0) > AGAIN):
        try:
            set_cache(claude, tell)
            if not await asyncio.to_thread(put_away, claude, tell):
                _save(state() | ({"looked": time.time()} if len(claude) >= ENOUGH else {}))
        except CopilotError as exc:
            tell(str(exc))
    _save(state() | {"quiet": sorted(k for k, got in outcomes(went(), sessions).items() if unsure(got))})
    groups: dict[str, list[Session]] = {}
    for x in sessions:
        if x.cwd and Path(x.cwd).is_dir() and (Path(copilot_hook.root_of(x.cwd)) / ".git").exists():
            groups.setdefault(copilot_hook.root_of(x.cwd), []).append(x)
    for root, mine in groups.items():
        copilot_find.keep_asked(root, str(folder()), asked_and_changed(mine))
        known = state().get("projects", {}).get(root, {})
        seen = set(known.get("sessions", []))
        if len(mine) < 2 or len([x for x in mine if x.id not in seen]) < (1 if now else NEW if known else 2):
            continue
        if sum(x[1] for x in state().get("spent", []) if time.time() - x[0] < 86400) >= BUDGET and not now:
            return tell(f"${BUDGET:.2f} was spent on this today")
        so_far = reader.spent.usd
        notes = await learn_notes(mine[-8:], reader, known.get("wrong"))
        fresh = state()
        fresh.setdefault("projects", {})[root] = {"wrong": known.get("wrong", []), "notes": notes, "told": told(notes), "sessions": [x.id for x in mine], "at": time.time(),
                                                  "usd": round(known.get("usd", 0) + reader.spent.usd - so_far, 5)}
        fresh["spent"] = [*fresh.get("spent", [])[-50:], [time.time(), round(reader.spent.usd - so_far, 5)]]
        _save(fresh)
        tell(f"{Path(root).name}: {len(notes)} notes from {len(mine)} sessions")


# What it saved ----------------------------------------------------------------------------------------------------

# US dollars for a million tokens: input, output, read from the cache. Writing to the cache is 1.25 of the input for five minutes, 2 for an hour.
# The first name that is in the name of the model counts. Gemini has no price for writing to the cache: what is written is counted as input.
PRICES = {"haiku": (0.10, 0.50, 0.01), "sonnet": (2.0, 10.0, 0.10), "opus": (4.0, 20.0, 0.20), "fable": (8.0, 40.0, 0.20),
          "gpt-6-luna": (0.10, 0.50, 0.01), "gpt-6.1-terra": (1.0, 5.0, 0.05), "gpt-6-sol": (2.0, 10.0, 0.20), "gpt-6.1-sol": (2.0, 10.0, 0.10), "gpt-6.2-sol": (2.0, 10.0, 0.10),
          "gpt-6-astra": (10.0, 50.0, 1.0), "gpt-6.2-astra": (8.0, 40.0, 0.40), "gpt-6.3-astra": (8.0, 40.0, 0.40),
          "gemini-3.1-pro": (2.0, 12.0, 0.20), "gemini-3.1-flash-lite": (0.25, 1.50, 0.025), "gemini-3.5-flash-lite": (0.30, 2.50, 0.03), "gemini-3.6-flash": (1.50, 7.50, 0.15),
          "gemini-3.8-flash": (1.50, 7.50, 0.15), "gemini-4-carbon": (4.0, 20.0, 0.20), "gemini-4-neon": (3.0, 15.0, 0.15)}


def price(model: str) -> tuple[float, float, float] | None:
    return next((p for k, p in PRICES.items() if k in model), None)


def spent(u: dict[str, Any], model: str) -> tuple[int, float]:
    """Tokens and dollars of one request, at the prices of the API."""
    n = {k: int(u.get(k) or 0) for k in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")}
    hour = int((u.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0)
    if not (p := price(model)):
        return sum(n.values()), 0.0
    usd = n["input_tokens"] * p[0] + n["output_tokens"] * p[1] + n["cache_read_input_tokens"] * p[2] + (n["cache_creation_input_tokens"] - hour) * p[0] * 1.25 + hour * p[0] * 2
    return sum(n.values()), usd / 1e6


def closed(spans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [x if "to" in x else x | {"to": time.time()} for x in spans]


def at(stamp: str) -> float:
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def saved(s: dict[str, Any], sessions: list[Session], first: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Only what can be counted: the tokens that were not sent, times the requests that did not send them. What the notes save is
    not in it, since nobody knows how a session would have gone without them."""
    rows, kept_out, usd_out = [], 0, 0.0
    for x in sessions:
        began = at(x.started)
        span = next((p for p in s.get("spans", []) if x.agent == "claude" and p["from"] <= began < p.get("to", 1e18)), None)
        each = [spent(u, x.model) for u in x.calls.values()]
        less = (span["before"] - span["after"]) if span else 0
        row = {"id": x.id, "agent": x.agent, "at": began, "project": Path(x.cwd).name, "asked": x.asked[:120], "model": x.model, "requests": len(x.calls),
               "tokens": sum(a for a, _ in each), "usd": round(sum(b for _, b in each), 6), "not_sent": less * len(x.calls), "first": x.first}
        if less and (p := price(x.model)):
            row["usd_not_sent"] = round(less * len(x.calls) * p[2] / 1e6, 6)  # as if all of it came from the cache: the least it can be
            usd_out += row["usd_not_sent"]
        kept_out += row["not_sent"]
        rows.append(row)
    return {"on": bool(s.get("on")), "since": s.get("since"), "before": s.get("before"), "after": s.get("after"), "away": s.get("away", {"tools": [], "skills": []}),
            "cache": {"holds": s["cache"], "less": s.get("cache_less", 0), "sessions": s.get("cache_sessions", 0)} if s.get("cache") else None,
            "ahead": {"on": bool(s.get("ahead")), "times": len(first or []), "usd": round(sum(x["usd"] for x in first or []), 5), "seconds": round(sum(x["seconds"] for x in first) / len(first), 1) if first else 0},
            "kept": s.get("kept", []), "not_sent": kept_out, "usd_not_sent": round(usd_out, 6), "tokens": sum(x["tokens"] for x in rows), "usd": round(sum(x["usd"] for x in rows), 6),
            "learning_usd": round(sum(p.get("usd", 0) for p in s.get("projects", {}).values()), 5),
            "projects": [{"path": k, "name": Path(k).name, "notes": p["notes"], "sessions": len(p["sessions"])} for k, p in s.get("projects", {}).items()],
            "sessions": sorted(rows, key=lambda x: -x["at"]), "waiting": max(0, ENOUGH - len(claude)) if (claude := of_claude(sessions)) and not any(s.get("away", {}).values()) else 0}


SEARCH = re.compile(r"^\s*(?:cd [^;&|]+[;&]+\s*)?(?:rg|grep|find|ls|cat|head|tail|sed -n|tree|wc|git (?:log|show|diff|status|grep|ls-files))\b")


def check(sessions: list[Session], sizes: tuple[int, int] | None = None) -> dict[str, Any]:
    """What these sessions cost and what of it need not have been, from the sessions alone. Nothing is changed.

    sizes: the tokens of the shortest request now, and without the tools that none of these sessions used."""
    steps = looked = 0
    tokens, usd, by = 0, 0.0, Counter()
    for s in sessions:
        each = [spent(u, s.model) for u in s.calls.values()]
        tokens, usd = tokens + sum(a for a, _ in each), usd + sum(b for _, b in each)
        by[next((k for k in PRICES if k in s.model), "other")] += len(s.calls)
        begun = next((n for n, (name, *_) in enumerate(s.steps) if name in ("Edit", "Write", "MultiEdit", "NotebookEdit")), None)
        if begun is not None:  # a session that changed something: what it did to find the place
            steps += len(s.steps)
            looked += sum(name in ("Read", "Grep", "Glob") or (name == "Bash" and bool(SEARCH.match(str(given.get("command", ""))))) for name, given, *_ in s.steps[:begun])
    away = unused(sessions, 1)
    less = sizes[0] - sizes[1] if sizes else 0
    tools = sum(less * len(s.calls) * p[2] / 1e6 for s in of_claude(sessions) if (p := price(s.model)))
    kinds = Counter()
    for s in sessions:
        for u in s.calls.values():
            kinds.update({k: int((u.get("cache_creation") or {}).get(f"ephemeral_{k}_input_tokens") or 0) for k in HOLDS})
    cache, hold = 0.0, None
    if any(kinds.values()):
        used = kinds.most_common(1)[0][0]
        cost = {k: cached(of_claude(sessions), k) for k in HOLDS}
        best = min(cost, key=lambda k: cost[k])
        if best != used and cost[best] < 0.97 * cost[used]:
            cache, hold = cost[used] - cost[best], best
    return {"sessions": len(sessions), "requests": sum(len(s.calls) for s in sessions), "tokens": tokens, "usd": round(usd, 4), "models": dict(by),
            "tools": away["tools"], "skills": away["skills"], "before": sizes[0] if sizes else None, "after": sizes[1] if sizes else None,
            "tool_tokens": less * sum(len(s.calls) for s in of_claude(sessions)), "tool_usd": round(tools, 4), "cache": hold, "cache_usd": round(cache, 4),
            "searching": round(looked / steps, 3) if steps else 0, "could": round(tools + cache, 4)}


def forget(project: str, note: str) -> bool:
    """Takes out a note that is wrong. It is not written again."""
    s = state()
    p = s.get("projects", {}).get(project)
    if not p or note not in p["notes"]:
        return False
    p["notes"].remove(note)
    p["told"], p["wrong"] = told(p["notes"]), [*p.get("wrong", []), note]
    _save(s)
    return True


def status(days: float = DAYS) -> dict[str, Any]:
    sessions, first = past(days), went(days)
    got, right = saved(state(), sessions, first), outcomes(first, sessions)
    every = [x for xs in right.values() for x in xs]
    got["right"] = {"of": len(every), "times": sum(every)}
    for p in got["projects"]:  # how many earlier changes help to find the place of a new one
        p["remembers"] = len(copilot_find.earlier(p["path"], str(folder()), p["path"]))
        tried = right.get(p["path"], [])
        p["right"] = {"of": len(tried), "times": sum(tried), "quiet": unsure(tried)}
    got["agents"] = agents()
    return got


def page(port: int = 0) -> tuple[Any, str]:
    """The page that shows it, for this computer only. Its address holds a word that other pages and programs do not know."""
    import secrets
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    word = secrets.token_urlsafe(18)
    shown = (Path(__file__).parent / "copilot.html").read_bytes()

    class Page(BaseHTTPRequestHandler):
        def log_message(self, *_: Any) -> None:
            pass

        def _send(self, body: bytes, kind: str, code: int = 200) -> None:
            self.send_response(code)
            for k, v in (("content-type", kind), ("content-length", str(len(body))), ("cache-control", "no-store"), ("x-frame-options", "DENY"), ("referrer-policy", "no-referrer")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _known(self) -> str | None:
            host = (self.headers.get("host") or "").rsplit(":", 1)[0]
            return self.path.removeprefix(f"/{word}/") if self.path.startswith(f"/{word}/") and host in ("127.0.0.1", "localhost") else None

        def do_GET(self) -> None:
            what = self._known()
            if what == "":
                self._send(shown, "text/html; charset=utf-8")
            elif what == "status":
                self._send(json.dumps(status()).encode(), "application/json")
            else:
                self._send(b"", "text/plain", 404)

        def do_POST(self) -> None:
            if self._known() != "do" or self.headers.get("content-type") != "application/json":
                return self._send(b"", "text/plain", 404)
            try:
                do(json.loads(self.rfile.read(int(self.headers.get("content-length") or 0))))
                self._send(b"{}", "application/json")
            except (CopilotError, ValueError, KeyError) as exc:
                self._send(json.dumps({"problem": str(exc)}).encode(), "application/json", 400)

    server = ThreadingHTTPServer(("127.0.0.1", port), Page)
    return server, f"http://127.0.0.1:{server.server_address[1]}/{word}/"


def do(q: dict[str, Any]) -> None:
    """What the buttons of the page do, here, in the app and in an editor."""
    if q["what"] == "on":  # the command also connects what learns in the background
        ran = subprocess.run([sys.executable, "-P", "-m", "nightskill", "copilot", "on"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        if ran.returncode:
            raise CopilotError((ran.stdout + ran.stderr).strip()[-300:])
    elif q["what"] == "off":
        off()
    elif q["what"] in ("ahead", "no-ahead"):
        go_ahead(q["what"] == "ahead")
    elif q["what"] == "forget":
        forget(q["project"], q["note"])
    else:
        raise ValueError(f"no {q['what']}")


# The benchmark (scripts/bench/copilot.py) --------------------------------------------------------------------------


def bench_learn(work: Path, repo: str, name: str, arm: str) -> None:
    from nightskill.watch import Reader, claude_dir

    every = [s for f in sorted((claude_dir() / "projects").glob("*-w-*/*.jsonl")) if (s := read(f)) and s.cwd.startswith((f"{work}/w/plain-", f"{work}/w/history-plain-"))]
    past = {(json.loads(f.read_text())["session"]) for f in (work / "history").glob("*/result.json")}
    every = [s for s in every if s.file.stem in past]
    mine = [s for s in every if Path(s.cwd).name == name]
    reader = Reader()
    notes = asyncio.run(learn_notes(mine, reader))
    d = work / "data" / name
    d.mkdir(parents=True, exist_ok=True)
    cost = {k: round(cached(every, k), 5) for k in HOLDS}
    (d / "learned.json").write_text(json.dumps({"away": unused(every, ENOUGH), "cache": min(cost, key=lambda k: cost[k]), "cache_cost": cost, "notes": notes, "asked": asked_and_changed(mine), "usd": reader.spent.usd, "sessions": len(mine), "all sessions": len(every)}, indent=1, ensure_ascii=False))
    print(name, len(mine), "of", len(every), "sessions", f"${reader.spent.usd:.4f}", *notes, sep="\n  ")


def bench_dress(data: Path, d: Path, model: str) -> tuple[list[str], dict[str, str]]:
    """data: WORK/data/ARM/PROJECT. The arm says which parts are on, for the development runs. The hook is the one that people get."""
    arm, got = data.parent.name, json.loads((data.parent.parent / data.name / "learned.json").read_text())
    parts = set(arm.split("-")[1:]) or {"trim", "notes", "cache", "find", "ahead"}
    s, state = d / ".claude/settings.json", d.parent / "state.json"
    write(str(state), {"settings": str(s), "words": OPTIONAL, "away": got["away"] if "trim" in parts else {}, "projects": {str(d.resolve()): {"told": told(got["notes"] if "notes" in parts else [])}},
                       "find": "find" in parts, "ahead": scout() if "ahead" in parts else None})
    copilot_find.keep_asked(str(d.resolve()), str(d.parent), got.get("asked", []))
    copilot_find.remember(str(d.resolve()), str(d.parent))  # as in a project that was opened before
    out = settings(got["away"] if "trim" in parts else {})
    command = " ".join(["/usr/bin/python3", "-I", "-S", str(Path(copilot_hook.__file__).resolve()), str(state)])  # a run sees its own /tmp, where the Python of this program may be
    out["hooks"] = {e: [{"hooks": [{"type": "command", "command": command, "timeout": seconds}]}] for e, seconds in WAITS.items()}
    if "cache" in parts and got.get("cache"):
        out["promptCacheTtl"] = got["cache"]
    s.parent.mkdir(exist_ok=True)
    s.write_text(json.dumps(out, indent=1))
    return [], {"ANTHROPIC_MODEL": model}
