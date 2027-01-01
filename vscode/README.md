# nightskill copilot for Claude Code

Works beside Claude Code: it learns from your sessions, and the next ones need fewer tokens. The status bar says how many tokens were not sent. A click on it shows the rest: tokens per day, what nightskill found out about your projects, and what it put away.

![The page in VS Code](https://raw.githubusercontent.com/melih-unsal/nightskill/main/docs/copilot-vscode.png)

## Start

1. Install nightskill: `uv tool install nightskill` (or `pipx install nightskill`)
2. Run **nightskill: Turn the copilot on** from the command palette.
3. Use Claude Code as always, in VS Code or in a terminal.

It can be turned off at any time, which takes back exactly what it added to the settings of Claude Code.

Everything stays on your computer. The extension sends nothing anywhere: it shows what the `nightskill` command answers. To learn, nightskill asks a small model through your own Claude Code login, and the page shows what that cost.

How it works, and what was measured: https://nightskill.web.app/docs/copilot/
