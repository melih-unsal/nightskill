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

<video class="ns-video" src="demo-crm.mp4" autoplay muted loop playsinline preload="metadata"
       aria-label="nightskill learning an admin panel with no API: agents explore it in sandbox browsers, generate and test an MCP server, then Claude Code uses the tools"></video>
<span class="ns-caption">A real run on an admin panel with no API, sped up: 9 tested MCP tools for $0.46, then Claude Code uses them.</span>

<div class="ns-stats">
  <div><b>11</b><span>apps learned in the real runs table</span></div>
  <div><b>71</b><span>verified tools across those runs</span></div>
  <div><b>$0.06 to $0.71</b><span>model cost of one learning run</span></div>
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

## Real runs, real numbers

Each row is one real run on the small model tier, straight from the run's `report.md`.

| App | Kind | Screens mapped | Actions seen (dangerous) | Verified tools | Cost of the run |
| --- | --- | ---: | ---: | ---: | ---: |
| [EspoCRM](https://github.com/melih-unsal/nightskill/blob/main/outputs/espocrm/report.md) | real web app with a login | 67 | 181 (13) | 12 | $0.30 |
| [Galculator](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/report.md) | Linux desktop | 15 | 69 (16) | 5 | $0.034 |
| [Mousepad](https://github.com/melih-unsal/nightskill/blob/main/outputs/texteditor/report.md) | Linux desktop | 77 | 284 (43) | 5 | $0.026 |
| [Todo](https://github.com/melih-unsal/nightskill/blob/main/outputs/todo/report.md) | web app | 14 | 103 (35) | 5 | $0.047 |
| [LibreOffice Calc](https://github.com/melih-unsal/nightskill/blob/main/outputs/libreoffice-calc/report.md) | large Linux desktop app | 58 | 277 (86) | 4 | $0.060 |
| [regex101.com](https://github.com/melih-unsal/nightskill/blob/main/outputs/regex101/report.md) | public web app | 94 | 482 (205) | 3 | $0.227 |

[More about these runs, with a web app video :octicons-arrow-right-24:](examples.md)

## Three commands

```bash
git clone https://github.com/melih-unsal/nightskill.git && cd nightskill
cp .env.example .env        # add one key, for example ANTHROPIC_API_KEY=...
docker compose up           # then open http://localhost:5173 and type the app to learn
```

[Read the quick start :octicons-arrow-right-24:](getting-started.md){ .md-button .md-button--primary }
