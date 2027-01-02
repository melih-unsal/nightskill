---
description: "Install nightskill with docker compose, pick an app in plain words and start your first learning run."
---

# Quick start

Requirements: Docker with Compose v2, about 8 GB of free RAM, and one model provider (an API key or a
[local model](local-models.md)).

```bash
git clone https://github.com/melih-unsal/nightskill.git
cd nightskill
cp .env.example .env        # add one key, for example ANTHROPIC_API_KEY=...
docker compose up
```

When everything is healthy, the API prints where to go:

```text
+----------------------------------------------------+
|              nightskill 0.11.0 is up               |
+----------------------------------------------------+
| Control room (UI):        http://localhost:5173    |
| API:                      http://localhost:8000    |
| Langfuse (traces, cost):  http://localhost:3000    |
| Grafana (logs):           http://localhost:3001    |
| Hatchet (queue):          http://localhost:8888    |
+----------------------------------------------------+
```

Logins: Langfuse `admin@nightskill.local` / `nightskill`, Grafana is open read only (admin / `nightskill`).

## Try it without Docker

For a web app, or a desktop app installed on your Linux computer, you only need Python 3.12 and a model key. Lite
mode runs everything in one process: an embedded Postgres with pgvector, an in-memory Redis, the inline queue, the
API and one sandbox slot (a headless Chromium for a web app, a private desktop for a desktop app).

```bash
uv tool install "nightskill[lite]"     # or pipx, or pip in a virtual environment
nightskill init                        # pick a model provider and a web search, check the keys, get the browser
nightskill learn https://some.site --lite --budget 0.5
nightskill learn slack --lite          # a name works too: the web app, or the app installed here
```

`nightskill init` saves the key in `.env`, readable by you only; `export ANTHROPIC_API_KEY=...` works too. It also
asks for a search key (a free [Tavily](https://app.tavily.com) key is enough): before it clicks anything, a run reads
about the app on the web, see [Research before clicking](research.md). Add
`--connect claude` (or `codex`, `cursor`, `gemini`, `copilot`, `all`) and the run ends with the verified skills copied into
that agent and its MCP server registered, after you say yes. No key yet? `uv tool install "nightskill[demo]"` and
`nightskill demo` run an example admin panel with its learned tools. Start Claude Code once the demo says it is ready.

<video class="ns-video" src="../videos/learn.mp4" poster="../videos/posters/learn.jpg" controls muted loop playsinline preload="metadata"
       aria-label="nightskill learn todo --lite --connect claude: the agents explore a todo app, the tools are verified and connected to Claude Code"></video>
<span class="ns-caption">A real run, sped up: <code>nightskill learn todo --lite --connect claude</code> verifies its tools and connects them to Claude Code.</span>

`todo` is an example task list that ships with nightskill: outside Docker Compose, the browser slot serves it on
`http://127.0.0.1:8097/` (`NIGHTSKILL_TODOAPP_PORT`), during the run and later for its tools
(`nightskill daemon --web-only`). A link whose host does not resolve, or where nothing answers, stops the run
before anything is planned, with the reason.

The link becomes an app entry in `data/apps.user.yaml` (the same one the app finder makes); the name of an app in
`config/apps.yaml` works too. Any other name is looked up twice: in the apps installed on this computer (the menu
entries of Linux, snap and flatpak included, or `/Applications` on a Mac) and on the web (a small model call, or
`name.com` style guesses without a key). When both answer, you pick:

```text
? There is no app named 'slack' yet. Did you mean:
  1. Slack, the app installed on this computer (slack)
  2. Slack on the web: https://app.slack.com (you will be asked to sign in)
```

The terminal shows the plan, every step and the test results, and at
the end the cost, the verified tools and the outputs folder. Chromium is installed on the first run if
Playwright does not have it yet. When a frontend build is found (`npm run build` in `frontend/`, or
`NIGHTSKILL_UI_DIST`), the control room is served on the API's port and the live page opens.

| Option | Default | |
| --- | --- | --- |
| `--api-port` | 8100, or the next free port | API and control room |
| `--daemon-port` | 7201, or the next free port | the browser slot (`nightskill daemon --web-only`) |
| `--keep-open` | off | keep the API and the control room up after the run, until Ctrl-C |
| `--no-browser` | off | do not open the live page |
| `--new` | off | start a new run even when the app's last run did not finish |
| `--sandbox` | off | run the app in the sandbox container (Docker), not on this computer: see below |

When another program (or another run) has a default port, the run takes the next free one and says so. A port
you give with `--api-port` or `--daemon-port` is kept, and the run stops if it is taken.

Everything lives in `<data dir>/lite/` (the database in `pgdata/`, the logs in `nightskill.log` and
`daemon.log`), the tools in `outputs/<app>/`. Memory uses the hash embedder unless you set
`NIGHTSKILL_EMBEDDING_PROVIDER`. When the budget runs out the run does not wait for you: it generates and
tests the tools from what it learned. Langfuse, Grafana and Hatchet still need `docker compose up`.

### Desktop apps without Docker

On Linux, lite mode starts the app on a **private desktop**: its own virtual screen (Xvfb), home folder and
accessibility bus. The agents click and type there, never on your screen, and it works under X11 and Wayland
alike. The terminal says where it runs:

```text
Private desktop :70 on http://127.0.0.1:7201 (the app runs there, not on your screen)
```

With processors and memory to spare, the run starts up to three private desktops, and the agents learn different tasks, and
test the tools, at the same time. `--desktops 1` keeps it to one. An app that runs only once on a computer stays on one.

<video class="ns-video" src="../videos/desktop.mp4" poster="../videos/posters/desktop.jpg" controls muted loop playsinline preload="metadata"
       aria-label="nightskill learn galculator --lite: the app found on this computer runs on a private desktop while the agents learn it"></video>
<span class="ns-caption">A real run on Galculator, sped up: the name finds the installed app, the agents work on a private desktop (right) and the tools are verified.</span>

It needs a few system packages. When one is missing (or the app itself, when apt has it), `nightskill learn ...
--lite` names them and offers to install them with `sudo apt-get install`: sudo asks for your password in the
terminal and the run waits for it. Say no and it stops with the command to run yourself:

```bash
sudo apt install xvfb dbus-x11 at-spi2-core xdotool python3-gi python3-pyatspi libatk-adaptor
```

A name that is no app on this computer but an apt package (`nightskill learn "gnome mines" --lite`) is offered
in the "did you mean" list too, and installed the same way after a yes.

nightskill has to run on the same Python version as the system's (`/usr/bin/python3 --version`), because `python3-pyatspi`
is built for that one. `uv tool install` may take a newer one. nightskill then says so, with the command that installs it
again the right way: `uv tool install --reinstall --python /usr/bin/python3.12 "nightskill[lite]"`. A conda, pyenv or venv Python of
that version works too. The app must be installed on this computer; its program and window class come from its menu entry
and are saved in `data/apps.user.yaml`. After the run, the tools start a private desktop for the app by themselves,
off your screen, when your agent first uses them.

On a Mac there is no private desktop: lite mode asks first, then uses your own screen, so do not touch the mouse
during the run (or run `nightskill daemon` in a macOS VM, see [Operating systems](platforms.md)). Windows apps
need the daemon on a Windows machine or Windows Sandbox.

### The app in a sandbox container

The private desktop keeps the agents off your screen, but the app still runs as you, with your files. To keep it
off this computer altogether, add `--sandbox` (it implies `--lite`; it needs Docker, nothing else of the stack):

```bash
nightskill learn gnumeric --sandbox
nightskill learn "gnome mines" --sandbox     # not in the sandbox yet: installed in it with apt
```

Only the stack's desktop container starts, on `127.0.0.1`: its own display, accessibility bus and browser,
LibreOffice and a few small apps, and none of your files. The API, the database and the agents stay in this
process as in any lite run. The first run builds the image from the files that ship with nightskill (a few
minutes, once per version). Behind a proxy that re-signs HTTPS, set `NIGHTSKILL_CA_BUNDLE` to its CA and the
build trusts it ([details](web-apps.md#behind-a-tls-inspecting-proxy)). An app it lacks is installed **in the container** with apt (never on this computer),
and the container is saved as a local image (`nightskill-desktop:<version>-apps`) so later runs and the tools
find it. Web apps work too: they open in the container's browser.

After the run, the tools start the container by themselves when your agent first uses them. To watch its screen in a
browser, start it yourself before that:

```bash
nightskill daemon --sandbox --port 7001 --vnc-port 6081
```

A run that did not finish (Ctrl-C, a crash, a reboot) is not lost. Run the same command again: it continues
that run from its last checkpoint, with what it already spent and learned. `--new` starts over instead.

## Which install

| You want | Install | Needs |
| --- | --- | --- |
| Web apps | `uv tool install "nightskill[lite]"` | Python 3.12 and one model key (or a [local model](local-models.md)) |
| Desktop apps on your Linux computer, no Docker | `uv tool install "nightskill[lite]"` | the same, plus the packages in [Desktop apps without Docker](#desktop-apps-without-docker) |
| The example, no key | `uv tool install "nightskill[demo]"` | Python 3.12 |
| Any desktop app, and the control room | `git clone`, then `docker compose up` | Docker with Compose v2, about 8 GB of free RAM |

[uv](https://docs.astral.sh/uv/getting-started/installation/) puts `nightskill` on your PATH in an environment of its own, and brings
Python 3.12 when you do not have it. `pipx install` does the same. Plain `pip install` works in a virtual environment; outside of one,
newer Linux distributions and Homebrew refuse it (`externally-managed-environment`).

Windows and macOS apps run through `nightskill daemon` on that machine ([Operating systems](platforms.md)).

## Learn only what you need

Name the tasks you want with `-t` (`--target`), in your words: the run learns only those and ends when every one is
reached. Repeat `-t`, or give a file with one task per line (`--targets-file tasks.txt`). Without any,
`nightskill learn` asks "Is there anything in particular you want nightskill to learn?" in the terminal (press
Enter to learn the whole app), and the Runs page of the control room has the same optional field.

```bash
nightskill learn gimp --lite -t "scale the image" -t "export the image as png"
```

Apps you are signed in to, such as Slack or WhatsApp, are learned with `--account`, in a separate window on your
computer, without sending or changing anything: see [Your own account](accounts.md). Tasks that act for real
(send, post, buy) are learned up to the last control and ship untested when the model is confident enough: see
[Tools that act for real](safety.md#tools-that-act-for-real).

## What you can do

| | Command | What it does |
| --- | --- | --- |
| Learn an app | `nightskill learn calculator` | a name, a description ("a paint program") or a link; it asks "did you mean ...?" when unsure |
| Learn only what you need | `nightskill learn gimp -t "flip the image"` | the run learns those tasks and stops when every one is reached; `nightskill research APP` shows what it found on the web first ([Web research](research.md)) |
| Learn it signed in as you | `nightskill learn slack --lite --account` | Slack, WhatsApp and other apps with a sign-in, in a separate window on your computer ([Your own account](accounts.md)) |
| Install a learned one | `nightskill install admin-panel` | apps already learned are in the [hub](hub.md) |
| Teach by doing | `nightskill teach APP "Add a task"` | an agent does a task once, in a web or desktop app; it becomes a tested tool ([Teach by showing](record.md)) |
| Teach by showing | `nightskill record APP --name refund` | do a task once in a browser window; it becomes a tested tool ([Teach by showing](record.md)) |
| Decide what runs | `nightskill policy APP` | `--mode read-only` lets only tools that read run, `--deny TOOL` stops one; `audit` shows every call ([Safety](safety.md)) |
| Keep tools working | `nightskill schedule APP --at 03:00` | every night: test each tool, repair the broken ones, `diff` what changed ([Healing](outputs.md#when-the-app-changes)) |
| Find bugs instead | `nightskill qa URL` | console errors, broken links, failed requests, accessibility issues; JUnit for CI ([QA mode](qa.md)) |

Also: [export](export.md) the tools as OpenAPI, OpenAI or Anthropic tool schemas, a CLI or a REST server; use
the tools from [Slack, WhatsApp or Telegram](chat.md); add a "learned by nightskill" badge to an app's
README with `nightskill badge APP`. Every command: [Command line](cli.md).

## Your first run

1. Open the **Runs** page and type what to learn: an app's name ("LibreOffice Calc"), what it is ("a paint
   program") or a link to a web app.
2. The [app finder](how-it-works.md#choosing-an-app-the-app-finder) checks what the sandbox already has, asks
   "did you mean ...?" when it is not sure, and offers to install a missing app with apt. It installs
   nothing until you say yes.
3. Set a budget (for example `0.25` USD) and press **Start learning**.
4. Watch the agents on the **Live** page. Pause, step or stop at any time.
5. When the run ends, the **Learned** page lists the verified tools, the report and the MCP server.
   [Install the skills](coding-agents.md) into your coding agent from there.

From a terminal:

```bash
pip install nightskill                 # the CLI; or: docker compose exec api nightskill learn calculator
nightskill learn calculator            # opens the live control room in your browser
```

The CLI talks to the API over HTTP, so run it next to a running `docker compose up`.

## Apps that are ready

These apps are ready to learn without installing anything:

| App | What it is |
| --- | --- |
| `admin-panel` | the Acme CRM, a Django admin with no API (`nightskill demo`, or `docker compose up adminpanel`) |
| `libreoffice-writer` | LibreOffice Writer, a large real app |
| `calculator` | galculator, a Linux desktop calculator |
| `texteditor` | Mousepad, a Linux text editor |
| `libreoffice-calc` | LibreOffice Calc, a large real app |
| `todo` | a small task manager web app |
| `homebank` | HomeBank, personal finance, opened on its own sample file |
| `abiword` | AbiWord, a word processor |
| `gnumeric` | Gnumeric, the GNOME spreadsheet |
| `gedit` | gedit, the GNOME text editor |

For a smaller desktop image without LibreOffice, set `INSTALL_LIBREOFFICE=false` in `.env` and rebuild it.
Apps the app finder adds are kept in `data/apps.user.yaml`; hand written ones go in
[`config/apps.yaml`](https://github.com/melih-unsal/nightskill/blob/main/config/apps.yaml).

## Next steps

- [Use with coding agents](coding-agents.md): install the skills, or apps someone already learned from the hub.
- [Safety](safety.md): which tools run, which never do, and the log of every call.
- [When the app changes](outputs.md#when-the-app-changes): heal broken tools, nightly if you want.
- [Teach by showing](record.md): do a task once in a browser window, and it becomes a tool.
- [How it works](how-it-works.md): the planner, the explorers and the safety rules.
- [Operating systems](platforms.md): learn Windows and macOS apps through a small daemon.
- [Local models](local-models.md): run everything with Ollama or vLLM.
