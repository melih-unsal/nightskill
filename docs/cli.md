---
description: "The nightskill command line: start and control runs, inspect cost, test generated tools and install skills."
---

# Command line

```text
nightskill init                                  pick a model provider and a web search, check the keys, install the browser
nightskill learn URL --lite --connect claude     learn, test, then copy the skills and register the MCP server
nightskill learn APP [--budget USD] [--detach]   start a run, open the live page and follow it
nightskill learn APP -t TASK [-t TASK ...]       learn only these tasks, stop when they are reached (--targets-file F)
nightskill learn "a paint program"               APP may be a typo or a description: "did you mean ...?"
nightskill find QUERY                            the apps QUERY may mean, without starting anything
nightskill research APP [-t TASK] [--json]       what a run reads about the app first: its tasks, what never to do
nightskill learn URL --lite [--show-browser]     web apps without Docker, all in this process
nightskill learn NAME --lite                     a name: the web app, or the app installed on this computer
nightskill learn NAME --lite --desktops 2        a desktop app on Linux, on this many private desktops at the same time
nightskill learn NAME --sandbox                  lite mode with the app in a Docker container, not on this computer
nightskill learn NAME --lite --account           signed in as you, in a separate window on this computer
# The tools of apps learned with --lite start their own daemon in the background. By hand, to keep one up:
nightskill daemon --private [--port 7001]        a private desktop (Linux) where desktop apps and their tools run
nightskill daemon --private --account            the same with your own HOME, shown as a window (Xephyr)
nightskill daemon --sandbox [--port 7001]        the sandbox container where apps learned with --sandbox run
nightskill demo [--headless]                     the example CRM, a browser slot and its learned tools, no Docker
nightskill runs | status RUN | cost [RUN]        inspect runs and spend
nightskill pause | resume | step | stop RUN      control a run (resume also works after a restart)
nightskill speed RUN 2 | budget RUN 1.00         playback speed, raise the budget
nightskill generate RUN                          re-run generation for a run
nightskill repair APP [--tool T] [--lite]        relearn and retest the tools that stopped working on the app
nightskill test APP [--e2e]                      run the generated tests on this machine
nightskill failures [APP] [--auto-repair on]    the tools that broke in use lately; on: relearn them by itself
nightskill heal APP [--check-only] [--lite]      test every tool on the app now and repair the broken ones
nightskill schedule APP --at 03:00 [--lite]      heal every day (cron, or the Task Scheduler on Windows)
learn, heal and schedule --notify telegram        a report in Telegram when the run ends (heal: when something broke)
nightskill diff APP [--back N]                   what changed in the tools since an earlier version
nightskill run TOOL [NAME=VALUE ...]             run a learned tool once, without a model
nightskill run TOOL --fresh                      the same, with the desktop app opened anew first
nightskill run TOOL --from FILE                  once for each row of a CSV or Excel table (see Tables)
nightskill copilot check [--json]                what your sessions cost and what of it need not have been; changes nothing
nightskill copilot on | off                      works beside Claude Code, Codex, Gemini CLI, Cursor and OpenClaw and makes the next sessions need fewer tokens (see A copilot for your coding agent)
nightskill copilot [--json]                      what it put away, what it learned and what was not sent; copilot open: the same as a page
nightskill copilot now                           look at the sessions now, not in the background
nightskill copilot ahead | no-ahead              whether Haiku looks into a request before a larger model begins
nightskill copilot forget --project P --note N   take a note away for good
nightskill watch --connect claude                once: what Claude does in a browser or a git project becomes a command by itself (see One command, no model)
nightskill job save NAME [--input N=VALUE]       what your agent just did, as one command (see One command, no model)
nightskill run NAME [N=VALUE ...]                that job again, without a model; --show-browser: see it work
                                                    a model looks once at a step that does not work; --no-model: stop there; --no-compare: do not open
                                                    a saved record again to compare it
nightskill run NAME products=@FILE:COLUMN        an input that is a list, from a column of a table
nightskill run "WHAT YOU WANT DONE"              in your own words: a small model picks the job and its inputs; --no-code, --dry-run
nightskill job list | show NAME | delete NAME    the saved jobs
nightskill job share NAME                        a link of a job in a website, for others; --out FILE.yaml, --examples, --no-examples
nightskill run LINK [N=VALUE ...]                a job that somebody shared: shows it, asks, runs it; job add LINK keeps it only
nightskill ui                                    the same in the browser, with install buttons for your agents
nightskill install-skills APP [--agent A]        copy skills to claude, codex, cursor, gemini, copilot, openclaw or all
nightskill hub | install APP [--agent A]         apps already learned, and their skills and MCP server
nightskill hub search WORDS                      apps and tools in the hub that match ("word count")
nightskill hub publish APP [--dry-run]           share an app you learned: checked, then a pull request
nightskill hub contributors                      everyone who taught the hub an app, most tools first
nightskill hub combine APP FOLDER                combine another learned copy of APP into yours
nightskill badge APP [--format html]             the "learned by nightskill" badge for the app's README
nightskill policy APP [--mode M]                 which tools run and which never do
nightskill audit APP                             the last tool calls of APP and how they went
nightskill export APP [--as FORMAT]              OpenAPI, OpenAI or Anthropic tools, a Python module, a CLI, REST, ClawHub
nightskill qa URL|APP [--fail-on high]           find bugs instead of learning: errors, broken links, a11y
nightskill teach APP|URL "TASK"                  an agent does a task once, in a web or desktop app: it becomes a tool
nightskill teach APP "TASK" --after 'TOOL A=B'    the same, after a tool of the app put something there to work on
nightskill teach APP "TASK" --name X --replace   the same, in place of the app's tool X, once the new one passed its tests
nightskill teach APP "TASK" --no-research        the same without reading on the web first how the task is done
nightskill teach URL "TASK" --account            the same on a site you sign in to, once, in a window of its own
nightskill teach --mcp                           the same with your own agent: an MCP server with the actions
nightskill record URL|APP --name TAG             do a task once in a browser window: it becomes a tool
nightskill describe APP --name TAG "TEXT"        a skill from your words, using the app's tools
nightskill chat serve | chat try "TEXT"           use the learned tools from Slack, WhatsApp and Telegram
nightskill memory l0 | search Q | grep P | promote | approve ID | reject ID
nightskill providers | doctor | hello            check providers, services, slots and tracing
nightskill doctor --fix [--local]                repair the browser, folders, .env and local models (asks first)
nightskill daemon [--port 7101] [--host 0.0.0.0] serve this machine's desktop as a slot (Windows, macOS, Linux)
nightskill daemon --web-only                     serve a browser slot for web apps only
nightskill access URL                            open a web app locally and get past certificate errors, bot checks
                                                 and overlays (spend capped by NIGHTSKILL_GLOBAL_MAX_USD)
nightskill captcha URL [--record DIR]            open a page locally and solve its CAPTCHAs
nightskill session export URL [--cdp ADDR]       save a site's login from your running Chrome
nightskill session list | delete HOST            saved sessions (sites and counts, never values)
nightskill credentials set URL [--user NAME]     save a site's login: learn, teach and the tools log in with it
nightskill credentials list | delete HOST        saved logins (sites and user names, never passwords)
nightskill login URL                             log in once from the terminal, 2FA included; saves the session
```

`learn --lite` continues the app's last run when it did not finish (Ctrl-C, a crash); `--new` starts over.

In a terminal, `learn` asks two things before it starts, when it needs to: a Tavily key when no search key is
found ([Research before clicking](research.md#how-it-searches)), and "Is there anything in particular you want
nightskill to learn?" when no `-t` was given. For Slack, WhatsApp and other apps with a sign-in it also asks
whether to use your account in a separate window ([Your own account](accounts.md)). `--yes`, a script or
`NIGHTSKILL_NO_ASK=1` asks nothing.
`repair`, `heal`, `schedule` and `diff` are explained in [When the app changes](outputs.md#when-the-app-changes). `policy` and
`audit` are explained in [Safety](safety.md), `export` in [Export to other formats](export.md), `qa` in [QA mode](qa.md), `teach`, `record` and `describe` in [Teach by showing](record.md), `chat` in [Slack and WhatsApp](chat.md).

`access`, `captcha`, `session`, `credentials` and `login` are explained in [Hard to reach web apps](web-apps.md).
`research` is explained in [Research before clicking](research.md).

The CLI talks to the API over HTTP, so it works the same on the host and inside the containers
(`docker compose exec api nightskill runs`). `learn --lite` is the exception: it starts its own embedded
Postgres, API and sandbox slot (a browser, or a private desktop for a desktop app), see [Try it without Docker](getting-started.md#try-it-without-docker).

## From nothing to tools in one command

```bash
uv tool install "nightskill[lite]"                       # or pipx, or pip in a virtual environment
nightskill init                                          # provider, key (checked, saved readable by you only), browser
nightskill learn https://your.app --lite --connect claude
```

`--connect AGENT` (claude, codex, cursor, gemini, copilot, openclaw or all) waits for the run, then copies the verified skills into the
agent's folder, registers the MCP server with the agent's own `mcp add` (asking first, unless `--yes`), and prints a
first thing to ask, for example `claude "Use the nightskill-todo tools to add a new task to the list by its title"`.

`nightskill doctor` checks the services and what this machine needs; `--local` checks only this machine (lite
mode), and `--fix` repairs what it can here: it installs Chromium, creates the data and outputs folders, copies
`.env.example` to `.env`, pulls missing Ollama models, and updates the library that shows Java apps
(`libatk-wrapper-java`) when it is older than 0.44.

## Did you mean ...?

`nightskill learn` takes what you would type on the Runs page. An exact name starts right away. A typo
(`calculater`) is matched against the configured apps for free and asks "Did you mean calculator (Galculator)?".
A description (`"a paint program"`) or a link goes to the app finder, which answers with candidates; an app that
must be installed first is installed only after you pick it. `--yes` takes the best match without asking.
In lite mode a link is learned as it is. A name is matched against the configured apps that run here, the apps
installed on this computer and the web (`slack` offers the Slack app and https://app.slack.com), and you pick one.
On Linux the apt packages of that name are offered too: one you pick is installed with `sudo apt-get install`, and
sudo asks for your password in the terminal. With `--sandbox` the list holds the apps of the sandbox container and
the apt packages it can install, and a package is installed in the container, never on this computer.
When the API is not running, `learn` says so and offers `--lite`, and `find` still answers from the configured apps.

## Progress and cost

`nightskill learn` follows the run until it ends: the groups print as they change, and a live line at the bottom
shows the phase, the groups done, the steps, and the cost against the budget:

```text
exploring  groups 2/5  steps 34  $0.12 of $0.50 [#####---------------] 24%  3:12
```

The line turns yellow past 60% of the budget and red past 90%. `--detach` starts the run and returns;
`--no-progress` (or `NIGHTSKILL_NO_PROGRESS=1`) hides the line. In a pipe or in CI nothing is drawn, and the cost
is printed as a line each time another tenth of the budget is spent. Ctrl-C stops following, not the run.

## Share what you learned

`nightskill hub publish APP` shares an app you learned with everyone. The folder is checked first: every part is
there, the tools have tests, no file is over 10 MB, and no file holds an API key, a token, a private key, a saved
browser session or cookies. Then, with the GitHub CLI (`gh auth login` once), it forks the hub repository (the hub's
owner uses a branch of the hub itself), adds the app under `outputs/`, rebuilds the index and opens a pull request.
It calls only GitHub's REST API (`gh api`), so it also works where the CLI's other commands are not allowed. `--dry-run` only runs the checks and
says what is missing to share it. The programs in the folder are written again by your version of nightskill first.
On every pull request CI runs the same checks and compares every program with what nightskill writes from the tool specs. It runs
nothing of the shared app, and has no secrets. The start commands and the words an agent reads are listed for a person to
read before the merge.

Runs of the same app rarely ship the same tools, so an app the hub already has is combined, not replaced:
tools with the same steps become one (the hub's name stays, the tests of both are kept), new tools are added,
and a tool with the same name but other steps is replaced by the newer one, which was verified on the app as it
is now. The server, its tests and the skills are rendered again from the combined list, and `report.md` notes
what each contribution added. When the hub already has every tool as it is under your name, no pull request is opened.
`nightskill hub combine APP FOLDER` does the same on your machine.

Your GitHub name goes with what you share. Each app keeps a `contributors.json` with who gave which tools, and an
update keeps the earlier contributors. `nightskill hub` shows who taught each app, `nightskill install` thanks
them by name before it installs, and `nightskill hub contributors` lists everyone:

```text
Thank you to the people who taught nightskill HomeBank:
  @ada: 12 tools (homebank_list_payees, homebank_list_categories, homebank_list_all_transactions, ...)
```

## The "learned by nightskill" badge

Show in an app's README that AI agents can use it, and how many tools they get:

![learned by nightskill: 6 tools](https://img.shields.io/badge/learned%20by%20nightskill-6%20tools-6f42c1)

```bash
nightskill badge todo                   # Markdown; --format html or --format rst
```

Every learned app has a `badge.svg` and a `badge.json` next to its report, written whenever its tools are. The
command writes them again and prints the snippet to paste. For an app in the hub the badge reads the hub's
`badge.json` through shields.io, so it updates itself as the tools grow, and links to the app's page in the hub.
Any other app gets a static badge that needs no hosting (`--static` forces one, `--live` the other).

Every file in the hub's index has its SHA-256. `nightskill install` checks each download against it and installs
nothing when one does not match.

## When something fails

Every failure is printed as two lines: what happened, and what to do about it.

```text
error  Cannot reach the nightskill API at http://localhost:8000.
fix    Start it with `docker compose up`, or learn without Docker: nightskill learn URL --lite (or an app's name).
```

A missing extra names the `pip install` that adds it, a port you chose that is busy names the option that moves it (a busy default port moves to a free one by itself), and an error
of the API names the command that helps (`nightskill runs` for an unknown run). Set `NIGHTSKILL_DEBUG=1` to see
the full traceback of an unexpected failure.
