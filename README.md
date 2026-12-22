<p align="center">
  <img src="docs/banner.svg" alt="nightskill: your agents learn any app overnight, while you sleep" width="100%">
</p>

<p align="center">
  <a href="https://github.com/melih-unsal/nightskill/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/melih-unsal/nightskill/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://pypi.org/project/nightskill/"><img alt="PyPI" src="https://img.shields.io/pypi/v/nightskill?color=8b5cf6&cacheSeconds=3600"></a>
  <a href="https://pepy.tech/projects/nightskill"><img alt="PyPI Downloads" src="https://static.pepy.tech/personalized-badge/nightskill?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads"></a>
  <a href="https://melih-unsal.github.io/nightskill/"><img alt="Documentation" src="https://img.shields.io/badge/docs-melih--unsal.github.io%2Fnightskill-22d3ee"></a>
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-8b5cf6"></a>
</p>

<h3 align="center">Learn an app once. Your coding agent then uses it with one tested tool call per task.</h3>

<p align="center">
  <img src="docs/videos/flat.gif" alt="A real run, sped up: Claude Code with Haiku 5.5 furnishes an empty 45 square meter flat in Sweet Home 3D with the tools nightskill learned. 18 pieces for 2,992 of 3,000 euro, 20 tool calls, 6.5 minutes, $0.02" width="100%">
  <br><sub>Real runs, sped up. <a href="docs/videos/flat.mp4">The one minute video</a>, with the learning. The big pictures are drawn afterwards from the run by Sweet Home 3D's own photo renderer</sub>
</p>

<p align="center"><b>nightskill learned an interior design app from its window. Then Claude furnished a flat, for $0.02.</b></p>

| Sweet Home 3D, one recorded run each | Time | Model cost | Result |
| --- | ---: | ---: | --- |
| nightskill learns the app, two repair runs included | 162 min | $2.93 | 20 tools, each passed its test |
| Claude Code with Haiku 5.5 furnishes an empty flat | 6.5 min | $0.02 | 18 pieces for 2,992 of 3,000 euro, every rule of the request kept |

<sub>The request gave the rooms, the doors to keep free, a price list and the budget. A script checked the saved home:
prices, walls, overlaps, doors. It was the second run: in the first one the kitchen faced the wall, because the request
did not say which way an angle turns a piece. [The tools and the report](outputs/sweethome3d/report.md).</sub>

<p align="center">
  <img src="docs/videos/gimp-short.gif" alt="A real run, sped up: Claude Code gets one request and makes five remixes of the Mona Lisa in GIMP, with no plugin and no screenshots: cubism, pop art, pixel art, an X-ray and stained glass. 20 tool calls, 4 min 13 s, $0.36, and GIMP never restarted. Before that, nightskill learned GIMP by itself: 1005 screens, 2010 actions, 108 tools that each passed its test, in 2 h 16 min for $2.94" width="480">
  <br><sub>A real run, sped up. <a href="docs/videos/gimp-short.mp4">The 41 second video</a></sub>
</p>

<p align="center"><b>GIMP learned by itself in 2 h 16 min, for $2.94: 108 tools, each passed its test.</b></p>

| Mirror, rotate, scale, brighten and export a photo in GIMP | Time | Cost | Actions |
| --- | ---: | ---: | ---: |
| Computer use: screenshots and clicks | 82 s | $0.138 | 69 screenshots, clicks and keys |
| **nightskill: tested tools** | **52 s** | **$0.073** | **6 tool calls** |

<sub>Median of 5 runs each with Claude Sonnet 5.5, the same prompt, and every export checked pixel by pixel: all 10
passed. nightskill's time includes starting GIMP; its server has 128 tools, the 108 above and 20 from an earlier
run. [The script](scripts/bench/gimp.py).</sub>

<p align="center">
  <img src="docs/videos/starry-night-race.gif" alt="A real run, sped up: two Claude Code sessions paint The Starry Night from scratch on a blank GIMP canvas, on the left with computer use (screenshots, xdotool clicks and drags), on the right with nightskill's tested GIMP tools" width="100%">
  <br><sub>Same Claude, same blank canvas, paint The Starry Night from scratch. One run, sped up. <a href="docs/videos/starry-night-race.mp4">The 52 second video</a></sub>
</p>

| Paint The Starry Night from scratch in GIMP, no image, filters or scripts | Judge score | Cost | Tool calls | Time |
| --- | ---: | ---: | ---: | ---: |
| Computer use: screenshots, xdotool clicks and drags | 3/10 | $0.027 | 218 | **141 s** |
| **nightskill: tested tools** | **5/10** | **$0.011** | **38** | 305 s |

<sub>Median of 3 runs each, both in Claude Code with Claude Haiku 5.5 and the same prompt. A blind judge (Claude Opus 5.5)
saw the original and both paintings unnamed, in a random order, and found nightskill's closer in 2 of 3; all 6 were
recognized as The Starry Night. nightskill is slower here: its tools still click through GIMP's menus.
[The script](scripts/bench/gimp.py) (`--task paint`).</sub>

**A rocket simulator, too.** nightskill learned OpenRocket, then Claude made a model rocket fly 61% higher:
[the one minute video](docs/videos/rocket.mp4).

| OpenRocket, one recorded run each | Time | Model cost | Result |
| --- | ---: | ---: | --- |
| nightskill learns the app | 129 min | $1.68 | 420 settings found, 132 proven, 27 tools verified |
| Claude Code with Haiku 5.5 tunes the rocket | 15 min | $0.20 | 317 m to **510 m** in 17 flights, same motor |

<sub>Simulated flights. Finding and proving the settings made no model call. Claude had 31 tools: 4 more passed when all
were tested again after a fix in the checker. The final design has 1.31 calibers of stability in OpenRocket, which also
warns that its parachute opens at 26 m/s. [The tools and the report](outputs/openrocket/report.md).</sub>

nightskill explores a web or desktop app in a sandbox and writes an MCP server and Agent Skills for it. A tool
ships only when its test passed twice on a fresh copy of the app. Claude Code, Codex, Gemini CLI or any MCP client
then calls it instead of looping over screenshots.

## What it can do

- **Tested, not guessed.** A tool ships only when its test passed twice in a row on a fresh copy of the app. The
  rest are listed in the run's report with the reason.
- **One tool call instead of a screenshot loop.** Tools return data like an API would: table rows keyed by their
  column headers, form fields, the message the app showed.
- **Cents per app.** Agents read the accessibility tree, not screenshots, and every run stops at its budget.
- **Any app, API or not.** Web apps, internal back offices and desktop programs on Linux, Windows and macOS.
  Give it a link, a name ("gimp") or a description ("a paint program").
- **Safe by default.** Tools that delete, overwrite, send or post wait for `nightskill approve`, and every call is
  logged (`nightskill audit`).

Signing in as you, teach by showing, self-healing, the shared hub and the rest:
[everything it can do](https://melih-unsal.github.io/nightskill/#everything-it-can-do).

## Try it, no key needed

```bash
pip install "nightskill[demo]" && nightskill demo
claude "Which Acme CRM customers are leads? Make Linus Torvalds active."
```

The demo installs tested tools for an example admin panel into Claude Code. No API key, no Docker.

## Quick start

```bash
pip install "nightskill[lite]"
nightskill init                                            # pick a model provider, check the key
nightskill learn https://your.app --lite --connect claude  # learn, test, install into Claude Code
```

Then just ask, in any folder, in your own words:

```bash
claude "Add 'buy milk' to my tasks"
```

There is nothing to start or keep open. Your agent picks the tool, and the tool opens the app in the background when
it is first used, signed in if you learned it with `--account`, and closes it after half an hour without use. A tool
that sends, posts or deletes first shows you the call and runs once you type `nightskill approve ID`.

Then pick what you need:

```bash
# Learn only the tasks you name, and stop when every one is reached
nightskill learn gimp --lite -t "scale the image" -t "export the image as png"

# Learn an app you are signed in to (Slack, WhatsApp), in its own window, without sending anything.
# You sign in once; afterwards: claude "Tell Ada on WhatsApp that I am on my way"
nightskill learn whatsapp --lite --account --connect claude -t "send a message to Ada"

# Teach by doing: an agent does a task once, and it becomes a tested tool with a plan and arguments
nightskill teach https://www.openstreetmap.org/directions "Get the driving directions from Berlin to Munich"

# Or show it yourself, in a browser window
nightskill record https://your.app --name refund

# Use apps others already learned, or share yours
nightskill hub search "spreadsheet"
nightskill install homebank --agent codex     # claude, codex, gemini, copilot or all
nightskill hub publish my-app

# Keep the tools working when the app changes
nightskill heal my-app                        # test every tool now and repair the broken ones
nightskill schedule my-app --at 03:00         # the same, every night

# Take the tools elsewhere
nightskill export my-app --as openapi,rest    # OpenAPI, OpenAI or Anthropic tools, Python, a CLI, a REST server
nightskill badge my-app                       # a "learned by nightskill" badge for the app's README
```

**Connecting an app later.** `--connect claude` gives the tools to Claude Code at the end of `learn`. If you left it out,
`nightskill install-skills my-app` does the same afterwards: it copies the skills and prints the command that registers
the tools (`--agent codex`, `gemini`, `copilot` or `all` for other agents).

**Updating.** `pip install -U "nightskill[lite]"` is all. The apps you already learned update themselves, without
learning them again.

## Learn more

| | |
| --- | --- |
| [Quick start](https://melih-unsal.github.io/nightskill/getting-started/) | targets, web research, Docker and desktop apps |
| [Why nightskill?](https://melih-unsal.github.io/nightskill/#why) | compared with computer use, browser agents and Playwright MCP |
| [Real runs](https://melih-unsal.github.io/nightskill/examples/) | apps from the hub, their tools and what each run cost |
| [Safety](https://melih-unsal.github.io/nightskill/safety/) | approvals, your own account, tools that act for real |
| [Command line](https://melih-unsal.github.io/nightskill/cli/) | learn, record, heal, policy, qa, hub and the rest |
| [How it works](https://melih-unsal.github.io/nightskill/how-it-works/) | the pipeline, memory and the control room |

## Citation

If you use nightskill in your research or your work, please cite it:

```bibtex
@software{unsal_nightskill_2026,
  author  = {Unsal, Melih},
  title   = {nightskill: Turn Any App into Tested MCP Tools and Agent Skills},
  year    = {2026},
  url     = {https://github.com/melih-unsal/nightskill},
  license = {Apache-2.0}
}
```

## Contributing

Learn an app you use and share it with `nightskill hub publish APP`, or
[open an issue](https://github.com/melih-unsal/nightskill/issues/new/choose). Code: [CONTRIBUTING.md](CONTRIBUTING.md).

Apache License 2.0. See [LICENSE](LICENSE).
