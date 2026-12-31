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

The shipped profile is the **budget profile**: every role that explores, teaches, or learns the tasks you ask for uses
`ANTHROPIC.SMALL` with low effort. `ANTHROPIC.MEDIUM` writes the tools when a whole app is learned, and finds what only
a picture shows.

The tasks you ask for (`learn -t`) are learned on the small tier alone since 0.9.4, the tools included (role
`task_codegen`). Measured with a limit of $0.15 to $0.20 a run:

| app | tasks | small tier only | small explores, medium writes the tools | medium only |
| --- | ---: | --- | --- | --- |
| CRM | 3 | 3 and 3 built, $0.07 and $0.08, 6.5 and 7 min | 3 built, $0.17, 8 min | |
| to-do list | 3 | 3 and 3 built, $0.04 and $0.05, 4 and 5 min | 3 built, $0.07, 3 min | 3 built, $0.19, 2.5 min |
| messenger | 2 | 2 and 2 built, $0.02 and $0.08, 3 and 8 min | 2 built, $0.11, 5.5 min | 1 built, $0.26, 2.5 min (stopped by the limit) |

The messenger's tool that sends is built and never tested, as always. The small tier is cheaper, and slower than the
medium one. One more run on the to-do list, before 0.9.4, built 1 of 3: nightskill's own check had refused a
right tool, and that check is fixed. `nightskill teach` runs on the small tier too ([measured](record.md#which-model)).

When a whole app is learned, the code generator is called a handful of times per run, reads what was learned from the
prompt cache, and decides which tools ship: on the same exploration of galculator it built 12 verified tools against 9
on the small tier (two of those proved nothing), for about $0.08 instead of $0.006. What was learned
about a big app is long, and then the medium tier can take most of a small budget ($0.22 on KeePassXC). So when what is left
of the budget does not pay for a whole generation with it, the small tier writes the tools. For better
plans too, route the planner to a bigger tier, without editing files:

```bash
NIGHTSKILL_ROLE_ORCHESTRATOR=ANTHROPIC.MEDIUM
NIGHTSKILL_ROLE_CODEGEN=ANTHROPIC.SMALL             # the cheapest code generator, for whole apps too
NIGHTSKILL_ROLE_TASK_EXPLORER=ANTHROPIC.MEDIUM      # a bigger model for the tasks you ask for
NIGHTSKILL_ROLE_TASK_CODEGEN=ANTHROPIC.MEDIUM       # and for writing their tools
NIGHTSKILL_MODEL_ANTHROPIC_SMALL=claude-haiku-5-5     # swap the model behind an alias
NIGHTSKILL_DISABLED_PROVIDERS=openai,gemini            # ignore keys that are in your shell
```

or change them on the Settings page. The vision fallback needs a model that accepts images.
