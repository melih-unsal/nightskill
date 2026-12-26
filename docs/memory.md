---
description: "nightskill's layered memory: raw L3 logs, L2 notes and the app's manual from dreaming jobs, per agent L1 retrieval and L0 rules."
---

# Memory: L3, L2, pages, L1, L0

```mermaid
flowchart TB
    classDef l3 fill:#dedce8,stroke:#5c5a72,color:#1b1a2b
    classDef l2 fill:#ffffff,stroke:#8f8bdc,color:#1b1a2b
    classDef l1 fill:#ecebfb,stroke:#3b37c4,color:#1b1a2b
    classDef l0 fill:#ffd36e,stroke:#c79012,color:#1b1a2b

    L3["L3 raw<br/>every action, effect, screen, screenshot<br/>Postgres + runs/&lt;id&gt;/l3.jsonl"]:::l3
    L2["L2 inferences<br/>facts, procedures, warnings, UI patterns<br/>pgvector + markdown mirror, each with L3 references"]:::l2
    PG["Pages: the app's manual<br/>one per screen: purpose, how-tos, pitfalls<br/>memory_pages + markdown mirror, each line cites L2"]:::l2
    L1["L1 working memory<br/>per agent, rebuilt per screen<br/>page index, this screen's page, notes; token budget"]:::l1
    L0["L0 rules<br/>short, per app, always in the prompt<br/>versioned file data/memory/L0.md"]:::l0
    P(["agent prompt"])

    L3 -- "dreaming jobs (TaskQueue, async, parallel)" --> L2
    L2 -- "dreaming jobs: distil per screen" --> PG
    PG -- "retire notes newer evidence disproved" --> L2
    PG -- "index + current screen, memory_open for the rest" --> L1
    L2 -- "retrieve in what is left of L1_MAX_TOKENS" --> L1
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
  that support it, and similar inferences are merged (their support grows instead of duplicating). How close two
  must be depends on the embedder (0.70 for the hash one of lite mode, 0.90 for the neural ones, set from judged
  pairs of a real app's notes), and two notes of another kind, with different numbers ("length 15", "length 20"),
  or where only one says "does not" stay two. Duplicates stored by an older version are merged on the next run.
  L2 is stored in pgvector and mirrored as markdown under `data/memory/l2/` so agents can grep it.
- **Pages** are the app's manual, one page per screen: a line for the index, what the screen is for, how to do each
  task there step by step with the exact control names, and what goes wrong, every line citing its L2 notes. A note
  belongs to the screen its log lines come from in the app graph (a window, a tab of the main window, a web route),
  so no model guesses the topic. A second dreaming job writes them: after each consolidation it takes the screens with
  at least four new notes, one cheap call per screen with the old page, the notes oldest first and what the actions on
  that screen were seen to do; before the tools are generated it takes what is left. The same call names the notes
  that newer evidence disproved ("this button ignores clicks", from before a fix). Those become `superseded` and are
  not loaded again, by an agent, codegen or L0. nightskill checks each one: the replacement must have newer log lines,
  and a note a verified tool was built from is never retired. Pages are in Postgres and mirrored under
  `data/memory/pages/<app>/`, with an `index.md` you can read.
- **L1** is built per agent and per screen within a token budget (`L1_MAX_TOKENS`), from the top down: the index of
  the pages, the page of the screen the agent is on, then L2 notes by vector search plus exact ripgrep search. An
  agent reads the rest itself: `memory_open` for another page, `memory_search` and `memory_grep` for notes.
  Codegen reads the pages before the single notes.
- **L0** holds a handful of rules that every agent of the app sees. Items come from L2 entries that were seen often
  (`L0_MIN_OCCURRENCES`) with high confidence (`L0_MIN_CONFIDENCE`); above
  `L0_AUTO_APPROVE_CONFIDENCE`, or found again in a second run and seen twice as often as needed, they are approved
  automatically, otherwise they wait for you on the Memory page. A rule nightskill approved itself is demoted when
  all its notes are superseded. Every change writes a new version of `data/memory/L0.md`.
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

What this does to one real memory (OpenRocket, 7 learn runs in lite mode, 372 notes), on a copy, with
[`scripts/bench/memory.py`](https://github.com/melih-unsal/nightskill/blob/main/scripts/bench/memory.py). "Stale" is a
note that says to use the keyboard or that a control is not listed, true only of an older driver:

| | Before | Merged | With pages |
| --- | ---: | ---: | ---: |
| Active notes | 372 | 312 | 292 |
| Notes seen more than once | 3 | 33 | 32 |
| Stale notes in memory | 16 | 11 | 6 |
| Stale lines codegen reads | 10 | 7 | 4 |
| Notes codegen can cite as evidence | 80 | 80 | 152 |
| Approved L0 rules of the app | 0 | 0 | 4 |

The 19 pages took 16 seconds and $0.018 with Claude Haiku 5.5. How many notes a run retires varies with the model's
answers (20 to 50 in four runs on the same copy).

Embeddings: by default a local open source model, **Qwen3-Embedding-0.6B** (1024 dimensions, via fastembed,
no API key, multilingual and strong on retrieval benchmarks for its size). Anthropic has no embedding model
of its own and recommends Voyage AI, so `NIGHTSKILL_EMBEDDING_PROVIDER=voyage` with `VOYAGE_API_KEY`
switches to `voyage-4-lite`. The vector store is **pgvector**: Postgres is already needed for runs,
checkpoints and the app graph, L2 lookups join with L3 references and filters in one transaction, the data
is small (thousands of items, not millions), and it is one service less to run than Qdrant.
