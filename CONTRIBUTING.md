# Contributing to nightskill

Thanks for your interest. The first part needs no code. After it come the setup, the tests and the conventions.

## Teach nightskill an app

The most useful contribution needs no code. You need the app, a model key and half an hour or more, most of it waiting.

```bash
uv tool install "nightskill[lite]"
nightskill init                              # pick a model and check its key
nightskill learn APP --lite -t "a task" -t "another task"
nightskill hub publish APP --dry-run         # what would be shared, and what is still wrong
nightskill hub publish APP                   # opens the pull request
```

`APP` is an installed desktop app (`gedit`) or the address of a web app. The last command needs the
[GitHub CLI](https://cli.github.com), logged in: it makes your fork, adds `outputs/APP`, writes the index and opens the pull
request. Your GitHub name is kept with the tools you gave, and `nightskill install` thanks you by name. If the hub already has
the app, your tools are combined with the ones there.

Before you share:

- **Use made up data.** `report.md` and `app_graph.json` hold words the run saw on the screens. Read them.
- **Read the terms of a closed app.** Some forbid automation.
- **Tools that failed their test are not shared.** Two tools that work are worth more than ten that might.

What happens then: a check compares your files with what nightskill writes from the tool specs, so no program of yours has to
be trusted or run, and looks for keys and logins. A maintainer reads the commands that start the app and the words an agent
will see, and merges.

No idea which app? [30 apps that are not in the hub yet](.github/app-ideas.md).

When an app needs more than its name (a saved file to open, a way to reset it), add an entry to `config/apps.yaml` with how to
launch, find and reset it, a learning goal and a tool hint. Desktop apps must show an accessibility tree (GTK, Qt, Java Swing,
Electron, or a browser).

## Setup

```bash
git clone https://github.com/melih-unsal/nightskill.git && cd nightskill
cp .env.example .env                       # one model provider is enough
uv venv && uv pip install -e ".[server,sandbox,dev]"
docker compose up -d postgres redis desktop todoapp
```

Run the whole stack with `docker compose up`, or run the API and worker from your checkout
(`nightskill serve`, `nightskill worker`) against the services in compose.

## Tests

```bash
pytest                                     # unit and database tests (no model calls)
NIGHTSKILL_RUN_LLM_TESTS=1 pytest -m llm   # one real call to the SMALL tier, costs a fraction of a cent
pytest -m sandbox                          # drives galculator in the desktop container
cd frontend && npm test                    # UI smoke tests
```

Database tests create and drop a `nightskill_test` database on the compose Postgres (port 5439).
Model calls in tests are faked by the `fake_llm` fixture; please keep it that way, so the suite stays free.

## Conventions

- Python 3.12, type hints, small modules. Keep the agents' hot path free of model calls where code can decide.
- Prompts are versioned files in `nightskill/prompts/` (`name.vN.md`). Change a prompt by adding a new
  version and selecting it with `NIGHTSKILL_PROMPT_<NAME>=vN`, so runs stay reproducible.
- Every model call goes through `nightskill.models.llm.invoke` with a role, so it is routed, traced in
  Langfuse and counted against the budgets. Never call a provider SDK directly.
- New background work is a task in `nightskill/queue/tasks.py`, so it runs on Hatchet and Celery alike.
- Docs: plain, clear English, and the docs page of a feature in the same pull request as the feature.
- Errors the user sees say what happened and what to do next (`nightskill.errors.Problem`).
- A command that installs, registers or deletes something asks first, unless `--yes`.

## Issues

[Open an issue](https://github.com/melih-unsal/nightskill/issues/new/choose) with one of the templates: a bug, an
app you want learned (or one you tried, and what it learned), or an idea. For a bug, `nightskill doctor` output
and the run's `report.md` help most. Never paste API keys, passwords or saved sessions.

## Pull requests

Keep them focused, include tests, and describe what you verified. Run `pytest` and `npm test` first.

## Documentation

The site at https://nightskill.web.app/docs/ is built with MkDocs Material from `docs/` and
`mkdocs.yml`, and deployed by `.github/workflows/docs.yml` on every push to `main`. Preview it locally:

```bash
pip install "mkdocs-material==9.*"
mkdocs serve                                # http://127.0.0.1:8000
```

## Releasing

1. Set the new `version` in `pyproject.toml` and `nightskill/__init__.py` and merge it.
2. Either publish a GitHub release whose tag is `v` plus that version (for example `v0.2.0`), or run the
   Release workflow by hand (Actions, Release, Run workflow).
3. `.github/workflows/release.yml` builds the wheel and the source distribution, checks them and publishes them
   to PyPI when the repository variable `PYPI_PUBLISH` is `true` (a version already on PyPI is skipped). On a
   release it attaches the files to it; on a run by hand it then creates the release `v<version>` with notes
   generated from the merged pull requests, or replaces the files of that release when it exists.

PyPI publishing uses trusted publishing, so no token is stored. Once, on pypi.org: Account settings, Publishing,
add a pending publisher with project `nightskill`, owner `melih-unsal`, repository `nightskill`, workflow
`release.yml` and environment `pypi`. Then set `PYPI_PUBLISH=true` under Settings, Secrets and variables,
Actions, Variables, and run the Release workflow (or publish the next release).
