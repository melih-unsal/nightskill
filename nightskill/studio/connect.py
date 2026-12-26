"""Finds the agents on this computer and gives them nightskill's tools (agent.py) with one click.

Where an agent has a command for it, that is used, else its settings file. What else is in the file stays as it is, and there is a copy
of it from before. A file that cannot be read safely is left alone, and the person gets the text to paste."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from nightskill.generation.install import agent_path
from nightskill.studio import home

NAME = "nightskill"


class ConnectError(ValueError):
    """It could not be connected; the text says why."""


def _config() -> Path:
    """Where apps keep their settings on this system."""
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    return Path.home() / "Library" / "Application Support" if sys.platform == "darwin" else Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def _claude_desktop() -> Path:
    if sys.platform == "win32":  # from the Microsoft Store its settings are in a folder of their own
        packages = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "Packages"
        if found := sorted(packages.glob("Claude_*/LocalCache/Roaming/Claude")):
            return found[0] / "claude_desktop_config.json"
    return _config() / "Claude" / "claude_desktop_config.json"


def agents() -> dict[str, dict[str, Any]]:
    """Each agent: its name, the settings file, the folder that shows it is installed, and where in the file its servers are."""
    return {
        "claude": {"label": "Claude Code", "file": agent_path("claude", "mcp"), "home": agent_path("claude", "home"), "command": "claude", "key": ["mcpServers"]},
        "claude-desktop": {"label": "Claude", "file": _claude_desktop(), "home": _claude_desktop().parent, "key": ["mcpServers"], "restart": True},
        "codex": {"label": "Codex", "file": agent_path("codex", "mcp"), "home": agent_path("codex", "home"), "command": "codex"},
        "cursor": {"label": "Cursor", "file": agent_path("cursor", "mcp"), "home": agent_path("cursor", "home"), "key": ["mcpServers"]},
        "gemini": {"label": "Gemini CLI", "file": agent_path("gemini", "mcp"), "home": agent_path("gemini", "home"), "key": ["mcpServers"]},
        "copilot": {"label": "GitHub Copilot CLI", "file": agent_path("copilot", "mcp"), "home": agent_path("copilot", "home"), "key": ["mcpServers"]},
        "openclaw": {"label": "OpenClaw", "file": agent_path("openclaw", "mcp"), "home": agent_path("openclaw", "home"), "command": "openclaw"},
        "vscode": {"label": "VS Code", "file": _config() / "Code" / "User" / "mcp.json", "home": _config() / "Code" / "User", "key": ["servers"]},
        "windsurf": {"label": "Windsurf", "file": Path.home() / ".codeium" / "windsurf" / "mcp_config.json", "home": Path.home() / ".codeium" / "windsurf", "key": ["mcpServers"]},
    }


def command() -> list[str]:
    """What starts the tools. The app says where it is (NIGHTSKILL_STUDIO_COMMAND), since an update may move the program itself."""
    try:
        told = json.loads(os.environ.get("NIGHTSKILL_STUDIO_COMMAND") or "[]")
    except ValueError:
        told = []
    if isinstance(told, list) and told and all(isinstance(t, str) for t in told):
        return told
    return [sys.executable, "mcp"] if getattr(sys, "frozen", False) else [sys.executable, "-m", "nightskill.studio", "mcp"]


def _entry(agent: str) -> dict[str, Any]:
    start, *args = command()
    entry: dict[str, Any] = {"command": start, "args": args}
    return {"type": "local", **entry, "tools": ["*"]} if agent == "copilot" else {"type": "stdio", **entry} if agent in ("vscode", "claude", "cursor") else entry


def snippet(agent: str) -> str:
    """What a person can paste into the settings of an agent that is not in the list, or whose file could not be changed."""
    if agent == "codex":
        return _toml()
    key = (agents().get(agent) or {}).get("key", ["mcpServers"])[0]
    return json.dumps({key: {NAME: _entry(agent)}}, indent=2, ensure_ascii=False)


def _toml() -> str:
    start, *args = command()
    return f"[mcp_servers.{NAME}]\ncommand = {json.dumps(start)}\nargs = {json.dumps(args)}\ntool_timeout_sec = 600\n"


def _find(text: str) -> bool:
    return bool(re.search(rf'"{NAME}"\s*:\s*\{{|\[mcp_servers\.{NAME}\]', text))


def _read(file: Path) -> str:
    try:
        return file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _command_of(agent: dict[str, Any]) -> str:
    """The agent's command. An app started from the desktop does not have the search path of a terminal."""
    name = agent.get("command")
    if not name:
        return ""
    more = [Path.home() / p for p in (".local/bin", ".npm-global/bin", ".claude/local", "AppData/Roaming/npm", ".volta/bin", ".bun/bin")]
    more += [Path(p) for p in ("/opt/homebrew/bin", "/usr/local/bin")] + sorted((Path.home() / ".nvm" / "versions" / "node").glob("*/bin"), reverse=True)
    return shutil.which(name) or shutil.which(name, path=os.pathsep.join(map(str, more))) or ""


def found() -> list[dict[str, Any]]:
    """Every agent that nightskill knows: whether it is on this computer, and whether it has the tools."""
    seen = {}
    from nightskill.studio.agent import live_file

    for line in home.lines(live_file()):
        seen[line.get("agent")] = line.get("at", 0)
    out = []
    for ident, a in agents().items():
        text = _read(a["file"])
        out.append({"id": ident, "label": a["label"], "there": a["home"].is_dir() or bool(_command_of(a)), "connected": _find(text), "seen": seen.get(a["label"], 0),
                    "restart": bool(a.get("restart"))})
    return out


def _backup(file: Path) -> None:
    if file.is_file():
        folder = home.folder() / "settings-before"
        folder.mkdir(parents=True, exist_ok=True)
        copy = folder / f"{time.strftime('%Y%m%d-%H%M%S')}-{file.name}"
        shutil.copyfile(file, copy)
        os.chmod(copy, 0o600)  # an agent's settings may have keys in them


def _replace(file: Path, text: str) -> None:
    """The new text in one go. The file keeps who may read it, and a link stays a link."""
    file = file.resolve()
    file.parent.mkdir(parents=True, exist_ok=True)
    part = file.with_name(file.name + ".nightskill")
    with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(text)
    if file.exists():
        shutil.copymode(file, part)
    part.replace(file)


def _json(ident: str, a: dict[str, Any], entry: dict[str, Any] | None) -> None:
    text = _read(a["file"])
    if a["file"].exists() and not text and a["file"].stat().st_size:
        raise ConnectError(f"{a['file']} cannot be read")
    try:
        settings = json.loads(text.lstrip("\ufeff")) if text.strip() else {}
    except ValueError:
        settings = None
    key = a["key"][0]
    if not isinstance(settings, dict) or not isinstance(settings.get(key, {}), dict):
        raise ConnectError(f"{a['file']} has comments or is not plain JSON, so it was not changed")
    if entry is None:
        settings.get(key, {}).pop(NAME, None)
    else:
        settings.setdefault(key, {})[NAME] = entry
    _backup(a["file"])
    _replace(a["file"], json.dumps(settings, indent=2, ensure_ascii=False) + "\n")


def _without_toml(text: str) -> str:
    return re.sub(rf"(?ms)^\[mcp_servers\.{NAME}(?:\.[^\]]*)?\]\n.*?(?=^\[|\Z)", "", text)


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    hidden = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL, **hidden)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ConnectError(f"{Path(cmd[0]).name} did not answer: {str(exc)[:200]}") from None


def connect(ident: str) -> dict[str, Any]:
    a = agents().get(ident)
    if a is None:
        raise ConnectError(f"unknown agent {ident}")
    start, *args = command()
    if ident == "codex":
        _backup(a["file"])
        _replace(a["file"], (_without_toml(_read(a["file"])).rstrip("\n") + "\n\n").lstrip("\n") + _toml())
    elif ident == "openclaw":
        if not (cli := _command_of(a)):
            raise ConnectError("the command openclaw was not found")
        _backup(a["file"])
        _run([cli, "mcp", "unset", NAME])
        done = _run([cli, "mcp", "add", NAME, "--command", start, *(x for arg in args for x in ("--arg", arg)), "--timeout", "600", "--connect-timeout", "60", "--no-probe"])
        if done.returncode:
            raise ConnectError(f"openclaw said: {(done.stderr or done.stdout).strip()[:300]}")
    elif ident == "claude" and (cli := _command_of(a)):  # it may be running and write its file itself
        _backup(a["file"])
        _run([cli, "mcp", "remove", "-s", "user", NAME])
        done = _run([cli, "mcp", "add", "-s", "user", NAME, "--", start, *args])
        if done.returncode:
            raise ConnectError(f"claude said: {(done.stderr or done.stdout).strip()[:300]}")
    else:
        _json(ident, a, _entry(ident))
    return next(f for f in found() if f["id"] == ident)


def disconnect(ident: str) -> dict[str, Any]:
    a = agents().get(ident)
    if a is None:
        raise ConnectError(f"unknown agent {ident}")
    if _find(_read(a["file"])):
        cli = _command_of(a)
        if ident == "codex":
            _backup(a["file"])
            _replace(a["file"], _without_toml(_read(a["file"])))
        elif ident == "openclaw":
            if cli:
                _run([cli, "mcp", "unset", NAME])
        elif ident == "claude" and cli:
            _run([cli, "mcp", "remove", "-s", "user", NAME])
        else:
            _json(ident, a, None)
    return next(f for f in found() if f["id"] == ident)
