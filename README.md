<p align="center">
  <img src="docs/banner.svg" alt="nightskill: your agents learn any app overnight, while you sleep" width="100%">
</p>

<p align="center">
  <a href="https://melih-unsal.github.io/nightskill/"><img alt="Documentation" src="https://img.shields.io/badge/docs-melih--unsal.github.io%2Fnightskill-22d3ee"></a>
  <a href="https://pypi.org/project/nightskill/"><img alt="PyPI" src="https://img.shields.io/pypi/v/nightskill?color=8b5cf6&cacheSeconds=3600"></a>
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-8b5cf6"></a>
  <img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-22d3ee">
  <img alt="Linux, Windows, macOS" src="https://img.shields.io/badge/OS-Linux%20%7C%20Windows%20%7C%20macOS-a78bfa">
  <img alt="MCP" src="https://img.shields.io/badge/output-MCP%20%2B%20Agent%20Skills-f472b6">
  <a href="https://www.tensorblock.co/mcp/servers/github-melih-unsal-nightskill-c7da9ffd"><img alt="Indexed on TensorBlock MCP Index" src="https://mcp-index.tensorblock.co/v1/servers/github-melih-unsal-nightskill-c7da9ffd/badge.svg" height="20"></a>
</p>

<h3 align="center">Your agents learn any app overnight, while you sleep.</h3>

<p align="center">
  <img src="docs/demo-crm.gif" alt="nightskill learning an admin panel with no API: agents explore the Acme CRM in two sandbox browsers, generate and test an MCP server, 9 verified tools for $0.46, then Claude Code answers a question about customers with two tool calls" width="100%">
  <br>
  <sub>One real run, sped up: an admin panel with no API becomes 9 tested MCP tools for $0.46, and Claude Code uses them (<a href="docs/demo-crm.mp4">mp4</a>).</sub>
</p>

nightskill learns an app once and gives your coding agent tools for it. Point it at a web app, or a desktop app on
Linux, Windows or macOS. A few agents explore the app in a sandbox, and nightskill turns what they learned into an
MCP server and Agent Skills. Each tool is tested on a fresh copy of the app before it ships. Claude Code, Codex,
Gemini CLI, Copilot CLI or any MCP client can then use the app with one tool call per task.

[Documentation](https://melih-unsal.github.io/nightskill/) ·
[Quick start](#quick-start) ·
[Real runs](#real-runs) ·
[How it works](#how-it-works) ·
[FAQ](docs/faq.md)

## Try it in one minute

This gives Claude Code tested tools for an admin panel that has no API. You need no clone, no Docker and no API key:

```bash
pip install "nightskill[demo]"
nightskill demo
```

Then, in another terminal:

```bash
claude "Which Acme CRM customers are leads? Make Linus Torvalds active."
```

`nightskill demo` runs the example CRM (a Django admin) and a local Chromium, installs the CRM's skills, and
registers its MCP server with Claude Code. Ctrl-C stops it.

To learn a web app of your own, you need Python 3.12 and a model key, still without Docker:

```bash
pip install "nightskill[lite]"
export ANTHROPIC_API_KEY=...
nightskill learn https://your.internal.tool --lite --budget 0.5
```

## Why

Computer use agents work out the same app again on every task: screenshot, think, click, repeat. nightskill
does that work once and saves the result as tested code. After that, your agent calls a tool:

```text
> Which of our customers are still leads? Mark Barbara Liskov as active.

  admin_panel_filter_customers_by_status(status="Lead")
  -> [{"name": "Barbara Liskov", "company": "CLU Systems", "status": "Lead"}, ...]
  admin_panel_change_customer_status(name="Barbara Liskov", status="Active")
  -> {"messages": ["The customer 'Barbara Liskov' was changed successfully."]}
```

The tools return data, like an API would: table rows keyed by their column headers, form fields, and the message the
app showed. That admin panel has no API. Neither do most internal back offices, old ERP screens or desktop programs.

| | Computer use agents | Browser agents (browser-use, Stagehand) | Playwright MCP | nightskill |
| --- | --- | --- | --- | --- |
| Apps | desktop and web | web | web | desktop and web |
| Per task | a model call for every step | a model call for every step | a model call for every step | one tool call |
| Before you rely on it | try it and see | try it and see | try it and see | every tool passed a test on the real app |
| What you keep | nothing | nothing, or a script you write | nothing | an MCP server, skills and tests in your repo |
| Sees the app through | pixels | the DOM | the accessibility snapshot | the accessibility tree, and vision when that is not enough |

Those agents fit one-off tasks. nightskill is for the apps your agents use every day.

## Real runs

Each row is one real run, from its `report.md`. The explorers ran on Claude Haiku and the code generator on Claude
Sonnet. A tool counts as verified only when its test passed twice in a row on a fresh copy of the app. You can read
all the generated code in [`outputs/`](outputs) before installing anything.

| App | What it is | Screens | Actions (dangerous) | Verified tools | Cost |
| --- | --- | ---: | ---: | ---: | ---: |
| [Acme CRM](outputs/admin-panel/report.md) | admin panel, no API ([source](nightskill/demo/acme_crm)) | 33 | 187 (12) | **9** | $1.29 |
| [EspoCRM](outputs/espocrm/report.md) | open source CRM, real web app with a login | 67 | 181 (13) | **12** | $0.30 |
| [osTicket](outputs/osticket/report.md) | open source help desk, staff panel with a login | 95 | 339 (65) | 6 | $0.38 |
| [HomeBank](outputs/homebank/report.md) | personal finance desktop app | 50 | 165 (2) | **12** | $0.23 |
| [LibreOffice Writer](outputs/libreoffice-writer/report.md) | large desktop app, four runs | 511 | 1589 (5) | **32** | $2.69 |
| [AbiWord](outputs/abiword/report.md) | word processor | 49 | 152 (2) | 5 | $0.17 |
| [LibreOffice Calc](outputs/libreoffice-calc/report.md) | large desktop app | 58 | 277 (86) | 4 | $0.06 |
| [Gnumeric](outputs/gnumeric/report.md) | spreadsheet | 25 | 120 (2) | 3 | $0.21 |
| [gedit](outputs/gedit/report.md) | text editor | 12 | 62 (1) | 3 | $0.11 |
| [Mousepad](outputs/texteditor/report.md) | text editor | 21 | 86 (2) | 8 | $0.13 |
| [regex101.com](outputs/regex101/report.md) | public web app | 94 | 482 (205) | 3 | $0.23 |
| [Galculator](outputs/calculator/report.md) | calculator | 31 | 144 (2) | 12 | $0.16 |
| [Todo](outputs/todo/report.md) | small web app | 4 | 34 (1) | 6 | $0.21 |

LibreOffice Writer is four runs on one database, each starting from what the last one learned; its cost is the
sum. The first shipped 11 tools, the last 32: tools verified before are tested again and kept, and new capabilities
from the catalog are added. In the last two runs, 55 of 65 tools passed their test on the first try.

Most runs also ended with an end to end check: Claude Code got the MCP server and a task, and had to answer it with
the tools alone. All passed except AbiWord, where Claude read the word count dialog as empty. The regex101 and Calc
runs are older and had no check. Recordings: [regex101.com](docs/demo-web.gif) and [Mousepad](docs/demo.gif).

One thing that does not work yet: GTK2 apps such as GIMP 2.10 do not report open menus to the accessibility API.
GTK3, GTK4, Qt, LibreOffice, Electron and web apps work.

## Quick start

For desktop apps and the full control room you need Docker with Compose v2, about 8 GB of free RAM, and one model
provider (an API key or a local model).

```bash
git clone https://github.com/melih-unsal/nightskill.git
cd nightskill
cp .env.example .env        # add one key, for example ANTHROPIC_API_KEY=...
docker compose up
```

Open the control room at http://localhost:5173. On the Runs page, type what to learn: an app's name ("LibreOffice
Calc"), a description ("a paint program") or a link. The app finder asks "did you mean ...?" when it is not sure,
and installs a missing app with apt only after you say yes. Or from a terminal:

```bash
pip install nightskill
nightskill learn calculator
```

These apps are ready to learn: `admin-panel`, `libreoffice-writer`, `libreoffice-calc`, `texteditor`, `calculator`
and `todo`. Windows and macOS apps run through `nightskill daemon` on that machine; see
[Operating systems](docs/platforms.md). More in [Getting started](docs/getting-started.md).

## How it works

<p align="center">
  <a href="https://melih-unsal.github.io/nightskill/pipeline/"><img src="docs/pipeline.svg" alt="The nightskill pipeline: launch, explore, catalog, dedupe, tasks, codegen, test, ship. Click to open the interactive version." width="100%"></a>
</p>

Click the pipeline for [the interactive version](https://melih-unsal.github.io/nightskill/pipeline/): each stage
says what it does, and one Writer capability plays through all of them.

1. A planner splits the app into task groups, and explorers work on them in parallel, each in its own sandbox desktop
   or browser.
2. Explorers read the accessibility tree, which is free. The model is called only for screens nobody has seen yet.
   Vision is a fallback for screens the tree does not describe, and every vision call is logged.
3. Every menu, tab and button an explorer sees goes on a todo list. The run continues until that list is done or the
   budget runs out.
4. Only buttons that end the session or act outside the sandbox (Quit, Send, Print, Pay) are recorded as dangerous
   and never pressed. Inside the scratch copy, explorers clear, delete and confirm dialogs like a user would.
5. Every path of the app graph goes to a small model, which says what it is for: a capability with its arguments,
   a dialog option, navigation, or nothing. Copies are dropped by similarity search and a model check, so a toolbar
   button and its shortcut are one capability.
6. Capabilities nobody has done yet become task groups: explorers do each one end to end with sample data.
7. Background jobs turn the raw log into shared memory while the agents work, so each agent builds on what the
   others found ([Memory](docs/memory.md)).
8. The generator builds one tool per capability. Every control a tool names must be one the exploration saw, and
   every test value must be one the screen offers, before any test runs. Each tool is tested on a fresh copy of the
   app, on every free slot at once, and only the ones that pass ship.

<p align="center">
  <img src="docs/architecture.svg" alt="nightskill architecture: the control room, CLI and MCP clients, the API, queue, orchestrator, explorers, dreaming jobs and generator, the sandbox desktops, storage and models" width="100%">
</p>

Every run has a USD budget and can be paused, stepped, resumed or stopped from the UI or the CLI. The control room
shows the agents live, a replay of every step, the memory, the cost of each model call and the generated tools.
Details: [How it works](docs/how-it-works.md), [The control room](docs/control-room.md).

### Hard to reach web apps

Web apps often show something else before the app: a certificate error behind a corporate proxy, a bot check, a
CAPTCHA or a cookie wall. A small access agent gets past these, and a CAPTCHA solver handles text CAPTCHAs, "I am
not a robot" boxes and image puzzles. In a browser, the mouse moves like a person's on sites that watch it. For
sites with strict risk controls, nightskill can work in your own Chrome, or carry your login from Chrome into the
sandbox browser.

#### Logins and 2FA

<img src="docs/site-login.gif" alt="A run asks for the login and the 2FA code of a classic ASP style app once; the exploration, the tool tests and Claude Code then reuse the saved session, and the phone gets no second code" width="100%">

When the first page asks to log in, the run uses the login you saved for the site, or asks you for it in a dialog.
A 2FA code is asked the same way, once: the session is then kept, so later runs and the generated tools start
logged in, without a new code. Older apps work too: framesets, menus that open on mouse over, WebForms postbacks,
popup windows and `confirm()` dialogs (classic ASP, intranets). The recording above is one real run on such an
app, sped up in the middle ([mp4](docs/site-login.mp4)).

How it all works, what was measured, and the settings: [Hard to reach web apps](docs/web-apps.md).

## Use the tools in your coding agent

Skills are never installed automatically. When you want them:

```bash
nightskill install-skills calculator                  # Claude Code; asks first
nightskill install-skills calculator --agent codex    # or gemini, copilot, all
```

Apps already in the hub do not need to be learned again:

```bash
nightskill hub                                  # apps with their verified tools
nightskill install admin-panel --agent claude   # skills and MCP server registration
```

Each app's output folder has a report, the app graph, the skills, the MCP server and its tests
([Outputs](docs/outputs.md), [Coding agents](docs/coding-agents.md)).

## Models and cost

Each role asks for a model as `PROVIDER.TIER`: Anthropic, OpenAI, Gemini, or local models through Ollama or vLLM. A
provider without a key is skipped, and its roles fall back to another provider. By default every role uses
`ANTHROPIC.SMALL` except the code generator, which uses `ANTHROPIC.MEDIUM`. Roles can be changed on the Settings
page.

A run stops at its budget (`NIGHTSKILL_MAX_RUN_USD`, $0.50 by default) and asks whether to raise it. All runs
together stop at `NIGHTSKILL_GLOBAL_MAX_USD`. Every model call is traced in Langfuse with its cost.

See [Model providers](docs/models.md), [Local models](docs/local-models.md), [Cost](docs/cost.md),
[Configuration](docs/configuration.md) and the [command line](docs/cli.md).

## Development

```bash
uv venv && uv pip install -e ".[server,sandbox,dev]"
docker compose up -d postgres redis desktop todoapp    # services the tests use
pytest
cd frontend && npm install && npm test
```

The project layout, the roadmap and how to contribute: [Development](docs/development.md),
[Roadmap](docs/roadmap.md), [CONTRIBUTING.md](CONTRIBUTING.md). A good first contribution is a new app in
`config/apps.yaml` with a short report of what nightskill learned about it. Issues about apps you tried are welcome
too.

## License

Apache License 2.0. See [LICENSE](LICENSE).
