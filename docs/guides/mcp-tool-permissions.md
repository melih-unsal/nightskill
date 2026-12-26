---
title: "MCP permissions: how to let an agent read an app but not delete anything"
description: "Block MCP tools that delete or send with deny rules in Claude Code, with a rule in the server itself, and with an account that has fewer rights. With settings you can copy and what readOnlyHint is worth."
image: guides/img/crm-list.png
date: 2026-12-25
---

# MCP permissions: let an agent read, but not delete

**Short answer.** In Claude Code add a deny rule such as `"mcp__crm__*delete*"` to `.claude/settings.json`. Deny rules win over everything else, and the agent does not even see a tool that is denied by name. That protects one client on one computer. For all clients, leave the tool out of the server or refuse there. And for real safety give the agent an
account in the app that cannot delete.

## In Claude Code

`.claude/settings.json` in the project, or `~/.claude/settings.json` for everything:

```json
{
  "permissions": {
    "allow": ["mcp__crm__find_customers", "mcp__crm__read_customer"],
    "ask":   ["mcp__crm__add_customer"],
    "deny":  ["mcp__crm__*delete*", "mcp__crm__send_*"]
  }
}
```

- The name is `mcp__SERVER__TOOL`, with two underscores each time.
- [The order is deny, then ask, then allow](https://code.claude.com/docs/en/permissions). The first match counts, however exact another rule is. So you cannot deny `mcp__crm__*` and allow one tool of it.
- Patterns are fine in deny and ask. In allow a pattern works only after a full server name.
- Put the file into git, and the whole team has the rules.

For a run without a person:

```bash
claude -p "Which customers are leads?" --allowedTools "mcp__crm__find_customers"
```

Here a tool that is not allowed is refused, since nobody can be asked.

## In the server

A rule in the client protects that client. The same server in another agent has no rules. So a server that you write can have a switch:

```python
import os

READ_ONLY = os.environ.get("CRM_READ_ONLY") == "1"

if not READ_ONLY:
    mcp.tool(add_customer)
    mcp.tool(delete_customer)
mcp.tool(find_customers, annotations={"readOnlyHint": True})
```

```bash
claude mcp add crm -e CRM_READ_ONLY=1 -- python crm_server.py
```

A tool that does not exist cannot be called, and it takes no tokens either.

## In the app

<figure class="ns-fig" markdown>
![List of customers in a Django admin](img/crm-list.png)
<figcaption>Django's admin has the rights view, add, change and delete for each kind of record. An "agent" user with only "view" needs no other rule.</figcaption>
</figure>

This is the strongest of the three, because it holds even when the agent finds another way: a shell, a browser, a script. It also puts the agent's own name into the app's history, so you see later who changed what.

## What are readOnlyHint and destructiveHint worth?

An MCP tool can say about itself that it only reads (`readOnlyHint`) or that it may destroy something (`destructiveHint`). Clients use that to decide when to ask. [The specification](https://modelcontextprotocol.io/specification/2025-06-18/server/tools) says to treat these as untrusted unless the server is trusted. They come from whoever wrote the server.

They are also often missing or too careful. In our own servers, which are generated, a tool is marked as reading only when that is certain. The result for a finance app: 2 of 14 tools have the mark, although 13 of them only read. A rule built on the mark is safe there and nearly useless.

So use names, not hints, for the rules that matter.

## Which one when

| You want | Use |
| --- | --- |
| "Ask me before it adds something" | an `ask` rule |
| "Never delete, on my computer" | a `deny` rule |
| "Never delete, whoever uses the server" | leave the tool out |
| "Never delete, whatever happens" | an account without that right |
| "Who did that?" | an audit log in the server, and an own user for the agent |

## Questions

### Does "do not delete anything" in the prompt help?

It lowers the chance. It is a wish, not a rule, and [text on a web page](prompt-injection-browser-agents.md) can wish for the opposite.

### Can I limit a tool by its arguments?

Claude Code can deny by a parameter: `mcp__github__create_pull_request(repo:acme-private*)`, from version 2.1.352 on.

### What about a tool that can do anything?

`run_sql(query)` or `execute(code)` cannot be limited by its name. Offer the three queries that are needed as three tools.

## How we do it

Every server that our open source tool [nightskill](../developers.md) writes checks a policy file before each call and keeps a log of all calls:

```bash
nightskill policy crm --deny "crm_delete_*"
nightskill policy crm --mode read-only --allow "crm_list_*"
nightskill audit crm --limit 20
```

It holds for every agent that uses the server. It has no question before a call: a tool runs or it does not. [The page about safety](../safety.md) has the rest.

## Read next

- [Build an MCP server for a web app without an API](mcp-server-for-app-without-api.md): put the rule into a server of your own.
- [Test an MCP server with pytest](test-mcp-server.md): check through the protocol what a tool really changes.
- [OpenClaw with desktop apps](openclaw-desktop-apps.md): the same care in OpenClaw.
