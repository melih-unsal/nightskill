---
title: Build an MCP server for a web app that has no API
description: "Give Claude Code or another agent an internal web app that has no API. A complete MCP server of 50 lines with FastMCP and Playwright, tested on a Django admin, and what to add before others use it."
image: guides/img/crm-list.png
date: 2026-12-25
---

# How to build an MCP server for a web app that has no API

**Short answer.** Write one function for each task, let Playwright do the clicks in it, and offer the functions with FastMCP. The server below has two tools for an internal CRM, `add_customer` and `find_customers`, in about 50 lines. An agent then makes one call in place of ten clicks, and it does not need to see the page.

<figure class="ns-fig" markdown>
![The list of customers in an admin panel](img/crm-list.png)
<figcaption>The app: a Django admin with customers and orders. Many companies have something like this and no API for it.</figcaption>
</figure>

## First look for a hidden API

Open the developer tools, tab Network, and do the task once by hand. If the page itself loads its data from an address that answers with JSON, call that address from your server, with the same login. It is faster and steadier than clicking. Many older apps have nothing of the kind, and then you go on here.

## The server

```bash
pip install fastmcp playwright
python -m playwright install chromium
```

```python title="crm_server.py"
--8<-- "docs/guides/code/crm_server.py"
```

```bash
claude mcp add crm -e CRM_URL=http://localhost:8000/admin/crm/customer/ -- python crm_server.py
claude "Add Nora Lind, nora@example.com, from Birch Studio in Oslo to the CRM"
```

## What makes it a good tool

**It is a task, not a click.** `click(button)` and `fill(field, text)` would be general and leave all the thinking to the agent. `add_customer(name, email)` cannot be used wrongly in many ways.

**It returns the app's own words.** `The customer "Nora Lind" was added successfully.` comes from the page. So the tool cannot say "done" when it was not.

**It fails loudly.** The CRM refuses an email that it has already. The tool raises an error with the text of the form, and the agent can tell the user:

```text
not saved: Customer with this Email already exists.
```

**It says when it only reads.** `readOnlyHint` lets clients skip the question before a search.

## Before others use it

1. **Login.** Save a session and load it with `storage_state`: [how, and how to notice that it is over](save-login-session-playwright.md). The password does not belong into a tool's arguments, since the model reads those.
2. **One browser for all calls.** The example starts Chromium for each call, about one second. Keep one open with FastMCP's `lifespan` when that matters.
3. **Tests.** [Three tests with pytest](test-mcp-server.md) for exactly this server.
4. **Rights.** Give it a user of its own in the app, with only the rights it needs: [permissions](mcp-tool-permissions.md).
5. **Selectors that last**: [labels and roles, not positions](selectors-that-survive-a-redesign.md).

## How much work is it?

A CRM needs about ten tools: list, find, read and change, for customers and for orders. The first two are quick. The time goes into dates, dropdowns that load late, and lists with several pages.

## Questions

### Why not give the agent a browser?

For something that happens once, do that. For daily use each task then costs about a cent and 10 to 20 seconds, and it is a little different each time. [Measured](browser-agent-cost.md).

### Can Claude write the server?

Yes, and well, when it can open the app: give it Playwright MCP and let it do the task once before it writes the function. Then let it write the test, too.

### Is this allowed?

For your company's own tool ask whoever runs it. They may even have a database view for you. For a service of somebody else, read its terms.

### Does it work for desktop apps?

The same idea with another library in the functions: [automate a desktop app without an API](automate-desktop-app-without-api.md).

## The same without writing it

<video class="ns-video" src="../../demo-crm.mp4" poster="../../videos/posters/demo-crm.jpg" controls muted loop playsinline preload="none"
       aria-label="nightskill explores the Acme CRM admin panel and writes tools for it"></video>

[nightskill](../developers.md), our open source project, writes such servers. It opens the app, explores its forms and lists, writes the functions, and ships the ones whose test passed twice. For this CRM it made nine tools. The run on the video cost $0.46, other apps were between $0.06 and $2.69, see [the list](../examples.md). `nightskill demo` starts the CRM with its tools on your
computer, with no key, so that you can look at the result first.

## Read next

- [What MCP tool definitions cost](mcp-tool-definitions-cost.md): what each tool adds to a request.
- [When automation breaks after an app update](tools-break-after-app-update.md): notice it when the site changes.
- [Prompt injection in browser agents](prompt-injection-browser-agents.md): what a page can say to the agent.
