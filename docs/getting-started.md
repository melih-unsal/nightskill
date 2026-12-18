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
|               nightskill 0.6.0 is up               |
+----------------------------------------------------+
| Control room (UI):        http://localhost:5173    |
| API:                      http://localhost:8000    |
| Langfuse (traces, cost):  http://localhost:3000    |
| Grafana (logs):           http://localhost:3001    |
| Hatchet (queue):          http://localhost:8888    |
+----------------------------------------------------+
```

Logins: Langfuse `admin@nightskill.local` / `nightskill`, Grafana is open read only (admin / `nightskill`).

## Try it without Docker (web apps)

For a web app you only need Python 3.12 and a model key. Lite mode runs everything in one process: an
embedded Postgres with pgvector, an in-memory Redis, the inline queue, the API and a headless Chromium from
Playwright as the only sandbox slot.

```bash
pip install "nightskill[lite]"         # or: uvx --from "nightskill[lite]" nightskill learn ...
nightskill init                        # pick a model provider, check its key, install the browser
nightskill learn https://some.site --lite --budget 0.5
```

`nightskill init` saves the key in `.env`, readable by you only; `export ANTHROPIC_API_KEY=...` works too. Add
`--connect claude` (or `codex`, `gemini`, `copilot`, `all`) and the run ends with the verified skills copied into
that agent and its MCP server registered, after you say yes. No key yet? `pip install "nightskill[demo]"` and
`nightskill demo` run an example admin panel with its learned tools.

The link becomes an app entry in `data/apps.user.yaml` (the same one the app finder makes); the name of a web
app in `config/apps.yaml` works too. The terminal shows the plan, every step and the test results, and at
the end the cost, the verified tools and the outputs folder. Chromium is installed on the first run if
Playwright does not have it yet. When a frontend build is found (`npm run build` in `frontend/`, or
`NIGHTSKILL_UI_DIST`), the control room is served on the API's port and the live page opens.

| Option | Default | |
| --- | --- | --- |
| `--api-port` | 8100 | API and control room |
| `--daemon-port` | 7201 | the browser slot (`nightskill daemon --web-only`) |
| `--keep-open` | off | keep the API and the control room up after the run, until Ctrl-C |
| `--no-browser` | off | do not open the live page |
| `--new` | off | start a new run even when the app's last run did not finish |

Everything lives in `<data dir>/lite/` (the database in `pgdata/`, the logs in `nightskill.log` and
`daemon.log`), the tools in `outputs/<app>/`. Memory uses the hash embedder unless you set
`NIGHTSKILL_EMBEDDING_PROVIDER`. When the budget runs out the run does not wait for you: it generates and
tests the tools from what it learned. Desktop apps still need `docker compose up` (or `nightskill daemon`
on a Windows or Mac machine), and so do Langfuse, Grafana and Hatchet.

A run that did not finish (Ctrl-C, a crash, a reboot) is not lost. Run the same command again: it continues
that run from its last checkpoint, with what it already spent and learned. `--new` starts over instead.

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
- [Safety and approvals](safety.md): which tools run, which ask you first, and the log of every call.
- [When the app changes](outputs.md#when-the-app-changes): heal broken tools, nightly if you want.
- [Teach by showing](record.md): do a task once in a browser window, and it becomes a tool.
- [How it works](how-it-works.md): the planner, the explorers and the safety rules.
- [Operating systems](platforms.md): learn Windows and macOS apps through a small daemon.
- [Local models](local-models.md): run everything with Ollama or vLLM.
