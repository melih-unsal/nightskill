<p align="center"><img src="docs/assets/logo.svg" alt="" width="72"></p>

<h1 align="center">nightskill</h1>

<h3 align="center">A copilot for Claude Code, Codex, Gemini CLI, Cursor and OpenClaw. It learns from your sessions, and the next ones need fewer tokens.</h3>

<p align="center">Measured with Claude Code on 47 real jobs: <b>each one cost less, 36% in total, and more were solved.</b></p>

<p align="center">
  <a href="https://github.com/melih-unsal/nightskill/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/melih-unsal/nightskill/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://pypi.org/project/nightskill/"><img alt="PyPI" src="https://img.shields.io/pypi/v/nightskill?label=PyPI&color=3b37c4&cacheSeconds=3600"></a>
  <a href="https://nightskill.web.app/docs/developers/"><img alt="Documentation" src="https://img.shields.io/badge/docs-nightskill.web.app-ff7a3d"></a>
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-3b37c4"></a>
</p>

<p align="center">
  <img src="docs/copilot-vscode.png" alt="The page of the copilot: how many tokens were not sent, tokens per day, and what it found out about the project" width="100%">
  <br><sub>The page after 18 measured sessions</sub>
</p>

## Switch it on

See your own number first. This reads your sessions and changes nothing:

```bash
uvx nightskill copilot check
```

Then:

```bash
uv tool install "nightskill[lite]"
nightskill copilot on
```

Work as always. Codex asks once whether the hook may run. `nightskill copilot open` shows what it saved, and
`nightskill copilot off` takes back exactly what it added. No terminal? The
[VS Code extension](https://marketplace.visualstudio.com/items?itemName=nightskill.nightskill-copilot) and the [desktop app](https://nightskill.web.app/docs/app/) set it up.

## What it does

An agent sends everything so far again with each step. nightskill makes that less, and the steps fewer, from your own sessions:

| | |
| --- | --- |
| **Puts away what you never use** | The descriptions of tools go with every step, also of those that your sessions never used. These are no longer sent. A tool comes back by itself when you ask for something that needs it |
| **Finds the place in the code first** | nightskill compares your request with the whole project and with earlier changes, without a model. The small model of your agent then searches twice, each on its own. Your model begins with the code that both named, and decides itself what to change |
| **Remembers your project** | How the tests run here, what you had to correct. Each note is proven by your sessions, and one click removes it. It also learns which words went with which place in the code, so it finds the place better the more you work |
| **Picks the cheaper cache** | How long Claude should keep what was sent, from how long your own pauses are |
| **Makes one call of a job that comes back** | A release, one more example, a form on a website: [a script that runs without a model](https://nightskill.web.app/docs/jobs/), tried on a copy of your project first. On 48 jobs Claude Code used 18% fewer tokens with it |

<details><summary>How it works, as a picture</summary><br><img src="docs/copilot-how.png" alt="In the background nightskill reads past sessions, the git history and the code. With a request, a finder and two searches by Haiku name the places. Afterwards it compares what it named with what was changed" width="100%"></details>

Nothing stands between your agent and its model. It is settings and hooks, and your sessions stay on your computer. [What works with which agent](https://nightskill.web.app/docs/copilot/#with-codex-gemini-cli-cursor-and-openclaw).

## Measured

<p align="center">
  <a href="https://nightskill.web.app/docs/copilot/#what-came-out"><img src="docs/copilot-work.png" alt="The average cost of a job, alone and with nightskill. 16 bug fixes in Python: 0.223 and 0.131 dollars, 41% less. 17 new features in Python: 0.336 and 0.217 dollars, 36% less. 14 bug fixes in TypeScript and JavaScript: 0.212 and 0.146 dollars, 31% less" width="100%"></a>
</p>

| | Solved alone | with nightskill | Cost of a job |
| --- | --- | --- | --- |
| 16 bug fixes, Python | 38 of 48 | **39 of 48** | **41% less** |
| 17 new features, Python | 25 of 51 | **26 of 51** | **36% less** |
| 14 bug fixes, TypeScript and JavaScript | 24 of 42 | **28 of 42** | **31% less** |

Real commits from 25 open source projects, each job done three times on both sides by Claude Sonnet 5.6: 282 runs. Tests that Claude never saw decide what is solved.
What Haiku costs is included, and the rules were written down before the first run.
On an API key, where Claude Code already uses the cheaper cache, it is 11% to 24% less. [Every job, every run, and how to repeat it](https://nightskill.web.app/docs/copilot/#what-came-out)

## Apps with no API

nightskill explores an app through its screen and writes the tools for it. Try it on a demo, with no API key and no account:

```bash
uv tool install "nightskill[demo]"
nightskill demo
```

This starts Acme CRM, an admin panel with no API, and gives its tools to Claude Code. In a second terminal:

```bash
nightskill run admin_panel_filter_customers_by_status status=Lead

# or let Claude Code do it
claude "Which Acme CRM customers are leads? Make Linus Torvalds active."
```

Then your own app:

```bash
nightskill init    # pick a model and check its key
nightskill learn https://your.app --lite --connect claude
```

`--connect` also takes `codex`, `cursor`, `gemini`, `copilot`, `openclaw` or `all`. Or install one of the 23 apps that are [already learned](https://nightskill.web.app/docs/hub/),
such as GIMP, LibreOffice and HomeBank: `nightskill install homebank --agent codex`.

## More

[A tour with videos](https://nightskill.web.app/docs/tour/) | [Quick start](https://nightskill.web.app/docs/getting-started/) |
[Real runs](https://nightskill.web.app/docs/examples/) |
[Where the numbers come from](https://nightskill.web.app/docs/numbers/) | [Command line](https://nightskill.web.app/docs/cli/) |
[Safety](https://nightskill.web.app/docs/safety/) | [Security](SECURITY.md)

**Not a developer?** The [desktop app](https://nightskill.web.app/docs/app/) does the same for everyone: do a job on a website once, and it does the rest of your list.

Teach nightskill an app you use: [CONTRIBUTING.md](CONTRIBUTING.md#teach-nightskill-an-app). Apache License 2.0, see [LICENSE](LICENSE).
