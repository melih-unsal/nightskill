# nightskill copilot for Claude Code, Codex and more

Works beside Claude Code, Codex, Gemini CLI, Cursor and OpenClaw: it learns from your sessions, and the next ones need fewer tokens. The status bar says how many tokens were not sent. A click on it shows the rest: tokens per day, what nightskill found out about your projects, and what it put away.

![The page in VS Code](https://raw.githubusercontent.com/melih-unsal/nightskill/main/docs/copilot-vscode.png)

## Start

1. Install nightskill: `uv tool install nightskill` (or `pipx install nightskill`)
2. Run **nightskill: Turn the copilot on** from the command palette.
3. Work as always, in VS Code or in a terminal. Codex asks once whether the new hook may run: type `/hooks` there.

It can be turned off at any time, which takes back exactly what it added to the settings of your agents.

The extension only shows what the `nightskill` command on your computer answers. To learn, nightskill gives the steps of your sessions to a small model through your own login of Claude Code, Codex or Gemini CLI, and the page shows what that cost.

How it works, and what was measured: https://nightskill.web.app/docs/copilot/
