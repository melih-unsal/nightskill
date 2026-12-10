# nightskill build task list

This file tracks the build plan by milestone. It is kept up to date as work lands.

Legend: `[x]` done, `[~]` in progress, `[ ]` not started.

## M1 Skeleton
- [x] Repo layout, pyproject, license, gitignore
- [x] `.env.example` documenting every variable
- [x] Config loader (`nightskill/config.py`), `config/models.yaml`, `config/apps.yaml`
- [x] `ModelRouter` with tier aliases, provider status, fallback
- [x] Cost tracker, pricing table, global and per run budget guard
- [x] Langfuse tracing of every LLM call (explicit usage and cost)
- [x] structlog JSON logging with run, agent and task ids
- [x] docker compose: postgres(pgvector), redis, hatchet-lite, langfuse (web, worker, clickhouse, minio), loki, grafana, alloy, api, worker, desktop, frontend, todoapp
- [x] Healthchecks and startup banner with URLs

## M2 Sandbox and drivers
- [x] Desktop image: Xvfb, openbox, tint2, AT-SPI, x11vnc, noVNC, multiple slots
- [x] Sandbox daemon per slot (snapshot, act, screenshot, launch, reset)
- [x] `UIDriver` interface, `LinuxAtspiDriver`, `BrowserDriver`, `RemoteDriver`
- [x] `WindowsUIADriver` (UI Automation) and `MacAXDriver` (AX API), sharing `NativeDriver` (tree walk, selectors, pynput input, scaled screenshots)
- [x] Cross platform slot daemon (`nightskill daemon`, token auth), platform aware slot pool (`NIGHTSKILL_EXTRA_SLOTS`), screenshot live view for host slots
- [x] Windows Sandbox / macOS start scripts, example Windows and macOS apps
- [~] Windows and macOS drivers verified on real machines (unit tested against a simulated tree only)
- [x] Vision fallback (`VisionLocator`)
- [x] galculator, mousepad and the todo web app work end to end

## M3 Single agent exploration
- [x] State hashing, app graph store
- [x] L3 writes (DB + JSONL + screenshots + snapshots)
- [x] Versioned few-shot explorer prompt
- [x] Explorer sub-agent graph (tested with a fake calculator), real exploration of calculator, texteditor and todo

## M4 Orchestrator and parallel sub-agents
- [x] Planner producing task groups with tools, budgets, dependencies
- [x] Parallel dispatch with sandbox pool
- [x] Pause, resume, step, stop, speed; Postgres checkpointer; resume after restart

## M5 Hierarchical memory
- [x] L2 dreaming jobs through TaskQueue (Hatchet, Celery, inline)
- [x] L2 markdown mirror, L3 references
- [x] L1 MemoryManager (pgvector + ripgrep, token budget)
- [x] L0 promotion with thresholds and approval, versioned file

## M6 Control room UI
- [x] Live page (noVNC, overlay, plan, L1, player controls, cost counter)
- [x] Timeline, Memory, Learned, Cost, Settings pages
- [x] WebSocket live updates

## M7 Generation and tests
- [x] Skill specs from verified knowledge
- [x] SKILL.md, FastMCP server, generated pytest tests, report.md, app_graph.json
- [x] Test runner against fresh sandbox, verified or failed status
- [x] Optional `claude` CLI end to end test (`nightskill test APP --e2e` on the host)
- [x] Install skills only on request

## M8 Cost and budgets
- [x] Cost page, per run budget auto pause, Langfuse links and cross check

## M9 Local models
- [x] Ollama compose profile started and checked (`nightskill hello` with qwen3:4b, $0, traced in Langfuse)
- [x] vLLM provider checked against a real vLLM 0.35 server (Qwen3-8B on the host GPU): plain call and explorer structured output, $0, traced in Langfuse. Local models get `enable_thinking: false` when the role disables thinking
- [x] vLLM compose profile started (image v0.34.0, Qwen3-4B-Instruct-2507 on the GPU): `nightskill hello` and explorer structured output from the api container, $0. The image tag is configurable (`VLLM_IMAGE_TAG`) because `latest` needs CUDA 13.2

## M10 README and diagrams
- [x] README, Mermaid diagrams, SVG architecture diagram, docs

## Real runs (budget: Anthropic SMALL tier only, total spend under $5)
- [x] calculator learned, tools verified (run calculator-12101330-f5eb: 5/5 tools verified, $0.014)
- [x] texteditor learned, tools verified (texteditor-12101351-3b1b: write_text, save_as verified; find/replace and count failed with reasons, $0.025)
- [x] todo web app learned, tools verified (todo-12101528-4483 with DOM hints: add, list, list_completed, mark_done, delete verified; tests set up their own data)
- [x] Pause, step, resume, restart resume and budget auto pause checked on a real run (todo-12101507-0b83, calculator-12101514-8dba)
- [x] Claude Code e2e with the generated MCP servers (calculator 2+3=5, todo add, texteditor write; haiku, about $0.004 each)
- [x] Definition of done checklist verified (all services healthy, all UI pages checked, Langfuse cost matches the in-app cost for todo-12101528-4483: $0.04729 over 68 calls, worker logs in Loki)
