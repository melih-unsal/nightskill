---
title: "Too many MCP tools: what their definitions cost, measured"
description: "20 MCP servers with 337 tools take 63,745 tokens before you ask anything. What a tool definition costs, why Claude Code is less affected now, and how to keep it small in other clients."
image: guides/img/tool-definitions.png
date: 2026-12-25
---

# How many MCP tools are too many?

**Short answer.** Count tokens, not tools. We counted 20 MCP servers: a tool definition took 130 to 525 tokens on average, and all 337 together 63,745. A client that sends all of them pays that with every request. Claude Code does not do that any more: it loads tool names at the start and a definition when it needs it. In your own code with the API, or in
a client without such a search, stay below about 10,000 tokens.

<figure class="ns-fig" markdown>
![Bar chart: tokens of tool definitions for all servers together and for eleven single ones](img/tool-definitions.png)
</figure>

| Server | Tools | Tokens | Per tool |
| --- | ---: | ---: | ---: |
| All 20 together | 337 | 63,745 | 189 |
| GIMP | 135 | 23,137 | 171 |
| OpenRocket | 31 | 16,288 | 525 |
| Playwright MCP | 25 | 7,312 | 292 |
| LibreOffice Writer | 32 | 4,268 | 133 |
| LibreOffice Calc | 13 | 2,662 | 205 |
| HomeBank | 14 | 2,131 | 152 |
| Inkscape | 10 | 1,905 | 191 |
| Calculator | 12 | 1,780 | 148 |
| Audacity | 4 | 963 | 241 |

<p class="ns-tested">Counted on 25 December 2026 with the token counting API for Claude Haiku 5.5: name, description and argument schema, as a client sends them. All servers but Playwright MCP are generated ones from our own hub.</p>

Playwright MCP is not one of the 20, it is there for comparison. OpenRocket has fewer tools than Writer and takes four times the tokens. Its tools have many arguments, and each argument has a name, a type and a description.

## What 63,745 tokens cost

| | First request | Each further request, from the cache |
| --- | ---: | ---: |
| Claude Haiku 5.5 | $0.008 | $0.0006 |
| Claude Opus 5.6 | $0.32 | $0.013 |

([Prices](https://platform.claude.com/docs/en/about-claude/pricing) of December 2026.) The money is mostly the first request. The two other costs are worse: the room in the context window that is gone, and the choice. A model that reads 337 descriptions picks the wrong one of two similar tools more often.

## Is it still a problem in Claude Code?

Much less. [Tool search is on by default](https://code.claude.com/docs/en/mcp): "Only tool names and server instructions load at session start". You can steer it:

| `ENABLE_TOOL_SEARCH` | What it does |
| --- | --- |
| not set | definitions are loaded when needed |
| `auto` | all definitions at the start while they take less than 10% of the context window |
| `false` | all definitions at the start |

What gets more important is the description, since the search reads it. "Runs the export" is not found by an agent that needs a PDF.

## If you write a client or a server

1. **Give a job its tools, not all tools.** An agent for reports does not need the image editor.
2. **One tool with a clear argument beats five tools.** `set_status(status)` in place of `set_active`, `set_lead`, ...
3. **But not one tool for everything.** `do(action, params)` saves tokens and hides what is possible. The model then guesses.
4. **Shorten argument descriptions first.** In our OpenRocket server they are most of the tokens.
5. **With the Claude API**, use the [tool search tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool) and load definitions late.

## Count your own server

```python
import asyncio
from pathlib import Path

import anthropic
from fastmcp import Client


async def main(server: Path) -> None:
    async with Client(server) as client:
        tools = [{"name": t.name, "description": t.description or "", "input_schema": t.input_schema}
                 for t in await client.list_tools()]
    count = anthropic.Anthropic().messages.count_tokens
    ask = [{"role": "user", "content": "x"}]
    empty = count(model="claude-haiku-5-5", messages=ask).input_tokens
    full = count(model="claude-haiku-5-5", messages=ask, tools=tools).input_tokens
    print(len(tools), "tools,", full - empty, "tokens")


asyncio.run(main(Path("server.py")))
```

Counting is free.

## Questions

### What takes more, definitions or results?

In most sessions the results. One look at a web page can be [56,109 tokens](playwright-mcp-token-usage.md), as much as 300 tools.

### Do skills have the same problem?

Less, since only the name and one line of each skill are loaded until it is used.

## Where the servers come from

The 20 servers were made by [nightskill](../developers.md), our open source tool that learns an app and writes an MCP server and skills for it. The large ones are why we counted: GIMP with 135 tools is too much for a client that loads all of it. [Here is how to use them with different agents](../coding-agents.md).

## Read next

- [Build an MCP server for a web app without an API](mcp-server-for-app-without-api.md): write a server with a few good tools.
- [Computer use vs MCP tools](computer-use-vs-mcp-tools.md): what tools save during the job.
- [Local models for computer agents](local-models-for-agents.md): where every token takes time.
- [GIMP with an AI agent](gimp-with-ai-agent.md): what the 135 tools are for.
