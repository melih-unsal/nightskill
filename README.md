<p align="center">
  <img src="docs/banner.svg" alt="nightskill: your agents learn any app overnight, while you sleep" width="100%">
</p>

<p align="center">
  <a href="https://melih-unsal.github.io/nightskill/"><img alt="Documentation" src="https://img.shields.io/badge/docs-melih--unsal.github.io%2Fnightskill-22d3ee"></a>
  <a href="https://pypi.org/project/nightskill/"><img alt="PyPI" src="https://img.shields.io/pypi/v/nightskill?color=8b5cf6"></a>
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-8b5cf6"></a>
  <img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-22d3ee">
  <img alt="Linux, Windows, macOS" src="https://img.shields.io/badge/OS-Linux%20%7C%20Windows%20%7C%20macOS-a78bfa">
  <img alt="LangGraph" src="https://img.shields.io/badge/agents-LangGraph-34d399">
  <img alt="MCP" src="https://img.shields.io/badge/output-MCP%20%2B%20Agent%20Skills-f472b6">
  <img alt="Try it: nightskill demo" src="https://img.shields.io/badge/try%20it-nightskill%20demo-fbbf24">
  <img alt="Local models" src="https://img.shields.io/badge/local%20models-Ollama%20%7C%20vLLM-60a5fa">
  <a href="https://www.tensorblock.co/mcp/servers/github-melih-unsal-nightskill-c7da9ffd"><img alt="Indexed on TensorBlock MCP Index" src="https://mcp-index.tensorblock.co/v1/servers/github-melih-unsal-nightskill-c7da9ffd/badge.svg" height="20"></a>
</p>

<h3 align="center">Your agents learn any app overnight, while you sleep.</h3>

<p align="center">
  <img src="docs/demo-crm.gif" alt="nightskill learning an admin panel with no API: agents explore the Acme CRM in two sandbox browsers, generate and test an MCP server, 9 verified tools for $0.46, then Claude Code answers a question about customers with two tool calls" width="100%">
  <br>
  <sub>One real run, sped up: an admin panel with no API becomes 9 tested MCP tools for $0.46, and Claude Code uses them (<a href="docs/demo-crm.mp4">mp4</a>).</sub>
</p>

<p align="center">
  Point nightskill at a desktop app on <b>Linux, Windows or macOS</b>, or at a web app. A team of agents explores it in a sandbox desktop,
  remembers what works, and turns that knowledge into <b>verified Agent Skills</b> and a ready to use
  <b>MCP server</b> for Claude Code, Codex, Gemini CLI, Copilot CLI or any MCP client. You watch it happen live, and you can pause it at any time.
</p>

<p align="center">
  <a href="https://melih-unsal.github.io/nightskill/"><b>Documentation</b></a> ·
  <a href="#quick-start"><b>Quick start</b></a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#real-runs-real-numbers">Real runs</a> ·
  <a href="#what-you-get-outputs">Outputs</a> ·
  <a href="#use-the-skills-in-claude-code-codex-and-more">Claude Code, Codex and more</a> ·
  <a href="#local-models">Local models</a>
</p>

### Try it in one minute

Give Claude Code tested tools for an admin panel that has no API, from the [skill hub](#the-skill-hub). No
clone, no Docker, no API key:

```bash
pip install "nightskill[demo]"
nightskill demo          # the example CRM, a browser the tools drive, and its learned tools for Claude Code
```

Then, in another terminal:

```bash
claude "Which Acme CRM customers are leads? Make Linus Torvalds active."
```

`nightskill demo` starts Acme CRM (a Django admin) on http://localhost:8091/admin/ and a local Chromium, installs
the CRM's Agent Skills, and registers its MCP server with Claude Code. Ctrl-C stops it. `nightskill hub` lists
every app in the hub with its verified tools.

Or learn a web app of your own, with no Docker (Python 3.12 and a model key):

```bash
pip install "nightskill[lite] @ git+https://github.com/melih-unsal/nightskill"
nightskill learn https://your.internal.tool --lite --budget 0.5
```

---

## Why

Computer use agents are slow and expensive because they rediscover the same app every time: take a
screenshot, think, click, take another screenshot, for every step of every task, forever.

nightskill does the discovery **once**, overnight, and writes the result down as code that is tested
against the real app. The next morning your agent does not look at the screen at all. It calls a tool:

```text
> Which of our customers are still leads? Mark Barbara Liskov as active.

  admin_panel_filter_customers_by_status(status="Lead")       # one MCP call, generated and verified overnight
  -> [{"name": "Barbara Liskov", "email": "barbara@clu.example", "company": "CLU Systems", "city": "Boston", "status": "Lead"},
      {"name": "Hedy Lamarr", "email": "hedy@spread.example", "company": "Spread Spectrum", "city": "Vienna", "status": "Lead"},
      {"name": "Linus Torvalds", "email": "linus@kernel.example", "company": "Kernel Co", "city": "Portland", "status": "Lead"}]
  admin_panel_change_customer_status(name="Barbara Liskov", status="Active")
  -> {"messages": ["The customer 'Barbara Liskov' was changed successfully."], "rows": [...]}
```

The tools return data, not screen text: the rows of a table as records keyed by its column headers, a form as
its fields, and the confirmation the app showed, as if the app had an API.

That admin panel has no API. Neither do most of the tools people use at work: an internal back office, an old
ERP screen, a government or bank portal, a desktop program. nightskill learned it in one run.

| | A computer use agent, every time | An agent with nightskill tools |
| --- | --- | --- |
| How it acts | screenshot, reason, click, repeat | one tool call per task |
| Model cost | paid on every task, again and again | paid once, while learning (cents per app) |
| Reliability | depends on the model reading pixels | a tool ships only if its test passed on the real app |
| Risky buttons | found the hard way | marked dangerous while learning and never pressed |
| Works with | one agent framework | any MCP client, plus Agent Skills for Claude Code, Codex, Gemini CLI, Copilot CLI |

What makes it work:

- **Any desktop.** Linux, Windows and macOS apps are read through each system's own accessibility
  API (AT-SPI2, UI Automation, the macOS Accessibility API), web apps through the browser's.
- **Cheap by design.** Agents read the accessibility tree, not screenshots. A screen is hashed by its
  structure, and the model is only called for screens it has not seen. Vision is a fallback that the
  agent picks only when the accessibility tree is not enough, and every vision call is logged.
- **Memory that gets better.** Background "dreaming" jobs turn what agents did into shared knowledge while
  they keep working, so every agent builds on what the others found, and rules that keep holding become
  ones every agent sees. See [Memory](#memory-l3-l2-l1-l0).
- **Verified, not guessed.** A tool is only shipped when its generated test passes against a fresh
  instance of the app. Everything else is reported as a candidate or as failed, with the reason.
- **You stay in control.** Every run can be paused, stepped one action at a time, resumed (even after a
  restart) or stopped, from the UI or the command line. Each run has a USD budget. A run keeps exploring
  while parts of the app are unexplored; close to the budget it pauses and asks whether to raise the budget
  or finish with what it learned.
- **Bring any model.** Anthropic, OpenAI, Gemini, or fully local with Ollama or vLLM, chosen per role.

### How it compares

Computer use and browser agents decide every click at run time. nightskill moves that work to one learning
run and leaves you code you can read, test and keep.

| | Computer use agents (Claude computer use, Operator) | Browser agents (browser-use, Stagehand) | Playwright MCP | nightskill |
| --- | --- | --- | --- | --- |
| Apps | desktop and web | web | web | desktop (Linux, Windows, macOS) and web |
| How a task runs | screenshot, think, click, for every step | the model picks every page action | the model picks every browser call | one call to a tool that was learned before |
| Model calls per task | many | many | many | the one that picks the tool |
| Before you rely on it | try it and hope | try it and hope | try it and hope | every tool passed a test on a fresh copy of the real app |
| What you keep | nothing | nothing (or a script you write) | nothing | an MCP server, Agent Skills and their tests, in your repo |
| Sees the app through | pixels | the DOM | the accessibility snapshot | the accessibility tree; vision only when it is missing |

They are the right choice for a one off task on an app nobody will use again. nightskill is for the apps your
agents use every day, above all the ones with no API: desktop programs, internal admin panels, old portals.

## Real runs, real numbers

Each row is one real run, straight from the run's `report.md`: the agents that explore run on Claude Haiku,
the code generator on Claude Sonnet. A tool counts as verified only when its generated test passed on a fresh
copy of the app, twice in a row, and each run ended with a real end to end check: Claude Code got the MCP
server and a task, and had to answer it with the tools alone (all passed but AbiWord, see below; the regex101 and Calc runs are older and had no check). The full outputs are in [`outputs/`](outputs),
so you can read the generated code before installing anything.

| App | What it is | Screens mapped | Actions seen (dangerous) | Verified tools | Cost of the run |
| --- | --- | ---: | ---: | ---: | ---: |
| [Acme CRM](outputs/admin-panel/report.md) | internal admin panel, no API ([example](nightskill/demo/acme_crm)) | 33 | 187 (12) | **9** | $1.29 |
| [HomeBank](outputs/homebank/report.md) | personal finance desktop app | 50 | 165 (2) | **12** | $0.23 |
| [LibreOffice Writer](outputs/libreoffice-writer/report.md) | large Linux desktop app | 433 | 1133 (35) | 6 | $0.71 |
| [AbiWord](outputs/abiword/report.md) | word processor | 49 | 152 (2) | 5 | $0.17 |
| [LibreOffice Calc](outputs/libreoffice-calc/report.md) | large Linux desktop app | 58 | 277 (86) | 4 | $0.06 |
| [Gnumeric](outputs/gnumeric/report.md) | GNOME spreadsheet | 25 | 120 (2) | 3 | $0.21 |
| [gedit](outputs/gedit/report.md) | GNOME text editor | 12 | 62 (1) | 3 | $0.11 |
| [Mousepad](outputs/texteditor/report.md) | Linux desktop text editor | 21 | 86 (2) | 8 | $0.13 |
| [regex101.com](outputs/regex101/report.md) | public web app | 94 | 482 (205) | 3 | $0.23 |
| [Galculator](outputs/calculator/report.md) | Linux desktop calculator | 31 | 144 (2) | 12 | $0.16 |
| [Todo](outputs/todo/report.md) | small web app | 4 | 34 (1) | 6 | $0.21 |

Acme CRM and Todo were regenerated with structured (JSON) outputs, and their cost includes those regenerations. The AbiWord end to end check failed (Claude read its word count dialog as empty); its tools passed their tests.

The Acme CRM is a Django admin with customers and orders that ships with this repo as an example of the
software nightskill is for (`nightskill demo` runs it). Its 9 tools search and filter customers, read a customer
or an order, add a customer, and change a status or a city, and none of them needs an API. HomeBank, AbiWord,
Gnumeric and gedit are well known open source desktop apps that nightskill did not write and that have no API:
HomeBank was learned on its own sample file, and its 12 tools read accounts, transactions, payees, budgets and reports.

What does not work yet: apps on GTK2 (GIMP 2.10) do not report open menus to the accessibility API, so the
agents cannot see them. GTK3 and GTK4, Qt, LibreOffice, Electron and web apps work.

Every generated tool comes with an [Agent Skill](outputs/calculator/skills/calculator-add/SKILL.md) that
explains it to your coding agent, the [MCP server](outputs/calculator/mcp_server/server.py) that runs it, and
the [tests](outputs/calculator/mcp_server/tests/test_calculator_tools.py) that proved it works.

### A web app: regex101.com

The same flow on a public web site, sped up about 47 times: 17 minutes of exploring in 22 seconds. The agents
type patterns, switch the regex flavor, open the substitution and unit test pages and avoid Save & Share,
sign in and the Pro upsells. Three tools came out verified: count matches, substitute and switch flavor
([mp4](docs/demo-web.mp4)).

<p align="center">
  <img src="docs/demo-web.gif" alt="nightskill learning regex101.com: agents explore the site in two sandbox browsers, then the timeline, the memory, the verified tools and the cost of the run" width="100%">
</p>

### A desktop app: Mousepad

Asked for "a text editor" in plain words: the app finder picks Mousepad, and two agents explore its menus and
dialogs in parallel sandbox desktops. This recording is an earlier run with five verified tools; the latest
run has eight ([mp4](docs/demo.mp4)).

<p align="center">
  <img src="docs/demo.gif" alt="nightskill demo: ask for a text editor in plain words, agents explore Mousepad live in sandbox desktops, then the replay, the verified skills and MCP server, and the cost of the run" width="100%">
</p>

## Contents

- [Why](#why)
- [How it compares](#how-it-compares)
- [Real runs, real numbers](#real-runs-real-numbers)
- [Quick start](#quick-start)
- [Try it without Docker (web apps)](#try-it-without-docker-web-apps)
- [Operating systems](#operating-systems)
- [How it works](#how-it-works)
- [The control room](#the-control-room)
- [Memory: L3, L2, L1, L0](#memory-l3-l2-l1-l0)
- [What you get: outputs](#what-you-get-outputs)
- [Use the skills in Claude Code, Codex and more](#use-the-skills-in-claude-code-codex-and-more)
  - [The skill hub](#the-skill-hub)
- [Model providers](#model-providers)
- [Local models](#local-models)
- [Cost control](#cost-control)
- [Observability](#observability)
- [Configuration](#configuration)
- [Command line](#command-line)
- [Development](#development)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

## Quick start

Requirements: Docker with Compose v2, about 8 GB of free RAM, and one model provider (an API key or a local model).

```bash
git clone https://github.com/melih-unsal/nightskill.git
cd nightskill
cp .env.example .env        # add one key, for example ANTHROPIC_API_KEY=...
docker compose up
```

When everything is healthy, the API prints where to go:

```
+----------------------------------------------------+
|               nightskill 0.3.0 is up               |
+----------------------------------------------------+
| Control room (UI):        http://localhost:5173    |
| API:                      http://localhost:8000    |
| Langfuse (traces, cost):  http://localhost:3000    |
| Grafana (logs):           http://localhost:3001    |
| Hatchet (queue):          http://localhost:8888    |
+----------------------------------------------------+
```

Then open the Runs page and type what to learn: an app's name ("LibreOffice Calc"), what it is ("a paint
program") or a link to a web app. The [app finder](#choosing-an-app-the-app-finder) checks what the sandbox
already has, asks "did you mean ...?" when it is not sure, and offers to install a missing app with apt. It
installs nothing until you say yes. Then press "Start learning". From a terminal:

```bash
pip install nightskill                 # or: docker compose exec api nightskill learn calculator
nightskill learn calculator            # opens the live control room in your browser
```

These apps are ready to learn without installing anything: `admin-panel` (the Acme CRM, a Django admin with
no API), `libreoffice-writer` and `libreoffice-calc` (large real apps), `texteditor` (mousepad), `calculator`
(galculator) and `todo` (a small task manager web app). For a smaller desktop image without LibreOffice, set `INSTALL_LIBREOFFICE=false` in `.env` and rebuild
it. Apps the app finder adds are kept in `data/apps.user.yaml`; hand written ones go in
[`config/apps.yaml`](config/apps.yaml).

Logins: Langfuse `admin@nightskill.local` / `nightskill`, Grafana is open read only (admin / `nightskill`).

## Try it without Docker (web apps)

For a web app you only need Python 3.12 and a model key. Lite mode runs everything in one process: an
embedded Postgres with pgvector, an in-memory Redis, the inline queue, the API and a headless Chromium from
Playwright as the only sandbox slot.

```bash
pip install "nightskill[lite]"         # or: uvx --from "nightskill[lite]" nightskill learn ...
export ANTHROPIC_API_KEY=...
nightskill learn https://some.site --lite --budget 0.5
```

The link becomes an app entry in `data/apps.user.yaml` (the same one the app finder makes); the name of a web
app in `config/apps.yaml` works too. The terminal shows the plan, every step and the test results, and at
the end the cost, the verified tools and the outputs folder. Chromium is installed on the first run if
Playwright does not have it yet. When a frontend build is found (`npm run build` in `frontend/`, or
`NIGHTSKILL_UI_DIST`), the control room is served on the API's port and the live page opens.

| Option | Default | |
| --- | --- | --- |
| `--api-port` | 8100 | API and control room |
| `--daemon-port` | 7201 | the browser slot (`nightskill daemon --web-only`) |
| `--keep-open` | off | keep the API and the control room up after the run, until Ctrl-C |
| `--no-browser` | off | do not open the live page |

Everything lives in `<data dir>/lite/` (the database in `pgdata/`, the logs in `nightskill.log` and
`daemon.log`), the tools in `outputs/<app>/`. Memory uses the hash embedder unless you set
`NIGHTSKILL_EMBEDDING_PROVIDER`. When the budget runs out the run does not wait for you: it generates and
tests the tools from what it learned. Desktop apps still need `docker compose up` (or `nightskill daemon`
on a Windows or Mac machine), and so do Langfuse, Grafana and Hatchet.

## Operating systems

nightskill learns desktop apps on Linux, Windows and macOS. Each one is read through its own
accessibility API, and the agent falls back to a vision model (VLM) on any of them when the
accessibility tree is missing or not useful for a screen.

| | Linux | Windows | macOS | Web |
| --- | --- | --- | --- | --- |
| Accessibility API | AT-SPI2 | UI Automation (UIA) | Accessibility API (AXUIElement) | the DOM: ARIA roles plus HTML hints |
| Driver | [`atspi.py`](nightskill/drivers/atspi.py) | [`windows_uia.py`](nightskill/drivers/windows_uia.py) | [`mac_ax.py`](nightskill/drivers/mac_ax.py) | [`browser.py`](nightskill/drivers/browser.py) |
| Input | xdotool | SendInput (pynput), UIA Invoke | CGEvent (pynput), AXPress | Playwright |
| Sandbox | Docker desktop (Xvfb + noVNC), started by `docker compose up` | Windows Sandbox or a VM running `nightskill daemon` | macOS VM (tart, UTM) running `nightskill daemon` | the same Docker desktop |
| Live view in the UI | noVNC stream | screenshots, refreshed every 1.5 s | screenshots, refreshed every 1.5 s | noVNC stream |
| Vision fallback | yes | yes | yes | yes |
| Example apps | `calculator`, `texteditor`, `libreoffice-calc` | `notepad-windows`, `calculator-windows` | `textedit-macos`, `calculator-macos` | `todo` |

All drivers produce the same snapshot (roles, names, values, states, boxes) and accept the same
actions, so the explorer, the memory, the generated skills and the MCP servers do not change from one
system to another. Keys use one syntax everywhere (`Return`, `Escape`, `ctrl+s`); on macOS the agent
is told that shortcuts use `cmd`. Window buttons (close, minimize) are never offered to the agent.

**How the agent picks between accessibility and vision.** Every step starts with the accessibility
snapshot, which costs nothing. When a screen has fewer than two named, actionable elements (a canvas,
a game, a custom drawn toolbar), the explorer switches to vision for that screen: a screenshot goes to
the vision model, which returns the controls and their boxes. The agent can also call `look_at_screen`
itself when it suspects the tree is missing something, or `vision_click` to find one control by description and click it.
Screenshots are taken in the same coordinate space as the accessibility API (points on a Retina Mac),
so what the vision model finds can be clicked directly. Every vision call shows up in the Cost page.

**Web apps** get more than an accessibility tree, because the DOM knows more:

- a stable selector for each control when the page has one (`data-testid`, a hand written `#id`, a
  form field `name`; generated ids such as `react-select-123` are ignored),
- where a link goes (`href=/settings`), and whether it leaves the app (such links are never followed),
- which list row or form a control belongs to, so the agent knows which task a "Delete" button removes,
- placeholder, input type, required, `aria-expanded` and the options of a select,
- the page URL: two pages with the same widgets on different routes are different screens.

The agent can open a route directly with `open_url` (same site only), and an `href` such as `/logout`
marks a link as dangerous even when its label only says "Account". Generated tools for web apps find
their controls by that stable selector first, then by ARIA role and name, so they keep working when
the page re-renders.

**Web apps behind a TLS-inspecting proxy.** A corporate or sandbox proxy that inspects HTTPS re-signs
every site with its own CA. curl, git and Python find that CA in a bundle (`SSL_CERT_FILE`,
`REQUESTS_CA_BUNDLE`, ...), but Chromium on Linux reads only its own root store and the NSS database in
`$HOME/.pki/nssdb`, so pages fail with `ERR_CERT_AUTHORITY_INVALID`, sometimes only for some sites. Before
the first browser starts, the sandbox copies the certificate authorities of that bundle into the NSS
database (`nightskill/sandbox/trust.py`), so the browser verifies sites exactly as the rest of the
environment does. Certificate verification is never turned off: a site signed by no trusted CA still
fails, and leaf certificates in the bundle are not trusted to sign anything. Point
`NIGHTSKILL_CA_BUNDLE` at the bundle when none of those variables is set (docker compose mounts it into the
desktop container). It needs `certutil` (`libnss3-tools`, already in the desktop image). Newer Chromium builds
(Chrome for Testing, which Playwright runs) read `~/.local/share/pki/nssdb` instead of `~/.pki/nssdb`, so
both databases are kept in step.

**The access agent: a page that is not the app yet.** Before a web app is explored, a small LangGraph agent
([`nightskill/agents/access.py`](nightskill/agents/access.py)) makes sure the app itself is on the screen and
not a certificate error, a bot check or a cookie wall. It reads the page for free first (title, HTTP status,
load error, frames, an overlay), and a vision model looks at a screenshot when the rules cannot tell, when a
fix did not work, and once at the end to confirm the app is usable (about $0.0003 a look on the small tier).

| What the page shows | What the agent does |
| --- | --- |
| `ERR_CERT_AUTHORITY_INVALID` (pypi.org behind a TLS-inspecting proxy) | checks the site with the trust of the OS and the CA bundle, follows the chain the server sends to the CA that anchors it, adds that one CA to the browser and restarts it. A certificate nobody trusts stays refused |
| "Just a moment...", "Checking your browser" with no widget | waits (3 to 6 s, up to four times), then reloads once |
| the same page with an "I am human" box (Cloudflare Turnstile) | hands it to the explorer at once, which looks at the screen and ticks the box like a person, because waiting never passes it |
| a cookie wall or a modal | clicks reject, close or accept (in that order), else the point the vision model found, else Escape |
| "429 Too Many Requests", a proxy or DNS error | backs off and reloads |

**Bot checks do not stop a run.** Sites behind a Cloudflare "Verify you are human" check used to send an
automated browser into a loop of "Just a moment..." pages. The sandbox browser now starts without the
automation switch and looks like a normal one (`navigator.webdriver` is false, plugins, languages and
`window.chrome` are present), so the check lets a ticked box through. On the
[nopecha.com Cloudflare demo](docs/access/nopecha-bot-check.mp4) (the control room, live) the old browser stayed
on the check after every tick, and the new one passes it on the first tick and goes on to explore the site.
Handing the box to the explorer at once instead of waiting made the first tick come after 61 s instead of 103 s.

**CAPTCHAs are solved.** A page that asks for a CAPTCHA no longer stops a run: the CAPTCHA solver
([`nightskill/agents/captcha.py`](nightskill/agents/captcha.py)) finds it in the page and its frames for free
([`nightskill/drivers/captcha_dom.py`](nightskill/drivers/captcha_dom.py)), and a vision model answers only what
needs eyes. It runs when the access agent sees a check and whenever an explorer opens a page that has one, and the
explorer can call it as the `solve_captcha` tool.

| CAPTCHA | What the solver does |
| --- | --- |
| a distorted code and a field ("Type the code you see") | the model reads the picture, the code is typed in. A form that holds nothing else is submitted; a new picture after the submit means a wrong reading, so it reads again (3 tries). In a larger form (a sign up) only the code's field is filled, the form stays the agent's |
| an "I am not a robot" box (reCAPTCHA, hCaptcha, Turnstile) | ticked like a person, no model call |
| "Select all images with ..." (reCAPTCHA) | the puzzle's picture goes to the model with each tile numbered on it; it names the tiles, they are clicked, tiles that fade in new pictures are looked at again, then Verify |
| another image puzzle (hCaptcha, Arkose) | the model gives the points to click and the button that submits |

<p align="center">
  <a href="docs/captcha/captcha-solver.mp4"><img src="docs/captcha/captcha-solver.png" alt="The CAPTCHA solver: a code typed into a members area gate, and text CAPTCHAs of many styles answered on the nopecha.com demo" width="100%"></a>
  <br>
  <sub>The recording (<a href="docs/captcha/captcha-solver.mp4">mp4</a>, made by <a href="scripts/record_captcha_demo.py"><code>scripts/record_captcha_demo.py</code></a>, results in <a href="docs/captcha/captcha-solver.json">json</a>).</sub>
</p>

Measured on Claude Sonnet (the `captcha` role, `ANTHROPIC.MEDIUM`): on the CAPTCHA lab
([`nightskill/demo/captcha_lab.py`](nightskill/demo/captcha_lab.py), a members area whose server checks the answer)
every reading its server checked was right on the first try, 10 of 10 (6 from `nightskill captcha` and the
recording, 4 in a learning run that met the gate at the start of each task group), about $0.0014 each. On the [nopecha.com text CAPTCHA demo](https://nopecha.com/demo/textcaptcha),
which mixes many styles but checks no answers, most readings match the pictures and the hardest ones do not.

Image puzzles are where the site's trust decides, not the model. On the
[nopecha.com reCAPTCHA demo](https://nopecha.com/demo/recaptcha) ("reCAPTCHA v2 Hard Difficulty"), from the same
cloud IP, with the same model, only the browser changed:

| The browser | Runs passed | |
| --- | ---: | --- |
| headless, Playwright's `chrome-headless-shell` (lite mode before this change) | 0 of 4 | 8 to 14 puzzles each, every answer refused ([recording](docs/captcha/recaptcha-hard-live.mp4)) |
| headless, the full Chromium (now the default without a window) | 1 of 3 | |
| a window (the Docker sandbox desktop, or `--lite --show-browser`) | 4 of 4 | 1 to 9 puzzles, about $0.02 a run ([recording](docs/captcha/recaptcha-headed-live.mp4)) |
| headless, the full Chromium, with the person's mouse | 0 of 2 | measured later the same day from the same IP; a third run did not load the widget. No gain here: on this test the headless browser and the cloud IP outweigh the mouse |

The answers were not the problem: asked about one refused puzzle on its own ("a fire hydrant"), the model named
exactly the three tiles with a hydrant. A browser reCAPTCHA does not trust gets pictures blurred with noise and a
new puzzle after every right answer. hCaptcha was not tested (its frames come from hosts this test environment does
not reach).

Try it on one page: `nightskill captcha https://nopecha.com/demo/textcaptcha` (`--record DIR` keeps a video).
Settings: `NIGHTSKILL_CAPTCHA_SOLVER` (`full`, the default; `checkbox` only ticks boxes; `off`),
`NIGHTSKILL_CAPTCHA_MAX_ATTEMPTS`, `NIGHTSKILL_CAPTCHA_MAX_USD` (per page) and `NIGHTSKILL_CAPTCHA_DENY`, a list
of hosts where CAPTCHAs are never solved. Solve CAPTCHAs only where the site's terms let you automate it.

**Sites with strict risk controls.** Banks and similar sites score far more than a CAPTCHA: the device and its
history, the IP and its network, the TLS fingerprint of the browser, how the mouse moves, how many sessions use an
account at once. A fresh sandbox browser on a cloud IP and several agents in parallel lower that score; the
browser a site already knows raises it.

nightskill does not fake the device or the network (no proxy pools, no made up fingerprints). What it offers is the
real thing: the browser a site already knows, on the network it already knows. The mouse it moves the way a person
does, since the agent acts in a person's place (below).

| Setting | What the site sees |
| --- | --- |
| `NIGHTSKILL_BROWSER_CDP_URL=http://127.0.0.1:9222` | your own Chrome, started with `--remote-debugging-port=9222`: your profile, your logins, your home IP. The agent works in a tab of its own and never closes your browser or your tabs. Chrome 136 and later accept the port only with a profile of its own (`--user-data-dir`) |
| `nightskill session export URL --cdp http://127.0.0.1:9222` | your login, inside the sandbox browser. The site's cookies and storage are read once from your running Chrome and every later run on that site starts logged in as you, while the agents keep working in the sandbox. On by default; a switch on the Settings page (or `NIGHTSKILL_BROWSER_SESSIONS=false`) turns it off. See [Saved sessions](#saved-sessions) |
| `NIGHTSKILL_BROWSER_PROFILE_DIR=~/.nightskill/profile` | one profile kept on disk: cookies, logins and history carry over from run to run, so the site meets a returning browser, not a new device each time. A reset keeps them too |
| `NIGHTSKILL_BROWSER_CHANNEL=chrome` | the installed Google Chrome (or `msedge`) instead of Playwright's Chromium, with its own network stack |
| `NIGHTSKILL_HUMAN_MOUSE=auto` (the default) | a person's hand on the mouse: curved paths, slower near the target, a spot on the button rather than its center pixel, a held click, a wheel that turns a notch at a time. `auto` uses it only where it matters: on a site where a bot detection script or cookie is seen (reCAPTCHA, hCaptcha, Turnstile, Akamai, PerimeterX, DataDome, Kasada, Imperva), on CAPTCHAs, and with a saved login; elsewhere the mouse goes straight, which is faster. These scripts score the mouse from the first move, before any challenge shows, so `auto` looks for them as soon as a page opens rather than waiting for a CAPTCHA. `always` and `off` on the Settings page too |
| `nightskill learn URL --lite --show-browser` | a window instead of a headless browser (screenshots are still only the page) |
| running nightskill on your own computer | your home or office IP instead of a cloud one: lite mode and `nightskill daemon --web-only` run the browser where they run |

### Saved sessions

Copying a Chrome profile folder does not carry your logins: Chrome encrypts its cookies with a key of the operating
system. So nightskill reads them from your running Chrome instead, one site at a time:

```bash
# 1. Chrome with a debugging port (Chrome 136+ wants a profile folder of its own for it); log in to the site there
google-chrome --remote-debugging-port=9222 --user-data-dir=~/.nightskill/chrome
# 2. save that site's session
nightskill session export https://app.example --cdp http://127.0.0.1:9222
nightskill session list            # sites and counts, never cookie values
nightskill session delete app.example
```

Only that site's cookies and local storage are kept, in `<data_dir>/sessions/<host>.json`, readable by you alone.
A run on the site (or a subdomain of it) then opens its sandbox browser with them. The session goes with the browser
launch only: it is never part of a run's state, events, logs or database. The Settings page lists the saved
sessions, deletes them, and has the switch that turns their use on (the default) or off. A session file is a key
to the account: keep it out of repositories and backups you share.

<img src="docs/settings/settings-sessions.png" alt="The saved browser sessions card on the Settings page: the switch, and the saved sites with their cookie counts" width="820">

The switch saves on click ([switched off](docs/settings/settings-sessions-off.png)). The whole page:
[Settings](docs/settings/settings-full.png).

For such a site, you can also list it in `NIGHTSKILL_CAPTCHA_DENY`, keep one agent (`NIGHTSKILL_MAX_PARALLEL_AGENTS=1`, lite mode's default), keep the exploration read only, and prefer
the site's own API (open banking) where there is one.

Try it on one site, without the API or a database: `nightskill access https://pypi.org/` (needs a display).
Recordings on real sites behind a TLS-inspecting proxy, with a fresh sandbox browser:
[before](docs/access/before-main.mp4) (every launch fails with `ERR_CERT_AUTHORITY_INVALID`) and
[after](docs/access/after-access-agent.mp4) (pypi.org, crates.io, nodejs.org, rubygems.org and hex.pm open).

**Linux** needs nothing beyond `docker compose up`: the desktop container is the sandbox.

**Windows.** Run the daemon on the Windows machine that should run the apps. Windows Sandbox is the
easiest throwaway desktop: edit the folder in [`scripts/windows/nightskill-sandbox.wsb`](scripts/windows/nightskill-sandbox.wsb)
and open it. On a VM or a normal machine:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\windows\start-daemon.ps1
```

**macOS.** Run the daemon in a macOS VM (or on your Mac, if you accept that agents use its desktop),
and allow Accessibility and Screen Recording for the terminal when macOS asks:

```bash
scripts/macos/start-daemon.sh
```

Both scripts install `nightskill[windows]` or `nightskill[macos]`, create a token and print the two lines
to add to `.env` on the machine that runs `docker compose`:

```bash
NIGHTSKILL_EXTRA_SLOTS=win1=http://192.168.1.50:7101,mac1=http://192.168.1.51:7101
NIGHTSKILL_DAEMON_TOKEN=...
```

Restart `api` and `worker`, then `nightskill learn notepad-windows` or `nightskill learn textedit-macos`.
Each daemon reports its platform and every app in [`config/apps.yaml`](config/apps.yaml) declares its own
(`platform: windows`), so the pool only gives an app a slot of the right system. Linux and web apps keep
using the Docker desktop. To add your own app, give `launch` and `process` (Windows: the exe name, plus
`window_title` for UWP apps; macOS: `bundle_id`).

The daemon moves the mouse and types on the desktop it runs on, so keep it on a private network and
always set the token when it listens beyond `localhost`.

Status: the Linux driver is the reference and is exercised by real learning runs. The Windows and macOS
drivers share all of their logic with it and are covered by unit tests against a simulated
accessibility tree; reports from runs on real Windows and macOS apps are very welcome.

## How it works

```mermaid
flowchart LR
    classDef you fill:#1a1440,stroke:#8b5cf6,color:#e5e9f5
    classDef core fill:#0f2233,stroke:#22d3ee,color:#e5e9f5
    classDef box fill:#1d2a12,stroke:#84cc16,color:#e5e9f5
    classDef store fill:#2b2210,stroke:#fbbf24,color:#e5e9f5
    classDef model fill:#2a1630,stroke:#f472b6,color:#e5e9f5

    subgraph YOU["You"]
        UI["Control room<br/>React + noVNC"]:::you
        CLI["nightskill CLI"]:::you
        CC["Claude Code<br/>or any MCP client"]:::you
    end
    subgraph CORE["nightskill"]
        API["API<br/>REST + WebSocket"]:::core
        FIND["App finder<br/>name, description or link"]:::core
        Q["TaskQueue<br/>Hatchet or Celery"]:::core
        ORCH["Orchestrator<br/>task list planner"]:::core
        A1["Explorer A"]:::core
        A2["Explorer B"]:::core
        DREAM["Dreaming jobs<br/>L3 to L2"]:::core
        GEN["Generator<br/>skills, MCP, tests"]:::core
        ROUTER["ModelRouter<br/>PROVIDER.TIER"]:::core
    end
    subgraph SANDBOX["Sandbox desktops"]
        S1["Slot 1<br/>Linux: Xvfb + AT-SPI"]:::box
        S2["Slot 2<br/>Linux: Xvfb + AT-SPI"]:::box
        S3["Extra slots<br/>Windows: UIA<br/>macOS: AX"]:::box
    end
    subgraph DATA["Storage and observability"]
        PG[("Postgres<br/>pgvector")]:::store
        LF["Langfuse"]:::store
        LOKI["Loki + Grafana"]:::store
        OUT["outputs/&lt;app&gt;"]:::store
    end
    subgraph MODELS["Models"]
        CLOUD["Anthropic / OpenAI / Gemini"]:::model
        LOCAL["Ollama / vLLM"]:::model
    end

    UI <--> API
    CLI --> API
    API --> FIND
    FIND -. "apt install, after your yes" .-> S1
    API --> Q --> ORCH
    ORCH --> A1 & A2
    A1 --> S1
    A2 --> S2
    A1 & A2 -.-> S3
    A1 & A2 --> PG
    Q --> DREAM --> PG
    ORCH --> GEN --> OUT
    OUT --> CC
    FIND & A1 & A2 & ORCH & DREAM & GEN --> ROUTER --> CLOUD & LOCAL
    ROUTER -. traces and cost .-> LF
    CORE -. JSON logs .-> LOKI
    S1 & S2 -. live view .-> UI
```

A static version of this picture lives in [`docs/architecture.svg`](docs/architecture.svg).

**The orchestrator is a task list planner, not a ReAct loop.** It reads the app goal, the L0 rules,
the relevant L2 memory and what earlier groups found, and writes a short list of *task groups*. Each group
has an objective, the tools it may use, a step and USD budget, and dependencies on other groups.
Independent groups run in parallel (`NIGHTSKILL_MAX_PARALLEL_AGENTS`, default 2), each on its own sandbox
slot. After a round it replans, and after generation it plans a repair round for tools whose tests failed.

**A run ends when the app's todo list does, not when the planner thinks it is enough.** Every menu, tab and
button an agent sees goes on the app's todo list (table `app_todo`, kept across runs). While items are open
the orchestrator keeps planning rounds and shares the items among the groups, adding groups of their own
when the planner has none. An item a group could not reach twice is dropped, and a round that clicks
nothing new ends exploring. Exploring may spend the budget minus a small reserve for generating the tools
(10%, at least one cent). When that is spent and items are still open, the run pauses and asks: raise the
budget and go on, or finish with what was learned.

**Each explorer is a LangGraph loop:** `observe -> decide -> act`.

- `observe` takes an accessibility snapshot, hashes the screen structure (content such as the display
  value is ignored, so `0` and `42` are the same screen), records the effect of the last action and
  stores the transition in the app graph. No model call.
- `decide` uses, in this order: the rest of its plan for this screen, what it or another agent planned
  earlier for this screen, the model for a screen it has not decided on yet, then its **todo list**, and
  finally the known app graph to go back to the nearest screen with work left. The model sees a compact
  text view of the screen, its L1 memory, the L0 rules, its todo list and seven worked examples
  ([`nightskill/prompts/explorer.v1.md`](nightskill/prompts/explorer.v1.md)).
- **The todo list** ([`nightskill/agents/todo.py`](nightskill/agents/todo.py)) is what keeps exploration
  broad. The first time an agent sees a screen, its menus, tabs, menu items, named buttons and links go on
  the list (never dangerous ones, and not OK or Cancel). An item is done once any agent, in this run or an
  earlier one, has clicked it, so the list shrinks as the agents work and grows whenever a menu, a submenu
  or a dialog shows new items. The items of a menu or dialog that just opened go first. Working through the
  list costs no model call except on new screens, and the agent goes on with it after its objective is
  reached, until the list is empty or the step budget is used. What is left stays on the app's todo list
  for the next round. On LibreOffice Calc, a run with the same budget went from 4
  screens and the File menu to 31 to 35 screens and most of the menus.
- `act` is the safe point where pause, step and stop take effect. Before a menu title is clicked, any
  other open menu is closed, so the click opens the menu every time. The effect of an action names the
  controls it showed ("showed menu item 'New', menu item 'Open...'"), so a menu that opens is never
  mistaken for "no visible change".
- **Dangerous** means: ends the session (Quit, Log out, ctrl+q), acts outside the sandbox (Send, Buy, Pay,
  Print) or wipes everything at once (Delete all). Those are never executed, only recorded as warnings.
  Opening something is never dangerous: menus, tabs, fields and items that open a window ("Save As...",
  "Preferences") are always explored, even when the model would rather not
  ([`nightskill/agents/safety.py`](nightskill/agents/safety.py)). Inside dialogs the explorer leaves with
  Cancel or Escape and never applies settings.

### Choosing an app: the app finder

There is no list to pick from. You type what to learn on the Runs page, and the app finder
([`nightskill/agents/app_finder.py`](nightskill/agents/app_finder.py)) turns it into an app the agents can
start:

```mermaid
flowchart TD
    classDef you fill:#1a1440,stroke:#8b5cf6,color:#e5e9f5
    classDef step fill:#0f2233,stroke:#22d3ee,color:#e5e9f5
    classDef ask fill:#2b2210,stroke:#fbbf24,color:#e5e9f5
    classDef ok fill:#1d2a12,stroke:#84cc16,color:#e5e9f5

    Q["You type: a name, a description or a link"]:::you
    Q --> L{"A link?"}:::step
    L -- "web page" --> WEB["Web app, opened in the sandbox browser"]:::ok
    L -- ".deb file" --> ASKD["Download and install it?"]:::ask
    L -- no --> EX{"Exact name of an app the sandbox has?<br/>(no model call)"}:::step
    EX -- yes --> READY["Ready: Start learning"]:::ok
    EX -- no --> M["Model (SMALL): which installed app fits?<br/>otherwise apt search terms and package guesses"]:::step
    M -- "the app you named" --> READY
    M -- "a similar app" --> ASK1["Did you mean X? It is already installed"]:::ask
    M -- "nothing installed fits" --> APT["apt-cache search in the sandbox<br/>model picks up to 3 desktop apps"]:::step
    APT -- found --> ASK2["Did you mean X? Install it with apt?"]:::ask
    APT -- nothing --> NONE["Describe it differently, or paste a link"]:::you
    ASK1 & ASK2 & ASKD -- yes --> INST["Install if needed, start the app once<br/>to read its process, window class and a11y name"]:::step
    INST --> READY
    ASK1 & ASK2 & ASKD -- no --> NONE
```

- **Nothing is installed without your yes.** Searching only reads; the install happens when you press
  "Yes, install ... with apt". The sandbox user may run `apt-get update` and `apt-get install` as root and
  nothing else (a sudoers rule in the desktop image). Set `ALLOW_APP_INSTALL=false` in `.env` and rebuild the
  desktop image to leave sudo out entirely: then only preinstalled apps and web links can be learned.
- **It suggests, it does not guess silently.** When what you typed is only close to an app ("a spreadsheet"
  for LibreOffice Calc, a paint program for KolourPaint), it asks "did you mean ...?" and offers up to three
  apps, each with the reason it fits.
- **New apps are configured for you.** After the install the finder starts the app once on a free slot and
  reads what the accessibility driver needs (process, window class, name on the AT-SPI bus), then adds the
  app to `data/apps.user.yaml` with a learning goal. The commands come from the sandbox's own desktop entries,
  never from the browser.
- **It is cheap.** An exact name costs nothing; a description costs one or two SMALL calls (about $0.0003
  each with Claude Haiku), shown under the `app_finder` role on the Cost page.
- Installs live in the desktop container, so they are gone when it is recreated. The app stays in
  `data/apps.user.yaml`; type its name again and the finder offers to reinstall it.
- The finder installs apps in the Linux sandbox. Windows and macOS apps still go in `config/apps.yaml`.

Then a run:

```mermaid
sequenceDiagram
    autonumber
    actor You
    participant UI as Control room
    participant API
    participant W as Worker (orchestrator)
    participant E as Explorer
    participant D as Desktop slot
    participant M as Model (SMALL tier)
    participant MEM as Memory

    You->>UI: type "a spreadsheet", answer "did you mean ...?"
    UI->>API: POST /api/apps/find, then /api/apps/accept
    You->>UI: Start learning
    UI->>API: POST /api/runs
    API->>W: enqueue learn_run (Hatchet)
    W->>MEM: load L0 + L1 for the goal
    W->>M: plan task groups
    M-->>W: groups, tools, budgets, dependencies
    par each independent group
        W->>E: run group on a free slot
        loop until objective, budget or nothing left
            E->>D: accessibility snapshot
            alt new screen
                E->>M: decide (screen, L1, L0)
                M-->>E: plan of actions, warnings, skill ideas
            else known screen
                E->>E: reuse plan or navigate (free)
            end
            E->>D: act (click, type, key)
            E->>MEM: write L3 (action, effect, screenshot)
            E-->>UI: live events over WebSocket
        end
    end
    W->>MEM: dreaming: L3 to L2 (async jobs)
    W->>M: generate tool specs from confident L2
    W->>D: run generated tests on a fresh slot
    W-->>UI: verified tools, report, cost
```

## The control room

Seven pages, all live over a WebSocket:

| Page | What it shows |
| --- | --- |
| **Runs** | The app finder (type an app, a description or a link; it asks before installing anything), the budget of the next run, and every run with its cost against its budget. |
| **Live** | The desktop of every slot (noVNC) with a box drawn over the element each agent is acting on, the reason whenever the app is restarted, each agent's todo list (left, done, next), the plan with the status of every task group, the activity feed, the L1 working memory of the selected agent, player controls (pause, resume, step, stop, speed) and a live cost counter that turns into a "budget reached" dialog. |
| **Timeline** | Replay of a run: a scrubber over every step with the screenshot, the action box, the decision and the effect. |
| **Memory** | L0 rules (approve, edit, demote, reject), L1 retrieval playground (vector search and ripgrep), L2 inferences with their L3 evidence and screenshots, raw L3. |
| **Learned** | The app graph, the generated tools and skills with status and reason, the report, the MCP server code, and a button that installs the skills into Claude Code, Codex, Gemini CLI or GitHub Copilot CLI (or shows the commands to run on your machine). |
| **Cost** | Spend by model, role, agent, task group and run, vision calls, every call with a link to its Langfuse trace, and a cross check against Langfuse. |
| **Settings** | Provider status, the model of every role (change it from the UI), limits and memory thresholds. |

<p align="center">
  <img src="docs/screenshots/runs.png" alt="Runs page: the app finder asks did you mean Gnome Paint for a simple paint program; every run with its cost against its budget" width="49%">
  <img src="docs/screenshots/settings.png" alt="Settings page: enabled providers, and the model alias each agent role resolves to" width="49%">
  <br>
  <sub>Type an app and the app finder asks before it uses or installs anything (left). Every role is routed to a provider and tier you choose (right).</sub>
</p>

<p align="center">
  <img src="docs/screenshots/timeline-desktop.png" alt="Timeline of a real run: an agent opens the File menu of galculator, a Linux desktop app, through its accessibility tree" width="49%">
  <img src="docs/screenshots/timeline-web.png" alt="Timeline of a real run: an agent clicks the Completed filter of a web app in the sandbox browser" width="49%">
  <br>
  <sub>Replays of two real runs: a desktop app (galculator, read through AT-SPI) and a web app (read through the DOM).
  The cyan box is the element the agent acted on.</sub>
</p>

## Memory: L3, L2, L1, L0

```mermaid
flowchart TB
    classDef l3 fill:#1f2937,stroke:#9ca3af,color:#f3f4f6
    classDef l2 fill:#0f2233,stroke:#22d3ee,color:#e5e9f5
    classDef l1 fill:#1a1440,stroke:#8b5cf6,color:#e5e9f5
    classDef l0 fill:#2b2210,stroke:#fbbf24,color:#fef3c7

    L3["L3 raw<br/>every action, effect, screen, screenshot<br/>Postgres + runs/&lt;id&gt;/l3.jsonl"]:::l3
    L2["L2 inferences<br/>facts, procedures, warnings, UI patterns<br/>pgvector + markdown mirror, each with L3 references"]:::l2
    L1["L1 working memory<br/>per agent, rebuilt per screen<br/>vector search + ripgrep, token budget"]:::l1
    L0["L0 rules<br/>short, per app, always in the prompt<br/>versioned file data/memory/L0.md"]:::l0
    P(["agent prompt"])

    L3 -- "dreaming jobs (TaskQueue, async, parallel)" --> L2
    L2 -- "retrieve within L1_MAX_TOKENS" --> L1
    L2 -- "seen L0_MIN_OCCURRENCES times,<br/>confidence over L0_MIN_CONFIDENCE,<br/>auto or user approval" --> L0
    L1 --> P
    L0 --> P
```

- **Every memory item belongs to one app.** L3 rows, L2 inferences and learned L0 rules carry the app they
  were learned in, and an agent only loads its own app's memory, so the calculator's "main window" never
  turns up in a text editor's prompt. The only general rules are the hand-written seeds in
  [`config/l0_seed.md`](config/l0_seed.md).
- **L3** is the raw log. It is never summarised in place.
- **L2** is produced by background *dreaming* jobs, 80 L3 rows per model call (action rows are skipped:
  the result row of the same step already says what was done). Each job claims a disjoint batch of L3 rows, so
  several can run in parallel while agents keep working. Every inference keeps references to the L3 rows
  that support it, and similar inferences are merged (their support grows instead of duplicating).
  L2 is stored in pgvector and mirrored as markdown under `data/memory/l2/` so agents can grep it.
- **L1** is built per agent and per screen from L2 by vector search plus exact ripgrep search, ranked and
  packed into a token budget (`L1_MAX_TOKENS`).
- **L0** holds a handful of rules that every agent of the app sees. Items come from L2 entries that were seen often
  (`L0_MIN_OCCURRENCES`) with high confidence (`L0_MIN_CONFIDENCE`); above
  `L0_AUTO_APPROVE_CONFIDENCE` they are approved automatically, otherwise they wait for you on the Memory
  page. Every change writes a new version of `data/memory/L0.md`.

<p align="center">
  <img src="docs/screenshots/memory.png" alt="Memory page: L0 rules with their status, scope, confidence, how often they were seen and the L2 items behind them" width="85%">
  <br>
  <sub>L0 rules learned on real runs. Each one links to the L2 inferences it came from; candidates wait for approval.</sub>
</p>

Embeddings: by default a local open source model, **Qwen3-Embedding-0.6B** (1024 dimensions, via fastembed,
no API key, multilingual and strong on retrieval benchmarks for its size). Anthropic has no embedding model
of its own and recommends Voyage AI, so `NIGHTSKILL_EMBEDDING_PROVIDER=voyage` with `VOYAGE_API_KEY`
switches to `voyage-4-lite`. The vector store is **pgvector**: Postgres is already needed for runs,
checkpoints and the app graph, L2 lookups join with L3 references and filters in one transaction, the data
is small (thousands of items, not millions), and it is one service less to run than Qdrant.

## What you get: outputs

```
outputs/calculator/
├── report.md                  # what was learned, coverage, cost, verified and failed tools with reasons
├── app_graph.json             # screens and transitions, dangerous actions marked
├── skills/
│   └── calculator-multiply/
│       └── SKILL.md           # Agent Skills format: name, description, steps, warnings
└── mcp_server/
    ├── server.py              # FastMCP server with the verified tools only
    ├── ns_runtime.py          # tiny runtime that drives the app through the sandbox daemon
    ├── tool_specs.json
    ├── requirements.txt
    └── tests/test_calculator_tools.py
```

<p align="center">
  <img src="docs/screenshots/learned.png" alt="Learned page: five verified tools generated for the todo web app, each with its description, parameters and L2 evidence" width="85%">
  <br>
  <sub>What a real run on the todo web app produced: five tools, all verified by their generated tests.</sub>
</p>

Tools are generated only from L2 knowledge above `GEN_MIN_CONFIDENCE` and must cite it as evidence.
Every tool gets a test that runs against a fresh sandbox slot; only tools whose tests pass are put in
`server.py` and get a skill. Run the tests yourself:

```bash
nightskill test calculator           # generated pytest suite against http://localhost:7001
nightskill test calculator --e2e     # plus a headless Claude Code check (skipped if `claude` is missing)
```

## Use the skills in Claude Code, Codex and more

The skills are plain [Agent Skills](https://agentskills.io) (a folder with a `SKILL.md` per skill), so every
coding agent that reads that format can use them. They are **never installed automatically**. When you want
them, pick the agent:

| Agent | Skills folder | `--agent` |
| --- | --- | --- |
| Claude Code | `~/.claude/skills` | `claude` (default) |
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
claude mcp add nightskill-calculator -e NIGHTSKILL_SANDBOX_URL=http://localhost:7001 -- python "$PWD/outputs/calculator/mcp_server/server.py"
codex mcp add nightskill-calculator --env NIGHTSKILL_SANDBOX_URL=http://localhost:7001 -- python "$PWD/outputs/calculator/mcp_server/server.py"
gemini mcp add -s user -e NIGHTSKILL_SANDBOX_URL=http://localhost:7001 nightskill-calculator python "$PWD/outputs/calculator/mcp_server/server.py"
```

For GitHub Copilot CLI, add the server to `~/.copilot/mcp-config.json` (`"type": "local"`, `"command": "python"`,
the server path in `"args"`, the same `env`); `nightskill install-skills calculator --agent copilot` prints the
exact snippet.

The tools drive the app in the sandbox desktop, so keep `docker compose up` running (or run the
desktop service alone with `docker compose up desktop`).

### The skill hub

Apps that were already learned do not need to be learned again. Their verified tools live in
[`outputs/`](outputs), indexed in [`outputs/hub.json`](outputs/hub.json):

```bash
nightskill hub                                   # every app in the hub, with its verified tools
nightskill install admin-panel --agent claude    # skills + MCP server registration; asks first
nightskill install texteditor --agent codex
```

`install` takes the outputs from your checkout, or downloads them from GitHub when you installed with pip.
It copies the skills into the agent's folder, registers the MCP server with the agent's CLI if it is
installed (and prints the command otherwise), and tells you what the tools need in order to run:

- **web apps**: a browser slot, `nightskill daemon --web-only --port 7001`, no Docker. If the app runs
  somewhere else for you than where it was learned, pass `--app-url`. For the Acme CRM example,
  `nightskill demo` does all of it: it runs the CRM and the browser slot, and installs its tools.
- **desktop apps**: the Docker desktop (`docker compose up desktop`), or `nightskill daemon` on the machine
  that has the app.

To add an app to the hub, learn it, copy `outputs/<app>` into the repo, run `python scripts/build_hub.py`
and open a pull request.

## Model providers

Every role (orchestrator, explorer, memory consolidator, L0 promoter, codegen, verifier, vision fallback)
asks for a model by alias, `PROVIDER.TIER`, in [`config/models.yaml`](config/models.yaml). Providers
without a key are disabled and never crash a run: a role that asks for one falls back to an enabled
provider with the same tier, and the fallback is logged and shown in Settings.

| Provider | Enabled by | SMALL | MEDIUM | LARGE |
| --- | --- | --- | --- | --- |
| Anthropic | `ANTHROPIC_API_KEY` | `claude-haiku-5-5` | `claude-sonnet-5-5` | `claude-opus-5-5` |
| OpenAI | `OPENAI_API_KEY` | `gpt-6-luna` | `gpt-6.2-sol` | `gpt-6.2-astra` |
| Google Gemini | `GOOGLE_API_KEY` | `gemini-3.5-flash-lite` | `gemini-3.8-flash` | `gemini-4-carbon` |
| Ollama | `OLLAMA_BASE_URL` | `qwen3:4b-instruct` | `qwen3:14b` | `qwen3:32b` |
| vLLM | `VLLM_BASE_URL` | `Qwen/Qwen3-4B-Instruct-2507` | same | same |

The shipped profile is the **budget profile**: every role uses `ANTHROPIC.SMALL` with low effort, except the
code generator, which uses `ANTHROPIC.MEDIUM`. It is called a handful of times per run, reads what was learned
from the prompt cache, and decides which tools ship: on the same exploration of galculator it built 12 verified
tools against 9 on the small tier (two of those proved nothing), for about $0.08 instead of $0.006. For better
plans too, route the planner to a bigger tier, without editing files:

```bash
NIGHTSKILL_ROLE_ORCHESTRATOR=ANTHROPIC.MEDIUM
NIGHTSKILL_ROLE_CODEGEN=ANTHROPIC.SMALL             # back to the cheapest code generator
NIGHTSKILL_MODEL_ANTHROPIC_SMALL=claude-haiku-5-5     # swap the model behind an alias
NIGHTSKILL_DISABLED_PROVIDERS=openai,gemini            # ignore keys that are in your shell
```

or change them on the Settings page. The vision fallback needs a model that accepts images.

## Local models

```bash
# Ollama (CPU or GPU). Pulls the models listed in OLLAMA_PULL_MODELS on first start.
echo "OLLAMA_BASE_URL=http://ollama:11434/v1" >> .env
docker compose --profile ollama up

# vLLM (NVIDIA GPU and the NVIDIA container toolkit). The `latest` image needs a recent driver;
# with an older one set VLLM_IMAGE_TAG to a tag built for your CUDA version (nvidia-smi shows it).
echo "VLLM_BASE_URL=http://vllm:8000/v1" >> .env
echo "VLLM_IMAGE_TAG=v0.34.0" >> .env        # CUDA 13.0 drivers
docker compose --profile vllm up
```

A vLLM server you already run on the host works too: set `VLLM_BASE_URL=http://host.docker.internal:8001/v1`
(or `http://localhost:8001/v1` for host commands) and name its model with `NIGHTSKILL_MODEL_VLLM_SMALL`.
Every role's `max_tokens` is a hard cap on local models too: it goes out as both `max_completion_tokens`
(read by vLLM) and `max_tokens` (the only one Ollama reads). For hybrid models such as Qwen3, roles with
`thinking: disabled` send `enable_thinking: false` (vLLM, SGLang) and `reasoning_effort: none` (Ollama), so
the model answers directly instead of spending its token budget on reasoning. Pick instruct models for the
small tier: Ollama's plain `qwen3:4b` tag is now the thinking-only Qwen3-4B-Thinking-2507, which reasons
before every answer whatever the switch says; the default `qwen3:4b-instruct` does not.

Then point roles at them, for example `NIGHTSKILL_ROLE_EXPLORER=OLLAMA.SMALL`. Local calls are traced and
counted like cloud calls, at zero cost. Small local models plan less well; a good split is a local model
for the explorer and the memory jobs, and a cloud model for planning and code generation.

## Cost control

- `NIGHTSKILL_MAX_RUN_USD` (default `0.50`): budget of one run. When it is reached the run pauses itself at
  the next safe point and the UI asks you to raise the budget or stop. `nightskill budget <run> 1.00`
  does the same from a terminal.
- `NIGHTSKILL_GLOBAL_MAX_USD` (default `4.50`): hard cap over all runs.
- Each task group gets a share of the remaining run budget and a step budget.
- Every model call writes a cost entry (tokens in, out, cache read and write, USD) linked to its Langfuse
  trace. The Cost page shows the totals by model, role, agent, group and run.

<p align="center">
  <img src="docs/screenshots/cost.png" alt="Cost page: 286 model calls over six runs for about 16 cents, split by model, role, agent and task group" width="85%">
  <br>
  <sub>All the real runs behind these screenshots: 286 model calls for about $0.16 on the small tier.
  Local models (vLLM, Ollama) show up at $0.</sub>
</p>

## Observability

- **Langfuse** (self hosted, `http://localhost:3000`): one session per run, one trace per model call,
  tagged with role, model alias and task group, with explicit token usage and cost.
- **Loki and Grafana** (`http://localhost:3001`): every service logs JSON through structlog with `run_id`,
  `agent_id`, `group_id` and `trace_id`. Alloy ships the container logs to Loki. The provisioned
  "nightskill" dashboard shows model calls, cost, vision usage, warnings and errors per run.
- **Hatchet** (`http://localhost:8888`): queue dashboard for runs, dreaming and generation jobs.

`nightskill hello` makes one tiny traced call and prints its Langfuse link: a quick end to end check.

## Configuration

Everything is documented in [`.env.example`](.env.example). The most useful knobs:

| Variable | Default | Meaning |
| --- | --- | --- |
| `NIGHTSKILL_QUEUE_BACKEND` | `hatchet` | `hatchet` or `celery` (both behind the same `TaskQueue`) |
| `NIGHTSKILL_MAX_PARALLEL_AGENTS` | `2` | explorers running at the same time |
| `NIGHTSKILL_DESKTOP_SLOTS` | `2` | desktops in the sandbox container |
| `NIGHTSKILL_EXTRA_SLOTS` | empty | Windows and macOS daemons, `name=url` pairs separated by commas |
| `NIGHTSKILL_DAEMON_TOKEN` | empty | shared token for those daemons (`X-Nightskill-Token`) |
| `NIGHTSKILL_MAX_RUN_USD` | `0.50` | budget per run |
| `L0_MIN_OCCURRENCES` | `3` | times an L2 item must be seen to become an L0 candidate |
| `L0_MIN_CONFIDENCE` | `0.8` | confidence an L2 item needs to become an L0 candidate |
| `L1_MAX_TOKENS` | `600` | token budget of each agent's L1 |
| `NIGHTSKILL_EMBEDDING_PROVIDER` | `local` | `local` (Qwen3-Embedding-0.6B) or `voyage` |
| `NIGHTSKILL_CA_BUNDLE` | empty | CA bundle the sandbox browser trusts, for a TLS-inspecting proxy (else `SSL_CERT_FILE` and the like) |
| `NIGHTSKILL_ACCESS_MAX_USD` | `0.03` | vision model spend of the access agent per page |
| `NIGHTSKILL_CAPTCHA_SOLVER` | `full` | `full` answers CAPTCHAs, `checkbox` only ticks "I am not a robot" boxes, `off` |
| `NIGHTSKILL_CAPTCHA_MAX_ATTEMPTS` | `3` | tries for one CAPTCHA |
| `NIGHTSKILL_CAPTCHA_MAX_USD` | `0.10` | model spend for the CAPTCHAs of one page |
| `NIGHTSKILL_CAPTCHA_DENY` | | comma separated hosts where CAPTCHAs are never solved (`mybank.example,.gov`) |
| `NIGHTSKILL_BROWSER_CDP_URL` | | drive your own running Chrome (`http://127.0.0.1:9222`) in a tab of its own |
| `NIGHTSKILL_BROWSER_PROFILE_DIR` | | keep one browser profile on disk, so sites meet the same returning browser |
| `NIGHTSKILL_HUMAN_MOUSE` | `auto` | move the mouse like a person: `auto` (where a bot detection script or cookie is seen, on CAPTCHAs, with a saved login), `always`, `off` |
| `NIGHTSKILL_BROWSER_SESSIONS` | `true` | use the sessions saved with `nightskill session export` (also a switch on the Settings page) |
| `NIGHTSKILL_BROWSER_CHANNEL` | | `chrome` or `msedge`: the installed browser instead of Playwright's Chromium |

Apps live in [`config/apps.yaml`](config/apps.yaml): how to launch and reset them, the learning goal and
hints for naming tools. Apps the app finder adds go to `data/apps.user.yaml` in the same format (a name in
`config/apps.yaml` wins). `ALLOW_APP_INSTALL` (default `true`, a build argument of the desktop image) lets
the finder install apps you confirm. Prompts are versioned files in [`nightskill/prompts/`](nightskill/prompts); select
another version with `NIGHTSKILL_PROMPT_<NAME>=v2`.

## Command line

```text
nightskill learn APP [--budget USD] [--follow]   start a run and open the live page
nightskill learn URL --lite [--show-browser]     web apps without Docker, all in this process
nightskill demo [--headless]                     the example CRM, a browser slot and its learned tools, no Docker
nightskill runs | status RUN | cost [RUN]        inspect runs and spend
nightskill pause | resume | step | stop RUN      control a run (resume also works after a restart)
nightskill speed RUN 2 | budget RUN 1.00         playback speed, raise the budget
nightskill generate RUN                          re-run generation for a run
nightskill test APP [--e2e]                      run the generated tests on this machine
nightskill install-skills APP [--agent A]        copy skills to claude, codex, gemini, copilot or all (asks first)
nightskill memory l0 | search Q | grep P | promote | approve ID | reject ID
nightskill providers | doctor | hello            check providers, services, slots and tracing
nightskill daemon [--port 7101] [--host 0.0.0.0] serve this machine's desktop as a slot (Windows, macOS, Linux)
nightskill daemon --web-only                     serve a browser slot for web apps only
nightskill access URL                            open a web app locally and get it past certificate errors,
                                                 bot checks and overlays (spend capped by NIGHTSKILL_GLOBAL_MAX_USD)
nightskill captcha URL [--record DIR]            open a page locally and solve its CAPTCHAs with the vision model
```

The CLI talks to the API over HTTP, so it works the same on the host and inside the containers
(`docker compose exec api nightskill runs`).

## Development

```bash
uv venv && uv pip install -e ".[server,sandbox,dev]"
docker compose up -d postgres redis desktop todoapp      # services the tests use
pytest                                                   # unit + database tests
NIGHTSKILL_RUN_LLM_TESTS=1 pytest -m llm                 # one real, very cheap model call
cd frontend && npm install && npm test                   # UI smoke tests
```

Project layout:

```
nightskill/
├── agents/        orchestrator, explorer sub-agent, tools, app graph, runs
├── drivers/       UIDriver, AT-SPI (Linux), UI Automation (Windows), AX (macOS),
│                  browser, remote, vision fallback, state hashing
├── memory/        L3, L2 dreaming, L1 retrieval, L0 promotion, embeddings
├── generation/    tool specs, FastMCP + SKILL.md rendering, test runner, install
├── models/        ModelRouter, pricing, traced LLM calls with budgets
├── queue/         TaskQueue: Hatchet, Celery, inline
├── sandbox/       slot daemon (one per desktop, any OS) and the platform aware slot pool
├── api/ cli.py    FastAPI backend and the command line
└── prompts/       versioned prompt files
frontend/          React control room
docker/            images and service configuration
scripts/           start the daemon on Windows (and Windows Sandbox) or macOS
```

## Roadmap

- A video stream (instead of screenshots) for the live view of Windows and macOS slots.
- Ready made VM images (Windows, macOS) that start `nightskill daemon` on boot.
- Learning from a recorded human demonstration, as a seed for the planner.
- Skill versioning: re-learn an app after an update and diff the tools.
- More apps in the hub (Thunderbird, Inkscape, KeePassXC, internal web apps you send us), each with its run report.
- Signed hub entries, and a way to submit the apps you learned to the hub.
- A packaged control room in the pip wheel, so lite mode shows the live view without a frontend build.

## Contributing

If nightskill taught your agent a new app, or you want it to, a star helps other developers find the
project. Issues with the app you tried and what it learned are just as welcome.

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) for the setup, the test commands and
the conventions. A good first contribution is a new app in `config/apps.yaml` with a short report of what
nightskill learned about it.

## License

Apache License 2.0. See [LICENSE](LICENSE).
