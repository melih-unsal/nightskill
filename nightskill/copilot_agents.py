"""The copilot for other agents than Claude Code: where each keeps its hooks and its sessions.

What is learned is the same for all of them and is kept in one place, so what one agent found out about a project helps the next one
too. Each of them only needs a hook (copilot_hook.py), and a reader that turns its sessions into the steps that copilot.py knows.

Codex asks once whether a new hook may run (/hooks). Cursor keeps its sessions without the steps and the tokens, so there the copilot
tells what it knows and cannot learn.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any

from nightskill.copilot_hook import agent_answer, agent_command, write

if TYPE_CHECKING:
    from nightskill.copilot import Session

NAMES = {"claude": "Claude Code", "codex": "Codex", "gemini": "Gemini CLI", "cursor": "Cursor"}
# The file with the hooks, its events, and how long each may take. Gemini CLI counts in milliseconds.
HOOKS: dict[str, tuple[str, dict[str, int]]] = {
    "codex": ("hooks.json", {"SessionStart": 10, "UserPromptSubmit": 60}),
    "gemini": ("settings.json", {"SessionStart": 10_000, "BeforeAgent": 60_000}),
    "cursor": ("hooks.json", {"sessionStart": 10, "beforeSubmitPrompt": 60}),
}


def home(agent: str) -> Path:
    from nightskill.generation.install import agent_path

    return Path(own).expanduser() if agent == "codex" and (own := os.environ.get("CODEX_HOME", "").strip()) else agent_path(agent, "home")


def program(agent: str) -> str:
    """Its command on this computer, or nothing."""
    from nightskill.studio.connect import _command_of

    return next((found for name in (("cursor-agent",) if agent == "cursor" else (agent,)) if (found := _command_of({"command": name}))), "")


def there(agent: str) -> bool:
    return home(agent).is_dir()


def _file(agent: str) -> Path:
    return home(agent) / HOOKS[agent][0]


def _ours(entry: Any) -> bool:
    return bool(re.search(r"copilot[_-]hook", json.dumps(entry)))


def _settings(f: Path) -> dict[str, Any]:
    from nightskill.copilot import CopilotError

    try:
        got = json.loads(f.read_text(encoding="utf-8") or "{}") if f.exists() else {}
        if isinstance(got, dict) and isinstance(got.get("hooks", {}), dict):
            return got
    except ValueError:
        pass
    raise CopilotError(f"{f} is not valid JSON, so nothing was changed in it")


def without(s: dict[str, Any]) -> dict[str, Any]:
    """The settings of an agent without the hooks of nightskill. Everything else stays as it is."""
    hooks = {event: [x for x in rows if not _ours(x)] if isinstance(rows, list) else rows for event, rows in s.get("hooks", {}).items()}
    hooks = {event: rows for event, rows in hooks.items() if rows or rows == s["hooks"][event]}
    left = {k: v for k, v in s.items() if k != "hooks"}
    return left | {"hooks": hooks} if hooks else left


def connect(agent: str, command: str) -> None:
    """Adds the hook to the agent. Once, also when it is there already."""
    f, events = _file(agent), HOOKS[agent][1]
    s = without(_settings(f))
    for event, limit in events.items():
        row = {"command": f"{command} {agent}", "timeout": limit}
        s.setdefault("hooks", {}).setdefault(event, []).append(row if agent == "cursor" else {"hooks": [{"type": "command", **row}]})
    if agent == "cursor":
        s.setdefault("version", 1)
    f.parent.mkdir(parents=True, exist_ok=True)
    write(str(f), s)


def disconnect(agent: str) -> None:
    f = _file(agent)
    if f.exists() and (left := without(had := _settings(f))) != had:
        if left in ({}, {"version": 1}):  # it was made for the hook
            f.unlink()
        else:
            write(str(f), left)


def connected(agent: str) -> bool:
    try:
        return _ours(_settings(_file(agent)).get("hooks", {}))
    except ValueError:
        return False


# Their sessions ---------------------------------------------------------------------------------------------------


def files(since: float) -> list[tuple[float, str, Path]]:
    found = [("codex", f) for f in (home("codex") / "sessions").glob("*/*/*/rollout-*.jsonl")] + [("gemini", f) for f in (home("gemini") / "tmp").glob("*/chats/session-*.jsonl")]
    return sorted((at, agent, f) for agent, f in found if (at := f.stat().st_mtime) >= since)


def _usage(new: int, cached: int, out: int, kept: int = 0) -> dict[str, int]:
    """In the words of Claude Code: there what came from the cache is not counted as input."""
    return {"input_tokens": max(0, new - cached - kept), "cache_read_input_tokens": cached, "cache_creation_input_tokens": kept, "output_tokens": out}


def _lines(file: Path, *kinds: str) -> Iterator[dict[str, Any]]:
    from nightskill.watch import entries

    return entries(file, kinds)


def _said(s: Session, text: str) -> None:
    """What the person wrote: the first is the job, and what comes after an answer may correct it."""
    if not s.asked:
        s.asked = text
    elif s.answer and len(text) < 2000:
        s.later.append(text)


def read_codex(file: Path) -> Session | None:
    from nightskill.copilot import Session

    s = Session(file, agent="codex")
    for n, e in enumerate(_lines(file, "session_meta", "turn_context", "event_msg", "token_usage_record")):
        p, at = e.get("payload") or {}, e.get("timestamp", "")
        kind = e["type"]
        if kind == "session_meta":
            s.id = p.get("id") or s.id
            if p.get("parent_thread_id") or isinstance(p.get("source"), dict):  # a helper of another session
                return None
            s.cwd, s.started = p.get("cwd", ""), p.get("timestamp") or at
        elif kind == "turn_context":
            s.model, s.cwd = p.get("model") or s.model, s.cwd or p.get("cwd", "")
        elif kind == "token_usage_record" and (u := p.get("usage")):
            _count(s, f"{p.get('response_id') or ''}-{n}", at, _usage(u.get("input_tokens") or 0, u.get("cached_input_tokens") or 0, u.get("output_tokens") or 0, u.get("cache_write_input_tokens") or 0))
            s.model = p.get("model") or s.model
        elif p.get("type") == "item_completed":
            _codex_item(s, p.get("item") or {})
    return s if s.calls else None


def _count(s: Session, name: str, at: str, usage: dict[str, int]) -> None:
    s.first = s.first or usage["input_tokens"] + usage["cache_read_input_tokens"] + usage["cache_creation_input_tokens"]
    s.calls[name], s.when[name] = usage, at


def _codex_item(s: Session, item: dict[str, Any]) -> None:
    what, bad = item.get("type"), item.get("status") == "failed"
    text = "\n".join(x.get("text", "") for x in item.get("content") or [] if isinstance(x, dict)) if isinstance(item.get("content"), list) else ""
    if what == "UserMessage" and text:
        _said(s, text)
    elif what == "AgentMessage":
        s.answer = text or s.answer
    elif what == "CommandExecution":
        ran = item.get("command") or []
        command = ran[2] if isinstance(ran, list) and len(ran) == 3 and str(ran[1]).startswith("-") else ran if isinstance(ran, str) else " ".join(map(str, ran))
        s.steps.append(("Bash", {"command": command}, str(item.get("aggregated_output") or "")[-2000:], bad or bool(item.get("exit_code"))))
    elif what == "FileChange":
        s.steps += [("Edit", {"file_path": path}, str(item.get("stderr" if bad else "stdout") or "")[-2000:], bad) for path in item.get("changes") or {}]


GEMINI = {"run_shell_command": "Bash", "read_file": "Read", "replace": "Edit", "write_file": "Write", "grep_search": "Grep", "glob": "Glob", "list_directory": "Glob"}


def read_gemini(file: Path) -> Session | None:
    """Its session does not say the folder, but the folder beside it does."""
    from nightskill.copilot import Session

    s, seen = Session(file, agent="gemini"), {}
    with_root = file.parent.parent / ".project_root"
    s.cwd = with_root.read_text(encoding="utf-8").strip() if with_root.exists() else ""
    with file.open(encoding="utf-8", errors="replace") as f:
        if found := re.search(r'"sessionId":\s?"([\w-]+)"', f.readline()):
            s.id = found[1]
    for e in _lines(file, "user", "gemini"):
        seen[e.get("id") or len(seen)] = e  # an answer is written again when its tools are done
    for name, e in seen.items():
        at = e.get("timestamp", "")
        s.started = s.started or at
        content = e.get("displayContent") or e.get("content")
        text = content if isinstance(content, str) else "\n".join(x.get("text", "") for x in content or [] if isinstance(x, dict))
        if e["type"] == "user":
            text = re.sub(r"<hook_context>.*?</hook_context>", "", text, flags=re.S).strip()
            if text and not text.startswith("<"):
                _said(s, text)
            continue
        s.answer, s.model = text or s.answer, e.get("model") or s.model
        if u := e.get("tokens"):
            _count(s, str(name), at, _usage((u.get("input") or 0) + (u.get("tool") or 0), u.get("cached") or 0, (u.get("output") or 0) + (u.get("thoughts") or 0)))
        for call in e.get("toolCalls") or []:
            given = {k: v for k, v in (call.get("args") or {}).items() if isinstance(v, (str, int))}
            if "file_path" in given and s.cwd:
                given["file_path"] = os.path.join(s.cwd, str(given["file_path"]))
            out = json.dumps(call.get("result") or call.get("resultDisplay") or "", ensure_ascii=False)[-2000:]
            s.steps.append((GEMINI.get(call.get("name", ""), call.get("name", "")), given, out, call.get("status") in ("error", "cancelled") or bool(re.search(r"Exit Code: [1-9]", out))))
    return s if s.calls else None


READ: dict[str, Callable[[Path], Any]] = {"codex": read_codex, "gemini": read_gemini}


# Their small model ------------------------------------------------------------------------------------------------


def small() -> dict[str, str]:
    """The agents here that can send a small model ahead, with their commands."""
    return {agent: found for agent in READ if there(agent) and (found := program(agent))}


def ask(agent: str, command: str, system: str, text: str) -> tuple[Any, float]:
    """One question to the small model of an agent that answers with JSON, and its price in dollars."""
    with tempfile.TemporaryDirectory() as d:
        ran = subprocess.run(agent_command(agent, command), input=f"{system}\n\n{text}".encode(), capture_output=True, cwd=d, timeout=300)
    got = agent_answer(agent, ran.stdout.decode(errors="replace"))
    found = re.search(r"\{.*\}", got["text"], re.S)
    try:
        return json.loads(found[0]) if found else None, got["usd"]
    except ValueError:
        return None, got["usd"]
