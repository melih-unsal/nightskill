---
title: "OpenClaw with desktop apps: computer use or tools, and what each costs"
description: "Let OpenClaw work in desktop apps such as LibreOffice or HomeBank. Its own computer tool needed 51 calls and $0.055 for a report, with tools for the two apps 11 calls and $0.005. Setup, limits, safety."
image: guides/img/openclaw-table.jpg
date: 2026-12-25
---

# How to use desktop apps with OpenClaw

**Short answer.** OpenClaw can operate any window with its own `computer` tool: it looks at the screen, clicks and looks again. For an app that you use often, connect an MCP server for that app with `openclaw mcp add`, and it calls functions in place of clicking. For the same report from two apps the first way cost $0.055, the second $0.005. Both reports were right, three times of three.

<video class="ns-video" src="../../videos/openclaw.mp4" poster="../../videos/posters/openclaw.jpg" controls muted loop playsinline preload="none"
       aria-label="The same message to OpenClaw alone and to OpenClaw with tools for the two apps, side by side"></video>

## The comparison

The same message, word for word: "Look up in HomeBank what I spent per category, make a spreadsheet with a chart of it in LibreOffice Calc and save it as a one page PDF. Do it in the two apps, not with scripts or by reading their files."

| OpenClaw with Claude Haiku 5.5 | Run 1 | Run 2 | Run 3 | Median |
| --- | ---: | ---: | ---: | ---: |
| Computer tool: cost | $0.055 | $0.046 | $0.066 | $0.055 |
| App tools: cost | $0.005 | $0.007 | $0.005 | $0.005 |
| Computer tool: time | 2:09 | 2:18 | 2:07 | 2:09 |
| App tools: time | 1:28 | 1:57 | 1:27 | 1:28 |
| Computer tool: calls | 48 | 53 | 51 | 51 |
| App tools: calls | 11 | 17 | 11 | 11 |

The tools were made before that, for $0.29 once. With a report a week that is paid back after six weeks. With one report in your life, use the computer tool.

## Connect an app

If somebody has made an MCP server for your app:

```bash
openclaw mcp add my-app --command python --arg "/home/ada/my-app/server.py" --timeout 300
```

Say `/new` in an open chat, since a running session does not see new tools.

For apps that are learned already, `nightskill install` does the same and adds a skill that tells OpenClaw how to use them:

```bash
pip install "nightskill[lite]"
nightskill install homebank --agent openclaw
nightskill install libreoffice-calc --agent openclaw
openclaw agent --agent main --message "Which payees are in HomeBank?"
```

## Three things that we learned the hard way

1. **A long chat gets expensive suddenly.** With Claude Haiku 5.5 a token costs five times as much once the conversation passes 100,000 tokens. One of our trials cost $0.295 for this reason. Begin a new chat for a new job.
2. **Ask it to save.** When OpenClaw's Gateway stops, it stops the servers that it started, and the app with them. What was not saved is gone.
3. **"Done" is not a proof.** One earlier PDF had two pages, and the agent did not know. Tools should say what they made: "saved, 2 pages".

## Safety

An agent with your desktop can do what you can do. So:

- Give it a screen and a user of its own, not your open session with your mail in it: [an app on a private screen](run-gui-app-without-screen.md).
- Do not open its Gateway to the internet.
- If it answers in a chat app, allow only your own account.
- Leave out tools that pay or delete: [how](mcp-tool-permissions.md).

## Questions

### Can it do the same report each month without a model?

Yes. The calls of a finished job can be saved and run from cron, at no cost: [run an agent's task again without the LLM](run-agent-task-without-llm.md).

### Which model?

We used the smallest Claude for all runs here. With clear tools it was enough. For computer use a larger model makes fewer wrong clicks and costs more per picture.

### Does it work on a server without a monitor?

Yes, with a virtual screen. All runs in the table were made that way.

## Who wrote this

We make [nightskill](../developers.md), the open source tool that made the app tools in the table, and have nothing to do with OpenClaw. The runs, the message and the failed trials are described in [Real runs](../examples.md#one-message-two-apps-openclaw), so that you can repeat them.

## Read next

- [Computer use vs MCP tools](computer-use-vs-mcp-tools.md): the two ways side by side, three runs each.
- [Prompt injection in browser agents](prompt-injection-browser-agents.md): what hidden text can do to an agent.
- [HomeBank monthly report](homebank-monthly-report.md): the report without any agent.
- [Local models for computer agents](local-models-for-agents.md): how long a step takes with Ollama.
