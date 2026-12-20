<p align="center">
  <img src="docs/banner.svg" alt="nightskill: your agents learn any app overnight, while you sleep" width="100%">
</p>

<p align="center">
  <a href="https://github.com/melih-unsal/nightskill/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/melih-unsal/nightskill/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://pypi.org/project/nightskill/"><img alt="PyPI" src="https://img.shields.io/pypi/v/nightskill?color=8b5cf6&cacheSeconds=3600"></a>
  <a href="https://melih-unsal.github.io/nightskill/"><img alt="Documentation" src="https://img.shields.io/badge/docs-melih--unsal.github.io%2Fnightskill-22d3ee"></a>
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-8b5cf6"></a>
</p>

<h3 align="center">Learn an app once. Your coding agent then uses it with one tested tool call per task.</h3>

<p align="center">
  <img src="docs/videos/gimp-short.gif" alt="A real run, sped up: Claude Code uses GIMP with no plugin. One request opens photos/sunset.png, reads its size, mirrors, rotates, scales it to half, brightens it and exports it. Before that, nightskill explored GIMP by itself for 39.5 minutes, $0.89, and shipped 32 tools that each passed its test" width="480">
  <br><sub>A real run, sped up. <a href="docs/videos/gimp.mp4">The full 87 second video</a></sub>
</p>

nightskill explores a web or desktop app in a sandbox and writes an MCP server and Agent Skills for it. A tool
ships only when its test passed twice on a fresh copy of the app. Claude Code, Codex, Gemini CLI or any MCP client
then calls it instead of looping over screenshots.

## What it can do

- **Learns any app, API or not.** Web apps, internal back offices and desktop programs on Linux, Windows and macOS.
  Give it a link, a name ("gimp") or a description ("a paint program").
- **Tested, not guessed.** A tool ships only when its test passed twice in a row on a fresh copy of the app. The
  rest are listed in the run's report with the reason.
- **One tool call instead of a screenshot loop.** Tools return data like an API would: table rows keyed by their
  column headers, form fields, the message the app showed. Choices the app offers are enums in the schema.
- **Cents per app.** Agents read the accessibility tree, not screenshots, and every run stops at its budget.
- **Learns what you ask for.** Name the tasks with `-t`; a research agent reads about the app on the web first, so
  the explorers go straight to them.
- **Signed in as you.** `--account` learns Slack, WhatsApp and other apps with your account, in a separate window,
  and the driver itself refuses Send, Post and Delete while it learns.
- **Tools that act for real.** Sending a message or posting is learned up to the last control and ships untested
  when the model is confident enough, and every call waits for your approval.
- **Teach by showing.** `nightskill record` turns a task you do once into a tested tool.
- **Safe by default.** Tools that delete, overwrite, send or post wait for `nightskill approve`, and every call is
  logged (`nightskill audit`).
- **Self-healing.** `nightskill heal` tests every tool and repairs the broken ones, nightly with `schedule`, and
  `diff` shows what changed.
- **A shared hub.** Apps already learned install in one command, checked against their SHA-256; share yours with
  `hub publish`.
- **Works with your agent.** Claude Code, Codex, Gemini CLI, Copilot CLI or any MCP client; export to OpenAPI,
  OpenAI or Anthropic tool schemas, a CLI or a REST server.
- **Yours to keep.** An MCP server, Agent Skills and their tests, as plain files you can read before you run them.
- **More.** Find bugs instead with `nightskill qa`, run and approve from Slack or WhatsApp, watch runs live in the
  control room, and add a "learned by nightskill" badge to your app's README.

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

# Teach by showing: do a task once in a browser window, and it becomes a tested tool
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
| [Real runs](https://melih-unsal.github.io/nightskill/examples/) | 13 apps, their tools and what each run cost |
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
