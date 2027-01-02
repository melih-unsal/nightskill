# nightskill

**A copilot for Claude Code, Codex, Gemini CLI, Cursor and OpenClaw. It learns from your sessions, and the next ones need fewer tokens.**

<p align="center">
  <img src="https://raw.githubusercontent.com/melih-unsal/nightskill/main/docs/videos/learn-then-use.gif" alt="Two real runs, sped up and cut: nightskill learns Sweet Home 3D from its window, then Claude Code furnishes an empty flat with the tools" width="100%">
</p>

nightskill works in the background while you use Claude Code, and shows how many tokens were not sent.

```bash
uv tool install "nightskill[lite]"
nightskill copilot on
```

Then use Claude Code as always. nightskill puts away the tools that none of your sessions used, remembers what they found out about a project, and makes
[one call](https://nightskill.web.app/docs/jobs/) of a job that comes back. `nightskill copilot open` shows it. [How that works](https://nightskill.web.app/docs/copilot/).

For an app with no API, point nightskill at a web app or a Linux desktop app. Agents explore it through its screen, write an **MCP server** and
**Agent Skills** for it, and test every tool on the real app. The tools work in Claude Code, Codex, Cursor, Gemini CLI, Copilot CLI, OpenClaw and any MCP client.
Windows and macOS have drivers too, which are experimental.

- **Documentation:** https://nightskill.web.app/docs/
- **Source and demo videos:** https://github.com/melih-unsal/nightskill
- **Real runs with their outputs:** https://nightskill.web.app/docs/examples/

## Why

Computer use agents rediscover the same app on every task: screenshot, think, click, repeat. nightskill does
the discovery **once** and writes it down as code tested against the real app. After that your agent
calls a tool instead:

```text
> Which of our customers are still leads? Mark Barbara Liskov as active.

  admin_panel_filter_customers_by_status(status="Lead")       # one MCP call
  -> [{"name": "Barbara Liskov", "email": "barbara@clu.example", "company": "CLU Systems", "city": "Boston", "status": "Lead"},
      {"name": "Hedy Lamarr", "email": "hedy@spread.example", "company": "Spread Spectrum", "city": "Vienna", "status": "Lead"},
      {"name": "Linus Torvalds", "email": "linus@kernel.example", "company": "Kernel Co", "city": "Portland", "status": "Lead"}]
  admin_panel_change_customer_status(name="Barbara Liskov", status="Active")
  -> {"messages": ["The customer 'Barbara Liskov' was changed successfully."], "rows": [...]}
```

The tools return data, not screen text: the rows of a table as records keyed by its column headers, a form as
its fields, and the confirmation the app showed, as if the app had an API.

That admin panel has no API. Neither do most of the tools people use at work: an internal back office, an old
ERP screen, a government or bank portal, a desktop program.

| App | What it is | Verified tools | Cost of the run |
| --- | --- | ---: | ---: |
| Acme CRM | internal admin panel, no API | 9 | $1.29 |
| EspoCRM | open source CRM, real web app with a login | 12 | $0.30 |
| osTicket | open source help desk, staff panel with a login | 6 | $0.38 |
| HomeBank | personal finance desktop app | 12 | $0.23 |
| LibreOffice Writer | large Linux desktop app, the last of four runs | 32 | $0.49 |
| AbiWord | word processor | 5 | $0.17 |
| LibreOffice Calc | large Linux desktop app | 4 | $0.06 |
| Gnumeric | GNOME spreadsheet | 3 | $0.21 |
| gedit | GNOME text editor | 3 | $0.11 |
| Mousepad | Linux desktop text editor | 8 | $0.13 |
| regex101.com | public web app | 3 | $0.23 |
| Galculator | Linux desktop calculator | 12 | $0.16 |
| Todo | small web app | 6 | $0.21 |

## Quick start

```bash
uv tool install "nightskill[lite]"                         # or pipx, or pip in a virtual environment
nightskill init                                            # pick a model provider, check the key
nightskill learn https://your.app --lite --connect claude  # learn, test, install into Claude Code
nightskill learn slack --lite                              # or a name: the web app, or the app on this computer
claude "Add 'buy milk' to my tasks"                        # then just ask: the tools start what they need
```

No key yet? `uv tool install "nightskill[demo]"` and `nightskill demo` give Claude Code tested tools for an example
admin panel, with no API key and no Docker. Start Claude Code once the demo says it is ready.

## What you can do

| | Command |
| --- | --- |
| Learn an app: a name, a description or a link | `nightskill learn calculator` |
| Install one someone already learned | `nightskill hub search "spreadsheet"`, `nightskill install admin-panel` |
| Share yours, with your name on its tools | `nightskill hub publish APP` |
| Teach a task by doing it once in a browser | `nightskill record APP --name refund` |
| Decide which tools run and which never do | `nightskill policy APP`, `nightskill audit APP` |
| Test every tool and repair the broken ones, nightly | `nightskill heal APP`, `nightskill schedule APP --at 03:00` |
| Find bugs instead of learning | `nightskill qa URL` |
| Use the tools outside MCP | `nightskill export APP --as openapi` (or openai, anthropic, python, cli, rest) |
| Use the tools and start runs from Slack, WhatsApp or Telegram | `nightskill chat serve` |
| A "learned by nightskill" badge for the app's README | `nightskill badge APP` |

## What this package is

The command line, the skill hub, lite mode (one process, no Docker: embedded Postgres, a headless Chromium for
web apps, and a private desktop for the apps installed on your Linux computer) and `nightskill daemon`, which
serves a **Windows** or **macOS** desktop as a sandbox slot (`pip install "nightskill[windows]"` or
`pip install "nightskill[macos]"`). The full control room and the ready made Linux desktop run as services from
the repository:

```bash
git clone https://github.com/melih-unsal/nightskill.git && cd nightskill
cp .env.example .env        # add one key, for example ANTHROPIC_API_KEY=...
docker compose up           # then open http://localhost:5173
```

See the [quick start](https://nightskill.web.app/docs/getting-started/) and the
[command line](https://nightskill.web.app/docs/cli/) for the details.

## License

Apache License 2.0.
