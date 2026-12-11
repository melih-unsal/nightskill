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
|               nightskill 0.1.0 is up               |
+----------------------------------------------------+
| Control room (UI):        http://localhost:5173    |
| API:                      http://localhost:8000    |
| Langfuse (traces, cost):  http://localhost:3000    |
| Grafana (logs):           http://localhost:3001    |
| Hatchet (queue):          http://localhost:8888    |
+----------------------------------------------------+
```

Logins: Langfuse `admin@nightskill.local` / `nightskill`, Grafana is open read only (admin / `nightskill`).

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
pip install -e .                       # the CLI, from the checkout; or: docker compose exec api nightskill learn calculator
nightskill learn calculator            # opens the live control room in your browser
```

The CLI talks to the API over HTTP, so run it next to a running `docker compose up`.

## Apps that are ready

Four apps are ready to learn without installing anything:

| App | What it is |
| --- | --- |
| `calculator` | galculator, a Linux desktop calculator |
| `texteditor` | Mousepad, a Linux text editor |
| `libreoffice-calc` | LibreOffice Calc, a large real app |
| `todo` | a small task manager web app |

For a smaller desktop image without LibreOffice, set `INSTALL_LIBREOFFICE=false` in `.env` and rebuild it.
Apps the app finder adds are kept in `data/apps.user.yaml`; hand written ones go in
[`config/apps.yaml`](https://github.com/melih-unsal/nightskill/blob/main/config/apps.yaml).

## Next steps

- [How it works](how-it-works.md): the planner, the explorers and the safety rules.
- [Operating systems](platforms.md): learn Windows and macOS apps through a small daemon.
- [Use with coding agents](coding-agents.md): Claude Code, Codex, Gemini CLI and Copilot CLI.
- [Local models](local-models.md): run everything with Ollama or vLLM.
