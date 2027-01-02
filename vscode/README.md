# nightskill copilot for Claude Code, Codex and more

Your coding agent sends everything so far again with each step. nightskill learns from your sessions, and the next ones need fewer tokens. For Claude Code, Codex, Gemini CLI, Cursor and OpenClaw.

![The page in VS Code: tokens per day, what was not sent, and what nightskill found out about the project](https://raw.githubusercontent.com/melih-unsal/nightskill/main/docs/copilot-vscode.png)

- **In the status bar:** how many tokens were not sent.
- **One click on it:** tokens per day and session, what nightskill found out about your projects, and the tools it put away. A note that is wrong goes with one click.

On 47 real jobs, each done three times on both sides with Claude Sonnet, each one cost less with nightskill: bug fixes in Python **41%**, new features **36%**, fixes in TypeScript and JavaScript **31%**. And 93 of 141 were solved instead of 87. [How it was measured](https://nightskill.web.app/docs/copilot/#what-came-out)

## Start

1. Click **nightskill** in the status bar, then **Set up**. That installs the `nightskill` command for your user. Do you have it already? Then there is nothing to set up.
2. Click **Turn on**.
3. Work as always, in VS Code or in a terminal. Codex asks once whether the new hook may run: type `/hooks` there.

**nightskill: Turn the copilot off** takes back exactly what it added to the settings of your agents. Do that before you remove the extension.

## Your data

**Set up** downloads nightskill from PyPI, and [uv](https://github.com/astral-sh/uv), which installs it, from its makers on GitHub if your computer has none. What it installed is kept at the version of the extension. Without your click nothing is installed.

Your sessions stay on your computer. The extension only shows what the `nightskill` command there answers. To learn, nightskill gives the steps of your sessions to a small model through your own login of Claude Code, Codex or Gemini CLI, and the page shows what that cost. [Privacy](https://nightskill.web.app/docs/privacy/)

[How it works](https://nightskill.web.app/docs/copilot/) | [Source](https://github.com/melih-unsal/nightskill)
