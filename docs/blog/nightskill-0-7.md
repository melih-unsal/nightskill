---
description: "What is new in nightskill 0.7: learn web and desktop apps without Docker, teach a tool by showing it once, approvals for risky tools, self-healing tools, QA mode, export, Slack and WhatsApp, and the skill hub."
---

# nightskill 0.7: no Docker, desktop apps, record, approvals, heal and QA

nightskill turns an app, even one with no API, into tested MCP tools and Agent Skills for your coding agent. 0.7 is
about everything around that: getting started in one command, teaching it what you need, keeping the tools safe,
and keeping them working when the app changes. Every video here is a real run, recorded for this release and sped
up where the agents work.

<video class="ns-video" src="../../videos/nightskill-0.7.mp4" poster="../../videos/posters/nightskill-0.7.jpg" controls muted playsinline preload="none"
       aria-label="The 2.5 minute tour of nightskill 0.7: learn without Docker, desktop apps, record, Claude Code with approvals, heal and QA"></video>

## Learn an app without Docker

```bash
pip install "nightskill[lite]"
nightskill init                                  # pick a model provider, check the key, install the browser
nightskill learn todo --lite --connect claude    # learn, test, install into Claude Code
```

Lite mode runs the whole thing in one process: an embedded Postgres with pgvector, an in-memory Redis, the API and
one sandbox slot. `--connect claude` (or `codex`, `gemini`, `copilot`, `all`) ends the run with the verified skills
in your agent and its MCP server registered, after you say yes. On the todo app: 8 verified tools in 3.8 minutes
for $0.08.

<video class="ns-video" src="../../videos/learn.mp4" poster="../../videos/posters/learn.jpg" controls muted loop playsinline preload="none"
       aria-label="nightskill learn todo --lite --connect claude"></video>

The progress bar shows the cost as it grows, and an error says what happened and what to do next.
`nightskill doctor --fix` repairs the browser, the folders and the settings after asking.

## Apps by their name, desktop apps included

A link works, and so does a name. nightskill looks in two places: the apps installed on this computer (Linux menu
entries, snap and flatpak, `/Applications` on a Mac) and the web. When it is not sure, it asks "did you mean ...?".

On Linux, a desktop app is learned on a **private desktop**: its own virtual screen, home folder and accessibility
bus. The agents click and type there, never on your screen. On Galculator: 12 verified tools for $0.27.

<video class="ns-video" src="../../videos/desktop.mp4" poster="../../videos/posters/desktop.jpg" controls muted loop playsinline preload="none"
       aria-label="nightskill learn galculator --lite on a private desktop"></video>

[Desktop apps without Docker](../getting-started.md#desktop-apps-without-docker)

## Teach by showing

When you already know the task you want, show it once:

```bash
nightskill record http://localhost:3000 --name add-done --describe "Add a task that is already done"
```

A window opens. Do the task and close the window. Every click, typed text and choice becomes a step; what you typed
becomes the tool's arguments, and a control named after it ("Mark Pay rent as done") follows the argument.

<video class="ns-video" src="../../videos/record.mp4" poster="../../videos/posters/record.jpg" controls muted loop playsinline preload="none"
       aria-label="nightskill record"></video>

You can also describe a skill in words, built from the tools the app already has. [Teach by showing](../record.md)

## Approvals for risky tools

An agent with a delete tool can delete the wrong thing. Every generated server now checks each call against a
policy. Tools that delete or overwrite data wait for you:

<video class="ns-video" src="../../videos/claude.mp4" poster="../../videos/posters/claude.jpg" controls muted loop playsinline preload="none"
       aria-label="Claude Code with an approval before a delete"></video>

`nightskill approve ID` lets that one call through, `nightskill policy APP` sets what runs, what asks and what never
runs, and `nightskill audit APP` lists every call. [Safety and approvals](../safety.md)

## Tools that heal

A tool clicks the app's own controls, so an update that renames one breaks it. `nightskill heal` runs every tool's
test on the app and relearns only the ones that broke. In the video the app renamed its controls, three tools
broke, and heal shipped them again for $0.03.

<video class="ns-video" src="../../videos/heal.mp4" poster="../../videos/posters/heal.jpg" controls muted loop playsinline preload="none"
       aria-label="nightskill heal"></video>

```bash
nightskill schedule todo --at 03:00 --lite    # every night
nightskill diff todo                          # what the last repair changed
```

[When the app changes](../outputs.md#when-the-app-changes)

## QA mode

The same browser, looking for bugs instead of tools. `nightskill qa URL` walks the site, clicks what is safe to click
and reports errors on the page, failed requests, broken links and accessibility issues, as Markdown, JSON and JUnit
XML for CI. It needs no model and costs nothing.

<video class="ns-video" src="../../videos/qa.mp4" poster="../../videos/posters/qa.jpg" controls muted loop playsinline preload="none"
       aria-label="nightskill qa"></video>

[QA mode](../qa.md)

## And more

- **The skill hub:** `nightskill hub search`, `nightskill install APP` and `nightskill hub publish APP`. Files are
  checked against their SHA-256, a shared app is checked for keys and saved sessions before it leaves your machine,
  tools taught by two people are combined, and your GitHub name goes with the tools you shared.
  [The skill hub](../coding-agents.md#the-skill-hub)
- **Export:** OpenAPI, OpenAI or Anthropic tool schemas, a Python module, a CLI or a REST server, with the same
  approvals. [Export](../export.md)
- **Slack and WhatsApp:** start runs, hear when they finish and approve tool calls from your phone.
  [Slack and WhatsApp](../chat.md)
- **Simple tool names:** `todo_add_task`, not a path through the app's menus, with a description an agent can act on.
- **A badge:** `nightskill badge APP` writes a "learned by nightskill" badge for the app's README.

## Try it

```bash
pip install "nightskill[lite]"
nightskill init
nightskill learn https://your.app --lite --connect claude
```

No key yet? `pip install "nightskill[demo]" && nightskill demo` gives Claude Code tested tools for an example admin
panel. The code is on [GitHub](https://github.com/melih-unsal/nightskill), Apache 2.0.
