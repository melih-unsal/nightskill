---
description: "Real nightskill runs on an admin panel with no API, LibreOffice Writer and Calc, Mousepad, regex101.com, Galculator and a todo web app, with their cost, verified tools and full outputs."
---

# Real runs, real numbers

Each row is one real run, straight from the run's `report.md`: the agents that explore run on Claude Haiku,
the code generator on Claude Sonnet. Each run ended with a real end to end check in Claude Code (all passed;
the regex101 and Calc runs are older and had no check). The full outputs are in the repository's
[`outputs/`](https://github.com/melih-unsal/nightskill/tree/main/outputs) folder, so you can read the
generated code before installing anything.

| App | What it is | Screens mapped | Actions seen (dangerous) | Verified tools | Cost of the run |
| --- | --- | ---: | ---: | ---: | ---: |
| [Acme CRM](https://github.com/melih-unsal/nightskill/blob/main/outputs/admin-panel/report.md) | internal admin panel, no API | 31 | 178 (12) | **9** | $0.46 |
| [LibreOffice Writer](https://github.com/melih-unsal/nightskill/blob/main/outputs/libreoffice-writer/report.md) | large Linux desktop app | 433 | 1133 (35) | 6 | $0.71 |
| [LibreOffice Calc](https://github.com/melih-unsal/nightskill/blob/main/outputs/libreoffice-calc/report.md) | large Linux desktop app | 58 | 277 (86) | 4 | $0.06 |
| [Mousepad](https://github.com/melih-unsal/nightskill/blob/main/outputs/texteditor/report.md) | Linux desktop text editor | 21 | 86 (2) | 8 | $0.13 |
| [regex101.com](https://github.com/melih-unsal/nightskill/blob/main/outputs/regex101/report.md) | public web app | 94 | 482 (205) | 3 | $0.23 |
| [Galculator](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/report.md) | Linux desktop calculator | 31 | 144 (2) | 12 | $0.16 |
| [Todo](https://github.com/melih-unsal/nightskill/blob/main/outputs/todo/report.md) | small web app | 4 | 34 (1) | 6 | $0.07 |

- **Screens mapped**: distinct screens in the app graph (a screen is identified by its structure, not its content).
- **Actions seen (dangerous)**: actions tried or found, and how many were marked dangerous and never pressed.
- **Verified tools**: tools whose generated test passed against a fresh instance of the app, twice in a row. Only those ship.

Every generated tool comes with an
[Agent Skill](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/skills/calculator-add/SKILL.md)
that explains it to your coding agent, the
[MCP server](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/mcp_server/server.py) that
runs it, and the
[tests](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/mcp_server/tests/test_calculator_tools.py)
that proved it works.

## An admin panel with no API: Acme CRM

The example app in `docker/adminpanel`: a Django admin with customers and orders. Two agents explore it in
sandbox browsers, the code generator writes and tests an MCP server, and nine tools come out verified for
$0.46. Then Claude Code answers "Which of our customers are still leads? Mark Barbara Liskov as active." with
two tool calls.

<video class="ns-video" src="../demo-crm.mp4" controls muted loop playsinline preload="metadata"
       aria-label="nightskill learning the Acme CRM admin panel"></video>

## A desktop app: Mousepad

Asked for "a text editor" in plain words. The app finder picks Mousepad, two agents explore its menus and
dialogs in parallel sandbox desktops, and the verified tools come out (five in the run on the video, eight in
the latest run).

<video class="ns-video" src="../demo.mp4" controls muted loop playsinline preload="metadata"
       aria-label="nightskill learning Mousepad"></video>

## A web app: regex101.com

The same flow on a public web site, sped up about 47 times: 17 minutes of exploring in 22 seconds. The
agents type patterns, switch the regex flavor, open the substitution and unit test pages, and avoid Save &
Share, sign in and the Pro upsells. Three tools came out verified: count matches, substitute and switch flavor.

<video class="ns-video" src="../demo-web.mp4" controls muted loop playsinline preload="metadata"
       aria-label="nightskill learning regex101.com"></video>

What did not ship, and why, is in its
[report](https://github.com/melih-unsal/nightskill/blob/main/outputs/regex101/report.md): for example the
regex explanation sits behind a paywall, so no test could confirm a readable result.

## Try one yourself

```bash
nightskill learn calculator --budget 0.10
```

Then open the **Learned** page, or read `outputs/calculator/report.md`.
