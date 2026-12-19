"""Copy generated skills into a coding agent's skills folder. Only ever called on an explicit user request.

Every target reads the same Agent Skills format (a folder per skill with a SKILL.md), so the files are
copied as they are; only the folder and the way the MCP server is registered differ per agent:

    claude   Claude Code          ~/.claude/skills
    codex    OpenAI Codex         ~/.agents/skills   (the shared folder; Gemini CLI and Copilot CLI read it too)
    gemini   Gemini CLI           ~/.gemini/skills
    copilot  GitHub Copilot CLI   ~/.copilot/skills

Each folder can be overridden with NIGHTSKILL_<AGENT>_SKILLS_DIR.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
from pathlib import Path
from typing import Any

from nightskill.config import get_settings

MARK = "Learned automatically by nightskill"  # in every generated SKILL.md: only such folders are replaced

AGENTS: dict[str, dict[str, str]] = {
    "claude": {"label": "Claude Code", "dir": "~/.claude/skills", "home": "~/.claude"},
    "codex": {"label": "Codex", "dir": "~/.agents/skills", "home": "~/.codex",
              "note": "The shared Agent Skills folder: Gemini CLI and GitHub Copilot CLI read it too."},
    "gemini": {"label": "Gemini CLI", "dir": "~/.gemini/skills", "home": "~/.gemini"},
    "copilot": {"label": "GitHub Copilot CLI", "dir": "~/.copilot/skills", "home": "~/.copilot"},
}


def check_agent(agent: str) -> str:
    if agent not in AGENTS:
        raise ValueError(f"unknown agent {agent!r}: use one of {', '.join(AGENTS)}")
    return agent


def skills_dir(agent: str = "claude") -> Path:
    override = os.environ.get(f"NIGHTSKILL_{check_agent(agent).upper()}_SKILLS_DIR")
    return Path(override).expanduser() if override else Path(AGENTS[agent]["dir"]).expanduser()


def claude_skills_dir() -> Path:
    return skills_dir("claude")


def _ours(folder: Path) -> bool:
    try:
        return MARK in (folder / "SKILL.md").read_text(errors="replace")
    except OSError:
        return False


def refresh_runtime(app_dir: Path) -> bool:
    """Gives the MCP server of an app learned by an older nightskill this version's runtime (ns_runtime.py), which
    starts the app's daemon by itself. Not in a nightskill checkout, whose outputs/ are the hub's files."""
    from nightskill.hub import repo_outputs

    mine = Path(__file__).resolve().parent.parent / "runtime" / "ns_runtime.py"
    theirs = app_dir / "mcp_server" / "ns_runtime.py"
    root = repo_outputs()
    if not theirs.is_file() or theirs.read_bytes() == mine.read_bytes() or (root and root.resolve() in theirs.resolve().parents):
        return False
    shutil.copy(mine, theirs)
    return True


def starts_itself(app_dir: Path) -> bool:
    """Whether the app's MCP server starts its daemon when none runs."""
    try:
        return "def ensure_daemon" in (app_dir / "mcp_server" / "ns_runtime.py").read_text()
    except OSError:
        return False


def install(app: str, target: Path | None = None, agent: str = "claude", outputs: Path | None = None) -> dict[str, Any]:
    """Copies every skill of `app` into `target` (default: the agent's skills folder).

    A skill keeps its own folder name, which is the `name` in its SKILL.md as the Agent Skills format
    expects. A folder that exists and was not written by nightskill is left alone and reported.
    `outputs` is where the app's folder is (default: the outputs dir; the hub passes its own).
    """
    check_agent(agent)
    src = (outputs or get_settings().outputs_dir) / app / "skills"
    if not src.exists():
        raise FileNotFoundError(f"No generated skills for {app!r} at {src}. Run a learning run first.")
    dest_root = (target or skills_dir(agent)).expanduser()
    refresh_runtime(src.parent)
    # The agent's home folder shows it is installed; a folder named in NIGHTSKILL_<AGENT>_SKILLS_DIR is enough.
    named = os.environ.get(f"NIGHTSKILL_{agent.upper()}_SKILLS_DIR")
    if target is None and not named and not Path(AGENTS[agent]["home"]).expanduser().exists():
        raise FileNotFoundError(
            f"{AGENTS[agent]['home']} does not exist on this machine (is {AGENTS[agent]['label']} installed here?)")
    if target is not None and not dest_root.parent.exists():
        raise FileNotFoundError(f"{dest_root.parent} does not exist on this machine")
    dest_root.mkdir(parents=True, exist_ok=True)
    # Folders of older nightskill versions were named nightskill-<app>-<skill>: replace them too.
    for old in dest_root.glob(f"nightskill-{app}-*"):
        if old.is_dir() and _ours(old):
            shutil.rmtree(old)
    installed, skipped = [], []
    for d in sorted(p for p in src.iterdir() if (p / "SKILL.md").exists()):
        dest = dest_root / d.name
        if dest.exists():
            if not _ours(dest):
                skipped.append(f"{dest} (exists and was not written by nightskill)")
                continue
            shutil.rmtree(dest)
        shutil.copytree(d, dest)
        installed.append(str(dest))
    return {"agent": agent, "installed": installed, "skipped": skipped, "target": str(dest_root)}


# Commands for the user's own machine ------------------------------------------------


def _shell_path(path: str) -> str:
    # "$PWD/..." must stay expandable; anything else is quoted as it is.
    return f'"{path}"' if path.startswith("$PWD") else shlex.quote(path)


def mcp_setup(app: str, agent: str, server: str, sandbox_url: str = "http://localhost:7001",
              app_url: str | None = None, python: str = "python", data_dir: str | None = None,
              daemon: str | None = None) -> str:
    """How to register the app's MCP server with `agent`: a shell command, or a JSON snippet for Copilot.

    `server` is the path of outputs/<app>/mcp_server/server.py on the user's machine, `python` the interpreter
    that runs it there: the CLI passes its own (sys.executable), which has the server's packages, because a bare
    `python` may not exist (Ubuntu, macOS) or may be another environment's. `data_dir` is where the sign-ins are
    kept, `daemon` the options of the daemon the server starts in the background when they are not the usual ones.
    """
    name = f"nightskill-{app}"
    envs = {"NIGHTSKILL_SANDBOX_URL": sandbox_url} | ({"NIGHTSKILL_APP_URL": app_url} if app_url else {}) \
        | ({"NIGHTSKILL_DATA_DIR": data_dir} if data_dir else {}) | ({"NIGHTSKILL_DAEMON": daemon} if daemon else {})
    pairs = [shlex.quote(f"{k}={v}") for k, v in envs.items()]
    path = _shell_path(server)
    py = python if python == "python" else shlex.quote(python)
    if check_agent(agent) == "claude":
        # -s user: every folder the user opens Claude Code in, not only the one `learn --connect` ran in.
        return f"claude mcp add -s user {name} " + " ".join(f"-e {p}" for p in pairs) + f" -- {py} {path}"
    if agent == "codex":
        return f"codex mcp add {name} " + " ".join(f"--env {p}" for p in pairs) + f" -- {py} {path}"
    if agent == "gemini":
        return "gemini mcp add -s user " + " ".join(f"-e {p}" for p in pairs) + f" {name} {py} {path}"
    snippet = {"mcpServers": {name: {"type": "local", "command": python, "args": [server],
                                     "env": envs, "tools": ["*"]}}}
    head = "# add to ~/.copilot/mcp-config.json" + (" ($PWD: your nightskill folder)" if server.startswith("$PWD") else "")
    return head + "\n" + json.dumps(snippet, indent=2)


def mcp_remove(app: str, agent: str) -> str | None:
    """The command that unregisters the app's MCP server, so connecting the same app again replaces it."""
    name = f"nightskill-{app}"
    return {"claude": f"claude mcp remove -s user {name}", "codex": f"codex mcp remove {name}",
            "gemini": f"gemini mcp remove -s user {name}"}.get(agent)


def host_commands(app: str, agent: str, repo: str = "$PWD") -> dict[str, str]:
    """What to run on the user's machine when the API (in a container) cannot reach its home folder.

    `repo` is the nightskill checkout; "$PWD" means "run it from the nightskill folder".
    """
    check_agent(agent)
    folder = AGENTS[agent]["dir"]
    outputs = f"{repo}/outputs/{app}"
    copy = f'mkdir -p {folder} && cp -r "{outputs}/skills/"* {folder}/'
    server = f"{outputs}/mcp_server/server.py"
    return {
        "nightskill": f"nightskill install-skills {app} --agent {agent}",
        "copy": copy,
        "requirements": f'pip install -r "{outputs}/mcp_server/requirements.txt"',
        "mcp": mcp_setup(app, agent, server),
    }
