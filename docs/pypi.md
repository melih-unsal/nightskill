<p align="center">
  <img src="https://raw.githubusercontent.com/melih-unsal/nightskill/main/docs/social-preview.png" alt="nightskill: your agents learn any app overnight, while you sleep" width="100%">
</p>

# nightskill

**Your agents learn any app overnight, while you sleep.**

Point nightskill at a desktop app on **Linux, Windows or macOS**, or at a web app. A team of agents explores
it in a sandbox desktop, remembers what works, and turns that knowledge into **verified Agent Skills** and a
ready to use **MCP server** for Claude Code, Codex, Gemini CLI, Copilot CLI or any MCP client.

- **Documentation:** https://melih-unsal.github.io/nightskill/
- **Source and demo videos:** https://github.com/melih-unsal/nightskill
- **Real runs with their outputs:** https://melih-unsal.github.io/nightskill/examples/

## Why

Computer use agents rediscover the same app on every task: screenshot, think, click, repeat. nightskill does
the discovery **once** and writes it down as code tested against the real app. The next morning your agent
calls a tool instead:

```text
> Add 12 and 30 in the calculator.

  calculator_add(first="12", second="30")      # one MCP call, generated and verified overnight
  -> "42"
```

| App | Kind | Verified tools | Cost of the run |
| --- | --- | ---: | ---: |
| Galculator | Linux desktop | 5 | $0.034 |
| Mousepad | Linux desktop | 5 | $0.026 |
| Todo | web app | 5 | $0.047 |
| LibreOffice Calc | large Linux desktop app | 4 | $0.060 |
| regex101.com | public web app | 3 | $0.227 |

## What this package is

nightskill runs as a set of services (API, worker, sandbox desktops, Postgres, the control room UI) started
with `docker compose up` from the repository. This package gives you:

- the `nightskill` command line, which talks to that API: start and control runs, follow the cost, run the
  generated tests and install the skills into your coding agent,
- `nightskill daemon`, which serves a **Windows** or **macOS** desktop as a sandbox slot
  (`pip install "nightskill[windows]"` or `pip install "nightskill[macos]"`),
- the extras the services use (`nightskill[server]`, `nightskill[sandbox]`).

## Quick start

```bash
git clone https://github.com/melih-unsal/nightskill.git && cd nightskill
cp .env.example .env        # add one key, for example ANTHROPIC_API_KEY=...
docker compose up           # then open http://localhost:5173

pip install nightskill
nightskill learn calculator --budget 0.10
nightskill install-skills calculator --agent claude
```

Web apps without Docker, everything in one process (embedded Postgres, headless Chromium):

```bash
pip install "nightskill[lite]"
ANTHROPIC_API_KEY=... nightskill learn https://some.site --lite --budget 0.5
```

See the [quick start](https://melih-unsal.github.io/nightskill/getting-started/) for the details.

## License

Apache License 2.0.
