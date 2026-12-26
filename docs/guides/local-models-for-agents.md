---
title: "Local models for computer agents: how fast is Ollama without a GPU?"
description: "A 4B model with Ollama on 4 CPU cores needed 80 to 180 seconds for one agent step. What that means for desktop and browser agents, how large the prompts are, and which jobs a local model does well."
image: guides/img/window-tokens.png
date: 2026-12-25
---

# Local models for computer agents: is Ollama without a GPU fast enough?

**Short answer.** For an agent that you wait for, no. `qwen3:4b-instruct` with Ollama on 4 CPU cores took 80 to 180 seconds for one step, and a job has 10 to 50 steps. For work at night it can do. With a GPU a step takes seconds, and then the size of the model decides whether the plan is any good. The cheapest local agent is one that does not
ask a model at all for steps that repeat.

## Why it is so slow

It is not the answer, which has 50 words. It is the reading. An agent sends the state of the app with each step:

<figure class="ns-fig" markdown>
![Bar chart: tokens of the contents of five desktop windows, next to a screenshot](img/window-tokens.png)
</figure>

| One look at | Tokens |
| --- | ---: |
| Audacity | 847 |
| Inkscape, welcome window | 1,254 |
| LibreOffice Calc | 1,629 |
| GIMP | 2,729 |
| HomeBank with its lists | 9,970 |
| A CRM form in a browser | 2,491 |
| A long web page | 56,109 |

Add the instructions, the goal and the last steps, and our agent's prompts have about 4,000 tokens. At 80 seconds that is 50 tokens read per second. A graphics card reads thousands.

<p class="ns-tested">Tokens counted for Claude Haiku 5.5, Qwen counts a little differently. The step times are from a learning run on a demo CRM: 2 of 3 groups of tasks done in 27 minutes, at $0.</p>

So for a local agent on a CPU, small prompts matter more than a small model:

- Send the controls as text, not a picture. Vision models are slower still.
- Leave out what is not needed: rows of a table after the tenth, menus that are closed.
- Keep the fixed part at the start and the new part at the end. Ollama can then reuse what it has read already.

## Four settings that matter

```bash
ollama pull qwen3:4b-instruct
OLLAMA_KEEP_ALIVE=30m OLLAMA_CONTEXT_LENGTH=8192 ollama serve
```

1. **Context length.** The default can be as small as 4,096 tokens. A longer prompt is cut without an error, and the agent forgets its goal. Set it above your largest prompt.
2. **Keep it loaded**, or each step starts with loading the model.
3. **Take an instruct model.** The plain tag `qwen3:4b` is a model that thinks before each answer. On a CPU that is minutes for "press Save".
4. **One request at a time.** Two at once on 4 cores are both slower.

## What we would give to a small local model

This is our experience from such runs, not a scored test:

| Job | Local 4B model |
| --- | --- |
| Choose one of ten controls for a step | good |
| Take name, email and company from a text | good |
| Give a screen a title | good |
| Plan a job of 20 steps | poor |
| Write code that has to run | poor |

That leads to a split: a local model for the many small questions, a large one for the plan and the code, which are asked once.

## Questions

### Which model with a graphics card?

Take the largest instruct model with tool calls that fits with room for the context. For 12 GB something with 14 billion parameters, in 4 bit. Then test it with your own ten tasks, not with a list from the internet.

### Is it private?

The model is. Look at the rest of the program as well: a web search or an error report also sends data.

### Is it cheaper?

Compare honestly. A job in a browser cost about a cent with Claude Haiku 5.5, see [seven jobs](browser-agent-cost.md). For ten jobs a day that is $3 a month. Privacy is the better reason.

### vLLM or Ollama?

Ollama for one person. vLLM with an NVIDIA card when several agents ask at the same time.

## No model for the steps that repeat

A form with the same five fields needs a model the first time, at most. Our open source tool [nightskill](../developers.md) uses that: a model, local or not, learns the app once, and the result runs [as a command without one](../jobs.md). It works with Ollama and vLLM for all of it, or for the small questions only: [how to set that up](../local-models.md).

## Read next

- [Run an agent's task again without the LLM](run-agent-task-without-llm.md): use the slow model once, then no model.
- [Playwright MCP token usage](playwright-mcp-token-usage.md): how much a small context has to hold.
- [What MCP tool definitions cost](mcp-tool-definitions-cost.md): keep the list of tools short.
