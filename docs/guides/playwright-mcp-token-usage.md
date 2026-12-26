---
title: "Playwright MCP token usage, measured: 350 to 56,109 tokens for one look"
description: "How many tokens Playwright MCP uses: 7,312 for its 25 tool definitions and 350 to 56,109 for one page snapshot. browser_find, depth and one table cut a long page from 54,119 to 314 tokens."
image: guides/img/mcp-snapshot-tokens.png
date: 2026-12-25
---

# How many tokens does Playwright MCP use?

**Short answer.** The definitions of its 25 tools take 7,312 tokens. One look at a page takes from 350 (a login page) to 56,109 (a long Wikipedia article). The agent gets such a look after nearly every click. To spend less, use `browser_find` (4,895 tokens on that long page), `browser_snapshot` with a
`depth` (4,610) or with a `target` (314 for one table), or start the server with `--snapshot-mode none`.

<p class="ns-tested">Measured on 25 December 2026 with Playwright MCP 0.0.88 and the token counting API for Claude Haiku 5.5. Other models count somewhat differently.</p>

<figure class="ns-fig" markdown>
![Bar chart: tokens of one snapshot for seven pages, next to a screenshot with 1,197 tokens](img/mcp-snapshot-tokens.png)
</figure>

| Page | Snapshot | Screenshot |
| --- | ---: | ---: |
| Login page (saucedemo.com) | 350 | 1,197 |
| Table with 20 rows | 2,190 | 1,197 |
| CRM form with 5 fields | 2,491 | 1,197 |
| A docs home page | 13,132 | 1,197 |
| CRM list with 55 rows | 13,972 | 1,197 |
| Hacker News front page | 17,193 | 1,197 |
| Wikipedia, "Web browser" | 56,109 | 1,197 |

This is why the numbers that you find online differ so much. People measured different pages.

## What a snapshot is

Playwright MCP does not send HTML. It sends the accessibility tree: each heading, link, field and button with its name and a `ref` that the agent can click.

```text
- textbox "Email:" [ref=e41]
- button "Save" [ref=e52]
```

This is a good format. The CRM form has 5 fields that matter, and the tree has all of them by name. The cost comes from everything else: menus, footers, 55 rows of a list.

## Four ways to make it smaller

<figure class="ns-fig" markdown>
![Bar chart: the same page read in five ways, from 54,119 down to 53 tokens](img/mcp-smaller-looks.png)
</figure>

| What the agent calls | Tokens | Good for |
| --- | ---: | --- |
| `browser_snapshot` | 54,119 | the first look at an unknown page |
| `browser_find` with `text: "Market share"` | 4,895 | "where is ...?" |
| `browser_snapshot` with `depth: 6` | 4,610 | the outline of a page |
| `browser_snapshot` with `target` set to one table | 314 | reading one part |
| `browser_evaluate` with one line of code | 53 | one value |

You do not call these yourself. Tell the agent, for example in `CLAUDE.md`:

```markdown
In the browser: look for things with browser_find first. Take a full browser_snapshot only
of a page you do not know. Read a table with browser_snapshot and its target.
```

### Turn off the snapshots after each click

```bash
claude mcp add playwright -- npx @playwright/mcp@latest --snapshot-mode none
```

Then a click answers without the page, and the agent asks for a look when it wants one. For work on long pages that helps. On small forms it costs an extra call for each step, and the default is fine.

### Mind the size limit

Claude Code writes a tool result of more than 50,000 characters to a file and gives the agent the path ([its documentation](https://code.claude.com/docs/en/mcp)). The Wikipedia page has 130,706 characters, so there the agent reads the file in parts. You do not pay for all of it, but for the extra steps.

## And the 7,312 tokens of definitions?

In Claude Code they are mostly not a problem any more. It loads only the names of MCP tools at the start and the full definition of a tool when it needs it. Clients that send all definitions with each request do pay for them each time: [what tool definitions cost](mcp-tool-definitions-cost.md).

## Measure your own page

```python
import anthropic

client = anthropic.Anthropic()
text = open("snapshot.txt").read()          # what browser_snapshot gave the agent
n = client.messages.count_tokens(model="claude-haiku-5-5", messages=[{"role": "user", "content": text}])
print(n.input_tokens)
```

Counting is free. Dividing characters by four is too low for snapshots: our seven pages had 1.9 to 2.7 characters per token, because of all the brackets and refs.

## Questions

### Is the Playwright CLI cheaper than the MCP server?

It can be, since it writes snapshots to files and the agent reads what it needs. With `--snapshot-mode none` and `browser_find` the difference gets small. If your agent has a shell and can write scripts, a script is cheaper than both.

### Are screenshots the better way?

1,197 tokens is little, but a picture has no refs. The agent sees "Save" and does not have a safe way to press it.

### Does a second look cost the same?

Yes, and the first one stays in the conversation as well.

## No look at all

If you do the same thing on the same site each day, the cheapest snapshot is none. We make [nightskill](../developers.md), which reads what Claude Code did with Playwright MCP and writes a command from it. The command clicks without asking a model. It works for steps that repeat, and not for exploring. [How that works](../jobs.md).

## Read next

- [What a browser agent costs](browser-agent-cost.md): the same in dollars, for seven jobs.
- [Turn a Claude Code browser session into a script](claude-code-browser-session-to-script.md): keep the steps and stop looking.
- [Prompt injection in browser agents](prompt-injection-browser-agents.md): what else is in a snapshot.
