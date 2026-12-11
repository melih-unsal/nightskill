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
