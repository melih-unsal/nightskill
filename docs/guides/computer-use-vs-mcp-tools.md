---
title: "Computer use vs MCP tools: the same job in the same apps, measured"
description: "One message, two desktop apps, three runs each. An agent that looks at the screen needed $0.055 and 51 calls, the same agent with tools for the apps $0.005 and 11 calls. When each is the right choice."
image: guides/img/openclaw-both.jpg
date: 2026-12-25
---

# Computer use vs MCP tools: which one, and what does it cost?

**Short answer.** If the app has an API or an MCP server, use that. For an app without one, computer use works at once and costs more per run: in our test $0.055 and 51 calls, against $0.005 and 11 calls for the same agent with tools made for the two apps. Both got the result right in three of three runs. Computer use is
the right choice for something you do once.

<video class="ns-video" src="../../videos/openclaw.mp4" poster="../../videos/posters/openclaw.jpg" controls muted loop playsinline preload="none"
       aria-label="The same message to one agent with computer use and one with tools for the two apps, side by side"></video>

## What the two mean

| | Computer use | Tools |
| --- | --- | --- |
| What the agent sees | a picture of the screen | a list of functions with descriptions |
| What it does | clicks at x, y, then looks again | calls `export_pdf(path="report.pdf")` |
| Needs preparation | no | yes, somebody has to make the tools |
| Works with | everything that has a window | what the tools were made for |

A browser agent with Playwright MCP is between them: it reads the page as text and clicks by name. [What that costs](browser-agent-cost.md).

## Test 1: a report from two apps

"Look up in HomeBank what I spent per category, make a spreadsheet with a chart of it in LibreOffice Calc and save it as a one page PDF. Do it in the two apps, not with scripts or by reading their files."

<figure class="ns-fig" markdown>
![Bar chart: computer use $0.055, app tools $0.005](img/openclaw-cost.png)
</figure>

| OpenClaw with Claude Haiku 5.5, median of 3 runs | Computer use | Tools for the two apps |
| --- | ---: | ---: |
| Model cost | $0.055 | $0.005 |
| Time | 2:09 | 1:28 |
| Tool calls | 51 | 11 |
| Right PDF | 3 of 3 | 3 of 3 |

The tools did not come from nowhere. Making them cost $0.29 once for the two apps, so they paid off after six reports.

## Test 2: painting in GIMP

"Paint The Starry Night" is a job where nothing is exact and a picture of the screen should help.

<figure class="ns-fig" markdown>
![GIMP twice: left painted with computer use, right with tools, both a night sky with a hill and a tree](img/gimp-race.jpg)
<figcaption>Left: screenshots, clicks and drags. Right: tools for GIMP. The left one is done, the right one is still working.</figcaption>
</figure>

| Claude Code with Haiku 5.5, median of 3 runs | Computer use | Tools for GIMP |
| --- | ---: | ---: |
| Time | **2:21** | 5:05 |
| Model cost | $0.027 | **$0.011** |
| Tool calls | 218 | **38** |
| Score of a judge model | 3 of 10 | 5 of 10 |

Here computer use was more than twice as fast. A drag of the mouse takes no time, while a tool opens a menu, waits, and checks its result. Neither painting is good.

## So which one?

- **Once, or never the same twice:** computer use. Do not build anything.
- **Every week, always the same app:** tools. Each run is cheaper, and a tool can say "saved, 1 page", while a screenshot has to be read.
- **Always the same steps:** neither. [Save the steps and run them without a model](run-agent-task-without-llm.md).
- **The app has an API:** the API, always.

## Questions

### Is computer use reliable?

In these tests it was right each time. Two dangers remain: a window that comes to the front between the picture and the click, and small text. On a screen that somebody uses at the same time it is a bad idea: [give it a screen of its own](run-gui-app-without-screen.md).

### Why is it more expensive?

Each click needs a look before and a look after, and the pictures stay in the conversation. When that passes 100,000 tokens, the price per token of Claude Haiku 5.5 goes up five times. One trial run that we did not count cost $0.295 because of that.

### Where do I get tools for an app that has none?

Search for an MCP server for it first. GIMP, Blender, LibreOffice and many others have one, made by volunteers. Else write one with a few functions for what you need ([an example for a web app](mcp-server-for-app-without-api.md)), or let a program learn the app.

## Who measured this

We did, and we make one of the two sides: the tools in both tests were learned by [nightskill](../developers.md), our open source project. So we publish the message, the three runs of each and what went wrong [in the list of real runs](../examples.md#one-message-two-apps-openclaw), and the GIMP test is a script in the repository (`scripts/bench/gimp.py`).

## Read next

- [OpenClaw with desktop apps](openclaw-desktop-apps.md): set up both ways in OpenClaw.
- [Automate a desktop app that has no API](automate-desktop-app-without-api.md): make tools for a desktop app.
- [What MCP tool definitions cost](mcp-tool-definitions-cost.md): what many tools cost in return.
