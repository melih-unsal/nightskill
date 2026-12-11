---
description: "Real nightskill runs on Galculator, Mousepad, LibreOffice Calc, a todo web app and regex101.com, with their cost, verified tools and full outputs."
---

# Real runs, real numbers

Each row is one real run on the small model tier (Claude Haiku), straight from the run's `report.md`. The
full outputs of all five are in the repository's
[`outputs/`](https://github.com/melih-unsal/nightskill/tree/main/outputs) folder, so you can read the
generated code before installing anything.

| App | Kind | Screens mapped | Actions seen (dangerous) | Verified tools | Cost of the run |
| --- | --- | ---: | ---: | ---: | ---: |
| [Galculator](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/report.md) | Linux desktop | 15 | 69 (16) | 5 | $0.034 |
| [Mousepad](https://github.com/melih-unsal/nightskill/blob/main/outputs/texteditor/report.md) | Linux desktop | 77 | 284 (43) | 5 | $0.026 |
| [Todo](https://github.com/melih-unsal/nightskill/blob/main/outputs/todo/report.md) | web app | 14 | 103 (35) | 5 | $0.047 |
| [LibreOffice Calc](https://github.com/melih-unsal/nightskill/blob/main/outputs/libreoffice-calc/report.md) | large Linux desktop app | 58 | 277 (86) | 4 | $0.060 |
| [regex101.com](https://github.com/melih-unsal/nightskill/blob/main/outputs/regex101/report.md) | public web app | 94 | 482 (205) | 3 | $0.227 |

- **Screens mapped**: distinct screens in the app graph (a screen is identified by its structure, not its content).
- **Actions seen (dangerous)**: actions tried or found, and how many were marked dangerous and never pressed.
- **Verified tools**: tools whose generated test passed against a fresh instance of the app. Only those ship.

Every generated tool comes with an
[Agent Skill](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/skills/calculator-add/SKILL.md)
that explains it to your coding agent, the
[MCP server](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/mcp_server/server.py) that
runs it, and the
[tests](https://github.com/melih-unsal/nightskill/blob/main/outputs/calculator/mcp_server/tests/test_calculator_tools.py)
that proved it works.

## A desktop app: Mousepad

Asked for "a text editor" in plain words. The app finder picks Mousepad, two agents explore its menus and
dialogs in parallel sandbox desktops, and five tools come out verified.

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
