---
description: "Install the generated Agent Skills and MCP server into Claude Code, OpenAI Codex, Gemini CLI or GitHub Copilot CLI."
---

# Use with coding agents

The skills are plain [Agent Skills](https://agentskills.io) (a folder with a `SKILL.md` per skill), so every
coding agent that reads that format can use them. They are **never installed automatically**. When you want
them, pick the agent:

| Agent | Skills folder | `--agent` |
| --- | --- | --- |
| Claude Code | `~/.claude/skills` | `claude` (default) |
| OpenAI Codex | `~/.agents/skills` (the shared folder; Gemini CLI and Copilot CLI read it too) | `codex` |
| Gemini CLI | `~/.gemini/skills` | `gemini` |
| GitHub Copilot CLI | `~/.copilot/skills` | `copilot` |

```bash
nightskill install-skills calculator                 # Claude Code; asks first
nightskill install-skills calculator --agent codex   # or gemini, copilot, or all (every agent installed here)
```

or pick the agent next to "Install skills" on the Learned page. The API runs in a container that cannot see
your home folder, so there the page shows the commands to run on your machine instead, ready to copy. A skill
keeps its own folder name (the `name` in its SKILL.md), and a folder nightskill did not write is never
replaced. Override a folder with `NIGHTSKILL_<AGENT>_SKILLS_DIR`.

The skills call the app's MCP server, so register it with the same agent (the command prints after the
install). From the nightskill folder, after `pip install -r outputs/calculator/mcp_server/requirements.txt`:

```bash
claude mcp add nightskill-calculator -e NIGHTSKILL_SANDBOX_URL=http://localhost:7001 -- python "$PWD/outputs/calculator/mcp_server/server.py"
codex mcp add nightskill-calculator --env NIGHTSKILL_SANDBOX_URL=http://localhost:7001 -- python "$PWD/outputs/calculator/mcp_server/server.py"
gemini mcp add -s user -e NIGHTSKILL_SANDBOX_URL=http://localhost:7001 nightskill-calculator python "$PWD/outputs/calculator/mcp_server/server.py"
```

For GitHub Copilot CLI, add the server to `~/.copilot/mcp-config.json` (`"type": "local"`, `"command": "python"`,
the server path in `"args"`, the same `env`); `nightskill install-skills calculator --agent copilot` prints the
exact snippet.

The tools drive the app in the sandbox desktop, so keep `docker compose up` running (or run the
desktop service alone with `docker compose up desktop`).
