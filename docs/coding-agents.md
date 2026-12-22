---
description: "Install the generated Agent Skills and MCP server into Claude Code, OpenAI Codex, Gemini CLI or GitHub Copilot CLI."
---

# Use with coding agents

The skills are plain [Agent Skills](https://agentskills.io) (a folder with a `SKILL.md` per skill), so every
coding agent that reads that format can use them. They are **never installed automatically**. When you want
them, pick the agent:

| Agent | Skills folder | `--agent` |
| --- | --- | --- |
| Claude Code | `~/.claude/skills`, or `$CLAUDE_CONFIG_DIR/skills` when that is set | `claude` (default) |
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

There is nothing to keep running. When a tool is called and nothing answers at `NIGHTSKILL_SANDBOX_URL` on this
computer, the MCP server starts a nightskill daemon in the background (a browser for a web app, a private desktop for a
Linux app, the container for an app learned with `--sandbox`), opens the app in it, and the daemon stops by itself after
half an hour without a call. Its log is `data/daemon/<port>.log`. With the Docker stack up, its desktop is used instead.
`NIGHTSKILL_AUTOSTART=0` in the server's environment turns this off; then keep `nightskill daemon --web-only --port
7001` running yourself. Desktop apps on a Mac or Windows use the real screen, so there you always start it yourself.

Ask in your own words ("add milk to my tasks"); you do not have to name the tools.

Each learned app has its own copy of the file that drives the app (`mcp_server/ns_runtime.py`). After
`pip install -U nightskill` a server renews its copy when your agent starts it, and any `nightskill` command renews the
copies of the apps in the current folder and of those registered with your agents. Nothing is learned again, and your
policies and approvals stay. Apps learned before 0.8.8 need that one command, `nightskill version` for example; from
then on it happens by itself. `NIGHTSKILL_AUTO_UPDATE=0` turns it off.

A web app stays open in its browser between your agent's sessions. Every session starts the MCP server again, and
its first tool call goes on in the browser the app is open in, with the same cookies and local storage: a task
added in one session is there in the next, even in an app that keeps its data in the browser. Only the generated
tests start from a clean browser. A restart of the daemon starts a clean one too, unless the app was learned with
`--account` or `NIGHTSKILL_BROWSER_PROFILE_DIR` keeps the browser on disk.

A tool runs when your agent calls it. `nightskill policy APP` sets what runs, asks you first, or never runs. A tool that asks
gives the agent a request id, and `nightskill approve ID`, typed in any folder, lets that one call through; see
[Safety and approvals](safety.md).

<video class="ns-video" src="../videos/claude.mp4" poster="../videos/posters/claude.jpg" controls muted loop playsinline preload="metadata"
       aria-label="Claude Code adds and completes tasks with the learned tools; the delete waits for nightskill approve"></video>
<span class="ns-caption">Claude Code using the tools of a learned todo app, here with <code>nightskill policy todo --mode ask-destructive</code>: the delete waits for your approval.</span>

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

- Web apps open in a browser the tools start themselves, no Docker. Pass `--app-url` if the app runs somewhere else for
  you than where it was learned. For the Acme CRM, `nightskill demo` does all of it.
- Desktop apps run on a private desktop the tools start themselves (Linux, with the app installed), in the Docker
  desktop (`docker compose up desktop`), or through `nightskill daemon` on the machine that has the app.

Search before you learn: `nightskill hub search "spreadsheet"` lists the apps and tools that match.

To add an app you learned, run `nightskill hub publish APP`: it checks the folder (no keys, tokens or saved
sessions), then opens a pull request with your GitHub name on the tools. An app the hub already has is combined
with yours, not replaced. See [Share what you learned](cli.md#share-what-you-learned).

