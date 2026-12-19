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
| [LibreOffice Writer](https://github.com/melih-unsal/nightskill/blob/main/outputs/libreoffice-writer/report.md) | large Linux desktop app, four runs | 511 | 1589 (5) | **32** | $2.69 |
| [AbiWord](https://github.com/melih-unsal/nightskill/blob/main/outputs/abiword/report.md) | word processor | 49 | 152 (2) | 5 | $0.17 |
| [LibreOffice Calc](https://github.com/melih-unsal/nightskill/blob/main/outputs/libreoffice-calc/report.md) | large Linux desktop app | 58 | 277 (86) | 4 | $0.06 |
| [Gnumeric](https://github.com/melih-unsal/nightskill/blob/main/outputs/gnumeric/report.md) | GNOME spreadsheet | 25 | 120 (2) | 3 | $0.21 |
| [gedit](https://github.com/melih-unsal/nightskill/blob/main/outputs/gedit/report.md) | GNOME text editor | 12 | 62 (1) | 3 | $0.11 |
| [Mousepad](https://github.com/melih-unsal/nightskill/blob/main/outputs/texteditor/report.md) | Linux desktop text editor | 21 | 86 (2) | 8 | $0.13 |
| [regex101.com](https://github.com/melih-unsal/nightskill/blob/main/outputs/regex101/report.md) | public web app | 94 | 482 (205) | 3 | $0.23 |
| [Galculator](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/report.md) | Linux desktop calculator | 31 | 144 (2) | 12 | $0.16 |
| [Todo](https://github.com/melih-unsal/nightskill/blob/main/outputs/todo/report.md) | small web app | 4 | 34 (1) | 6 | $0.21 |

LibreOffice Writer is four runs on one database, each starting from what the last one learned, and its cost is the
sum: the first run shipped 11 tools and the last 32, because tools verified before are tested again and kept, and
new capabilities from the catalog are added. Acme CRM and Todo were regenerated with structured (JSON) outputs, and their cost includes those regenerations. The AbiWord end to end check failed (Claude read its word count dialog as empty); its tools passed their tests.

- **Screens mapped**: distinct screens in the app graph (a screen is identified by its structure, not its content).
- **Actions seen (dangerous)**: actions tried or found, and how many were marked dangerous and never pressed.
- **Verified tools**: tools whose generated test passed against a fresh instance of the app, twice in a row. Only those ship.

The runs in the 0.7 videos are newer, in lite mode with no Docker: Todo gave 8 verified tools for $0.08 and
Galculator 12 for $0.27.

In 0.8, runs learn what you ask for. [GIMP 2.10](research.md) with four targets (flip, rotate 90 degrees, scale,
export as PNG): 5 verified tools, nothing skipped, 10.3 minutes, $0.16. Excalidraw with four targets (draw a
rectangle, add a text label, change the stroke color, export as PNG): 4 verified tools, 6 minutes, $0.10.

Every generated tool comes with an
[Agent Skill](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/skills/calculator-add/SKILL.md)
that explains it to your coding agent, the
[MCP server](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/mcp_server/server.py) that
runs it, and the
[tests](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/mcp_server/tests/test_calculator_tools.py)
that proved it works.

## An admin panel with no API: Acme CRM

The example app in `nightskill/demo/acme_crm`: a Django admin with customers and orders. Two agents explore it in
sandbox browsers, the code generator writes and tests an MCP server, and nine tools come out verified for
$0.46. Then Claude Code answers "Which of our customers are still leads? Mark Barbara Liskov as active." with
two tool calls.

<video class="ns-video" src="../demo-crm.mp4" poster="../videos/posters/demo-crm.jpg" controls muted loop playsinline preload="metadata"
       aria-label="nightskill learning the Acme CRM admin panel"></video>

## A desktop app: Mousepad

Asked for "a text editor" in plain words. The app finder picks Mousepad, two agents explore its menus and
dialogs in parallel sandbox desktops, and the verified tools come out (five in the run on the video, eight in
the latest run).

<video class="ns-video" src="../demo.mp4" poster="../videos/posters/demo.jpg" controls muted loop playsinline preload="metadata"
       aria-label="nightskill learning Mousepad"></video>

## A web app: regex101.com

The same flow on a public web site, sped up about 47 times: 17 minutes of exploring in 22 seconds. The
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
