"""Copy generated skills into a coding agent's skills folder. Only ever called on an explicit user request.

Every target reads the same Agent Skills format (a folder per skill with a SKILL.md), so the files are
copied as they are; only the folder and the way the MCP server is registered differ per agent:

    claude   Claude Code          ~/.claude/skills
    codex    OpenAI Codex         ~/.agents/skills   (the shared folder; Gemini CLI and Copilot CLI read it too)
    gemini   Gemini CLI           ~/.gemini/skills
    copilot  GitHub Copilot CLI   ~/.copilot/skills
    cursor   Cursor               ~/.cursor/skills
    openclaw OpenClaw             ~/.openclaw/skills (one skill per app, see app_skill.py)

Each folder can be overridden with NIGHTSKILL_<AGENT>_SKILLS_DIR.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

from nightskill.config import get_settings

RUNTIME = Path(__file__).resolve().parent.parent / "runtime" / "ns_runtime.py"
MARK = "Learned automatically by nightskill"  # in every generated SKILL.md: only such folders are replaced

AGENTS: dict[str, dict[str, str]] = {
    "claude": {"label": "Claude Code", "dir": "~/.claude/skills", "home": "~/.claude", "mcp": "~/.claude.json"},
    "codex": {"label": "Codex", "dir": "~/.agents/skills", "home": "~/.codex", "mcp": "~/.codex/config.toml",
              "note": "The shared Agent Skills folder: Gemini CLI and GitHub Copilot CLI read it too."},
    "cursor": {"label": "Cursor", "dir": "~/.cursor/skills", "home": "~/.cursor", "mcp": "~/.cursor/mcp.json"},
    "gemini": {"label": "Gemini CLI", "dir": "~/.gemini/skills", "home": "~/.gemini", "mcp": "~/.gemini/settings.json"},
    "copilot": {"label": "GitHub Copilot CLI", "dir": "~/.copilot/skills", "home": "~/.copilot",
                "mcp": "~/.copilot/mcp-config.json"},
    "openclaw": {"label": "OpenClaw", "dir": "~/.openclaw/skills", "home": "~/.openclaw", "mcp": "~/.openclaw/openclaw.json",
                 "note": "One skill per app. A running session sees new tools after /new."},
}
# Agents without an `mcp add` command: their settings file lists the servers.
BY_FILE = ("copilot", "cursor")
# Agents that get one skill for the whole app instead of one per tool.
ONE_SKILL = ("openclaw",)


def _openclaw_dir() -> Path:
    """OpenClaw's state folder, found the way OpenClaw finds it."""
    def env(key: str) -> str:
        value = os.environ.get(key, "").strip()
        return "" if value in ("undefined", "null") else value

    if state := env("OPENCLAW_STATE_DIR"):
        return Path(state).expanduser()
    profile = env("OPENCLAW_PROFILE")
    name = f".openclaw-{profile}" if profile and profile != "default" else ".openclaw"
    return Path(env("OPENCLAW_HOME") or "~").expanduser() / name


def agent_path(agent: str, key: str) -> Path:
    """The agent's home folder ("home"), skills folder ("dir") or MCP settings file ("mcp") on this machine. Claude Code
    keeps all three in CLAUDE_CONFIG_DIR when that is set (a second account, a clean profile), OpenClaw in its state
    folder."""
    if agent == "openclaw":
        base, settings = _openclaw_dir(), os.environ.get("OPENCLAW_CONFIG_PATH", "").strip()
        return {"home": base, "dir": base / "skills",
                "mcp": Path(settings).expanduser() if settings else base / "openclaw.json"}[key]
    config = os.environ.get("CLAUDE_CONFIG_DIR", "").strip() if agent == "claude" else ""
    if config:
        base = Path(config).expanduser()
        return {"home": base, "dir": base / "skills", "mcp": base / ".claude.json"}[key]
    return Path(AGENTS[agent][key]).expanduser()


def check_agent(agent: str) -> str:
    if agent not in AGENTS:
        raise ValueError(f"unknown agent {agent!r}: use one of {', '.join(AGENTS)}")
    return agent


def skills_dir(agent: str = "claude") -> Path:
    override = os.environ.get(f"NIGHTSKILL_{check_agent(agent).upper()}_SKILLS_DIR")
    return Path(override).expanduser() if override else agent_path(agent, "dir")


def claude_skills_dir() -> Path:
    return skills_dir("claude")


def _ours(folder: Path) -> bool:
    try:
        text = (folder / "SKILL.md").read_text(errors="replace")
        return any(m in text for m in (MARK, "`nightskill teach`", "`nightskill record`", "with `nightskill describe "))
    except OSError:
        return False


def refresh_runtime(app_dir: Path) -> bool:
    """Gives the MCP server of an app learned by an older nightskill this version's runtime (ns_runtime.py). Not the
    apps of the hub in a nightskill checkout."""
    from nightskill.runtime.ns_runtime import renew

    return renew(app_dir / "mcp_server" / "ns_runtime.py", RUNTIME)


def registered_servers() -> list[Path]:
    """The mcp_server folders of the learned apps that your coding agents have registered, wherever you learned them."""
    found = []
    for a in AGENTS:
        try:
            text = agent_path(a, "mcp").read_text(encoding="utf-8")
        except (OSError, ValueError):
            continue
        for quoted in re.findall(r'"[^"\n]*mcp_server[\\/]+server\.py"', text):
            try:
                found.append(Path(json.loads(quoted)).parent)  # (a TOML string escapes as a JSON one)
            except ValueError:
                continue
    return found


def update_learned_apps() -> list[str]:
    """After an update of nightskill: the apps learned before it get its runtime, in this folder and in any other one
    an agent uses them from. Returns their names."""
    from nightskill.safety import server_dirs
    from nightskill.runtime.ns_runtime import auto_update

    if not auto_update():
        return []
    done = []
    for d in dict.fromkeys([*server_dirs(), *registered_servers()]):
        theirs = d / "ns_runtime.py"
        if (d / "tool_specs.json").is_file() and theirs.is_file() and refresh_runtime(d.parent):
            done.append(d.parent.name)
    return done


def starts_itself(app_dir: Path) -> bool:
    """Whether the app's MCP server starts its daemon when none runs."""
    try:
        return "def ensure_daemon" in (app_dir / "mcp_server" / "ns_runtime.py").read_text()
    except OSError:
        return False


def install(app: str, target: Path | None = None, agent: str = "claude", outputs: Path | None = None) -> dict[str, Any]:
    """Copies every skill of `app` into `target` (default: the agent's skills folder).

    A skill keeps its own folder name, which is the `name` in its SKILL.md as the Agent Skills format
    expects. A folder that exists and was not written by nightskill is left alone and reported. OpenClaw gets one
    skill for the whole app.
    `outputs` is where the app's folder is (default: the outputs dir; the hub passes its own).
    """
    check_agent(agent)
    src = (outputs or get_settings().outputs_dir) / app / "skills"
    if not (src.exists() or (agent in ONE_SKILL and (src.parent / "mcp_server" / "tool_specs.json").is_file())):
        raise FileNotFoundError(f"No generated skills for {app!r} at {src}. Run a learning run first.")
    dest_root = (target or skills_dir(agent)).expanduser()
    refresh_runtime(src.parent)
    # The agent's home folder shows it is installed; a folder named in NIGHTSKILL_<AGENT>_SKILLS_DIR is enough.
    named = os.environ.get(f"NIGHTSKILL_{agent.upper()}_SKILLS_DIR")
    if target is None and not named and not agent_path(agent, "home").exists():
        raise FileNotFoundError(
            f"{agent_path(agent, 'home')} does not exist on this machine (is {AGENTS[agent]['label']} installed here?)")
    if target is not None and not dest_root.parent.exists():
        raise FileNotFoundError(f"{dest_root.parent} does not exist on this machine")
    dest_root.mkdir(parents=True, exist_ok=True)
    if agent in ONE_SKILL:
        from nightskill.generation.app_skill import skill_name, write

        dest = dest_root / skill_name(app)
        if dest.exists() and not _ours(dest):
            return {"agent": agent, "installed": [], "target": str(dest_root),
                    "skipped": [f"{dest} (exists and was not written by nightskill)"]}
        return {"agent": agent, "installed": [str(write(src.parent, dest_root))], "skipped": [], "target": str(dest_root)}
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


def _mcp_env(sandbox_url: str, app_url: str | None, data_dir: str | None, daemon: str | None) -> dict[str, str]:
    return {"NIGHTSKILL_SANDBOX_URL": sandbox_url} | ({"NIGHTSKILL_APP_URL": app_url} if app_url else {}) \
        | ({"NIGHTSKILL_DATA_DIR": data_dir} if data_dir else {}) | ({"NIGHTSKILL_DAEMON": daemon} if daemon else {})


def _mcp_entry(agent: str, python: str, server: str, envs: dict[str, str]) -> dict[str, Any]:
    entry: dict[str, Any] = {"command": python, "args": [server], "env": envs}
    return {"type": "local", **entry, "tools": ["*"]} if agent == "copilot" else {"type": "stdio", **entry}


def add_to_file(app: str, agent: str, server: str, sandbox_url: str = "http://localhost:7001", app_url: str | None = None,
                python: str = "python", data_dir: str | None = None, daemon: str | None = None) -> Path:
    """Registers the app's MCP server in the settings file of an agent that has no command for it. What else is in the file
    stays, and a file that is no JSON is left alone (ValueError)."""
    path = agent_path(agent, "mcp")
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    try:
        settings = json.loads(text) if text.strip() else {}
    except ValueError:
        settings = None
    if not isinstance(settings, dict) or not isinstance(settings.get("mcpServers", {}), dict):
        raise ValueError(f"{path} is not plain JSON, so it was not changed")
    settings.setdefault("mcpServers", {})[f"nightskill-{app}"] = _mcp_entry(
        agent, python, server, _mcp_env(sandbox_url, app_url, data_dir, daemon))
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".nightskill")
    part.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if path.exists():
        shutil.copymode(path, part)
    part.replace(path)
    return path


def register(app: str, agent: str, server: str, **how: Any) -> tuple[bool, str]:
    """(done, what): registers the app's MCP server with the agent itself. When that cannot be done here, `what` says why
    or is empty (the agent's command is not on this computer); mcp_setup() gives what to run by hand."""
    if check_agent(agent) in BY_FILE:
        try:
            return True, str(add_to_file(app, agent, server, **how))
        except (OSError, ValueError) as exc:
            return False, str(exc)
    if not shutil.which(agent):
        return False, ""
    cmd = mcp_setup(app, agent, server, **how)
    done = subprocess.run(shlex.split(cmd), capture_output=True, text=True, timeout=60)
    if done.returncode != 0 and "already exists" in f"{done.stdout} {done.stderr}" and (rm := mcp_remove(app, agent)):
        # Connected before (an earlier run of this app): replace it, it may point at another server path.
        subprocess.run(shlex.split(rm), capture_output=True, text=True, timeout=60)
        done = subprocess.run(shlex.split(cmd), capture_output=True, text=True, timeout=60)
    return (True, f"{agent} mcp add") if done.returncode == 0 else (False, f"`{agent} mcp add` failed: {done.stderr.strip()[:300]}")


def mcp_setup(app: str, agent: str, server: str, sandbox_url: str = "http://localhost:7001",
              app_url: str | None = None, python: str = "python", data_dir: str | None = None,
              daemon: str | None = None) -> str:
    """How to register the app's MCP server with `agent`: a shell command, or a JSON snippet for Copilot and Cursor.

    `server` is the path of outputs/<app>/mcp_server/server.py on the user's machine, `python` the interpreter
    that runs it there: the CLI passes its own (sys.executable), which has the server's packages, because a bare
    `python` may not exist (Ubuntu, macOS) or may be another environment's. `data_dir` is where the sign-ins are
    kept, `daemon` the options of the daemon the server starts in the background when they are not the usual ones.
    """
    name = f"nightskill-{app}"
    envs = _mcp_env(sandbox_url, app_url, data_dir, daemon)
    pairs = [shlex.quote(f"{k}={v}") for k, v in envs.items()]
    path = _shell_path(server)
    py = python if python == "python" else shlex.quote(python)
    if check_agent(agent) == "claude":
        # -s user: every folder the user opens Claude Code in, not only the one `learn --connect` ran in.
        return f"claude mcp add -s user {name} " + " ".join(f"-e {p}" for p in pairs) + f" -- {py} {path}"
    if agent == "codex":
        return f"codex mcp add {name} " + " ".join(f"--env {p}" for p in pairs) + f" -- {py} {path}"
    if agent == "openclaw":
        # --no-probe: with it `add` also works while OpenClaw's Gateway runs. The first call of a tool may start the app,
        # which takes longer than the 60 seconds OpenClaw waits when nothing is said.
        return (f"openclaw mcp add {name} --command {py} --arg {path} " + " ".join(f"--env {p}" for p in pairs)
                + " --timeout 300 --connect-timeout 60 --no-probe")
    if agent == "gemini":
        return "gemini mcp add -s user " + " ".join(f"-e {p}" for p in pairs) + f" {name} {py} {path}"
    snippet = {"mcpServers": {name: _mcp_entry(agent, python, server, envs)}}
    head = f"# add to {AGENTS[agent]['mcp']}" + (" ($PWD: your nightskill folder)" if server.startswith("$PWD") else "")
    return head + "\n" + json.dumps(snippet, indent=2)


def mcp_remove(app: str, agent: str) -> str | None:
    """The command that unregisters the app's MCP server, so connecting the same app again replaces it."""
    name = f"nightskill-{app}"
    return {"claude": f"claude mcp remove -s user {name}", "codex": f"codex mcp remove {name}",
            "gemini": f"gemini mcp remove -s user {name}", "openclaw": f"openclaw mcp unset {name}"}.get(agent)


def _write_command(app: str, folder: str) -> str:
    """A shell command that writes the app's one skill, for a computer without nightskill."""
    from nightskill.generation.app_skill import render, skill_name

    app_dir, dest = get_settings().outputs_dir / app, f"{folder}/{skill_name(app)}"
    try:
        text = render(app_dir)
    except (OSError, ValueError):  # nothing learned yet
        return f"mkdir -p {dest}"
    return f"mkdir -p {dest} && cat > {dest}/SKILL.md <<'NIGHTSKILL'\n{text}NIGHTSKILL"


def host_commands(app: str, agent: str, repo: str = "$PWD") -> dict[str, str]:
    """What to run on the user's machine when the API (in a container) cannot reach its home folder.

    `repo` is the nightskill checkout; "$PWD" means "run it from the nightskill folder".
    """
    check_agent(agent)
    folder = AGENTS[agent]["dir"]
    outputs = f"{repo}/outputs/{app}"
    copy = f'mkdir -p {folder} && cp -r "{outputs}/skills/"* {folder}/'
    if agent in ONE_SKILL:
        copy = _write_command(app, folder)
    server = f"{outputs}/mcp_server/server.py"
    return {
        "nightskill": f"nightskill install-skills {app} --agent {agent}",
        "copy": copy,
        "requirements": f'pip install -r "{outputs}/mcp_server/requirements.txt"',
        "mcp": mcp_setup(app, agent, server),
    }
