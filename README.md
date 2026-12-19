<p align="center">
  <img src="docs/banner.svg" alt="nightskill: your agents learn any app overnight, while you sleep" width="100%">
</p>

<p align="center">
  <a href="https://github.com/melih-unsal/nightskill/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/melih-unsal/nightskill/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://pypi.org/project/nightskill/"><img alt="PyPI" src="https://img.shields.io/pypi/v/nightskill?color=8b5cf6&cacheSeconds=3600"></a>
  <a href="https://melih-unsal.github.io/nightskill/"><img alt="Documentation" src="https://img.shields.io/badge/docs-melih--unsal.github.io%2Fnightskill-22d3ee"></a>
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-8b5cf6"></a>
  <img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-22d3ee">
  <img alt="Linux, Windows, macOS" src="https://img.shields.io/badge/OS-Linux%20%7C%20Windows%20%7C%20macOS-a78bfa">
  <img alt="MCP" src="https://img.shields.io/badge/output-MCP%20%2B%20Agent%20Skills-f472b6">
  <a href="https://github.com/langchain-ai/langgraph"><img alt="Built with LangGraph" src="https://img.shields.io/badge/built%20with-LangGraph-1c3c3c"></a>
  <a href="https://www.tensorblock.co/mcp/servers/github-melih-unsal-nightskill-c7da9ffd"><img alt="Indexed on TensorBlock MCP Index" src="https://mcp-index.tensorblock.co/v1/servers/github-melih-unsal-nightskill-c7da9ffd/badge.svg" height="20"></a>
</p>

<h3 align="center">Turn any app, even one with no API, into tested MCP tools your coding agent can call.</h3>

<p align="center">
  <img src="docs/videos/hero.gif" alt="A real run, sped up: nightskill learn todo --lite verifies 8 tools in 3.8 minutes for $0.08 and connects them to Claude Code; then Claude Code adds and completes tasks with one tool call each, and a delete waits until the user runs nightskill approve" width="100%">
  <br>
  <sub>Real runs, sped up. The 2.5 minute tour of 0.7, with desktop apps, record mode, healing and QA: <a href="docs/videos/nightskill-0.7.mp4">video</a>.</sub>
  <br>
  <sub>If it saves your agent a screenshot loop, a star ⭐ helps other developers find it.</sub>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> |
  <a href="#why-nightskill">Why nightskill?</a> |
  <a href="#what-you-can-do">What you can do</a> |
  <a href="#real-runs">Real runs</a> |
  <a href="#how-it-works">How it works</a> |
  <a href="https://melih-unsal.github.io/nightskill/">Documentation</a>
</p>

nightskill explores a web or desktop app once, in a sandbox, and writes an MCP server and Agent Skills for it.
Every tool is tested on a fresh copy of the app before it ships. Claude Code, Codex, Gemini CLI or any MCP client
then uses the app with one tool call per task, instead of a screenshot loop.

## Quick start

```bash
pip install "nightskill[lite]"
nightskill init                                            # pick a model provider, check the key
nightskill learn https://your.app --lite --connect claude  # learn, test, install into Claude Code
nightskill learn slack --lite --account                    # a name; --account: signed in as you, in its own window
nightskill learn gimp --lite -t "scale the image" -t "export the image as png"   # only what you need
```

**Targets (`-t`, `--target`).** Name the tasks you want, in your words: the run learns only those and ends when every
one is reached. Repeat `-t`, or give a file with one task per line (`--targets-file tasks.txt`). Without any,
`nightskill learn` asks "Is there anything in particular you want nightskill to learn?" in the terminal (press
Enter to learn the whole app), and the Runs page of the control room has the same optional field.

**Tavily.** Before the first click, a small research agent reads about the app on the web and one vision call reads
its home screen, so the explorers go straight to the tasks and never press Send, Post or Delete in a real account.
The research works best with a free [Tavily](https://app.tavily.com) key (1000 searches a month). When none is
found, `nightskill learn` says what it is for and asks for one (hidden, Enter to skip), checks it and saves it in
`.env`; without one it uses DuckDuckGo, which often blocks scripts. Set it yourself with
`export TAVILY_API_KEY=tvly-...` or `nightskill init`; Brave Search (`BRAVE_API_KEY`) works too. See
[Web research](docs/research.md).

**Signed in as you (`--account`).** Slack, WhatsApp and other apps that show little before a sign-in can be learned
with your account, on your own computer, in a separate window: a web app opens in a browser window that nightskill
keeps for the site (sign in once; WhatsApp: scan the QR code), and a desktop app on Linux runs with your own HOME
on a private desktop shown as a window. `nightskill learn` asks for such apps. In your account the run only opens,
reads and searches: the driver itself refuses Send, Post, Reply, Delete, typing into a message box and Enter
outside a search field, so nothing is sent or changed for real. See [Your own account](docs/accounts.md).

**Tools that act for real.** Sending a message, posting or deleting in an account cannot be tested without doing
it, so nightskill learns them up to the last control, finds that control (Send, Post, or Enter) in the element tree
or a screenshot without pressing it, and builds the tool from that evidence. It ships untested when the model is
confident enough (0.8 by default, `NIGHTSKILL_GEN_UNTESTED_MIN_CONFIDENCE`), and waits for your approval on every
call. See [Tools that act for real](docs/safety.md#tools-that-act-for-real).

No key yet? `pip install "nightskill[demo]" && nightskill demo` gives Claude Code tested tools for an example
admin panel, with no API key and no Docker. Then ask it:

```bash
claude "Which Acme CRM customers are leads? Make Linus Torvalds active."
```

## Why nightskill?

Computer use agents work out the same app again on every task: screenshot, think, click, repeat. nightskill does
that work once and saves the result as tested code. After that, your agent calls a tool:

```text
> Which of our customers are still leads? Mark Barbara Liskov as active.

  admin_panel_filter_customers_by_status(status="Lead")
  -> [{"name": "Barbara Liskov", "company": "CLU Systems", "status": "Lead"}, ...]
  admin_panel_change_customer_status(name="Barbara Liskov", status="Active")
  -> {"messages": ["The customer 'Barbara Liskov' was changed successfully."]}
```

- **One tool call instead of a screenshot loop.** The tools return data, like an API would: table rows keyed by
  their column headers, form fields and the message the app showed.
- **Tested, not guessed.** A tool ships only when its test passed twice in a row on a fresh copy of the app. The
  rest are listed in the run's report with the reason.
- **Cents per app.** 11 of the 13 apps below cost under $0.40 to learn. Agents read the accessibility tree, not
  screenshots, and every run stops at its budget.
- **Any app, API or not.** Web apps, internal back offices and desktop programs on Linux, Windows and macOS.
- **Safe by default.** Tools that delete or overwrite data, or send and post for real, wait for your approval, and
  every call is logged.
- **Keeps working when the app changes.** `nightskill heal` tests every tool and repairs the broken ones, nightly
  if you want.
- **Yours to keep.** An MCP server, Agent Skills and their tests, as plain files you can read before you run them.

| | Computer use agents | Browser agents (browser-use, Stagehand) | Playwright MCP | nightskill |
| --- | --- | --- | --- | --- |
| Apps | desktop and web | web | web | desktop and web |
| Per task | a model call for every step | a model call for every step | a model call for every step | one tool call |
| Before you rely on it | try it and see | try it and see | try it and see | every tool passed a test on the real app |
| What you keep | nothing | nothing, or a script you write | nothing | an MCP server, skills and tests in your repo |
| Sees the app through | pixels | the DOM | the accessibility snapshot | the accessibility tree, and vision when that is not enough |

Those agents fit one-off tasks. nightskill is for the apps your agents use every day.

## What you can do

| | Command | What it does |
| --- | --- | --- |
| Learn an app | `nightskill learn calculator` | a name, a description ("a paint program") or a link; it asks "did you mean ...?" when unsure ([web app](docs/videos/learn.mp4), [desktop app](docs/videos/desktop.mp4)) |
| Learn only what you need | `nightskill learn gimp -t "flip the image"` | the run learns those tasks and stops when every one is reached; `nightskill research APP` shows what it found on the web first ([Web research](docs/research.md)) |
| Learn it signed in as you | `nightskill learn slack --lite --account` | Slack, WhatsApp and other apps with a sign-in, in a separate window on your computer ([Your own account](docs/accounts.md)) |
| Install a learned one | `nightskill install admin-panel` | 13 apps and 115 verified tools are already in the [hub](#the-skill-hub) |
| Teach by showing | `nightskill record APP --name refund` | do a task once in a browser window; it becomes a tested tool ([video](docs/videos/record.mp4)) |
| Decide what runs | `nightskill policy APP` | tools that delete or overwrite wait for `nightskill approve ID`; `audit` shows every call ([Safety](docs/safety.md), [video](docs/videos/claude.mp4)) |
| Keep tools working | `nightskill schedule APP --at 03:00` | every night: test each tool, repair the broken ones, `diff` what changed ([Healing](docs/outputs.md#when-the-app-changes), [video](docs/videos/heal.mp4)) |
| Find bugs instead | `nightskill qa URL` | console errors, broken links, failed requests, accessibility issues; JUnit for CI ([QA mode](docs/qa.md), [video](docs/videos/qa.mp4)) |

Also: [export](docs/export.md) the tools as OpenAPI, OpenAI or Anthropic tool schemas, a CLI or a REST server; start
runs and approve tool calls from [Slack or WhatsApp](docs/chat.md); add a "learned by nightskill" badge to an app's
README with `nightskill badge APP`. When something fails, the message says what happened and what to do next, and
`nightskill doctor --fix` repairs the setup after asking. Every command: [Command line](docs/cli.md).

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

The runs in the 0.7 videos are newer, in lite mode with no Docker: Todo gave 8 verified tools for $0.08 and
Galculator 12 for $0.27.

LibreOffice Writer is four runs on one database, each starting from what the last one learned; its cost is the
sum. The first shipped 11 tools, the last 32: tools verified before are tested again and kept, and new capabilities
from the catalog are added. In the last two runs, 55 of 65 tools passed their test on the first try.

Most runs also ended with an end to end check: Claude Code got the MCP server and a task, and had to answer it with
the tools alone. All passed except AbiWord, where Claude read the word count dialog as empty. The regex101 and Calc
runs are older and had no check. Recordings: [Acme CRM](docs/demo-crm.gif) ([mp4](docs/demo-crm.mp4)),
[regex101.com](docs/demo-web.gif) and [Mousepad](docs/demo.gif).

In 0.8, runs learn what you ask for. [GIMP 2.10](docs/research.md) with four targets (flip, rotate 90 degrees,
scale, export as PNG): 5 verified tools, nothing skipped, 10.3 minutes, $0.16. Excalidraw with four targets (draw
a rectangle, add a text label, change the stroke color, export as PNG): 4 verified tools, 6 minutes, $0.10.
GTK2 apps such as GIMP 2.10 work now too, as do GTK3, GTK4, Qt, LibreOffice, Electron and web apps.

## The skill hub

Apps that were already learned do not need to be learned again:

```bash
nightskill hub search "spreadsheet"         # apps and tools that match
nightskill install homebank --agent codex   # skills and MCP server, for claude, codex, gemini, copilot or all
nightskill hub publish APP                  # share an app you learned, as a pull request
```

Every file is checked against its SHA-256 before it installs, and a shared app is checked for API keys, tokens and
saved sessions before it leaves your machine. When two people teach the same app, their tools are combined and
duplicates dropped. Your GitHub name goes with the tools you shared: `nightskill install` thanks the people who
taught the app, and `nightskill hub contributors` lists everyone.

## How it works

<p align="center">
  <a href="https://melih-unsal.github.io/nightskill/pipeline/"><img src="docs/pipeline.svg" alt="The nightskill pipeline: research, first look, explore, catalog, dedupe, tasks, codegen, test, ship. Click to open the interactive version." width="100%"></a>
</p>

1. A planner splits the app into task groups, and explorers work on them in parallel, each in its own sandbox desktop
   or browser.
2. Explorers read the accessibility tree, which is free. The model is called only for screens nobody has seen yet;
   vision is a logged fallback.
3. Buttons that end the session or act outside the sandbox (Quit, Send, Print, Pay) are recorded as dangerous and
   never pressed. A task that needs one (send a message) is still learned up to it, and its tool ships untested
   when the evidence is strong.
4. Every path the explorers found becomes a capability with its arguments. Copies are dropped, so a toolbar button
   and its shortcut are one capability.
5. Background jobs turn the raw log into shared memory while the agents work ([Memory](docs/memory.md)).
6. The generator builds one tool per capability, tests each one on a fresh copy of the app, and ships only the ones
   that pass.

Every run has a USD budget and can be paused, stepped, resumed or stopped from the control room or the CLI. Web
apps behind a certificate error, a bot check, a CAPTCHA or a login with 2FA work too: the login and the 2FA code are
asked once, then the session is kept ([Hard to reach web apps](docs/web-apps.md)).

<p align="center">
  <img src="docs/site-login.gif" alt="A run asks for the login and the 2FA code of a classic ASP style app once; the exploration, the tool tests and Claude Code then reuse the saved session, and the phone gets no second code" width="80%">
</p>

Built with [LangGraph](https://github.com/langchain-ai/langgraph) for the agents and their checkpoints,
[Playwright](https://playwright.dev) and each operating system's accessibility API to see and drive the apps,
[FastMCP](https://github.com/jlowin/fastmcp) for the generated servers, and Postgres with pgvector for the shared
memory. Details: [How it works](docs/how-it-works.md), [The control room](docs/control-room.md),
[Operating systems](docs/platforms.md).

## Installation

| You want | Install | Needs |
| --- | --- | --- |
| Web apps | `pip install "nightskill[lite]"` | Python 3.12 and one model key (or a [local model](docs/local-models.md)) |
| Desktop apps on your Linux computer, no Docker | `pip install "nightskill[lite]"` | the same, plus `sudo apt install xvfb dbus-x11 at-spi2-core xdotool python3-gi python3-pyatspi libatk-adaptor` ([details](docs/getting-started.md#desktop-apps-without-docker)) |
| The example, no key | `pip install "nightskill[demo]"` | Python 3.12 |
| Any desktop app, and the control room | `git clone`, then `docker compose up` | Docker with Compose v2, about 8 GB of free RAM |

```bash
git clone https://github.com/melih-unsal/nightskill.git && cd nightskill
cp .env.example .env        # add one key, for example ANTHROPIC_API_KEY=...
docker compose up           # then open http://localhost:5173 and type the app to learn
```

Windows and macOS apps run through `nightskill daemon` on that machine ([Operating systems](docs/platforms.md)).
Models: Anthropic, OpenAI, Gemini, or local through Ollama or vLLM, chosen per role
([Model providers](docs/models.md), [Cost](docs/cost.md)).

## Documentation

Everything is at **[melih-unsal.github.io/nightskill](https://melih-unsal.github.io/nightskill/)**:
[Quick start](https://melih-unsal.github.io/nightskill/getting-started/),
[Use with coding agents](https://melih-unsal.github.io/nightskill/coding-agents/),
[Outputs](https://melih-unsal.github.io/nightskill/outputs/),
[Command line](https://melih-unsal.github.io/nightskill/cli/),
[Configuration](https://melih-unsal.github.io/nightskill/configuration/) and the
[FAQ](https://melih-unsal.github.io/nightskill/faq/).

## Contributing

Contributions are welcome, and the easiest one needs no code: learn an app you use and share it with
`nightskill hub publish APP`. Your name goes with its tools. Bug reports, app requests and reports of what
nightskill learned about an app are just as useful: [open an issue](https://github.com/melih-unsal/nightskill/issues/new/choose).

For code, [CONTRIBUTING.md](CONTRIBUTING.md) has the setup, the tests and the conventions. If nightskill taught
your agent an app, a star ⭐ helps other developers find the project.

## License

Apache License 2.0. See [LICENSE](LICENSE).
