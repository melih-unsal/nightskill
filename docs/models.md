---
description: "Route every nightskill role to Anthropic, OpenAI, Gemini, Ollama or vLLM by alias, with fallbacks for missing keys."
---

# Model providers

Every role (orchestrator, explorer, task explorer, memory consolidator, L0 promoter, codegen, verifier, vision fallback)
asks for a model by alias, `PROVIDER.TIER`, in [`config/models.yaml`](https://github.com/melih-unsal/nightskill/blob/main/config/models.yaml). Providers
without a key are disabled and never crash a run: a role that asks for one falls back to an enabled
provider with the same tier, and the fallback is logged and shown in Settings.

| Provider | Enabled by | SMALL | MEDIUM | LARGE |
| --- | --- | --- | --- | --- |
| Anthropic | `ANTHROPIC_API_KEY` | `claude-haiku-5-5` | `claude-sonnet-5-5` | `claude-opus-5-5` |
| OpenAI | `OPENAI_API_KEY` | `gpt-6-luna` | `gpt-6.2-sol` | `gpt-6.2-astra` |
| Google Gemini | `GOOGLE_API_KEY` | `gemini-3.5-flash-lite` | `gemini-3.8-flash` | `gemini-4-carbon` |
| Ollama | `OLLAMA_BASE_URL` | `qwen3:4b-instruct` | `qwen3:14b` | `qwen3:32b` |
| vLLM | `VLLM_BASE_URL` | `Qwen/Qwen3-4B-Instruct-2507` | same | same |

The shipped profile is the **budget profile**: every role uses `ANTHROPIC.SMALL` with low effort, except the
code generator and the task explorer, which use `ANTHROPIC.MEDIUM`. The task explorer does the tasks you ask for
(`learn -t`): a few decisions that each must be right, where exploring an app is many that need not be. The code
generator is called a handful of times per run, reads what was learned
from the prompt cache, and decides which tools ship: on the same exploration of galculator it built 12 verified
tools against 9 on the small tier (two of those proved nothing), for about $0.08 instead of $0.006. For better
plans too, route the planner to a bigger tier, without editing files:

```bash
NIGHTSKILL_ROLE_ORCHESTRATOR=ANTHROPIC.MEDIUM
NIGHTSKILL_ROLE_CODEGEN=ANTHROPIC.SMALL             # back to the cheapest code generator
NIGHTSKILL_ROLE_TASK_EXPLORER=ANTHROPIC.SMALL       # and the cheapest explorer for your tasks
NIGHTSKILL_MODEL_ANTHROPIC_SMALL=claude-haiku-5-5     # swap the model behind an alias
NIGHTSKILL_DISABLED_PROVIDERS=openai,gemini            # ignore keys that are in your shell
```

or change them on the Settings page. The vision fallback needs a model that accepts images.
