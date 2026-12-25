---
description: "Install the generated Agent Skills and MCP server into Claude Code, OpenAI Codex, Cursor, Gemini CLI, GitHub Copilot CLI or OpenClaw."
---

# Use with coding agents

The skills are plain [Agent Skills](https://agentskills.io) (a folder with a `SKILL.md` per skill), so every
coding agent that reads that format can use them. They are **never installed automatically**. When you want
them, pick the agent:

| Agent | Skills folder | `--agent` |
| --- | --- | --- |
| Claude Code | `~/.claude/skills`, or `$CLAUDE_CONFIG_DIR/skills` when that is set | `claude` (default) |
| OpenAI Codex | `~/.agents/skills` (the shared folder; Gemini CLI and Copilot CLI read it too) | `codex` |
| Cursor | `~/.cursor/skills` | `cursor` |
| Gemini CLI | `~/.gemini/skills` | `gemini` |
| GitHub Copilot CLI | `~/.copilot/skills` | `copilot` |
| OpenClaw | `~/.openclaw/skills`, one skill per app | `openclaw` |

```bash
nightskill install-skills calculator                 # Claude Code; asks first
nightskill install-skills calculator --agent codex   # or cursor, gemini, copilot, openclaw, or all (every agent installed here)
```

or open `nightskill ui` and press "Install to Claude Code", "Install to Codex", "Install to Cursor" and so on next to a tool: it copies
the skills and registers the MCP server in one step.

With the Docker stack, pick the agent next to "Install skills" on the Learned page. There the API runs in a container that cannot see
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

Cursor keeps its servers in `~/.cursor/mcp.json`. `nightskill install calculator --agent cursor`, `learn --connect cursor` and the
button write the entry there and leave the rest of the file as it is. The same goes for GitHub Copilot CLI and
`~/.copilot/mcp-config.json`. By hand, add the server to `~/.copilot/mcp-config.json` (`"type": "local"`, `"command": "python"`,
the server path in `"args"`, the same `env`); `nightskill install-skills calculator --agent copilot` prints the
exact snippet.

## OpenClaw

[OpenClaw](https://docs.openclaw.ai) answers you in its own chat window or in a chat app, and with nightskill it works in your
apps too:

```bash
nightskill install homebank --agent openclaw
openclaw agent --agent main --message "Which payees are in HomeBank?"
```

`install` writes one skill for the whole app to `~/.openclaw/skills/nightskill-homebank` (OpenClaw puts every skill it finds into
the prompt, and GIMP alone has 135 tools) and registers the MCP server:

```bash
openclaw mcp add nightskill-homebank --command python --arg "$PWD/outputs/homebank/mcp_server/server.py" \
  --env NIGHTSKILL_SANDBOX_URL=http://localhost:7001 --timeout 300 --connect-timeout 60 --no-probe
```

- Installing the same app again replaces its entry. By hand: `openclaw mcp unset nightskill-homebank`.
- It works while OpenClaw's Gateway runs. In a session that is already open, `/new` shows the new tools.
- `OPENCLAW_STATE_DIR`, `OPENCLAW_HOME`, `OPENCLAW_PROFILE` and `OPENCLAW_CONFIG_PATH` are followed.
- When the Gateway stops, or a one-shot run ends, OpenClaw stops everything its servers started, the app included. The next call
  opens the app again. What was not saved is gone, so ask it to save. To keep an app open longer than OpenClaw, keep
  `nightskill daemon --private --port 7001` running in a terminal of your own.
- OpenClaw also reads `~/.agents/skills`, where `--agent codex` puts its skill per tool.

## Nothing to keep running

When a tool is called and nothing answers at `NIGHTSKILL_SANDBOX_URL` on this
computer, the MCP server starts a nightskill daemon in the background (a browser for a web app, a private desktop for a
Linux app, the container for an app learned with `--sandbox`), opens the app in it, and the daemon stops by itself after
half an hour without a call. Its log is `data/daemon/<port>.log`. Two desktop apps get a private desktop each, so you
can use both in one conversation: the second daemon is on the next free port. With the Docker stack up, its desktop is
used instead.
`NIGHTSKILL_AUTOSTART=0` in the server's environment turns this off; then keep `nightskill daemon --web-only --port
7001` running yourself. Desktop apps on a Mac or Windows use the real screen, so there you always start it yourself.

Ask in your own words ("add milk to my tasks"); you do not have to name the tools.

Each learned app has its own copy of the file that drives the app (`mcp_server/ns_runtime.py`). After
`pip install -U nightskill` a server renews its copy when your agent starts it, and any `nightskill` command renews the
copies of the apps in the current folder and of those registered with your agents. Nothing is learned again, and your
policies stay. Apps learned before 0.8.8 need that one command, `nightskill version` for example; from
then on it happens by itself. `NIGHTSKILL_AUTO_UPDATE=0` turns it off.

A web app stays open in its browser between your agent's sessions. Every session starts the MCP server again, and
its first tool call goes on in the browser the app is open in, with the same cookies and local storage: a task
added in one session is there in the next, even in an app that keeps its data in the browser. Only the generated
tests start from a clean browser. A restart of the daemon starts a clean one too, unless the app was learned with
`--account` or `NIGHTSKILL_BROWSER_PROFILE_DIR` keeps the browser on disk.

A tool runs when your agent calls it. `nightskill policy APP` sets which tools never run; see [Safety](safety.md).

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

Search before you learn: `nightskill hub search "spreadsheet"` lists the apps and tools that match, and `nightskill hub`
shows for each app the day its tools last passed their tests on the real app.

To add an app you learned, run `nightskill hub publish APP`: it checks the folder (no keys, tokens or saved
sessions), then opens a pull request with your GitHub name on the tools. An app the hub already has is combined
with yours, not replaced. See [Share what you learned](cli.md#share-what-you-learned).

## Guides

[What too many MCP tools cost](guides/mcp-tool-definitions-cost.md), [test an MCP server](guides/test-mcp-server.md) and [set permissions for its tools](guides/mcp-tool-permissions.md).
