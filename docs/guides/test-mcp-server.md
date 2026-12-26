---
title: How to test an MCP server with pytest
description: "Test an MCP server through the protocol, the way an agent uses it: in memory with FastMCP's Client and pytest. Three tests that find the common faults, run against a server for a real app."
image: guides/img/crm-refused.png
date: 2026-12-25
---

# How to test an MCP server

**Short answer.** Use FastMCP's `Client` with your server object inside pytest. It speaks the real protocol, in memory, with no process to start. Test three things: every tool has a useful description, a call really changes the app (read it back with a second call), and a refused call comes back as an error and not as a friendly text.
No model is needed, so the tests are free and give the same result each time.

## The server under test

A small one for a CRM that has no API: `add_customer` fills in the web form, `find_customers` reads the list. [How it is made](mcp-server-for-app-without-api.md).

## The tests

```python title="test_crm_server.py"
--8<-- "docs/guides/code/test_crm_server.py"
```

```text
$ pytest -q
...                                                                      [100%]
3 passed in 4.57s
```

<p class="ns-tested">Run on 25 December 2026 with FastMCP 4.2 and Playwright 1.66 against a Django admin. In FastMCP before version 4 the schema is `tool.inputSchema`.</p>

## What each test is for

### The description test

An agent chooses a tool by its name and description. An empty one, or `"""Adds."""`, means that the tool is not used, or used wrongly. This test costs nothing and finds the tool that somebody added in a hurry.

### Read it back

The first version of many tools says "Customer added" as soon as the click did not fail. So ask the app, with another tool:

```python
call("add_customer", name="Test Person", email=email)
assert email in " ".join(call("find_customers", text=email))
```

If both tools use the same wrong page, this test does not see it. For a tool that matters, read the database or the file as well.

### An error must be an error

<figure class="ns-fig" markdown>
![The CRM refuses a customer because the email exists already](img/crm-refused.png)
<figcaption>What the app shows for the second customer. The tool has to pass this on.</figcaption>
</figure>

A tool that returns the text "Sorry, that did not work" was successful, as far as the protocol knows. Agents read quickly and go on. Raise an exception, and FastMCP sends `isError: true` with your text:

```python
errors = await page.locator(".errorlist li").all_inner_texts()
if errors:
    raise ValueError(f"not saved: {' '.join(errors)}")
```

## Five more faults worth a test

| Fault | The test |
| --- | --- |
| The tool works once and not twice | call it two times in a row |
| Names with an apostrophe, an umlaut or a comma | `name="Ren\u00e9e O'Brien, Jr."` |
| A list tool that gives 5,000 rows | `len(str(result)) < 50_000` |
| Two calls at the same time | `asyncio.gather` of two calls |
| The app is not running | stop it: is the message one that a person understands? |

## Try it by hand, too

```bash
npx @modelcontextprotocol/inspector python crm_server.py
```

The MCP inspector shows the tools in a browser, with a form for each. That is good for a first look, and it is no test.

## And with a real agent?

Once, before you give it to others. The question then is not whether the tool works but whether the agent finds it:

```bash
claude -p "Add Nora Lind, nora@example.com, to the CRM" --allowedTools "mcp__crm__*"
```

Then look into the app. This costs a cent or so, and the answer is a little different each time, so it does not belong in the tests that run with each commit.

## Questions

### Can I test a server that is not written in Python?

Yes. Give the client a command in place of the object: `Client(StdioTransport("node", ["server.js"]))`. The tests stay the same.

### How do I test tools that send or delete?

Against a copy of the app that you throw away. If there is none, test up to the last click and say in the description that the tool was not tested.

## Tests that nobody has to write

[nightskill](../developers.md), our open source project, writes MCP servers for apps, and a tool is only shipped when its test passed twice on a fresh copy of the app. Tools that send something for real are the exception: they ship untested and say so. [What such a server looks like](../outputs.md).

## Read next

- [MCP permissions](mcp-tool-permissions.md): decide what a tool may do.
- [When automation breaks after an app update](tools-break-after-app-update.md): run the tests every night.
- [Find broken links and console errors in CI](find-broken-links-console-errors-ci.md): the same idea for a website.
