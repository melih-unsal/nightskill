---
description: "Run nightskill with local models through Ollama or vLLM, including hybrid thinking models such as Qwen3."
---

# Local models

```bash
# Ollama (CPU or GPU). Pulls the models listed in OLLAMA_PULL_MODELS on first start.
echo "OLLAMA_BASE_URL=http://ollama:11434/v1" >> .env
docker compose --profile ollama up

# vLLM (NVIDIA GPU and the NVIDIA container toolkit). The `latest` image needs a recent driver;
# with an older one set VLLM_IMAGE_TAG to a tag built for your CUDA version (nvidia-smi shows it).
echo "VLLM_BASE_URL=http://vllm:8000/v1" >> .env
echo "VLLM_IMAGE_TAG=v0.34.0" >> .env        # CUDA 13.0 drivers
docker compose --profile vllm up
```

A vLLM server you already run on the host works too: set `VLLM_BASE_URL=http://host.docker.internal:8001/v1`
(or `http://localhost:8001/v1` for host commands) and name its model with `NIGHTSKILL_MODEL_VLLM_SMALL`.
Every role's `max_tokens` is a hard cap on local models too: it goes out as both `max_completion_tokens`
(read by vLLM) and `max_tokens` (the only one Ollama reads). For hybrid models such as Qwen3, roles with
`thinking: disabled` send `enable_thinking: false` (vLLM, SGLang) and `reasoning_effort: none` (Ollama), so
the model answers directly instead of spending its token budget on reasoning. Pick instruct models for the
small tier: Ollama's plain `qwen3:4b` tag is now the thinking-only Qwen3-4B-Thinking-2507, which reasons
before every answer whatever the switch says; the default `qwen3:4b-instruct` does not.

Then point roles at them, for example `NIGHTSKILL_ROLE_EXPLORER=OLLAMA.SMALL`. Local calls are traced and
counted like cloud calls, at zero cost. Small local models plan less well; a good split is a local model
for the explorer and the memory jobs, and a cloud model for planning and code generation.

## Without Docker: lite mode and a local Ollama

```bash
ollama pull qwen3:4b-instruct        # explorer, labels, memory jobs
ollama pull qwen2.5vl:7b             # the vision model: pages with no usable text, captchas
export OLLAMA_BASE_URL=http://localhost:11434/v1     # the /v1 matters
export NIGHTSKILL_DISABLED_PROVIDERS=anthropic,openai,gemini   # only for a fully local run
nightskill doctor                    # lists any model a role needs that Ollama does not have
nightskill learn http://localhost:8080/ --lite --goal "..."
```

With every cloud provider disabled, all roles fall back to the Ollama tier of the same size. `nightskill doctor`
and the start of a lite run say which model is missing and the `ollama pull` that fixes it. The vision model is
the one people forget: it is only called when a page has no usable text, so without the check a run can go on
for a while before it needs it. A run without it still works on pages with text; the vision steps are skipped.

## Which model on which machine

What we measured, on a learning run of the [demo CRM](https://github.com/melih-unsal/nightskill/tree/main/nightskill/demo/acme_crm):

| Machine | Explorer model | One explorer call | Run |
| --- | --- | --- | --- |
| 4 CPU cores, no GPU | `qwen3:4b-instruct` (Ollama) | 80 to 180 s (about 4k tokens in) | 2 of 3 task groups in 27 min, $0 |
| any machine | Claude Haiku, with Sonnet for codegen | a few seconds | whole run, 9 verified tools, $1.29 |

Each call stays small (the current screen as text plus the few memory items it needs, about 4k tokens), so
context length is not the limit for small models; speed is. On CPU a 4b model is usable for a small app if you
leave it running (it continues where it stopped: run the same command again). On a GPU, a larger instruct model
(`qwen3:14b` on MEDIUM, for example) plans better and is the next thing to try. Code generation decides which
tools ship, so a good split is a local model for exploring and the memory jobs and a cloud model for `codegen`
(`NIGHTSKILL_ROLE_CODEGEN=ANTHROPIC.MEDIUM`). If you measure another machine or model, a pull request that
adds a row is welcome.

## Guide

[How fast is Ollama without a GPU for an agent?](guides/local-models-for-agents.md) has the prompt sizes and step times.
