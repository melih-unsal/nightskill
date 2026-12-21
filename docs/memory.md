---
description: "nightskill's layered memory: raw L3 logs, L2 inferences from dreaming jobs, per agent L1 retrieval and L0 rules."
---

# Memory: L3, L2, L1, L0

```mermaid
flowchart TB
    classDef l3 fill:#1f2937,stroke:#9ca3af,color:#f3f4f6
    classDef l2 fill:#0f2233,stroke:#22d3ee,color:#e5e9f5
    classDef l1 fill:#1a1440,stroke:#8b5cf6,color:#e5e9f5
    classDef l0 fill:#2b2210,stroke:#fbbf24,color:#fef3c7

    L3["L3 raw<br/>every action, effect, screen, screenshot<br/>Postgres + runs/&lt;id&gt;/l3.jsonl"]:::l3
    L2["L2 inferences<br/>facts, procedures, warnings, UI patterns<br/>pgvector + markdown mirror, each with L3 references"]:::l2
    L1["L1 working memory<br/>per agent, rebuilt per screen<br/>vector search + ripgrep, token budget"]:::l1
    L0["L0 rules<br/>short, per app, always in the prompt<br/>versioned file data/memory/L0.md"]:::l0
    P(["agent prompt"])

    L3 -- "dreaming jobs (TaskQueue, async, parallel)" --> L2
    L2 -- "retrieve within L1_MAX_TOKENS" --> L1
    L2 -- "seen L0_MIN_OCCURRENCES times,<br/>confidence over L0_MIN_CONFIDENCE,<br/>auto or user approval" --> L0
    L1 --> P
    L0 --> P
```

- **Every memory item belongs to one app.** L3 rows, L2 inferences and learned L0 rules carry the app they
  were learned in, and an agent only loads its own app's memory, so the calculator's "main window" never
  turns up in a text editor's prompt. The only general rules are the hand-written seeds in
  [`config/l0_seed.md`](https://github.com/melih-unsal/nightskill/blob/main/config/l0_seed.md).
- **L3** is the raw log. It is never summarised in place.
- **L2** is produced by background *dreaming* jobs, 80 L3 rows per model call (action rows are skipped:
  the result row of the same step already says what was done). Each job claims a disjoint batch of L3 rows, so
  several can run in parallel while agents keep working. Every inference keeps references to the L3 rows
  that support it, and similar inferences are merged (their support grows instead of duplicating).
  L2 is stored in pgvector and mirrored as markdown under `data/memory/l2/` so agents can grep it.
- **L1** is built per agent and per screen from L2 by vector search plus exact ripgrep search, ranked and
  packed into a token budget (`L1_MAX_TOKENS`).
- **L0** holds a handful of rules that every agent of the app sees. Items come from L2 entries that were seen often
  (`L0_MIN_OCCURRENCES`) with high confidence (`L0_MIN_CONFIDENCE`); above
  `L0_AUTO_APPROVE_CONFIDENCE` they are approved automatically, otherwise they wait for you on the Memory
  page. Every change writes a new version of `data/memory/L0.md`.
- **Lessons** are the one memory that crosses apps: short, generic sentences about apps built with one toolkit
  (the AT-SPI toolkit name, such as Java's, else web or desktop), for example "in a Java app a tree row's text is in
  its tooltip". The explorer and codegen prompts show up to five of them. A few true ones ship in
  `nightskill/memory/lessons_seed.md`; a learn run adds one when its report shows a known pattern (the explorer
  went round in circles, a test was inconclusive), from a fixed list of sentences, so a lesson never holds an
  app's names, data or secrets. Learned lessons are kept, deduplicated and capped, in `data/memory/lessons.json`.

<p align="center">
  <img class="ns-shot" src="../screenshots/memory.png" alt="Memory page: L0 rules with their status, scope, confidence, how often they were seen and the L2 items behind them" width="85%">
  <br>
  <sub>L0 rules learned on real runs. Each one links to the L2 inferences it came from; candidates wait for approval.</sub>
</p>

Embeddings: by default a local open source model, **Qwen3-Embedding-0.6B** (1024 dimensions, via fastembed,
no API key, multilingual and strong on retrieval benchmarks for its size). Anthropic has no embedding model
of its own and recommends Voyage AI, so `NIGHTSKILL_EMBEDDING_PROVIDER=voyage` with `VOYAGE_API_KEY`
switches to `voyage-4-lite`. The vector store is **pgvector**: Postgres is already needed for runs,
checkpoints and the app graph, L2 lookups join with L3 references and filters in one transaction, the data
is small (thousands of items, not millions), and it is one service less to run than Qdrant.
