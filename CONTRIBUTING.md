# Contributing to nightskill

Thanks for your interest. This guide covers the setup, the tests and the conventions.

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

## Sharing an app you learned

The easiest contribution needs no code. Learn an app, then share it:

```bash
nightskill hub publish APP --dry-run     # only the checks: every part there, tests, no keys or sessions
nightskill hub publish APP               # forks, adds outputs/APP, rebuilds the index, opens a pull request
```

Your GitHub name is saved in the app's `contributors.json` with the tools you gave, and `nightskill install`
thanks you by name. If the hub already has the app, your tools are combined with the ones there.

## Adding an app to learn

Add an entry to `config/apps.yaml` with how to launch, find and reset it, a learning goal and a tool hint.
Desktop apps must expose an accessibility tree (GTK, Qt with AT-SPI, or a browser). Open a pull request
with the `report.md` nightskill produced for it.

## Issues

[Open an issue](https://github.com/melih-unsal/nightskill/issues/new/choose) with one of the templates: a bug, an
app you want learned (or one you tried, and what it learned), or an idea. For a bug, `nightskill doctor` output
and the run's `report.md` help most. Never paste API keys, passwords or saved sessions.

## Pull requests

Keep them focused, include tests, and describe what you verified. Run `pytest` and `npm test` first.

## Documentation

The site at https://melih-unsal.github.io/nightskill/ is built with MkDocs Material from `docs/` and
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
