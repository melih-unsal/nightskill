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
claude mcp add -s user nightskill-calculator -e NIGHTSKILL_SANDBOX_URL=http://localhost:7001 -- python "$PWD/outputs/calculator/mcp_server/server.py"
codex mcp add nightskill-calculator --env NIGHTSKILL_SANDBOX_URL=http://localhost:7001 -- python "$PWD/outputs/calculator/mcp_server/server.py"
gemini mcp add -s user -e NIGHTSKILL_SANDBOX_URL=http://localhost:7001 nightskill-calculator python "$PWD/outputs/calculator/mcp_server/server.py"
```

For GitHub Copilot CLI, add the server to `~/.copilot/mcp-config.json` (`"type": "local"`, `"command": "python"`,
the server path in `"args"`, the same `env`); `nightskill install-skills calculator --agent copilot` prints the
exact snippet.

The tools drive the app in the sandbox desktop, so keep `docker compose up` running (or run the
desktop service alone with `docker compose up desktop`).

A web app stays open in its browser between your agent's sessions. Every session starts the MCP server again, and
its first tool call goes on in the browser the app is open in, with the same cookies and local storage: a task
added in one session is there in the next, even in an app that keeps its data in the browser. Only the generated
tests start from a clean browser. A restart of the daemon starts a clean one too, unless
`NIGHTSKILL_BROWSER_PROFILE_DIR` keeps the browser on disk.

Tools that delete or overwrite data wait for your approval before they run: the agent tells you the request id,
and `nightskill approve ID` lets that one call through. `nightskill policy APP` changes what runs, asks you
first, or never runs; see [Safety and approvals](safety.md).

<video class="ns-video" src="../videos/claude.mp4" poster="../videos/posters/claude.jpg" controls muted loop playsinline preload="metadata"
       aria-label="Claude Code adds and completes tasks with the learned tools; the delete waits for nightskill approve"></video>
<span class="ns-caption">Claude Code using the tools of a learned todo app, with a delete that waits for your approval.</span>

## The skill hub

Apps that were already learned do not need to be learned again. Their verified tools are in
[`outputs/`](https://github.com/melih-unsal/nightskill/tree/main/outputs), indexed in
[`outputs/hub.json`](https://github.com/melih-unsal/nightskill/blob/main/outputs/hub.json):

```bash
nightskill hub                                   # every app in the hub, with its verified tools
nightskill install admin-panel --agent claude    # skills + MCP server registration; asks first
nightskill install texteditor --agent codex
```

`install` uses the outputs in your checkout, or downloads them from GitHub when you installed with pip. It copies
the skills into the agent's folder, registers the MCP server with the agent's CLI (or prints the command), and says
what the tools need to run:

- Web apps need a browser slot: `nightskill daemon --web-only --port 7001`, no Docker. Pass `--app-url` if the app
  runs somewhere else for you than where it was learned. For the Acme CRM, `nightskill demo` does all of it.
- Desktop apps need the Docker desktop (`docker compose up desktop`), or `nightskill daemon` on the machine that has
  the app.

Search before you learn: `nightskill hub search "spreadsheet"` lists the apps and tools that match.

To add an app you learned, run `nightskill hub publish APP`: it checks the folder (no keys, tokens or saved
sessions), then opens a pull request with your GitHub name on the tools. An app the hub already has is combined
with yours, not replaced. See [Share what you learned](cli.md#share-what-you-learned).

