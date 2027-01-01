<p align="center"><img src="docs/assets/logo.svg" alt="" width="72"></p>

<h1 align="center">nightskill</h1>

<h3 align="center">Your AI agent works a job out once. After that, it is one call.</h3>

<p align="center">nightskill makes tested tools, MCP servers and skills of what your agent did, and of apps that have no API.<br>
Like a JIT compiler, for agents.</p>

<p align="center">
  <a href="https://github.com/melih-unsal/nightskill/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/melih-unsal/nightskill/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://pypi.org/project/nightskill/"><img alt="PyPI" src="https://img.shields.io/pypi/v/nightskill?label=PyPI&color=3b37c4&cacheSeconds=3600"></a>
  <a href="https://nightskill.web.app/docs/developers/"><img alt="Documentation" src="https://img.shields.io/badge/docs-nightskill.web.app-ff7a3d"></a>
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-3b37c4"></a>
</p>

<p align="center">
  <img src="docs/videos/jit.gif" alt="Real runs: ten sessions of Claude Code each add one customer to a demo CRM, together 2,133,242 tokens; nightskill reads a finished session and writes 7 lines of Playwright from it; the same ten customers with 0 tokens in 8.9 seconds" width="100%">
  <br><sub>The same small job in ten Claude Code sessions: 2,133,242 tokens. As a command: 0 tokens, 8.9 seconds. Real runs in a demo CRM: <a href="docs/videos/jit.mp4">video</a>, <a href="https://nightskill.web.app/docs/examples/#the-same-job-ten-times">numbers</a>.</sub>
</p>

## Switch it on

```bash
uv tool install "nightskill[lite]"
nightskill watch --connect claude
```

Use Claude Code as always. nightskill learns a job that comes back in the background and offers it to Claude as one call.
Learning costs about a cent, once, on your own Claude login.

| What came back | What nightskill makes of it | Measured |
| --- | --- | --- |
| a job on a website | Playwright steps that run without a model | ten customers: 2,133,242 tokens before, [0 after](https://nightskill.web.app/docs/examples/#the-same-job-ten-times) |
| a job in your git project: a release, a version bump, one more example | a script that made the same commit on a copy of the project | eight jobs in projects it had never seen: [18% fewer tokens](https://nightskill.web.app/docs/jobs/#jobs-that-come-back-in-a-git-project) than Claude Code alone |
| an app with no API | an MCP server and Agent Skills, [learned from its screen](#apps-with-no-api) | 23 apps, 372 tools |

`nightskill job list` shows what it learned.

**It does not help with new work.** A bug fix or a new feature has nothing to repeat. [1% to 28%](https://nightskill.web.app/docs/jobs/#jobs-that-come-back-in-a-git-project) of the commits in ten public projects were like an earlier one.

## Apps with no API

nightskill explores an app through its screen and writes the tools for it. Try it on a demo, with no API key and no account:

```bash
uv tool install "nightskill[demo]"
nightskill demo
```

This starts Acme CRM, an admin panel with no API, and gives its tools to Claude Code. Leave it running. In a second terminal:

```bash
nightskill run admin_panel_filter_customers_by_status status=Lead

# or let Claude Code do it
claude "Which Acme CRM customers are leads? Make Linus Torvalds active."
```

Then your own app:

```bash
nightskill init    # pick a model and check its key
nightskill learn https://your.app --lite --connect claude
```

`--connect` also takes `codex`, `cursor`, `gemini`, `copilot`, `openclaw` or `all`. Or install one of the 23 apps that are [already learned](https://nightskill.web.app/docs/hub/),
such as GIMP, LibreOffice and HomeBank: `nightskill install homebank --agent codex`.

## How it works

1. **See.** nightskill reads the sessions that Claude Code keeps on your computer. For an app, its own agents click through it.
2. **Write.** A model writes plain code from that, once: a script, browser steps or a typed MCP tool.
3. **Prove.** Only what passes ships. A script has to make the same commit on a copy of the project, and again with other values. A tool has to pass its test on the real app.
4. **Run.** No model. When an app changed, a small model or `nightskill heal` repairs it.

[How jobs are learned](https://nightskill.web.app/docs/jobs/), and a learned app: [server](outputs/admin-panel/mcp_server/server.py),
[tests](outputs/admin-panel/mcp_server/tests/test_admin_panel_tools.py), [report](outputs/admin-panel/report.md).

## When to use something else

| You want | Better |
| --- | --- |
| shorter command output | [RTK](https://github.com/rtk-ai/rtk) |
| an agent that remembers facts between sessions | a memory tool such as [claude-mem](https://github.com/thedotmack/claude-mem) |
| tools for an app whose source code you have | [CLI-Anything](https://github.com/HKUDS/CLI-Anything) |
| live control of an app for a job you do once | computer use, or [agent-desktop](https://github.com/vercel-labs/agent-desktop) |


## Limitations

- **Watching works with Claude Code only.** Learned apps work with any MCP client.
- **Project jobs must end in a commit** that had one like it before. Some are never learned, and Claude does not always choose the tool.
- **Windows and macOS are experimental** for learning apps. The Windows driver works on
  [Notepad, Calculator and Paint in CI](docs/platforms.md#what-is-proven), the macOS one is only tested against a simulated tree.
- **Learning an app costs time and money.** GIMP took 2 h 16 min and $2.94, small apps under $0.40. A run stops at its budget.
- **Canvases are hard**, tools are as slow as their app, and an update of the app can break them.
- **What is learned goes to your model provider**: the steps of a session, or the text on the screen. There are [local models](https://nightskill.web.app/docs/local-models/) for apps.
- **Tools really act.** They send, save and delete when your agent asks. [Set what may run](https://nightskill.web.app/docs/safety/).

## More

[A tour with videos](https://nightskill.web.app/docs/tour/) | [Quick start](https://nightskill.web.app/docs/getting-started/) |
[Real runs](https://nightskill.web.app/docs/examples/) |
[Where the numbers come from](https://nightskill.web.app/docs/numbers/) | [Command line](https://nightskill.web.app/docs/cli/) |
[Safety](https://nightskill.web.app/docs/safety/) | [Security](SECURITY.md) (the command line has no telemetry)

**Not a developer?** The [desktop app](https://nightskill.web.app/docs/app/) does the same for everyone: do a job on a website once, and it does the rest of your list.

Teach nightskill an app you use: [CONTRIBUTING.md](CONTRIBUTING.md#teach-nightskill-an-app). Apache License 2.0, see [LICENSE](LICENSE).
