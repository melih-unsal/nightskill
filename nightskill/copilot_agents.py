"""The copilot for other agents than Claude Code: where each keeps its hooks and its sessions. OpenClaw gets a plugin (copilot_openclaw.js) in place of a hook.

What is learned is the same for all of them and is kept in one place, so what one agent found out about a project helps the next one
too. Each of them only needs a hook (copilot_hook.py), and a reader that turns its sessions into the steps that copilot.py knows.

Codex asks once whether a new hook may run (/hooks). Cursor keeps its sessions without the steps and the tokens, so there the copilot
tells what it knows and cannot learn.
"""

from __future__ import annotations

import base64
import contextlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any

from nightskill.copilot_hook import agent_answer, agent_command, write

if TYPE_CHECKING:
    from nightskill.copilot import Session

NAMES = {"claude": "Claude Code", "codex": "Codex", "gemini": "Gemini CLI", "cursor": "Cursor", "openclaw": "OpenClaw"}
# The file with the hooks, its events, and how long each may take. Gemini CLI counts in milliseconds.
HOOKS: dict[str, tuple[str, dict[str, int]]] = {
    "codex": ("hooks.json", {"SessionStart": 10, "UserPromptSubmit": 60}),
    "gemini": ("settings.json", {"SessionStart": 10_000, "BeforeAgent": 60_000}),
    "cursor": ("hooks.json", {"sessionStart": 10, "beforeSubmitPrompt": 60}),
    "openclaw": ("openclaw.json", {}),
}
PLUGIN = "openclaw"  # it has no command for a hook, and gets a small plugin instead
PLUGIN_ID = "nightskill-copilot"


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
    from nightskill.generation.install import agent_path

    return agent_path(agent, "mcp") if agent == PLUGIN else home(agent) / HOOKS[agent][0]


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
    if isinstance(had := s.get("plugins"), dict) and PLUGIN_ID in (had.get("entries") or {}):
        plugins = had | {"entries": {k: v for k, v in had["entries"].items() if k != PLUGIN_ID}}
        if isinstance(had.get("allow"), list):
            plugins["allow"] = [x for x in had["allow"] if x != PLUGIN_ID]
        plugins = {k: v for k, v in plugins.items() if v not in ({}, []) or v == had.get(k)}
        s = {k: plugins if k == "plugins" else v for k, v in s.items() if k != "plugins" or plugins}
    hooks = {event: [x for x in rows if not _ours(x)] if isinstance(rows, list) else rows for event, rows in s.get("hooks", {}).items()}
    hooks = {event: rows for event, rows in hooks.items() if rows or rows == s["hooks"][event]}
    left = {k: v for k, v in s.items() if k != "hooks"}
    return left | {"hooks": hooks} if hooks else left


def connect(agent: str, command: str) -> None:
    """Adds the hook to the agent. Once, also when it is there already."""
    f, events = _file(agent), HOOKS[agent][1]
    s = without(_settings(f))
    if agent == PLUGIN:
        _plug_in(s, f"{command} {agent}")
    for event, limit in events.items():
        row = {"command": f"{command} {agent}", "timeout": limit}
        s.setdefault("hooks", {}).setdefault(event, []).append(row if agent == "cursor" else {"hooks": [{"type": "command", **row}]})
    if agent == "cursor":
        s.setdefault("version", 1)
    f.parent.mkdir(parents=True, exist_ok=True)
    write(str(f), s)


def _plug_in(s: dict[str, Any], command: str) -> None:
    """Writes the plugin into the folder of OpenClaw, and allows it to see a request and to add to it. A Gateway that is running takes it up by itself."""
    d = _plugin()
    d.mkdir(parents=True, exist_ok=True)
    about = "Tells the agent what is known about a project, and where in the code a request belongs"
    write(str(d / "package.json"), {"name": PLUGIN_ID, "version": "1.0.0", "type": "module", "openclaw": {"extensions": ["./index.js"]}})
    write(str(d / "openclaw.plugin.json"), {"id": PLUGIN_ID, "name": "nightskill copilot", "description": about, "activation": {"onStartup": True, "onCapabilities": ["hook"]},
                                            "configSchema": {"type": "object", "additionalProperties": False}})
    text = (Path(__file__).parent / "copilot_openclaw.js").read_text(encoding="utf-8")
    (d / "index.js").write_text(text.replace('"HOOK_COMMAND"', json.dumps(command)), encoding="utf-8")
    plugins = s.setdefault("plugins", {})
    plugins.setdefault("entries", {})[PLUGIN_ID] = {"enabled": True, "hooks": {"allowConversationAccess": True, "timeouts": {"before_prompt_build": 60_000}}}
    if plugins.get("allow"):  # then only what is in this list is loaded
        plugins["allow"] = [*plugins["allow"], PLUGIN_ID]


def _plugin() -> Path:
    return home(PLUGIN) / "extensions" / PLUGIN_ID


def disconnect(agent: str) -> None:
    f = _file(agent)
    if agent == PLUGIN:
        shutil.rmtree(_plugin(), ignore_errors=True)
    if f.exists() and (left := without(had := _settings(f))) != had:
        if left in ({}, {"version": 1}):  # it was made for the hook
            f.unlink()
        else:
            write(str(f), left)


def connected(agent: str) -> bool:
    try:
        s = _settings(_file(agent))
        return PLUGIN_ID in (s.get("plugins") or {}).get("entries", {}) and _plugin().is_dir() if agent == PLUGIN else _ours(s.get("hooks", {}))
    except ValueError:
        return False


# Their sessions ---------------------------------------------------------------------------------------------------


def files(since: float) -> list[tuple[float, str, Path]]:
    found = [("codex", f) for f in (home("codex") / "sessions").glob("*/*/*/rollout-*.jsonl")] + [("gemini", f) for f in (home("gemini") / "tmp").glob("*/chats/session-*.jsonl")]
    return sorted([(at, agent, f) for agent, f in found if (at := f.stat().st_mtime) >= since] + _openclaw_sessions(since))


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


def _rows(db: Path, query: str, *given: Any) -> list[tuple[Any, ...]]:
    """Reads the database of OpenClaw and changes nothing in it."""
    try:
        with contextlib.closing(sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True, timeout=5)) as c:
            return c.execute(query, given).fetchall()
    except sqlite3.Error:  # of another version
        return []


def _openclaw_sessions(since: float) -> list[tuple[float, str, Path]]:
    """All sessions of an agent are in one database there. Each is named like a file in it: database/session."""
    return [(last / 1000, PLUGIN, db / name) for db in (home(PLUGIN) / "agents").glob("*/agent/openclaw-agent.sqlite")
            for name, last in _rows(db, "SELECT session_id, MAX(created_at) FROM transcript_events GROUP BY session_id HAVING MAX(created_at) >= ?", since * 1000)
            if not name.startswith("nightskill-")]  # a search of the small model


def _unpacked(packed: list[bytes]) -> list[str]:
    """OpenClaw keeps long messages compressed. Node can read them, and is there, since OpenClaw runs with it."""
    node = shutil.which("node", path=os.pathsep.join([str(Path(program(PLUGIN) or ".").parent), os.environ.get("PATH", "")]))
    if not packed or not node:
        return []
    script = ("const z = require('zlib'); let s = ''; process.stdin.on('data', x => s += x).on('end', () => "
              "console.log(JSON.stringify(JSON.parse(s).map(x => z.zstdDecompressSync(Buffer.from(x, 'base64')).toString()))))")
    try:
        ran = subprocess.run([node, "-e", script], input=json.dumps([base64.b64encode(x).decode() for x in packed]).encode(), capture_output=True, timeout=30)
        return json.loads(ran.stdout) if ran.returncode == 0 else []
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []


OPENCLAW = {"exec": "Bash", "read": "Read", "edit": "Edit", "write": "Write", "ls": "Glob"}


def read_openclaw(file: Path) -> Session | None:
    from nightskill.copilot import Session

    rows = _rows(file.parent, "SELECT event_json, event_zstd FROM transcript_events WHERE session_id = ? AND (event_json IS NOT NULL OR message_role IS NOT NULL) ORDER BY seq", file.name)
    whole = iter(_unpacked([z for text, z in rows if text is None and z]))
    s, calls = Session(file, agent=PLUGIN, id=file.name), {}
    for e in [json.loads(x) for text, z in rows if (x := text if text is not None else next(whole, None) if z else None)]:
        m, at = e.get("message") or {}, e.get("timestamp", "")
        if e.get("type") == "session":
            s.cwd, s.started = e.get("cwd", ""), at
        content = m.get("content") or []
        text = content if isinstance(content, str) else "\n".join(x.get("text") or "" for x in content if isinstance(x, dict))
        if m.get("role") == "user" and (asked := re.sub(r"<hook_context>.*?</hook_context>", "", text, flags=re.S).strip()):
            _said(s, asked)
        elif m.get("role") == "assistant":
            s.answer, s.model = text.strip() or s.answer, m.get("model") or s.model
            if u := m.get("usage"):
                _count(s, str(e.get("id")), at, {"input_tokens": u.get("input") or 0, "cache_read_input_tokens": u.get("cacheRead") or 0,
                                                 "cache_creation_input_tokens": u.get("cacheWrite") or 0, "output_tokens": u.get("output") or 0})
            calls |= {x.get("id"): (x.get("name", ""), x.get("arguments") or {}) for x in content if isinstance(x, dict) and x.get("type") == "toolCall"}
        elif m.get("role") == "toolResult" and (call := calls.get(m.get("toolCallId"))):
            bad = bool(m.get("isError") or (m.get("details") or {}).get("exitCode"))
            paths = re.findall(r"^\*\*\* (?:Update|Add) File: (.+)$", str(call[1].get("input") or ""), re.M) if call[0] == "apply_patch" else [call[1]["path"]] if "path" in call[1] else []
            name = "Edit" if call[0] == "apply_patch" else OPENCLAW.get(call[0], call[0])
            given = {k: v for k, v in call[1].items() if isinstance(v, (str, int)) and k not in ("path", "input")}
            s.steps += [(name, given | {"file_path": os.path.join(s.cwd, p.strip())}, text[-2000:], bad) for p in paths] or [(name, given, text[-2000:], bad)]
    return s if s.calls else None


READ: dict[str, Callable[[Path], Any]] = {"codex": read_codex, "gemini": read_gemini, PLUGIN: read_openclaw}


# Their small model ------------------------------------------------------------------------------------------------


def small() -> dict[str, str]:
    """The agents here that can send a small model ahead, with their commands."""
    return {agent: found for agent in ("codex", "gemini") if there(agent) and (found := program(agent))}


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
