---
title: nightskill
description: >-
  Open source agent that learns any desktop or web app overnight in a sandbox, then writes verified Agent
  Skills and an MCP server your coding agents can call. Linux, Windows, macOS and web apps; cents per app.
hide:
  - navigation
  - toc
---

<div class="ns-hero" markdown>

![nightskill: your agents learn any app overnight, while you sleep](banner.svg){ .ns-banner }

# Turn any app into verified MCP tools and Agent Skills

<p class="ns-lead">Point nightskill at a desktop app on <b>Linux, Windows or macOS</b>, or at a web app. A team of
agents explores it in a sandbox, remembers what works, and turns that knowledge into <b>verified Agent
Skills</b> and a ready to use <b>MCP server</b> for Claude Code, Codex, Gemini CLI, Copilot CLI or any MCP
client.</p>

[Get started :material-rocket-launch:](getting-started.md){ .md-button .md-button--primary }
[See real runs](examples.md){ .md-button }
[GitHub :fontawesome-brands-github:](https://github.com/melih-unsal/nightskill){ .md-button }

</div>

<video class="ns-video" src="videos/nightskill-0.7.mp4" autoplay muted loop playsinline preload="metadata"
       aria-label="Real runs of nightskill 0.7, sped up: it learns a todo web app and the Galculator desktop app without Docker, records a tool, Claude Code uses the tools with an approval before a delete, heal repairs three tools and qa lists the bugs of a shop"></video>
<span class="ns-caption">Real runs, sped up: learn a web app and a desktop app without Docker, record a tool, use it from Claude Code with approvals, heal it, and sweep a site for bugs. The admin panel run is on <a href="examples/">Real runs</a>.</span>

<div class="ns-stats">
  <div><b>13</b><span>apps in the hub, ready to install</span></div>
  <div><b>115</b><span>verified tools across those apps</span></div>
  <div><b>under $0.40</b><span>to learn 11 of those 13 apps</span></div>
  <div><b>4</b><span>desktops: Linux, Windows, macOS, web</span></div>
</div>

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
ERP screen, a government or bank portal, a desktop program.

| | A computer use agent, every time | An agent with nightskill tools |
| --- | --- | --- |
| How it acts | screenshot, reason, click, repeat | one tool call per task |
| Model cost | paid on every task, again and again | paid once, while learning (cents per app) |
| Reliability | depends on the model reading pixels | a tool ships only if its test passed on the real app |
| Risky buttons | found the hard way | marked dangerous while learning and never pressed |
| Works with | one agent framework | any MCP client, plus Agent Skills for Claude Code, Codex, Gemini CLI, Copilot CLI |

## What makes it work

<div class="grid cards" markdown>

-   :material-monitor-dashboard:{ .lg .middle } **Any desktop**

    ---

    Linux, Windows and macOS apps are read through each system's own accessibility API (AT-SPI2, UI
    Automation, the macOS Accessibility API), web apps through the browser's.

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

    A tool ships only when its generated test passes against a fresh instance of the app. Everything else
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

-   :material-shield-check:{ .lg .middle } **Safe by default**

    ---

    Tools that delete or overwrite data wait for your approval. Pick what runs, what asks and what never
    runs, per app, and read the log of every call.

    [:octicons-arrow-right-24: Safety and approvals](safety.md)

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
    with the same approvals.

    [:octicons-arrow-right-24: Export to other formats](export.md)

-   :material-cellphone-message:{ .lg .middle } **From your phone**

    ---

    Start runs, hear when they finish and approve tool calls from Slack or WhatsApp.

    [:octicons-arrow-right-24: Slack and WhatsApp](chat.md)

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

Each row is a real run (LibreOffice Writer: four), straight from its `report.md`. The explorers ran on Claude
Haiku and the code generator on Claude Sonnet.

| App | What it is | Screens mapped | Actions seen (dangerous) | Verified tools | Cost of the run |
| --- | --- | ---: | ---: | ---: | ---: |
| [Acme CRM](https://github.com/melih-unsal/nightskill/blob/main/outputs/admin-panel/report.md) | internal admin panel, no API | 33 | 187 (12) | **9** | $1.29 |
| [EspoCRM](https://github.com/melih-unsal/nightskill/blob/main/outputs/espocrm/report.md) | open source CRM, real web app with a login | 67 | 181 (13) | **12** | $0.30 |
| [HomeBank](https://github.com/melih-unsal/nightskill/blob/main/outputs/homebank/report.md) | personal finance desktop app | 50 | 165 (2) | **12** | $0.23 |
| [LibreOffice Writer](https://github.com/melih-unsal/nightskill/blob/main/outputs/libreoffice-writer/report.md) | large Linux desktop app, four runs | 511 | 1589 (5) | **32** | $2.69 |
| [regex101.com](https://github.com/melih-unsal/nightskill/blob/main/outputs/regex101/report.md) | public web app | 94 | 482 (205) | 3 | $0.23 |
| [Galculator](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/report.md) | Linux desktop calculator | 31 | 144 (2) | 12 | $0.16 |

[More about these runs, with a web app video :octicons-arrow-right-24:](examples.md)

## Three commands

```bash
pip install "nightskill[lite]"
nightskill init                                            # pick a model provider, check the key
nightskill learn https://your.app --lite --connect claude  # learn, test, install into Claude Code
nightskill learn slack --lite                              # or a name: the web app, or the app on this computer
```

A desktop app installed on your Linux computer is learned on a private desktop, without Docker. The full control
room runs with `docker compose up`; the quick start has both.

[Read the quick start :octicons-arrow-right-24:](getting-started.md){ .md-button .md-button--primary }
