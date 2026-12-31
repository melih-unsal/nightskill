<p align="center"><img src="docs/assets/logo.svg" alt="" width="72"></p>

<h1 align="center">nightskill</h1>

<h3 align="center">Turn any app into tools for your AI agent. No API. No source code.</h3>

<p align="center">It explores an app through its screen, writes an MCP server and Agent Skills for it, and tests every tool on the real app.<br>
For Claude Code, Codex, Cursor and any MCP client.</p>

<p align="center">
  <a href="https://github.com/melih-unsal/nightskill/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/melih-unsal/nightskill/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://pypi.org/project/nightskill/"><img alt="PyPI" src="https://img.shields.io/pypi/v/nightskill?label=PyPI&color=3b37c4&cacheSeconds=3600"></a>
  <a href="https://nightskill.web.app/docs/developers/"><img alt="Documentation" src="https://img.shields.io/badge/docs-nightskill.web.app-ff7a3d"></a>
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-3b37c4"></a>
</p>

<p align="center">
  <img src="docs/videos/learn-then-use.gif" alt="Two real runs, sped up and cut: nightskill learns Sweet Home 3D from its window and ships 20 tools that passed their tests, for $2.93; then Claude Code with Haiku 5.5 furnishes an empty flat with those tools, 18 pieces for 2,992 of 3,000 euro, for $0.02" width="100%">
  <br><sub>nightskill learns an interior design app from its window. Then Claude furnishes a flat with the tools. Real runs, sped up and cut: <a href="docs/videos/flat.mp4">video</a>, <a href="https://nightskill.web.app/docs/examples/#furnish-a-flat-sweet-home-3d">numbers</a>.</sub>
</p>

## Quickstart: no API key, no account

```bash
uv tool install "nightskill[demo]"
nightskill demo
```

This starts Acme CRM, an admin panel with no API, and gives its tools to Claude Code if you have it. The first start downloads a browser.
Leave it running. In a second terminal, call a tool:

```bash
nightskill run admin_panel_filter_customers_by_status status=Lead

# or let Claude Code do it
claude "Which Acme CRM customers are leads? Make Linus Torvalds active."
```

No [uv](https://docs.astral.sh/uv/getting-started/installation/)? Use `pipx` and Python 3.12 or newer.

## Learn your own app

```bash
uv tool install "nightskill[lite]"
nightskill init    # pick a model and check its key
nightskill learn https://your.app --lite --connect claude
```

A name works too: `nightskill learn gimp --lite`. `--connect` also takes `codex`, `cursor`, `gemini`, `copilot`, `openclaw` or `all`. Then just ask your agent.

## How it works

1. **Explore.** Agents click through the app and read its accessibility tree or DOM. A vision model helps when that is not enough.
2. **Write.** What they found becomes MCP tools with typed arguments, in plain Python you can read.
3. **Test.** Only tools whose test passed on the real app ship. The report lists the rest, with the reason.
4. **Repair.** When the app changes, `nightskill heal` finds the broken tools and learns only those again.

See a result: [server](outputs/admin-panel/mcp_server/server.py), [tests](outputs/admin-panel/mcp_server/tests/test_admin_panel_tools.py), [report](outputs/admin-panel/report.md).

## When to use something else

| | How it reaches the app | What your agent gets | The better choice when |
| --- | --- | --- | --- |
| **nightskill** | its screen: accessibility tree or DOM | tested MCP tools, one call per task | you use the same app again and again, and have no API and no source |
| [CLI-Anything](https://github.com/HKUDS/CLI-Anything) | its source code | a command line tool that calls the app's real backend | you have the source code |
| [OpenCLI](https://github.com/jackwener/OpenCLI) | your logged-in Chrome | ready commands for 170+ sites | the site is on their list |
| [agent-desktop](https://github.com/vercel-labs/agent-desktop) | the accessibility tree | live control, your agent decides each step | the task is new each time, or you are on Windows or macOS today |
| Computer use | screenshots | live control, a model call per step | you do it once, or the app draws everything itself |

If the app has a good API or MCP server, use that. [More on this comparison](https://nightskill.web.app/docs/developers/#why).

## The hub

23 apps are already learned, with 372 tools: GIMP, LibreOffice, Inkscape, HomeBank, OBS and [more](https://nightskill.web.app/docs/hub/).

```bash
nightskill install homebank --agent codex
nightskill hub publish my-app --dry-run    # checks yours
```

[How to add an app](CONTRIBUTING.md#teach-nightskill-an-app).

## Once learned, no model

A tool is code, so it runs without a model. So does a job your agent did once, or a whole table:

```bash
nightskill job save month-report    # what your agent just did
nightskill run month-report         # again, no model cost
nightskill run homebank_add_transaction --from bank.csv account="Cheque account"
```

[Jobs](https://nightskill.web.app/docs/jobs/), [tables](https://nightskill.web.app/docs/tables/).

## Limitations

- **Windows and macOS are experimental.** Published learning runs are on Linux and the web. The Windows driver works on
  [Notepad, Calculator and Paint in CI](docs/platforms.md#what-is-proven), the macOS one is only tested against a simulated tree.
- **Two closed-source desktop apps so far**: [Typora](outputs/typora/report.md) and [PDF Studio Viewer](outputs/pdf-studio-viewer/report.md).
  The other desktop apps in the hub are open source. nightskill never reads code.
- **Learning costs time and money.** GIMP took 2 h 16 min and $2.94. Small apps cost under $0.40. A run stops at its budget,
  $0.50 unless you change it.
- **Tools are as slow as the app.** They click through it, so a call takes seconds.
- **Canvases are hard.** Menus, forms and tables work best.
- **An app update can break tools** until you repair them.
- **Screen text goes to your model provider** while it learns, unless you use a [local model](https://nightskill.web.app/docs/local-models/).
- **Tools really act.** They send, save and delete when your agent asks. [Set what may run](https://nightskill.web.app/docs/safety/).

## More

[A tour with videos](https://nightskill.web.app/docs/tour/) | [Quick start](https://nightskill.web.app/docs/getting-started/) |
[Real runs](https://nightskill.web.app/docs/examples/) |
[Where the numbers come from](https://nightskill.web.app/docs/numbers/) | [Command line](https://nightskill.web.app/docs/cli/) |
[Safety](https://nightskill.web.app/docs/safety/) | [Security](SECURITY.md) (the command line has no telemetry) | [How it works](https://nightskill.web.app/docs/how-it-works/)

## Not a developer? There is a desktop app

Do a job on a website once, and it does the rest of your list. No code. [Get the app](https://nightskill.web.app/docs/app/).

## Contributing

Teach nightskill an app you use: [CONTRIBUTING.md](CONTRIBUTING.md). Apache License 2.0, see [LICENSE](LICENSE).
