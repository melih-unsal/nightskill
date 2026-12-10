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
- Docs: plain, clear English.

## Adding an app

Add an entry to `config/apps.yaml` with how to launch, find and reset it, a learning goal and a tool hint.
Desktop apps must expose an accessibility tree (GTK, Qt with AT-SPI, or a browser). Open a pull request
with the `report.md` nightskill produced for it.

## Pull requests

Keep them focused, include tests, and describe what you verified. Run `pytest` and `npm test` first.
