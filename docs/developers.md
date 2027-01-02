---
title: For developers
description: >-
  A copilot for Claude Code, Codex, Gemini CLI, Cursor and OpenClaw: nightskill learns from your sessions, makes the next ones need fewer tokens, and shows what it saved. It also
  makes tools of jobs that come back, and of apps that have no API.
hide:
  - navigation
  - toc
---

<div class="ns-hero" markdown>

# A copilot for Claude Code, Codex, Gemini CLI, Cursor and OpenClaw. It learns from your sessions, and the next ones need fewer tokens.

<p class="ns-lead">nightskill works in the background while you use Claude Code. It <b>puts away</b> what you never use, <b>remembers</b> what your sessions found out about a
project, and makes <b>one call</b> of a job that comes back. A page shows how many tokens were not sent. And an app with no API becomes an <b>MCP server</b> and <b>Agent Skills</b>, learned from its screen, for Claude Code, Codex, Cursor, Gemini CLI,
Copilot CLI, OpenClaw or any MCP client.</p>

[How it works :material-rocket-launch:](copilot.md){ .md-button .md-button--primary }
[See real runs](examples.md){ .md-button }
[GitHub :fontawesome-brands-github:](https://github.com/melih-unsal/nightskill){ .md-button }

</div>

<div class="ns-install" markdown>

```bash
uv tool install "nightskill[lite]" && nightskill copilot on
```

</div>

<video class="ns-video" src="../videos/flat.mp4" poster="../videos/posters/flat.jpg" autoplay muted loop playsinline preload="metadata"
       aria-label="Two real runs, sped up: nightskill learns Sweet Home 3D from its window, 20 tools that each passed its test; then Claude Code with Haiku 5.5 furnishes an empty flat with 18 pieces for 2,992 of 3,000 euro in 6.5 minutes for $0.02"></video>
<span class="ns-caption">Real runs, sped up: nightskill learns an interior design app from its window, then Claude furnishes an empty flat with the tools: 18 pieces, 2,992 of 3,000 euro, $0.02. <a href="#see-it-work">More videos below</a>, or the <a href="../videos/nightskill-0.7.mp4">2.5 minute tour</a>.</span>

<div class="ns-stats">
  <div><b>23</b><span>apps in the hub, ready to install</span></div>
  <div><b>372</b><span>verified tools across those apps</span></div>
  <div><b>under $0.40</b><span>to learn 17 of those 23 apps</span></div>
  <div><b>$0</b><span>model cost when a learned tool runs by itself</span></div>
</div>

[32 guides](guides/index.md) on automating apps, with tested code and our own measurements: web forms from a CSV, Playwright errors, what browser agents cost, desktop apps without an API.

## See it work

Every video is a real run, sped up where the agents work.

=== ":material-web: Learn without Docker"

    <video class="ns-video" src="../videos/learn.mp4" poster="../videos/posters/learn.jpg" controls muted loop playsinline preload="none"
           aria-label="nightskill learn todo --lite --connect claude: the tools are verified and connected to Claude Code"></video>

    `uv tool install "nightskill[lite]"` runs everything in one process: no Docker, no database to set up. A link or a
    name is enough, and `--connect claude` ends with the tools in your agent.
    [Quick start :octicons-arrow-right-24:](getting-started.md#try-it-without-docker)

=== ":material-message-text: OpenClaw, 10x cheaper"

    <video class="ns-video" src="../videos/openclaw.mp4" poster="../videos/posters/openclaw.jpg" controls muted loop playsinline preload="none"
           aria-label="The same message to OpenClaw alone and to OpenClaw with nightskill, side by side"></video>

    The same message to OpenClaw, with and without nightskill: spending from HomeBank, a chart in LibreOffice Calc, a PDF.
    $0.055 alone, $0.005 with nightskill (median of 3 runs each). `nightskill install homebank --agent openclaw`
    [The numbers :octicons-arrow-right-24:](examples.md#one-message-two-apps-openclaw)

=== ":material-eye: Once with Claude, then a command"

    <video class="ns-video" src="../videos/words.mp4" poster="../videos/posters/words.jpg" controls muted loop playsinline preload="none"
           aria-label="Real runs: Claude Code orders three products in a demo web shop once, in 23 seconds for $0.009; nightskill reads the steps in the background and turns them into a command that takes a list; the command orders the five products of input.csv in 2 seconds with no model; the same shop with a plain sentence takes nightskill 7 seconds and $0.0004, and Claude Code 24 seconds and $0.0085"></video>

    Claude Code orders in a web shop once. nightskill learned it in the background, and from then on it is a command for $0, or a sentence for
    $0.0004. `nightskill watch --connect claude` [How it learns :octicons-arrow-right-24:](jobs.md#without-a-lesson-what-your-agent-does-in-its-browser)

=== ":material-repeat: The same job, 10 times"

    <video class="ns-video" src="../videos/jit.mp4" poster="../videos/posters/jit.jpg" controls muted loop playsinline preload="none"
           aria-label="Real runs: ten sessions of Claude Code each add one customer to a demo CRM, all ten right, together 2,133,242 tokens, seven of them with exactly the same 8 tool calls; nightskill watch reads a finished session and writes 7 lines of Playwright from it; the same ten customers with 0 tokens in 8.9 seconds; after a field on the page got another name the model looks at the page once, and the next run needs no model again"></video>

    Ten sessions of Claude Code did the same small job in a demo CRM, seven of them with exactly the same 8 tool calls: 2,133,242 tokens. nightskill
    made 7 lines of Playwright from one of them, and the same ten customers took 0 tokens.
    [The numbers :octicons-arrow-right-24:](examples.md#the-same-job-ten-times)

=== ":material-share-variant: Send it as a link"

    <video class="ns-video" src="../videos/share.mp4" poster="../videos/posters/share.jpg" controls muted loop playsinline preload="none"
           aria-label="Real runs: Claude Code looks up a forecast on weather.gov once, in 15 seconds for $0.009; nightskill job share makes a link of it; a second, clean install with no Claude and no API key opens the link, sees the steps, says yes and gets the forecast for another city in 5 seconds for $0, then for the 10 stops of trip.csv in 31 seconds"></video>

    What Claude did once, others run from a link, with no agent and no API key: 5 seconds, $0. `nightskill job share NAME`
    [How sharing works :octicons-arrow-right-24:](share.md)

=== ":material-play-circle: One command, $0"

    <video class="ns-video" src="../videos/one-command.mp4" poster="../videos/posters/one-command.jpg" controls muted loop playsinline preload="none"
           aria-label="OpenClaw makes a spending report from HomeBank in LibreOffice Calc once for $0.007; nightskill job save makes one command of it, and the command makes the report again with a new expense in it, for $0"></video>

    An agent did a job in two apps once, for $0.007. `nightskill job save` makes one command of it: the same report on new data,
    with no model, for $0. [One command, no model :octicons-arrow-right-24:](jobs.md)

=== ":material-video: OBS, Inkscape, Audacity"

    <video class="ns-video" src="../videos/obs.mp4" poster="../videos/posters/obs.jpg" controls muted loop playsinline preload="none"
           aria-label="Claude Haiku 5.5 sets up OBS Studio from one message: a profile, a scene collection, two scenes with titles and studio mode, 7 tool calls"></video>

    One message sets up OBS Studio: a profile, a scene collection, two scenes with their titles, studio mode. 7 tool calls,
    30 seconds, $0.002 with Claude Haiku 5.5. `nightskill install obs`
    [Inkscape and Audacity too :octicons-arrow-right-24:](examples.md#one-message-each-obs-studio-inkscape-audacity)

=== ":material-rocket: A rocket simulator"

    <video class="ns-video" src="../videos/rocket-short.mp4" poster="../videos/posters/rocket-short.jpg" controls muted loop playsinline preload="none"
           aria-label="Claude Code tunes a model rocket from 317 m to 510 m in 17 simulated flights for $0.20"></video>

    nightskill learned OpenRocket: 420 settings found, 132 proven. Claude Code with Haiku 5.5 then took a rocket from
    317 m to 510 m in simulation, with the same motor, for $0.20.

=== ":material-monitor: Desktop apps"

    <video class="ns-video" src="../videos/desktop.mp4" poster="../videos/posters/desktop.jpg" controls muted loop playsinline preload="none"
           aria-label="nightskill learn galculator --lite: the installed app is found by its name and learned on a private desktop"></video>

    `nightskill learn galculator --lite` finds the app installed on this computer by its name and runs it on a
    private desktop, so the agents never touch your screen.
    [Desktop apps without Docker :octicons-arrow-right-24:](getting-started.md#desktop-apps-without-docker)

=== ":material-gesture-tap: Teach by showing"

    <video class="ns-video" src="../videos/record.mp4" poster="../videos/posters/record.jpg" controls muted loop playsinline preload="none"
           aria-label="nightskill record: a task done once in a browser window becomes a tool"></video>

    `nightskill record URL` opens a window. Do the task once and close it: the steps become a tool, what you typed
    becomes its arguments, and its test runs like any other. [Teach by showing :octicons-arrow-right-24:](record.md)

=== ":material-autorenew: Heal"

    <video class="ns-video" src="../videos/heal.mp4" poster="../videos/posters/heal.jpg" controls muted loop playsinline preload="none"
           aria-label="nightskill heal: three tools broken by an app update are relearned"></video>

    The app renamed its controls and three tools broke. `nightskill heal todo --lite` tested every tool, relearned
    only those three and shipped them again. Schedule it nightly with `nightskill schedule`.
    [When the app changes :octicons-arrow-right-24:](outputs.md#when-the-app-changes)

=== ":material-bug-check: QA"

    <video class="ns-video" src="../videos/qa.mp4" poster="../videos/posters/qa.jpg" controls muted loop playsinline preload="none"
           aria-label="nightskill qa lists the bugs of a small shop"></video>

    `nightskill qa URL` walks a site and lists its bugs: errors on the page, failed requests, broken links and
    accessibility issues, with JUnit XML for CI. No model, no cost.
    [QA mode :octicons-arrow-right-24:](qa.md)

## Why

An agent starts from nothing every time. It reads the same files to make the same kind of release, and a computer use agent takes a
screenshot, thinks, clicks and takes another screenshot, for every step of every task, forever.

nightskill keeps the first time as code that is tested: on copies of your project, or against the real app. After that your agent does not
work it out and does not look at the screen. It calls a tool. Here in an app without an API:

```text
> Which of our customers are still leads? Mark Barbara Liskov as active.

  admin_panel_filter_customers_by_status(status="Lead")       # one MCP call
  -> [{"name": "Barbara Liskov", "email": "barbara@clu.example", "company": "CLU Systems", "city": "Boston", "status": "Lead"},
      {"name": "Hedy Lamarr", "email": "hedy@spread.example", "company": "Spread Spectrum", "city": "Vienna", "status": "Lead"},
      {"name": "Linus Torvalds", "email": "linus@kernel.example", "company": "Kernel Co", "city": "Portland", "status": "Lead"}]
  admin_panel_change_customer_status(name="Barbara Liskov", status="Active")
  -> {"messages": ["The customer 'Barbara Liskov' was changed successfully."], "rows": [...]}
```

The tools return data, not screen text: the rows of a table as records keyed by its column headers, a form as
its fields, and the confirmation the app showed, as if the app had an API.

That admin panel has no API. Neither do most of the tools people use at work: an internal back office, an old
ERP screen, a government or bank portal, a desktop program.

| | A computer use agent, every time | An agent with nightskill tools |
| --- | --- | --- |
| How it acts | screenshot, reason, click, repeat | one tool call per task |
| Model cost | paid on every task, again and again | paid once, while learning (most apps in the hub: under $0.40) |
| Reliability | depends on the model reading pixels | a tool ships only if its test passed on the real app |
| Risky buttons | found the hard way | marked dangerous while learning and never pressed |
| Works with | one agent framework | any MCP client, plus Agent Skills for Claude Code, Codex, Cursor, Gemini CLI, Copilot CLI, OpenClaw |

Compared with the other ways an agent can use an app:

| | Computer use agents | Browser agents (browser-use, Stagehand) | Playwright MCP | nightskill |
| --- | --- | --- | --- | --- |
| Apps | desktop and web | web | web | desktop and web |
| Per task | a model call for every step | a model call for every step | a model call for every step | one tool call |
| Before you rely on it | try it and see | try it and see | try it and see | every tool passed a test on the real app |
| What you keep | nothing | nothing, or a script you write | nothing | an MCP server, skills and tests in your repo |
| Sees the app through | pixels | the DOM | the accessibility snapshot | the accessibility tree, and vision when that is not enough |

Those agents fit one-off tasks. nightskill is for the apps your agents use every day.

And with the projects that give agents access to apps, as their READMEs said on 2026-12-30:

| | [CLI-Anything](https://github.com/HKUDS/CLI-Anything) | [OpenCLI](https://github.com/jackwener/OpenCLI) | [agent-desktop](https://github.com/vercel-labs/agent-desktop) | nightskill |
| --- | --- | --- | --- | --- |
| Reaches the app through | its source code | your logged-in Chrome | the accessibility tree | the accessibility tree or the DOM |
| Needs the source code | yes ("Relies on available source code") | no | no | no |
| Apps | software with source code | websites | desktop apps on macOS, Windows and Linux | web apps and Linux desktop apps; Windows and macOS are experimental |
| Your agent gets | a command line tool for the app | commands for 170+ sites, and browser control | live control of the screen | MCP tools and Agent Skills, each tested on the app |
| Who decides the steps of a task | nobody, the command is written once | nobody for a ready command, your agent for the rest | your agent, each time | nobody, the tool is written once |
| Choose it when | you have the source and want the app's real backend | the site is on their list | the task is new each time, or the app runs on Windows or macOS | you use the same app often, without an API or its source |

## Everything it can do

- **Learns any app, API or not.** Web apps, internal back offices and Linux desktop programs. There are drivers for Windows and
  macOS, [both experimental](platforms.md#what-is-proven).
  Give it a link, a name ("gimp") or a description ("a paint program").
- **Tested, not guessed.** A tool ships only when its generated test passed on the real app: a fresh copy of a desktop app, or the site itself. The
  rest are listed in the run's report with the reason.
- **One tool call instead of a screenshot loop.** Tools return data like an API would: table rows keyed by their
  column headers, form fields, the message the app showed. Choices the app offers are enums in the schema.
- **Cheap to learn.** 17 of the 23 apps in the hub cost under $0.40 each, GIMP with 108 tools $2.94. Agents read the accessibility tree, not screenshots, and every run stops at its budget.
- **Learns what you ask for.** Name the tasks with `-t`; a research agent reads about the app on the web first, so
  the explorers go straight to them ([Web research](research.md)).
- **Signed in as you.** `--account` learns Slack, WhatsApp and other apps with your account, in a separate window,
  and the driver itself refuses Send, Post and Delete while it learns ([Your own account](accounts.md)).
- **Tools that act for real.** Sending a message or posting is learned up to the last control and ships untested
  when the model is confident enough.
- **Teach by doing.** An agent does a task once, in a web or desktop app, and `nightskill teach` makes it a tested tool
  with a description, a plan and arguments ([Teach](record.md)).
- **Teach by showing.** `nightskill record` turns a task you do once into a tested tool ([Record](record.md)).
- **Safe while it learns.** It sends, posts and buys nothing, and on a site it never presses Delete. Afterwards you choose
  what never runs (`nightskill policy`), and every call is logged (`nightskill audit`) ([Safety](safety.md)).
- **Self-healing.** `nightskill heal` tests every tool and repairs the broken ones, nightly with `schedule`, and
  `diff` shows what changed.
- **A shared hub.** Apps already learned install in one command, checked against their SHA-256; share yours with
  `hub publish`.
- **Works with your agent.** Claude Code, Codex, Cursor, Gemini CLI, Copilot CLI, OpenClaw or any MCP client; export to OpenAPI,
  OpenAI or Anthropic tool schemas, a CLI or a REST server.
- **Yours to keep.** An MCP server, Agent Skills and their tests, as plain files you can read before you run them.
- **More.** Find bugs instead with `nightskill qa`, use the tools from Slack, WhatsApp or Telegram, watch runs live in the
  control room, and add a "learned by nightskill" badge to your app's README.

## What makes it work

<div class="grid cards" markdown>

-   :material-monitor-dashboard:{ .lg .middle } **Any desktop**

    ---

    Linux apps are read through AT-SPI2 and web apps through the DOM. Windows (UI Automation) and macOS (Accessibility API)
    have drivers that are experimental.

    [:octicons-arrow-right-24: Operating systems](platforms.md)

-   :material-cash-minus:{ .lg .middle } **Cheap by design**

    ---

    Agents read the accessibility tree, not screenshots. A screen is hashed by its structure and the model
    is only called for screens it has not seen. Vision is a logged fallback.

    [:octicons-arrow-right-24: Cost control](cost.md)

-   :material-brain:{ .lg .middle } **Memory that gets better**

    ---

    Background "dreaming" jobs turn what agents did into shared knowledge while they keep working, and
    rules that keep holding become ones every agent sees.

    [:octicons-arrow-right-24: Memory](memory.md)

-   :material-check-decagram:{ .lg .middle } **Verified, not guessed**

    ---

    A tool ships only when its generated test passes against the real app. Everything else
    is reported as failed, with the reason.

    [:octicons-arrow-right-24: Outputs](outputs.md)

-   :material-play-pause:{ .lg .middle } **You stay in control**

    ---

    Pause, step one action at a time, resume (even after a restart) or stop any run, from the UI or the
    command line. Each run has a hard USD budget.

    [:octicons-arrow-right-24: The control room](control-room.md)

-   :material-swap-horizontal:{ .lg .middle } **Bring any model**

    ---

    Anthropic, OpenAI, Gemini, or fully local with Ollama or vLLM, chosen per role.

    [:octicons-arrow-right-24: Model providers](models.md)

</div>

## After the tools ship

<div class="grid cards" markdown>

-   :material-shield-check:{ .lg .middle } **You are in control**

    ---

    Learning sends nothing and deletes nothing of yours. Pick what runs and what never
    runs, per app, and read the log of every call.

    [:octicons-arrow-right-24: Safety](safety.md)

-   :material-autorenew:{ .lg .middle } **Heals itself**

    ---

    When the app changes, `nightskill heal` tests every tool and repairs the broken ones. Schedule it nightly,
    and `nightskill diff` shows what changed.

    [:octicons-arrow-right-24: When the app changes](outputs.md#when-the-app-changes)

-   :material-store:{ .lg .middle } **A hub of learned apps**

    ---

    Install an app someone already learned with one command, share yours as a pull request, and your name
    goes with the tools you taught.

    [:octicons-arrow-right-24: The skill hub](coding-agents.md#the-skill-hub)

-   :material-gesture-tap:{ .lg .middle } **Teach by showing**

    ---

    Do a task once in a browser window, and it becomes a tested tool. Or describe a skill in your own words,
    built from the tools the app already has.

    [:octicons-arrow-right-24: Teach by showing](record.md)

-   :material-bug-check:{ .lg .middle } **QA mode**

    ---

    The same explorers, looking for bugs: console errors, broken links, failed requests and accessibility
    issues, with a JUnit file for CI.

    [:octicons-arrow-right-24: QA mode](qa.md)

-   :material-export:{ .lg .middle } **Not only MCP**

    ---

    Export the tools to OpenAPI, OpenAI or Anthropic tool schemas, a Python module, a CLI or a REST server,
    with the same policy.

    [:octicons-arrow-right-24: Export to other formats](export.md)

-   :material-cellphone-message:{ .lg .middle } **From your phone**

    ---

    Say what you want in Slack, WhatsApp or Telegram, and the learned tools do it.

    [:octicons-arrow-right-24: Slack, WhatsApp and Telegram](chat.md)

-   :material-check-circle-outline:{ .lg .middle } **Show it off**

    ---

    Every learned app gets a "learned by nightskill" badge for its README, with the number of tools.

    [:octicons-arrow-right-24: The badge](cli.md#the-learned-by-nightskill-badge)

-   :material-console:{ .lg .middle } **Easy from the first command**

    ---

    `nightskill init` sets up the model and the browser, `learn --connect claude` ends with the tools in your
    agent, and every error says what happened and what to do next.

    [:octicons-arrow-right-24: Command line](cli.md)

</div>

## Real runs, real numbers

Each row is a real run, straight from its `report.md` (LibreOffice Writer: four runs, with the cost of the last one). The explorers ran on Claude
Haiku and the code generator on Claude Sonnet, as they still do when a whole app is learned.

| App | What it is | Screens mapped | Actions seen (dangerous) | Verified tools | Cost of the run |
| --- | --- | ---: | ---: | ---: | ---: |
| [Acme CRM](https://github.com/melih-unsal/nightskill/blob/main/outputs/admin-panel/report.md) | internal admin panel, no API | 33 | 187 (12) | **9** | $1.29 |
| [EspoCRM](https://github.com/melih-unsal/nightskill/blob/main/outputs/espocrm/report.md) | open source CRM, real web app with a login | 67 | 181 (13) | **12** | $0.30 |
| [HomeBank](https://github.com/melih-unsal/nightskill/blob/main/outputs/homebank/report.md) | personal finance desktop app | 50 | 165 (2) | **12** | $0.23 |
| [LibreOffice Writer](https://github.com/melih-unsal/nightskill/blob/main/outputs/libreoffice-writer/report.md) | large Linux desktop app, four runs | 511 | 1589 (5) | **32** | $0.49 |
| [regex101.com](https://github.com/melih-unsal/nightskill/blob/main/outputs/regex101/report.md) | public web app | 94 | 482 (205) | 3 | $0.23 |
| [Galculator](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/report.md) | Linux desktop calculator | 31 | 144 (2) | 12 | $0.16 |

[More about these runs, with a web app video :octicons-arrow-right-24:](examples.md)

[Where every number comes from :octicons-arrow-right-24:](numbers.md)

## Three commands

```bash
uv tool install "nightskill[lite]"
nightskill init                                            # pick a model provider, check the key
nightskill learn https://your.app --lite --connect claude  # learn, test, install into Claude Code
nightskill learn slack --lite                              # or a name: the web app, or the app on this computer
```

A desktop app installed on your Linux computer is learned on a private desktop, without Docker. The full control
room runs with `docker compose up`; the quick start has both.

[Read the quick start :octicons-arrow-right-24:](getting-started.md){ .md-button .md-button--primary }
