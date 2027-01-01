---
description: "Answers about nightskill, the agent that turns any desktop or web app into an MCP server and Agent Skills - cost, safety, supported systems and models."
---

# FAQ

## What is nightskill?

A copilot for [Claude Code](copilot.md): it works in the background, learns from your sessions and makes the next ones need fewer tokens. A job that comes back
becomes [one call](jobs.md).

It is also an open source agent that learns how to use an app by exploring it in a sandbox, then writes what it learned
as code: a FastMCP server with tools such as `calculator_add`, Agent Skills (`SKILL.md`) that explain them, and
the tests that proved them on the real app. Your coding agent then calls a tool instead of clicking through
screenshots.

## How do I make an MCP server for an app that has no API?

Point nightskill at the app ("LibreOffice Calc", "a paint program" or a link to a web app) and start a run.
The agents drive the app through its accessibility tree, and the generator writes an MCP server with only the
tools whose tests passed. See [Quick start](getting-started.md) and [Outputs](outputs.md).

## How is this different from a computer use agent?

A computer use agent looks at the screen on every step of every task. nightskill explores the app once,
through its screen, and ships tested tools, so later tasks are one tool call with no screenshots and no model cost for
the clicking. See the comparison on the [home page](developers.md#why).

## How much does a run cost?

Of the 23 apps in the hub, 17 cost under $0.40 each to learn. Large ones cost more: GIMP, with 108 tools, took 2 h 16 min
and $2.94 ([real runs](examples.md), [where the numbers come from](numbers.md)).
Every run has a hard USD budget (default `0.50`), and a global cap guards all runs. Local models cost nothing.
See [Cost and observability](cost.md).

## Which apps and systems are supported?

Linux desktop apps (AT-SPI2) and web apps (the DOM). There are drivers for Windows (UI Automation) and macOS
(Accessibility API) too, which are [experimental](platforms.md#what-is-proven). A vision model is the fallback for screens without a useful accessibility tree, such as a canvas. See
[Operating systems](platforms.md).

## Do I need Docker?

No, for a web app or a desktop app installed on your Linux computer: `nightskill learn NAME --lite` runs
everything in one process, and a desktop app runs on a private desktop, not on your screen
([Try it without Docker](getting-started.md#try-it-without-docker)). Docker gives you the control room with
Langfuse and Grafana, and the ready made Linux desktop with the example apps.

## Does it get past CAPTCHAs and bot checks?

Mostly, on ordinary sites. A vision model reads text CAPTCHAs and picks the tiles of image puzzles, "I am not a
robot" boxes are ticked like a person, and checks that pass by themselves are waited for. Of 20 pictures
of our own CAPTCHA lab, Claude Haiku 5.5 read 19 right on the first try, for $0.0014 together. Image puzzles
are another matter: on a "hard" reCAPTCHA, from a headless browser on a cloud IP, the model picked the right tiles
and reCAPTCHA still refused every round, because it did not trust the browser.

## Will it trigger the risk controls of a bank or a similar site?

It depends on how much the site trusts the browser; it was not tested on a bank. Such sites score the device and
its history, the IP, the browser's TLS fingerprint, how the mouse moves and how many sessions use an account at
once, far more than a CAPTCHA. A fresh sandbox browser and several agents in parallel lower that score; the browser
a site already knows raises it. nightskill fakes neither the device nor the network. It moves the mouse the way a
person does where a site watches it (`NIGHTSKILL_HUMAN_MOUSE=auto`, the default), and it can use the real thing for the rest: your own Chrome with your
logins (`NIGHTSKILL_BROWSER_CDP_URL`), your login carried into the sandbox browser (`nightskill session export`), a profile kept from run to run (`NIGHTSKILL_BROWSER_PROFILE_DIR`), a window
instead of a headless browser (`--show-browser`), and your own IP when it runs on your computer. On a hard
reCAPTCHA, a windowed browser passed 4 of 4 runs where the headless one passed none. For such a site you can also list it in
`NIGHTSKILL_CAPTCHA_DENY`, run one agent (`NIGHTSKILL_MAX_PARALLEL_AGENTS=1`), keep the exploration read only,
and prefer the site's own API (open banking) where there is one.

## Is it safe to let agents click around?

Agents run in a sandbox desktop. Actions that end the session, act outside the sandbox (send, buy, pay,
print) or wipe everything at once are marked dangerous and never executed; links that leave a web app are
never followed. The app finder installs nothing without your yes.

With the Docker stack, or `nightskill learn APP --sandbox`, the app runs in a container that sees none of your
files. Plain `--lite` runs a desktop app on a private desktop on your computer: off your screen, but as you, with
your files. You can pause, step or stop a run at any time.

The generated tools do what you ask your agent for, also when that is a message or a delete, and every call is logged. `nightskill policy APP` sets what never runs. See
[Safety](safety.md).

## Which models does it use?

Any of Anthropic, OpenAI and Google Gemini, or local models through Ollama or vLLM, chosen per role. The
shipped profile uses the small Anthropic tier for the tasks you ask for (`teach`, `learn -t`) and for exploring. When a
whole app is learned, the medium tier writes the tools. See [Model providers](models.md) and
[Local models](local-models.md).

## Which coding agents can use the result?

Any MCP client can call the server. The skills install into Claude Code, OpenAI Codex, Cursor, Gemini CLI and GitHub
Copilot CLI, and into OpenClaw, with one command. See [Use with coding agents](coding-agents.md).

## What happens when a tool does not work?

It does not ship. The report lists every tool that failed with the reason (for example the value it read
instead of the expected one), and the orchestrator plans a repair round for tools whose tests failed.

A tool that worked can break later, when the app changes. `nightskill heal APP` tests every tool on the app as it
is now and repairs the broken ones; `nightskill schedule APP --at 03:00` does it every night, and
`nightskill diff APP` shows what changed. See [When the app changes](outputs.md#when-the-app-changes).

## Can I use the tools without MCP?

Yes. `nightskill export APP` writes them as an OpenAPI document, OpenAI or Anthropic tool schemas, a Python module,
a command line program or a small REST server. See [Export to other formats](export.md).

## Can I teach it a task myself?

Yes. `nightskill teach APP "TASK"` lets an agent do it once, in a web or desktop app, and makes a tested tool of it.
`nightskill record URL --name TAG` opens a browser window: do the task once, close the window, and it becomes a tool
with a test, like the learned ones. `nightskill describe` turns a few sentences into a skill. See
[Teach by showing](record.md).

## Can I use it from my phone?

Yes, from Slack, WhatsApp or Telegram: `nightskill chat serve` does what you write with the learned tools, starts
runs and tells you when they finish. See [Slack, WhatsApp and Telegram](chat.md).

## Lite mode stops with "server closed the connection unexpectedly"

That was pixeltable-pgserver 0.7.2, the embedded Postgres of lite mode: its pgvector was built with AVX-512
instructions, so Postgres crashed at `CREATE EXTENSION vector` on CPUs without AVX-512 (most desktop and laptop
CPUs). nightskill 0.7.5 skips that version; `pip install -U "nightskill[lite]"` replaces it. When a pgvector cannot
run on your computer, lite mode now stops before the run with what to do.

As root, the embedded Postgres runs as the user `pgserver`, so nightskill and its data must be in folders other
users can enter (not under `/root`); lite mode checks that first too.

## Is it free?

Yes. nightskill is open source under the Apache License 2.0. You pay only your model provider, or nothing
with local models.
