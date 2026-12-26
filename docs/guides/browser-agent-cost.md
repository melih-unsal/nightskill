---
title: What does a browser agent cost? Seven real jobs, measured
description: "Seven browser jobs with Claude Code and Playwright MCP cost $0.0045 to $0.0114 and took 8 to 20 seconds each. Where the tokens go, a formula for your own job, and four ways to pay less."
image: guides/img/agent-cost-jobs.png
date: 2026-12-25
---

# What does a browser agent cost?

**Short answer.** With a small model, about half a cent to one cent per job. Seven everyday jobs, done by Claude Code with Claude Haiku 5.5 and Playwright MCP, cost $0.0045 to $0.0114 and took 8 to 20 seconds each. A large model at 20 to 40 times the token price costs that much more. The number that
matters is how often you run the job: once it does not matter, 500 times a day it does.

<figure class="ns-fig" markdown>
![Bar chart: model cost of seven browser jobs, from $0.0045 to $0.0114](img/agent-cost-jobs.png)
</figure>

| Job | Agent: time | Agent: cost | Same job, saved as a command |
| --- | ---: | ---: | ---: |
| Order a product in a web shop, with name and zip | 19.9 s | $0.0098 | 1.8 s |
| Add a customer to a CRM, and an order for them | 15.7 s | $0.0114 | 1.8 s |
| Order three products in a web shop | 16.5 s | $0.0089 | 2.1 s |
| Add a lead from an email to a CRM | 11.0 s | $0.0057 | 1.4 s |
| An exchange rate of a past day | 7.9 s | $0.0045 | 1.6 s |
| The top 5 Hacker News stories on a topic | 9.4 s | $0.0045 | 2.0 s |
| The forecast for a city | 14.7 s | $0.0091 | 4.2 s |

The agent did each job once. The command ran six times, and the middle time is shown. A command asks no model, so its model cost is $0.

## Where the money goes

An agent pays for the page, not for the click. After each step it gets the new page as text and sends the whole conversation back to the model. So the bill grows with two things: how big the pages are, and how many steps there are.

One look at a page, counted for Claude Haiku 5.5:

| Page | Tokens |
| --- | ---: |
| A login page | 350 |
| A form with five fields | 2,491 |
| A list with 55 rows | 13,972 |
| The Hacker News front page | 17,193 |
| A long Wikipedia article | 56,109 |

[How this was measured, and how to make the looks smaller](playwright-mcp-token-usage.md).

## A formula for your own job

```text
cost of one job = sum over all steps of
    new tokens of the step x input price
  + tokens of the conversation so far x cache price
  + tokens the model writes x output price
```

An example with round numbers: 10 steps, 2,500 new tokens in each, 100 tokens written in each, Claude Haiku 5.5 ([prices](https://platform.claude.com/docs/en/about-claude/pricing) of December 2026: $0.10 in, $0.125 to write the cache, $0.01 to read it, $0.50 out, per million tokens):

```text
25,000 new tokens, written to the cache    $0.0031
112,500 tokens read again from the cache   $0.0011
1,000 tokens written                       $0.0005
                                           $0.0047   plus the start: system prompt and tools
```

With Claude Opus 5.6 ($5 to write the cache, $0.20 to read it, $20 out) the same ten steps come to $0.17.

!!! warning "The step at 100,000 tokens"

    For Claude Haiku 5.5 a prompt of more than 100,000 tokens costs five times as much per token. Two looks at a long article are enough to get there. One of our own trial runs with an agent that looked at the screen all the time cost $0.295 in place of about $0.05, for this reason alone.

## Four ways to pay less

1. **Smaller looks.** Let the agent search the page or read one table instead of the whole page. In our measurement that was 54,119 tokens against 314.
2. **A new conversation for each job.** Yesterday's pages are paid for again with every step.
3. **A small model for clicking.** Reading a form and typing five values does not need the largest one.
4. **Do not ask a model at all for the tenth run.** If the steps are always the same, they belong into a script: [how to get one from the agent's own session](claude-code-browser-session-to-script.md).

## Questions

### Is a screenshot cheaper than the page as text?

Often, yes. One picture of 1280 x 720 came to 1,197 tokens, whatever was on it. But the agent then has to guess where to click, needs more steps, and cannot read what is below the fold. In a comparison with desktop apps the way with pictures cost [eleven times as much](computer-use-vs-mcp-tools.md).

### What about hosted browser services?

They charge for browser minutes on top of the model. Count the minutes of a job, not only the tokens.

### Does an agent get cheaper the second time?

Not by itself. It reads the same pages again.

## About the last column

The commands in the table were made by [nightskill](../developers.md), our open source tool. It reads the session of Claude Code once, for $0.001 to $0.006, and writes the steps down as a command with inputs. It fits jobs that are always the same. When the job needs a decision, keep the agent. [All numbers and how we checked them](../jobs.md).

## Read next

- [Run an agent's task again without the LLM](run-agent-task-without-llm.md): the second run for $0.
- [Local models for computer agents](local-models-for-agents.md): no bill, but how long does it take?.
- [What MCP tool definitions cost](mcp-tool-definitions-cost.md): the part that you pay before the first question.
