---
description: "Real nightskill runs on an admin panel with no API, LibreOffice Writer and Calc, Mousepad, regex101.com, Galculator and a todo web app, with their cost, verified tools and full outputs."
---

# Real runs, real numbers

Each row is one real run, straight from the run's `report.md`: the agents that explore run on Claude Haiku,
the code generator on Claude Sonnet. Each run ended with a real end to end check in Claude Code (all passed but AbiWord, see below; the regex101 and Calc runs are older and had no check). The full outputs are in the repository's
[`outputs/`](https://github.com/melih-unsal/nightskill/tree/main/outputs) folder, so you can read the
generated code before installing anything.

| App | What it is | Screens mapped | Actions seen (dangerous) | Verified tools | Cost of the run |
| --- | --- | ---: | ---: | ---: | ---: |
| [Acme CRM](https://github.com/melih-unsal/nightskill/blob/main/outputs/admin-panel/report.md) | internal admin panel, no API | 33 | 187 (12) | **9** | $1.29 |
| [EspoCRM](https://github.com/melih-unsal/nightskill/blob/main/outputs/espocrm/report.md) | open source CRM, real web app with a login | 67 | 181 (13) | **12** | $0.30 |
| [osTicket](https://github.com/melih-unsal/nightskill/blob/main/outputs/osticket/report.md) | open source help desk, staff panel with a login | 95 | 339 (65) | 6 | $0.38 |
| [HomeBank](https://github.com/melih-unsal/nightskill/blob/main/outputs/homebank/report.md) | personal finance desktop app | 50 | 165 (2) | **12** | $0.23 |
| [LibreOffice Writer](https://github.com/melih-unsal/nightskill/blob/main/outputs/libreoffice-writer/report.md) | large Linux desktop app, four runs | 511 | 1589 (5) | **32** | $0.49 |
| [AbiWord](https://github.com/melih-unsal/nightskill/blob/main/outputs/abiword/report.md) | word processor | 49 | 152 (2) | 5 | $0.17 |
| [LibreOffice Calc](https://github.com/melih-unsal/nightskill/blob/main/outputs/libreoffice-calc/report.md) | large Linux desktop app | 58 | 277 (86) | 4 | $0.06 |
| [Gnumeric](https://github.com/melih-unsal/nightskill/blob/main/outputs/gnumeric/report.md) | GNOME spreadsheet | 25 | 120 (2) | 3 | $0.21 |
| [gedit](https://github.com/melih-unsal/nightskill/blob/main/outputs/gedit/report.md) | GNOME text editor | 12 | 62 (1) | 3 | $0.11 |
| [Mousepad](https://github.com/melih-unsal/nightskill/blob/main/outputs/texteditor/report.md) | Linux desktop text editor | 21 | 86 (2) | 8 | $0.13 |
| [regex101.com](https://github.com/melih-unsal/nightskill/blob/main/outputs/regex101/report.md) | public web app | 94 | 482 (205) | 3 | $0.23 |
| [Galculator](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/report.md) | Linux desktop calculator | 31 | 144 (2) | 12 | $0.16 |
| [Todo](https://github.com/melih-unsal/nightskill/blob/main/outputs/todo/report.md) | small web app | 4 | 34 (1) | 6 | $0.21 |

Two closed-source desktop apps and a game, learned from their windows alone:

| App | What it is | Screens mapped | Actions seen (dangerous) | Verified tools | Cost of the run |
| --- | --- | ---: | ---: | ---: | ---: |
| [Typora](https://github.com/melih-unsal/nightskill/blob/main/outputs/typora/report.md) | Markdown editor, closed source | 20 | 102 (2) | **9** | $0.36 |
| [PDF Studio Viewer](https://github.com/melih-unsal/nightskill/blob/main/outputs/pdf-studio-viewer/report.md) | PDF viewer, closed source | 28 | 117 (2) | **7** | $0.39 |
| [Bygfoot](https://github.com/melih-unsal/nightskill/blob/main/outputs/bygfoot/report.md) | football manager game, open source | 41 | 119 (1) | **16** | $0.46 |

Each of the three was learned several times while nightskill was improved, and the row is the last run
([what the others cost](numbers.md#learning-an-app)). The end to end check of PDF Studio Viewer failed on one letter: it
expected "1 Text Occurrence", and the app writes "1 Text Occurrences".

Where the other numbers on this page come from: [the logs of the runs](numbers.md).

LibreOffice Writer is four runs on one database, each starting from what the last one learned. Its screens, actions and
tools are those of all four, because tools verified before are tested again and kept. The cost is that of the last run
alone. Acme CRM and Todo were regenerated with structured (JSON) outputs, and their cost includes those regenerations. The AbiWord end to end check failed (Claude read its word count dialog as empty); its tools passed their tests.

- **Screens mapped**: distinct screens in the app graph (a screen is identified by its structure, not its content).
- **Actions seen (dangerous)**: actions tried or found, and how many were marked dangerous and never pressed.
- **Verified tools**: tools whose generated test passed on the real app: a fresh copy of a desktop app, or the site itself for a web app. Only those ship.

More tools were taught later, one task at a time, with `nightskill teach` on Claude Haiku 5.5. A lesson cost less than one
cent, and each tool passed its tests on a fresh copy of the app:

| App | Tools now | What was added |
| --- | ---: | --- |
| [LibreOffice Calc](https://github.com/melih-unsal/nightskill/blob/main/outputs/libreoffice-calc/report.md) | **13** | write and read a table, chart, sort, filter, number format, page orientation, save, export to PDF and CSV |
| [HomeBank](https://github.com/melih-unsal/nightskill/blob/main/outputs/homebank/report.md) | **14** | add a transaction, spending per category |
| [Inkscape](https://github.com/melih-unsal/nightskill/blob/main/outputs/inkscape/report.md) | **10** | QR code, calendar, size, position, rotate, opacity, page size, fit the page, save, export to PNG |
| [LibreOffice Impress](https://github.com/melih-unsal/nightskill/blob/main/outputs/libreoffice-impress/report.md) | **6** | title slide, new slide, layout, table, save, export to PDF |
| [OBS Studio](https://github.com/melih-unsal/nightskill/blob/main/outputs/obs/report.md) | **5** | scene, text source, scene collection, profile, studio mode |
| [Audacity](https://github.com/melih-unsal/nightskill/blob/main/outputs/audacity/report.md) | **4** | tone, noise, normalize, export to WAV |

A run can also learn [only what you ask for](research.md): name the tasks with `-t`.

Every generated tool comes with an
[Agent Skill](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/skills/calculator-add/SKILL.md)
that explains it to your coding agent, the
[MCP server](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/mcp_server/server.py) that
runs it, and the
[tests](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/mcp_server/tests/test_calculator_tools.py)
that proved it works.

## One message, two apps: OpenClaw

The same message to the same [OpenClaw](coding-agents.md#openclaw), once alone and once with the tools from the hub: "Look up in
HomeBank what I spent per category, make a spreadsheet with a chart of it in LibreOffice Calc and save it as a one page PDF. Do it in
the two apps, not with scripts or by reading their files."

<video class="ns-video" src="../videos/openclaw.mp4" poster="../videos/posters/openclaw.jpg" controls muted loop playsinline preload="none"
       aria-label="The same message to OpenClaw alone and to OpenClaw with nightskill, side by side: both make the PDF, alone for $0.055 and with nightskill for $0.005"></video>

| OpenClaw with Claude Haiku 5.5 | Run 1 | Run 2 | Run 3 | Median |
| --- | ---: | ---: | ---: | ---: |
| Alone: model cost | $0.055 | $0.046 | $0.066 | $0.055 |
| With nightskill: model cost | $0.005 | $0.007 | $0.005 | **$0.005** |
| Alone: time | 2:09 | 2:18 | 2:07 | 2:09 |
| With nightskill: time | 1:28 | 1:57 | 1:27 | **1:28** |
| Alone: tool calls | 48 | 53 | 51 | 51 |
| With nightskill: tool calls | 11 | 17 | 11 | **11** |

- **Both get it done.** All six PDFs have one page and the five amounts HomeBank shows, 16,337.30 in total. A script checked them.
- **Alone** OpenClaw has its own `computer` tool: it gets a picture of the screen, clicks or types, and looks again. The right side is the
  same OpenClaw with that tool too, plus nightskill's tools for the two apps.
- **The data** is HomeBank's example file, and each run starts a new conversation. Cost and calls are from OpenClaw's own log, and the
  cost agrees with the price list.
- **Learning is not in these numbers.** The hub lists $0.29 for the learning runs of the two apps. It is paid once, and installing them from the
  hub costs nothing.
- **What went wrong on the way.** One of three earlier runs with nightskill 0.9.15 saved a PDF of two pages, and nothing told the agent. Since 0.9.16 a tool
  that saves a PDF says how many pages it has, and all three runs with nightskill were made again: in run 2 the agent read "2 pages",
  turned the page and saved it once more. A trial of OpenClaw alone, not counted here, cost $0.295, because its conversation passed 100,000 tokens,
  where the model's price goes up.

```bash
nightskill install homebank --agent openclaw
nightskill install libreoffice-calc --agent openclaw
```

## Once with Claude, then a command

<video class="ns-video" src="../videos/watch.mp4" poster="../videos/posters/watch.jpg" controls muted loop playsinline preload="none"
       aria-label="Real runs, shown 3x faster: Claude Code with Haiku 5.5 orders one backpack in a demo web shop, in 22 seconds for $0.011; nightskill was watching and writes a command from it; the command places a list of 30 other orders in 23 seconds, with no model"></video>

`nightskill watch --connect claude` was on while Claude Code ordered in a demo web shop for the first time.

| One take each | Time | Model cost | Orders |
| --- | ---: | ---: | ---: |
| Claude Code with Haiku 5.5 and Playwright MCP | 22 s | $0.011 | 1 |
| nightskill makes a command of it, by itself | 21 s | $0.005 | |
| `nightskill run saucedemo-place-order --from orders.csv` | 23 s | $0 | 30 |

Each total was checked against the price list. [More jobs, and how it learns](jobs.md#without-a-lesson-what-your-agent-does-in-its-browser).

## The same job, ten times

<video class="ns-video" src="../videos/jit.mp4" poster="../videos/posters/jit.jpg" controls muted loop playsinline preload="none"
       aria-label="Real runs: ten sessions of Claude Code each add one customer to a demo CRM, all ten right, together 2,133,242 tokens, seven of them with exactly the same 8 tool calls; nightskill watch reads a finished session and writes 7 lines of Playwright from it; the same ten customers with 0 tokens in 8.9 seconds; after a field on the page got another name the model looks at the page once, and the next run needs no model again"></video>

Ten new sessions of Claude Code were each asked to add one customer to a demo CRM. All ten were right, and seven of them made exactly the same 8
tool calls. nightskill read one finished session and kept the 7 lines that matter.

| Haiku 5.5 with Playwright MCP, a demo CRM on the same computer | Time | Tokens | Customers |
| --- | ---: | ---: | ---: |
| Claude Code, 10 sessions | 97 s together, 9 to 12 s each | 2,133,242 (88% cache reads) | 10 |
| `nightskill watch` makes a command of one session | 21 s | one small request, $0.0034 | |
| `nightskill run crm-add-lead --from customers.csv` | 8.9 s | 0 | the same 10 |
| The same command with a longer list | 119 s | 0 | 200, none twice |

One take each, checked in the database of the CRM. Two sessions were started again because they stopped to ask for a permission. One session that gets all ten customers at once is a lot cheaper than ten sessions: this is for the
job that comes back every day.

Then the field Company was called Organisation on the page. The step did not fit, the model looked at the page once ($0.0011) and the command kept what it
found: the next run took 0.9 seconds, with no model. [How it learns](jobs.md#without-a-lesson-what-your-agent-does-in-its-browser).

## Done once, then one command

<video class="ns-video" src="../videos/one-command.mp4" poster="../videos/posters/one-command.jpg" controls muted loop playsinline preload="none"
       aria-label="OpenClaw makes a spending report from HomeBank in LibreOffice Calc once for $0.007; nightskill job save makes one command of it, and the command makes the report again with a new expense in it, for $0"></video>

An agent did the job once, and [`nightskill job save`](jobs.md) made one command of its five tool calls. Between the two runs an
expense in a new category was added in HomeBank.

| The same report | Time | Model cost | Rows in the table |
| --- | ---: | ---: | --- |
| OpenClaw with Claude Haiku 5.5, 11 calls | 88 s | $0.007 | 5 categories, total 16337.30 |
| `nightskill run spending-report`, 5 calls | 48 s | $0 | 6 categories, total 18337.20 |

One take each, on HomeBank's example file. The table, the range of the chart and the total were made again from what HomeBank showed.
The cost of learning the two apps happened once before and is not in the table.

## One message each: OBS Studio, Inkscape, Audacity

Three apps from the hub. Each video is one recorded run of Claude Haiku 5.5 with only that app's tools, sped up 1.5 to 3 times.

### OBS Studio

"Set up OBS for my podcast: a profile called Podcast and a scene collection called Season 2. Make a scene Intro with the text
"Season 2" and a scene Interview with the text "Q and A". Then turn on studio mode."

<video class="ns-video" src="../videos/obs.mp4" poster="../videos/posters/obs.jpg" controls muted loop playsinline preload="none"
       aria-label="Claude Haiku 5.5 sets up OBS Studio from one message: a profile, a scene collection, two scenes with titles and studio mode, 7 tool calls"></video>

### Inkscape

"Make a square sticker, 90 x 90 mm, with a QR code for https://github.com/melih-unsal/nightskill in the middle, 74 mm wide.
Export it as /tmp/sticker.png."

<video class="ns-video" src="../videos/inkscape.mp4" poster="../videos/posters/inkscape.jpg" controls muted loop playsinline preload="none"
       aria-label="Claude Haiku 5.5 makes a QR code sticker in Inkscape from one message and exports it to PNG, 5 tool calls"></video>

### Audacity

"I need a test tone for my speakers: a 440 Hz sine with its peak at exactly -6 dB. Save it as tone-440.wav in the folder /tmp."

<video class="ns-video" src="../videos/audacity.mp4" poster="../videos/posters/audacity.jpg" controls muted loop playsinline preload="none"
       aria-label="Claude Haiku 5.5 makes a 440 Hz test tone with its peak at -6 dB in Audacity and saves it as WAV, 3 tool calls"></video>

| One recorded run each | Tool calls | Time | Model cost | Result |
| --- | ---: | ---: | ---: | --- |
| OBS Studio | 7 | 30 s | $0.002 | both scenes with their titles on the recording, studio mode on |
| Inkscape | 5 | 46 s | $0.002 | a QR reader reads the link from the exported PNG |
| Audacity | 3 | 21 s | $0.001 | the WAV file measures 440 Hz, peak -6.0 dB |

`nightskill install obs`, `nightskill install inkscape` or `nightskill install audacity` gives your agent the same tools.
Audacity's tone is always 30 seconds long: the tool sets the frequency, not the duration.

## Furnish a flat: Sweet Home 3D

nightskill learned an interior design app from its window. Then Claude furnished an empty flat with the tools. The big
pictures in the video are drawn afterwards from the run by Sweet Home 3D's own photo renderer.

<video class="ns-video" src="../videos/flat.mp4" poster="../videos/posters/flat.jpg" controls muted loop playsinline preload="none"
       aria-label="nightskill learns Sweet Home 3D, then Claude Code furnishes an empty flat with 18 pieces for 2,992 of 3,000 euro"></video>

| Sweet Home 3D, one recorded run each | Time | Model cost | Result |
| --- | ---: | ---: | --- |
| nightskill learns the app, two repair runs included | 162 min | $2.93 | 20 tools, each passed its test |
| Claude Code with Haiku 5.5 furnishes an empty flat | 6.5 min | $0.02 | 18 pieces for 2,992 of 3,000 euro, every rule of the request kept |

The request gave the rooms, the doors to keep free, a price list and the budget. A script checked the saved home:
prices, walls, overlaps, doors. It was the second run: in the first one the kitchen faced the wall, because the request
did not say which way an angle turns a piece. [The tools and the report](https://github.com/melih-unsal/nightskill/blob/main/outputs/sweethome3d/report.md).

## Remix the Mona Lisa: GIMP

nightskill learned GIMP by itself: 1005 screens, 2010 actions and 108 tools that each passed its test, in 2 h 16 min for
$2.94. Claude Code then got one request and made five remixes of the Mona Lisa, with no plugin and no screenshots: 20 tool
calls, 4 min 13 s, $0.36.

<video class="ns-video" src="../videos/gimp-short.mp4" poster="../videos/posters/gimp-short.jpg" controls muted loop playsinline preload="none"
       aria-label="Claude Code makes five remixes of the Mona Lisa in GIMP with the learned tools"></video>

## Paint The Starry Night: GIMP

The same Claude and the same blank canvas, with computer use on the left and with nightskill's tools on the right. The
video shows one run.

<video class="ns-video" src="../videos/starry-night-race.mp4" poster="../videos/posters/starry-night-race.jpg" controls muted loop playsinline preload="none"
       aria-label="Two Claude Code sessions paint The Starry Night from scratch in GIMP"></video>

| Paint The Starry Night from scratch in GIMP, no image, filters or scripts | Judge score | Cost | Tool calls | Time |
| --- | ---: | ---: | ---: | ---: |
| Computer use: screenshots, xdotool clicks and drags | 3/10 | $0.027 | 218 | **141 s** |
| **nightskill: tested tools** | **5/10** | **$0.011** | **38** | 305 s |

Median of 3 runs each, both in Claude Code with Claude Haiku 5.5 and the same prompt. A blind judge (Claude Opus 5.5)
saw the original and both paintings unnamed, in a random order, and found nightskill's closer in 2 of 3; all 6 were
recognized as The Starry Night. nightskill is slower here: its tools still click through GIMP's menus.
[The script](https://github.com/melih-unsal/nightskill/blob/main/scripts/bench/gimp.py) (`--task paint`).

## Tune a rocket: OpenRocket

nightskill learned OpenRocket, a model rocket simulator. Then Claude made a rocket fly 61% higher with the same motor.

<video class="ns-video" src="../videos/rocket-short.mp4" poster="../videos/posters/rocket-short.jpg" controls muted loop playsinline preload="none"
       aria-label="17 simulated flights in OpenRocket in 28 seconds: Claude Code takes a model rocket from 317 m to 510 m with the same motor, and flight 9 does not count because it is unstable"></video>

The 17 flights in 28 seconds, one of them thrown out. [The longer video](videos/rocket.mp4) also shows nightskill learning the app.

| OpenRocket, one recorded run each | Time | Model cost | Result |
| --- | ---: | ---: | --- |
| nightskill learns the app | 129 min | $1.68 | 420 settings found, 132 proven, 27 tools verified |
| Claude Code with Haiku 5.5 tunes the rocket | 15 min | $0.20 | 317 m to **510 m** in 17 flights, same motor |

Simulated flights. Finding and proving the settings made no model call. Claude had 31 tools: 4 more passed when all
were tested again after a fix in the checker. The final design has 1.10 calibers of stability in OpenRocket, which also
warns that its parachute opens at 26 m/s. [The tools and the report](https://github.com/melih-unsal/nightskill/blob/main/outputs/openrocket/report.md).

## An admin panel with no API: Acme CRM

The example app in `nightskill/demo/acme_crm`: a Django admin with customers and orders. Two agents explore it in
sandbox browsers, the code generator writes and tests an MCP server, and nine tools come out verified for
$0.46. Then Claude Code answers "Which of our customers are still leads? Mark Barbara Liskov as active." with
two tool calls.

<video class="ns-video" src="../demo-crm.mp4" poster="../videos/posters/demo-crm.jpg" controls muted loop playsinline preload="metadata"
       aria-label="nightskill learning the Acme CRM admin panel"></video>

## A desktop app: Mousepad

Asked for "a text editor" in plain words. The app finder picks Mousepad, two agents explore its menus and
dialogs in parallel sandbox desktops, and the verified tools come out (eight in
the latest run).

<video class="ns-video" src="../demo.mp4" poster="../videos/posters/demo.jpg" controls muted loop playsinline preload="metadata"
       aria-label="nightskill learning Mousepad"></video>

## A web app: regex101.com

The same flow on a public web site, sped up. The
agents type patterns, switch the regex flavor, open the substitution and unit test pages, and avoid Save &
Share, sign in and the Pro upsells. Three tools came out verified: count matches, substitute and switch flavor.

<video class="ns-video" src="../demo-web.mp4" poster="../videos/posters/demo-web.jpg" controls muted loop playsinline preload="metadata"
       aria-label="nightskill learning regex101.com"></video>

What did not ship, and why, is in its
[report](https://github.com/melih-unsal/nightskill/blob/main/outputs/regex101/report.md): for example the
regex explanation sits behind a paywall, so no test could confirm a readable result.

## Try one yourself

```bash
nightskill learn calculator --budget 0.10
```

Then open the **Learned** page, or read `outputs/calculator/report.md`.
