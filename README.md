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
  <img src="docs/videos/hero.gif" alt="A real run, sped up: nightskill learn todo --lite verifies 8 tools in 3.8 minutes for $0.08 and connects them to Claude Code; then Claude Code adds and completes tasks with one tool call each, and a delete waits until the user runs nightskill approve" width="100%">
</p>

nightskill explores a web or desktop app in a sandbox and writes an MCP server and Agent Skills for it. A tool
ships only when its test passed twice on a fresh copy of the app. Claude Code, Codex, Gemini CLI or any MCP client
then calls it instead of looping over screenshots.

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

Learn only what you need with `-t "export the image as png"`, or an app you are signed in to with `--account`.
13 apps are already learned: `nightskill install admin-panel`.

## Learn more

| | |
| --- | --- |
| [Quick start](https://melih-unsal.github.io/nightskill/getting-started/) | targets, web research, Docker and desktop apps |
| [Why nightskill?](https://melih-unsal.github.io/nightskill/#why) | compared with computer use, browser agents and Playwright MCP |
| [Real runs](https://melih-unsal.github.io/nightskill/examples/) | 13 apps, their tools and what each run cost |
| [Safety](https://melih-unsal.github.io/nightskill/safety/) | approvals, your own account, tools that act for real |
| [Command line](https://melih-unsal.github.io/nightskill/cli/) | learn, record, heal, policy, qa, hub and the rest |
| [How it works](https://melih-unsal.github.io/nightskill/how-it-works/) | the pipeline, memory and the control room |

## Contributing

Learn an app you use and share it with `nightskill hub publish APP`, or
[open an issue](https://github.com/melih-unsal/nightskill/issues/new/choose). Code: [CONTRIBUTING.md](CONTRIBUTING.md).

Apache License 2.0. See [LICENSE](LICENSE).
