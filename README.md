<p align="center">
  <img src="docs/banner.svg" alt="nightskill: show it once, never do it again" width="100%">
</p>

<p align="center">
  <a href="https://github.com/melih-unsal/nightskill/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/melih-unsal/nightskill/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://pypi.org/project/nightskill/"><img alt="PyPI" src="https://img.shields.io/pypi/v/nightskill?label=PyPI&color=3b37c4&cacheSeconds=3600"></a>
  <a href="https://pepy.tech/projects/nightskill"><img alt="PyPI Downloads" src="https://static.pepy.tech/personalized-badge/nightskill?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=ORANGE&left_text=downloads"></a>
  <a href="https://nightskill.web.app/docs/"><img alt="Documentation" src="https://img.shields.io/badge/docs-nightskill.web.app-ff7a3d"></a>
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-3b37c4"></a>
</p>

<h3 align="center">For everyone who types the same things into the same websites.</h3>

<p align="center">Do it once yourself, let Claude, Codex or Cursor do it, or just say it. After that nightskill does the whole list by itself: no code, no AI bill.</p>

<p align="center">
  <a href="https://nightskill.web.app/docs/app/#get-it"><b>Get the app</b></a> &nbsp;&middot;&nbsp;
  <a href="https://nightskill.web.app/#demo"><b>Try the demo in your browser</b></a> &nbsp;&middot;&nbsp;
  <a href="#for-developers"><b>For developers</b></a>
</p>

<p align="center">
  <img src="docs/videos/nightskill-app.gif" alt="A real run of the app from the start: get the app, say which website, hand over one deal in a CRM by hand while the app looks on; the steps become a flow of cards; a sheet is dropped in, and the app does the other 28 deals in about 2 minutes without AI and opens each one again to compare it with the sheet" width="440">
  <br><sub>From the download to a finished list: do one deal by hand, drop in the sheet, and the app does the other 28 in about 2 minutes, without AI. Then it opens each one again to check it.<br>A real run in a CRM (Odoo Community) with made-up deals, sped up where it says so. <a href="docs/videos/nightskill-app.mp4">The 41 second video</a>, <a href="docs/videos/deals.mp4">another run</a></sub>
</p>

## The app

- **Teach it.** Do the job once in the window that opens, let your AI assistant do it, or say it in a sentence.
- **See it.** The job becomes a row of cards. Click one to change it.
- **Let it run.** Once, for every row of an Excel file, or each morning at eight.
- **Match two lists.** New prices and products, tracking numbers and orders, payments and invoices: the app finds what belongs together, asks when it is not sure, and enters the rest.

<p align="center">
  <img src="docs/screenshots/app-home.png" alt="The nightskill app with three flows: add a customer, today's euro rate and a leave request, and a field for the website of the next job" width="100%">
</p>

<p align="center">
  <img src="docs/videos/two-lists.gif" alt="A real run of the app in Odoo: a list of bank payments and a list of open invoices are given to it; 17 payments are sure, 18 take one click, and 3 stay out; one payment was entered by hand to show the steps, and the app enters the other 36 in 109 seconds without AI and opens each one again to compare it" width="440">
  <br><sub>Two lists, bank payments and open invoices: 17 were sure, 18 took one click, and the app made the 36 entries in 109 seconds, without AI.<br>A real run in Odoo Community with a made-up company, cut, and sped up where it says so. <a href="docs/videos/two-lists.mp4">The 33 second video</a>, <a href="https://nightskill.web.app/docs/app/#two-lists-what-belongs-together">how it works</a></sub>
</p>

<p align="center">
  <img src="docs/videos/receipts.gif" alt="A real run of the app: Claude submits one expense receipt, asks before it sends it, and the app keeps the steps as a flow of cards; then the app submits the other 40 receipts of a table in 12 seconds without AI" width="440">
  <br><sub>Claude submits one receipt for $0.0013, the app does the other 40 for $0. A real run on a demo expense page, sped up where it says so. <a href="docs/videos/receipts.mp4">The 40 second video</a></sub>
</p>

Your passwords and tables stay on your computer. It is for Windows, Mac and Linux, in English and Turkish.
[Get it](https://nightskill.web.app/docs/app/#get-it), or [read how it works](https://nightskill.web.app/docs/app/).

## For developers

**Your AI does the job once. After that, it's one command, no model, $0.** This is the command line tool that the app is built on.

<sub>For the jobs you repeat, on websites and in apps nightskill has learned. $0 is the model cost of each run. Learning uses a model once.</sub>

<p align="center">
  <img src="docs/videos/words.gif" alt="Real runs: Claude Code orders three products in a demo web shop once, in 23 seconds for $0.009; nightskill reads the steps in the background and turns them into a command that takes a list; the command orders the five products of input.csv in 2 seconds with no model; the same shop with a plain sentence takes nightskill 7 seconds and $0.0004, and Claude Code 24 seconds and $0.0085" width="100%">
  <br><sub>Claude does it once, nightskill learns it in the background, then it is a command for $0 or a sentence for $0.0004. Real runs in a demo shop; the clocks show the real seconds. <a href="docs/videos/words.mp4">The video</a>, <a href="https://nightskill.web.app/docs/jobs/#in-your-own-words">the numbers</a></sub>
</p>

### Let Claude do it once

```bash
uv tool install "nightskill[lite]"
nightskill watch --connect claude    # once; then use Claude Code as always
```

When Claude does something in its browser ([Playwright MCP](https://github.com/microsoft/playwright-mcp)), nightskill makes a
command of it by itself. You record nothing and teach nothing:

```bash
nightskill job list                                          # what it has learned
nightskill run saucedemo-place-order products=@input.csv:Item first_name=Ada last_name=Park zip=80202    # no model, $0
nightskill run "order what we still need from input.csv for Ada Park, zip 80202"                        # a small model picks the inputs
nightskill run add-crm-customer --from leads.csv status=Lead                                            # a whole table, $0
```

<p align="center">
  <img src="docs/videos/jit.gif" alt="Real runs: ten sessions of Claude Code each add one customer to a demo CRM, all ten right, together 2,133,242 tokens, seven of them with exactly the same 8 tool calls; nightskill watch reads a finished session and writes 7 lines of Playwright from it; the same ten customers with 0 tokens in 8.9 seconds; after a field on the page got another name the model looks at the page once, and the next run needs no model again" width="640">
  <br><sub>The same small job in 10 Claude Code sessions: 2,133,242 tokens. As a command: 0 tokens, 8.9 seconds. Real runs in a demo CRM. <a href="docs/videos/jit.mp4">The 44 second video</a>, <a href="https://nightskill.web.app/docs/examples/#the-same-job-ten-times">the numbers</a></sub>
</p>

In the shop above, Claude ordered three products; the command takes any number of them. With a sentence, a small model reads it and the files it names, once, and the
command still does the clicking: $0.0004 here, where Claude Code took $0.0085 for the same request
([the numbers](https://nightskill.web.app/docs/jobs/#in-your-own-words)).

Claude gets the job as a tool, too, and then makes one call instead of clicking through the pages. Jobs that only look something up are
checked with other inputs before they count. When Claude did not get it done, or you say that it was wrong, nothing is learned. Jobs that send, save or order are never tried by themselves. It needs no API key: without one, your own `claude` command
reads the session. [How it works, and what stays on your computer](https://nightskill.web.app/docs/jobs/#without-a-lesson-what-your-agent-does-in-its-browser).

## Send it to others

<p align="center">
  <img src="docs/videos/share.gif" alt="Real runs: Claude Code looks up a forecast on weather.gov once, in 15 seconds for $0.009; nightskill job share makes a link of it; a second, clean install with no Claude and no API key opens the link, sees the steps, says yes and gets the forecast for another city in 5 seconds for $0, then for the 10 stops of trip.csv in 31 seconds" width="100%">
  <br><sub>Claude does it once, then it is a link that others run for $0. Real runs on weather.gov, sped up where it says so. <a href="docs/videos/share.mp4">The 51 second video</a></sub>
</p>

```bash
nightskill job share city-forecast             # a link. The job is in the link itself, nothing is uploaded
nightskill run LINK city="Austin, TX"          # on any computer: no Claude, no API key, no model
```

They see what the job does and are asked before the first run. It runs in a window where they are signed in nowhere, and your logins are never in a link.
Try one: [the top Hacker News stories for a word](https://nightskill.web.app/docs/share/#1.fVPBUtswEP2VHR2IPQinHLiYxExvvbTDFG4YOoq9iTXIkpHWDZ6Qf-_KGEjaDr54tat97-1qdyesalHkorFn5LqzQM5rDEKKGkPldUfaWQ7fNggch2-qekQPP3AbYLoLbg3E4U4FgtZZamDtPCjYOl9LWA3QOW0p5ECaDMrpCMrWYLR9zJgsaHoVkSmzcUarrHJt9BN2QeR3Qm2VJqbYYLZx5JJZQ9SFfD4_Tplf1Yrwp7IbXEY936Ock6ce_bBcLMZ_UZwE52m5Gq5d1xvlNQ0nNHS4jPUMs_SSeQ_o8LcyPYMmsySFZQF3WZbVrupbtJSNiDdosOLcr8YkZTnLbiIOG-l9FoyuMPkizy_SrFVdEiLCDipnuVcKlhCOIT7yf43NAhVxLqeEjrv2WUqLpGCytV07CQeBVyCP1HvLEkb4HNRVpq1Ff4vPJKHxuB590ZAQ03JIPieMuAcgLy_siL7MY2cUVz8v-bPzjWQvvECMwf4S9mls9b0UHlUd33g3vrbIz6XoFBH6OHelGIWWIodSJFfXi_FY3D2U4v40LYUsLfBXiqj441acq_9cGvW-X3qdw6Is69N0Gkp--lbZQeTke5TC6FYTq1gsKtdbKgqxZ8HKhi36uBS8EG9LEEe-FO8zVgpYe9f-tRhH2xAQx7DRgeIOsGYcuWxRZLCYKi1yNielxZQr2TVWWHCatl3PwvOdGKmjcby6kSOg8lUzbaQKEOe9Bm3hILhyzxKM49IqFZCR8Vm1nYmawpOJC7qXYuzDvxyN20Js3Fs7mARs3664TYc4F2K_3_8B). [More about sharing](https://nightskill.web.app/docs/share/).

## Any app, with tools

nightskill explores a web or desktop app, even one with no API, and writes an MCP server for it: tools such as "add a
customer" or "export the image", each tested on the real app. Claude Code, Codex, Gemini CLI, OpenClaw or any
MCP client then makes one tool call instead of looping over screenshots.

What an agent did with those tools becomes one command, too, across several apps. Here is a report from HomeBank with a chart in LibreOffice Calc,
made by an agent once for $0.007, and then on new data with no model
([the video](docs/videos/one-command.mp4)):

```bash
nightskill job save month-report     # what your agent just did, in one app or in several
nightskill run month-report          # the same again, with no model
```

[More on jobs](https://nightskill.web.app/docs/jobs/).

## What your agent gets

Acme CRM is an admin panel with no API. nightskill learned it, and this is what its tools answer:

```text
> Which Acme CRM customers are leads? Make Linus Torvalds active.

  admin_panel_filter_customers_by_status(status="Lead")
  -> [{"name": "Barbara Liskov", "company": "CLU Systems", "status": "Lead", ...},
      {"name": "Hedy Lamarr", ...}, {"name": "Linus Torvalds", ...}]

  admin_panel_change_customer_status(name="Linus Torvalds", status="Active")
  -> {"messages": ["The customer 'Linus Torvalds' was changed successfully."], ...}
```

The tools click through the real app, with no model in them. They are plain files you can read before you run them:
[the MCP server](outputs/admin-panel/mcp_server/server.py),
[its tests](outputs/admin-panel/mcp_server/tests/test_admin_panel_tools.py),
[a skill](outputs/admin-panel/skills/admin-panel-filter-customers-by-status/SKILL.md) and
[the report of the run](outputs/admin-panel/report.md).

## Try it, no API key needed

```bash
uv tool install "nightskill[demo]"
nightskill demo
```

No [uv](https://docs.astral.sh/uv/getting-started/installation/)? `pipx install "nightskill[demo]"` does the same, or `pip` in a
virtual environment. It needs Python 3.12 or newer, which uv brings along, and no Docker. The first start downloads a
browser, about 210 MB.

This starts Acme CRM and gives its tools to Claude Code. **Wait until it says "Now ask Claude Code"**, because a session
opened earlier does not get the tools. Leave it running, and ask in a second terminal:

```bash
claude "Which Acme CRM customers are leads? Make Linus Torvalds active."
```

Then make one command of what it did, and run that with no model:

```bash
nightskill job save leads
nightskill run leads
```

No Claude Code? `nightskill run admin_panel_filter_customers_by_status status=Lead` calls a tool without any agent.

## Learn your own app

```bash
uv tool install "nightskill[lite]"
nightskill init                    # pick a model provider, check the key
nightskill learn https://your.app --lite --connect claude
```

Then just ask, in any folder, in your own words:

```bash
claude "Add 'buy milk' to my tasks"
```

nightskill's own agents do the learning, on the model you pick. Your agent uses the result: `--connect` takes `claude`,
`codex`, `cursor`, `gemini`, `copilot`, `openclaw` or `all`. There is nothing to start or keep open: the tool opens the app in the background when it is first used, and closes it
after half an hour without use. Not sure yet? `-t "export the image as png"` learns only the tasks you name.

## How it works

1. **Explore.** Agents click through the app in a sandbox. They read the accessibility tree, or the DOM on the web, and ask
   a vision model only when that is not enough. They never press a control that sends, buys or signs out.
2. **Write.** What they found becomes tools with typed arguments, and Agent Skills that say when to use them.
3. **Test.** A tool counts as verified only when its test passed twice in a row on a fresh copy of the app. The ones that
   failed are left out, and the report says why.
4. **Use, and repair.** The tools are a normal MCP server. When the app changes, `nightskill heal` finds the broken ones and
   learns only those again.

While it learns a website, nightskill never presses the button that sends, posts, buys or deletes, and adds nothing just to
delete it. Afterwards the tools do what you ask your agent for, without a second question, and answer the app's own "Delete
this task?" themselves. `nightskill policy APP` sets what may run.
[More on how it works](https://nightskill.web.app/docs/how-it-works/) and on [safety](https://nightskill.web.app/docs/safety/).

## A whole table, without a model

```bash
nightskill run homebank_add_transaction --from bank.csv account="Cheque account" --dry-run   # enters nothing yet
nightskill run homebank_add_transaction --from bank.csv account="Cheque account"             # row by row, with a progress bar
```

A learned tool runs once for each row of a CSV or Excel file. No model is asked, so it costs nothing however long the table is.
A row that was entered is never entered again, also after Ctrl-C or a crash. `nightskill ui` does the same in the browser.
[More on tables](https://nightskill.web.app/docs/tables/).

## Compared with screenshots and clicks

| Mirror, rotate, scale, brighten and export a photo in GIMP | Time | Cost | Actions |
| --- | ---: | ---: | ---: |
| Computer use: screenshots and clicks | 82 s | $0.138 | 69 screenshots, clicks and keys |
| **nightskill: tested tools** | **52 s** | **$0.073** | **6 tool calls** |

<sub>Median of 5 runs each with Claude Sonnet 5.5, the same prompt, and every export checked pixel by pixel: all 10
passed. nightskill's time includes starting GIMP; its server has 128 tools, from two learning runs. [The script](scripts/bench/gimp.py).</sub>

Computer use, browser-use and Playwright MCP have a model decide the steps while the task runs. That is the better choice
for something you do once. nightskill is for the apps your agent uses again and again.

## The same OpenClaw, 10x cheaper

<p align="center">
  <img src="docs/videos/openclaw.gif" alt="Two real runs side by side, sped up where the badge says so: the same message to OpenClaw alone and to OpenClaw with nightskill. Both read the spending per category in HomeBank, make a table and a chart in LibreOffice Calc and save a PDF. Alone $0.055, with nightskill $0.005" width="100%">
  <br><sub>One message to <a href="https://docs.openclaw.ai">OpenClaw</a>, with and without nightskill, same model (Claude Haiku 5.5). <a href="docs/videos/openclaw.mp4">The 44 second video</a></sub>
</p>

| Median of 3 runs each | OpenClaw alone, with its own `computer` tool | OpenClaw + nightskill |
| --- | ---: | ---: |
| Model cost | $0.055 | **$0.005** |
| Time | 2:09 min | **1:28 min** |
| Tool calls | 51 | **11** |
| Right PDF | 3 of 3 | 3 of 3 |

Both get it done. Alone, OpenClaw looks at a picture of the screen before every click; with nightskill it calls tools that were learned
from the app once. [How it was measured](https://nightskill.web.app/docs/examples/#one-message-two-apps-openclaw)

```bash
nightskill install homebank --agent openclaw
nightskill install libreoffice-calc --agent openclaw
```

## Do it once, and it is a tool

<p align="center">
  <img src="docs/videos/teach.gif" alt="A real run, cut: an agent finds the way from Berlin to Munich on OpenStreetMap once, nightskill makes a tool of it and tests it with other cities, and then one tool call answers for Paris to Lyon: 464 km, 4:57 hours" width="100%">
  <br><sub>A real run on openstreetmap.org, sped up where the badge says so, and cut. Map data from OpenStreetMap contributors. <a href="docs/videos/teach.mp4">The 54 second video</a></sub>
</p>

When you know the one task you want, show it once instead of learning the whole app. Who does it is up to you; the result is
the same tested tool. All three need nightskill once:

```bash
uv tool install "nightskill[lite]"
```

**nightskill's own agent** (uses the model key from `nightskill init`):

```bash
nightskill teach https://www.openstreetmap.org/directions "Get the driving directions from Berlin to Munich"
```

**Claude Code** (nightskill needs no key):

```bash
claude mcp add nightskill-teach -- nightskill teach --mcp
claude "Use nightskill-teach: open https://www.openstreetmap.org/directions, get the driving directions from Berlin to Munich, and save that as a tool"
```

**Codex** (nightskill needs no key):

```bash
codex mcp add nightskill-teach -- nightskill teach --mcp
codex "Use nightskill-teach: open https://www.openstreetmap.org/directions, get the driving directions from Berlin to Munich, and save that as a tool"
```

Then give the new tool to your agent, and ask for any two places:

```bash
nightskill install-skills www-openstreetmap-org        # or --agent codex
```

A lesson takes one to three minutes, most of it testing, and costs less than a cent with nightskill's own agent on Claude Haiku 5.5. It works for desktop apps too:
`nightskill teach gimp "Create a new image 400 pixels wide and 300 pixels high"`. [More on teaching](https://nightskill.web.app/docs/record/).

## What to know first

- **Learning costs time and money.** Most of the 20 apps in the hub cost under $0.40 each. GIMP, with 108 tools, took
  2 h 16 min and $2.94. Every run stops at its budget ($0.50 unless you change it).
- **The tools are as fast as the app.** They click through it, so a call takes seconds, not milliseconds. If your app has
  a good API or MCP server, use that.
- **Drawing on a canvas is hard.** Menus, forms and tables work best. Painting The Starry Night in GIMP scored 5 of 10.
- **Desktop apps on Windows and macOS** are learned on your own screen or in a VM:
  [how to set it up](https://nightskill.web.app/docs/platforms/).
- **Your data.** While it learns, the text of the app's screens goes to the model provider you pick, or stays with you on a
  [local model](https://nightskill.web.app/docs/local-models/). The command line tool has no telemetry, and the app
  [asks you first](https://nightskill.web.app/docs/privacy/).

## More demos

<p align="center">
  <img src="docs/videos/flat.gif" alt="A real run, sped up: Claude Code with Haiku 5.5 furnishes an empty 45 square meter flat in Sweet Home 3D with the tools nightskill learned. 18 pieces for 2,992 of 3,000 euro, 20 tool calls, 6.5 minutes, $0.02" width="100%">
  <br><sub>A real run, sped up. nightskill learned an interior design app from its window, then Claude furnished a flat with its tools, for $0.02. <a href="docs/videos/flat.mp4">The one minute video</a>, <a href="https://nightskill.web.app/docs/examples/#furnish-a-flat-sweet-home-3d">the numbers</a></sub>
</p>

- **GIMP**, learned by itself in 2 h 16 min for $2.94: 108 tools. Claude then made five remixes of the Mona Lisa.
  [Video](docs/videos/gimp-short.mp4), [numbers](https://nightskill.web.app/docs/examples/#remix-the-mona-lisa-gimp)
- **OpenRocket**, a rocket simulator: Claude made a model rocket fly 61% higher, in simulation.
  [Video](docs/videos/rocket.mp4), [numbers](https://nightskill.web.app/docs/examples/#tune-a-rocket-openrocket)
- **The Starry Night**, painted from scratch in GIMP: tools against screenshots and clicks.
  [Video](docs/videos/starry-night-race.mp4), [numbers](https://nightskill.web.app/docs/examples/#paint-the-starry-night-gimp)

## More commands

<details>
<summary>Your own account, the hub, repairs, exports</summary>

```bash
# Learn only the tasks you name, and stop when every one is reached
nightskill learn gimp --lite -t "scale the image" -t "export the image as png"

# Learn an app you are signed in to (Slack, WhatsApp), in its own window, without sending anything.
# You sign in once; afterwards: claude "Tell Ada on WhatsApp that I am on my way"
nightskill learn whatsapp --lite --account --connect claude -t "send a message to Ada"

# Show it yourself, in a browser window
nightskill record https://your.app --name refund

# Use apps others already learned, or share yours
nightskill hub search "spreadsheet"
nightskill install homebank --agent codex     # claude, codex, cursor, gemini, copilot, openclaw or all
nightskill hub publish my-app

# In OpenClaw: one command per app, then ask it in its chat ("Which payees are in HomeBank?")
nightskill install homebank --agent openclaw

# Keep the tools working when the app changes
nightskill heal my-app                        # test every tool now and repair the broken ones
nightskill schedule my-app --at 03:00         # the same, every night (--notify telegram: a message when something broke)

# Take the tools elsewhere
nightskill export my-app --as openapi,rest    # OpenAPI, OpenAI or Anthropic tools, Python, a CLI, a REST server
nightskill badge my-app                       # a "learned by nightskill" badge for the app's README
```

**Connecting an app later.** `--connect claude` gives the tools to Claude Code at the end of `learn`. If you left it out,
`nightskill install-skills my-app` does the same afterwards: it copies the skills and prints the command that registers
the tools (`--agent codex`, `cursor`, `gemini`, `copilot`, `openclaw` or `all` for other agents).

**Updating.** `pip install -U "nightskill[lite]"` is all. The apps you already learned update themselves, without
learning them again.

</details>

## Learn more

| | |
| --- | --- |
| [Quick start](https://nightskill.web.app/docs/getting-started/) | targets, web research, Docker and desktop apps |
| [Why nightskill?](https://nightskill.web.app/docs/developers/#why) | compared with computer use, browser agents and Playwright MCP |
| [Real runs](https://nightskill.web.app/docs/examples/) | apps from the hub, their tools and what each run cost |
| [Safety](https://nightskill.web.app/docs/safety/) | what may run, your own account, tools that act for real |
| [Command line](https://nightskill.web.app/docs/cli/) | learn, record, heal, policy, qa, hub and the rest |
| [How it works](https://nightskill.web.app/docs/how-it-works/) | the pipeline, memory and the control room |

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
