---
description: "Set up a nightskill development environment, run the tests and find your way around the code."
---

# Development

```bash
uv venv && uv pip install -e ".[server,sandbox,dev]"
docker compose up -d postgres redis desktop todoapp      # services the tests use
pytest                                                   # unit + database tests
NIGHTSKILL_RUN_LLM_TESTS=1 pytest -m llm                 # one real, very cheap model call
cd frontend && npm install && npm test                   # UI smoke tests
```

CI also tests what `pip install nightskill` gets: it builds the wheel, installs it with `[demo]` and with `[lite]`
in clean venvs outside the checkout, and runs `scripts/wheel_smoke.py` (the demo CRM's tools through MCP, and
`daemon --web-only` with no `DISPLAY` driving the example todo app). Windows and macOS install the wheel and run
`nightskill --version`. To run the smoke test yourself:

```bash
uv build && uv venv /tmp/w && uv pip install --python /tmp/w/bin/python "$(ls dist/*.whl)[demo]"
cd /tmp && PATH=/tmp/w/bin:$PATH /tmp/w/bin/python -I ~/nightskill/scripts/wheel_smoke.py demo
```

Project layout:

```
nightskill/
├── agents/        orchestrator, explorer sub-agent, tools, app graph, runs
├── drivers/       UIDriver, AT-SPI (Linux), UI Automation (Windows), AX (macOS),
│                  browser, remote, vision fallback, state hashing
├── memory/        L3, L2 dreaming, L1 retrieval, L0 promotion, embeddings
├── generation/    tool specs, FastMCP + SKILL.md rendering, test runner, install
├── models/        ModelRouter, pricing, traced LLM calls with budgets
├── queue/         TaskQueue: Hatchet, Celery, inline
├── sandbox/       slot daemon (one per desktop, any OS) and the platform aware slot pool
├── api/ cli.py    FastAPI backend and the command line
└── prompts/       versioned prompt files
frontend/          React control room
docker/            images and service configuration
scripts/           start the daemon on Windows (and Windows Sandbox) or macOS
```

Next to `cli.py`, one module per feature of the command line: `hub.py` and `hub_merge.py` (the skill hub),
`safety.py` and `runtime/ns_runtime.py` (the policy and audit log the generated servers use),
`heal.py` (heal, schedule, diff), `qa.py`, `record.py`, `export.py`, `chat.py` and `assistant.py` (Slack, WhatsApp and Telegram), `notify.py` (the report of a run in Telegram),
`badge.py`, `resolve.py` (the app finder), `java_bridge.py` (the library that shows Java apps), `setup_wizard.py` (`init`, `doctor --fix`), `progress.py` and
`errors.py` (what the terminal shows).

## Contributing

If nightskill taught your agent a new app, or you want it to, a star helps other developers find the
project. Issues with the app you tried and what it learned are just as welcome.

Contributions are welcome. Read [CONTRIBUTING.md](https://github.com/melih-unsal/nightskill/blob/main/CONTRIBUTING.md) for the setup, the test commands and
the conventions. A good first contribution is a new app in `config/apps.yaml` with a short report of what
nightskill learned about it.
