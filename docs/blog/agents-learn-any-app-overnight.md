# Your Agents Can Learn Any App Overnight, Even the Ones With No API

## nightskill turns a desktop or web app into tested MCP tools while you sleep. The next morning, Claude Code stops looking at the screen and starts calling functions.

![nightskill: your agents learn any app overnight](https://raw.githubusercontent.com/melih-unsal/nightskill/main/docs/blog/cover.jpg)

Most of the software people use at work has no API. The internal admin panel someone built in 2017. The ERP screen nobody wants to touch. The bank portal, the government form, the desktop program that only runs on one machine in the office.

Today, if you want an AI agent to use that kind of software, you reach for a computer use agent. It takes a screenshot, thinks, clicks, takes another screenshot, thinks again. For every step of every task. Forever. It is slow, it is expensive, and it rediscovers the same buttons every single time.

![A computer use agent versus an agent with nightskill tools](https://raw.githubusercontent.com/melih-unsal/nightskill/main/docs/blog/compare.jpg)
*The same task, two ways.*

I kept asking myself a simple question: why does the agent have to learn the app again on every task? A human learns an app once. After that, they just use it.

So I built **nightskill**, an open source project that does the learning once, overnight, and writes the result down as code.

## What it does

You point nightskill at an app: a Linux, Windows or macOS desktop app, or a web app. A small team of agents explores it in a sandbox. They map the screens, try the controls, remember what works and mark what is dangerous (Delete, Log out, Send) so it is never pressed.

Then a code generator turns that knowledge into:

- an **MCP server** you can plug into Claude Code, Codex, Gemini CLI, Copilot CLI or any MCP client,
- one **Agent Skill** per tool, which explains the tool to your coding agent,
- and a **test** for every tool.

The important part is the test. A tool ships only if its generated test passed against a fresh copy of the real app, twice in a row. At the end of the run, nightskill also starts Claude Code with the new MCP server, gives it a real task, and checks that it can answer using the tools alone.

You can watch the whole thing live in a control room, pause it, step through it, or raise its budget.

![nightskill learning the Acme CRM, then Claude Code using the tools](https://raw.githubusercontent.com/melih-unsal/nightskill/main/docs/demo-crm.gif)
*One real run, sped up: agents explore an admin panel in two sandbox browsers, nightskill generates and tests the MCP server, then Claude Code uses it.*

## A real example: an admin panel with no API

The repository ships with a small example app, Acme CRM: a Django admin with customers and orders. No REST endpoints, no GraphQL, nothing. Just pages and forms, like most internal tools.

In one recorded run, two explorer agents mapped the CRM in two sandbox browsers, and nightskill generated 9 verified tools for $0.46 of model cost.

The next morning, I asked Claude Code:

> Which of our customers are still leads? Mark Barbara Liskov as active.

Claude did not take a single screenshot. It made two tool calls:

![Claude Code calling two nightskill tools that return JSON](https://raw.githubusercontent.com/melih-unsal/nightskill/main/docs/blog/json.jpg)

```text
admin_panel_filter_customers_by_status(status="Lead")
-> [{"name": "Barbara Liskov", "email": "barbara@clu.example", "company": "CLU Systems", "city": "Boston", "status": "Lead"},
    {"name": "Hedy Lamarr", "email": "hedy@spread.example", "company": "Spread Spectrum", "city": "Vienna", "status": "Lead"},
    {"name": "Linus Torvalds", "email": "linus@kernel.example", "company": "Kernel Co", "city": "Portland", "status": "Lead"}]

admin_panel_change_customer_status(name="Barbara Liskov", status="Active")
-> {"messages": ["The customer 'Barbara Liskov' was changed successfully."], "rows": [...]}
```

Look at what comes back. Not a blob of page text with the header, the menu and the logout link mixed in, but records: the rows of a table keyed by its column headers, a form as its fields, and the confirmation message the app showed. From the agent's point of view, the admin panel now has an API. Nobody had to write it.

## How it works, briefly

![How nightskill works: explore, remember, generate, verify](https://raw.githubusercontent.com/melih-unsal/nightskill/main/docs/blog/pipeline.jpg)

**Exploration.** Explorer agents (Claude Haiku in my runs) read the app through its accessibility tree on the desktop (AT-SPI on Linux, UI Automation on Windows, the Accessibility API on macOS) or through the DOM on the web. Vision is only a fallback. Reading structure instead of pixels is what keeps the cost in cents.

**Memory.** What the agents learn goes into layered memory: raw observations, consolidated facts, and finally knowledge that was confirmed more than once. Code is only generated from confident knowledge, so one lucky click does not become a tool.

**Generation.** The code generator (Claude Sonnet) never writes Python. It writes a small, validated JSON spec for each tool: click this, type that, read the result from there. Templates turn the specs into the MCP server, the skills and the tests. That makes the output boring in the best way: readable, reviewable, and the same shape for every app.

**Verification.** Every tool gets a test that runs against a fresh instance of the app. A test that would pass whatever the tool did (expecting text that is always on screen, for example) is rejected before it runs. Tools that fail are sent back to the generator with the failure, and the ones that still fail are listed in the report instead of shipped.

## Real runs, real numbers

These are real runs, straight from each run's report:

![Real runs, real numbers](https://raw.githubusercontent.com/melih-unsal/nightskill/main/docs/blog/numbers.jpg)

- **Acme CRM** (internal admin panel, no API): 9 verified tools, $0.46
- **LibreOffice Writer** (large Linux desktop app): 6 verified tools, $0.71
- **LibreOffice Calc** (large Linux desktop app): 4 verified tools, $0.06
- **Mousepad** (Linux text editor): 8 verified tools, $0.13
- **regex101.com** (public web app): 3 verified tools, $0.23
- **Galculator** (Linux calculator): 12 verified tools, $0.16
- **Todo** (small web app): 6 verified tools, $0.07

The full outputs, including the generated code and tests, are in the repository, so you can read exactly what you would be installing.

## Try it in one minute

You do not need to run a learning session to see the result. Apps that were already learned live in a skill hub, and the CRM example runs on your machine with one command. No clone, no Docker, no API key:

```bash
pip install "nightskill[demo]"
nightskill demo
```

That starts the Acme CRM, a local Chromium that the tools drive, installs the CRM's Agent Skills and registers its MCP server with Claude Code. Then, in another terminal:

```bash
claude "Which Acme CRM customers are leads? Make Linus Torvalds active."
```

To learn a web app of your own, without Docker:

```bash
pip install "nightskill[lite]"
nightskill learn https://your.internal.tool --lite --budget 0.5
```

Desktop apps run in a sandbox desktop with `docker compose up`, or on your own Windows or Mac machine through `nightskill daemon`.

![nightskill learning Mousepad through its accessibility tree](https://raw.githubusercontent.com/melih-unsal/nightskill/main/docs/demo.gif)
*The same thing on a desktop app: nightskill learning Mousepad, a Linux text editor, through its accessibility tree.*

## What does not work yet

Honesty section. Apps on GTK2 (GIMP 2.10, for example) do not report open menus to the accessibility API, so the agents cannot see them. Apps that draw everything on a canvas are hard, because there is no structure to read. And a learned tool is only as stable as the screen it was learned on: if the app changes a lot, you learn it again (which is the cheap part).

## Why I think this matters

Computer use is a great fallback, but it is the wrong default. Paying a model to rediscover the same "Save" button thousands of times is not intelligence, it is waste. The better pattern is the one people already use: learn the app once, then use what you learned.

nightskill is open source under Apache 2.0. If you have an app that has no API and you wish it had one, I would love to hear how it goes, and pull requests that add new apps to the hub are very welcome.

GitHub: https://github.com/melih-unsal/nightskill
Docs: https://melih-unsal.github.io/nightskill/
PyPI: https://pypi.org/project/nightskill/
