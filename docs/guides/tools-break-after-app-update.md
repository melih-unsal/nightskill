---
title: "Automation breaks after an app update: find it early and repair less"
description: "UI scripts and agent tools break when an app is updated. How to notice it the same night instead of in the monthly report, which failures are dangerous, and how three broken tools were repaired for $0.03."
image: guides/img/heal-found.jpg
date: 2026-12-25
---

# What to do when an app update breaks your automation

**Short answer.** You cannot prevent it, so find it before your users do. Run one small check for each script every night, against a test account, and let it write to you only when something fails. Repair the one step that broke, not the script. And build scripts so that they stop when unsure, since a script that goes on after an update does more harm than one that stops.

<figure class="ns-fig" markdown>
![Terminal output: a table of tools, three of them broken, with the control that was not found](img/heal-found.jpg)
<figcaption>A nightly check after an update: three tools are broken, each with the name of the control that is gone.</figcaption>
</figure>

## What an update changes

| Change | What a script does | How bad |
| --- | --- | --- |
| A button has another name | finds nothing, stops | annoying |
| The page got a new design | depends on [the selector](selectors-that-survive-a-redesign.md) | annoying |
| A new required field | presses Save, and nothing is saved | bad, if nobody checks |
| Two buttons changed places | presses the wrong one | very bad |
| A "What's new" window | is blocked | annoying, the same day for everybody |
| Another date format | writes 3 April in place of 4 March | very bad, found in June |

The dangerous ones raise no error. Only a check of the result finds them.

## A check for each night

```python
"""check.py: does the important path still work? Exit code 1 when not."""
import sys
import uuid

from crm import add_customer, delete_customer, find_customers    # your own functions

email = f"check-{uuid.uuid4().hex[:6]}@example.com"
try:
    add_customer(name="Nightly Check", email=email)
    if email not in " ".join(find_customers(email)):
        sys.exit("add_customer said it worked, but the customer is not there")
finally:
    delete_customer(email)
```

```cron
0 3 * * *   cd /srv/crm-tools && python check.py || curl -s -d "CRM tools are broken" https://ntfy.example.com/my-topic
```

- **Read back what you wrote.** That catches the new required field.
- **A test account, or a test copy.** Never the real customers.
- **Silence means good.** A mail each morning is a mail that nobody reads.
- **Test the test:** rename a button in a copy and see if the message comes.

## Repair one step

1. **Which step?** A good script names it: `step 4: no button "Save"`. If yours says `TimeoutError` only, repair that first.
2. **Look at the page now**, with the same user. It may be a window in front, or a login that is over.
3. **Change the one line.** Then run the check.
4. **Keep the old version.** Git, always.

Ask an agent, if you like: give it the script, the error and a browser, and say "Repair only the step that fails. Do not change the others. Then run check.py." Without the second sentence you get a new script.

## Should it repair itself?

For finding a thing: yes, with limits. If "Company" is now called "Organisation", a model finds that out for a fraction of a cent, and you see it in the log.

For the button that sends, pays or deletes: no. "Save" may now be "Save and notify customer". Let a person look.

In our own tests with pages that we changed on purpose, 14 of 14 runs with a renamed field or a new window ended with the right record. With a renamed Save button or a missing field, 10 of 10 stopped and saved nothing. Both numbers matter, the second one more.

## Questions

### How often does it happen?

For an app that you run yourself: when you update it, so run the check right after that. For a service on the web: at any time, and not for all users on the same day.

### Is an API safer?

Much. An API has versions, and its changes are announced. A window has neither.

### Do AI agents with a browser have this problem?

Less, since they look at the page each time. They pay for that with time and money, and they do the wrong thing with the same confidence.

## The check in our tool

[nightskill](../developers.md), the open source project behind this site, keeps a test with each tool that it writes. `heal` runs them all on the app as it is now and learns only the broken ones again:

<video class="ns-video" src="../../videos/heal.mp4" poster="../../videos/posters/heal.jpg" controls muted loop playsinline preload="none"
       aria-label="nightskill heal: after the app renamed its controls, three broken tools are relearned and ship again"></video>

```bash
nightskill heal todo --check-only                                   # only look, no model
nightskill schedule todo --at 03:00 --lite --notify telegram        # each night
```

A to-do app had renamed its controls, and three tools were broken. They were learned again and passed their tests, for $0.03. A tool that sends something for real has no test of that kind, so there you still look yourself. [Details](../outputs.md).

## Read next

- [Test an MCP server with pytest](test-mcp-server.md): a test for each tool.
- [Run an agent's task again without the LLM](run-agent-task-without-llm.md): a scheduled job that needs this check.
- [Find broken links and console errors in CI](find-broken-links-console-errors-ci.md): for a site of your own.
