---
description: "Hard USD budgets per run, a cost entry for every model call, and traces and logs in Langfuse, Loki and Grafana."
---

# Cost and observability

- `NIGHTSKILL_MAX_RUN_USD` (default `0.50`): budget of one run. When it is reached the run pauses itself at
  the next safe point and the UI asks you to raise the budget or stop. `nightskill budget <run> 1.00`
  does the same from a terminal.
- `NIGHTSKILL_GLOBAL_MAX_USD` (default `4.50`): hard cap over all runs.
- Each task group gets a share of the remaining run budget and a step budget.
- Every model call writes a cost entry (tokens in, out, cache read and write, USD) linked to its Langfuse
  trace. The Cost page shows the totals by model, role, agent, group and run.

<p align="center">
  <img class="ns-shot" src="../screenshots/cost.png" alt="Cost page: 286 model calls over six runs for about 16 cents, split by model, role, agent and task group" width="85%">
  <br>
  <sub>All the real runs behind these screenshots: 286 model calls for about $0.16 on the small tier.
  Local models (vLLM, Ollama) show up at $0.</sub>
</p>

## Observability

- **Langfuse** (self hosted, `http://localhost:3000`): one session per run, one trace per model call,
  tagged with role, model alias and task group, with explicit token usage and cost.
- **Loki and Grafana** (`http://localhost:3001`): every service logs JSON through structlog with `run_id`,
  `agent_id`, `group_id` and `trace_id`. Alloy ships the container logs to Loki. The provisioned
  "nightskill" dashboard shows model calls, cost, vision usage, warnings and errors per run.
- **Hatchet** (`http://localhost:8888`): queue dashboard for runs, dreaming and generation jobs.

`nightskill hello` makes one tiny traced call and prints its Langfuse link: a quick end to end check.
