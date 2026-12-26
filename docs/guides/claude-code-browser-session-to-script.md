---
title: Turn what Claude Code did in the browser into a script
description: "Claude Code solves a browser job once. Three ways to keep the steps and run them again without tokens: ask for a script, read the session file, or let a tool watch. With times and limits of each."
image: guides/img/watch-run.jpg
date: 2026-12-25
---

# How to turn a Claude Code browser session into a script

**Short answer.** Ask for it at the end of the session: "Write a Playwright script that does what you just did, with these values as arguments, and run it once with other values." Claude Code still has every step in its conversation, so that works well. The steps are also in its session file on your disk, if you
want to build the script later. A demo order that took Claude 22 seconds and $0.011 ran as a command 30 times in 23 seconds, for nothing.

<video class="ns-video" src="../../videos/watch.mp4" poster="../../videos/posters/watch.jpg" controls muted loop playsinline preload="none"
       aria-label="Claude Code orders one item in a demo shop, a command is made from the session and orders 30 more"></video>

## Way 1: ask before you close the session

After Claude did the job with [Playwright MCP](https://github.com/microsoft/playwright-mcp), write something like this:

```text
Now write order.py with Playwright for Python that does exactly these steps.
Arguments: product, first name, last name, zip.
Find elements by role and name, not by ref or position.
After the last click, wait for the site's own confirmation and print the total.
If the confirmation does not come, exit with an error.
Then run it with another product and show me the output.
```

Each line has a reason:

- **"exactly these steps"**: else you get what Claude believes such a shop looks like.
- **"not by ref"**: refs such as `e41` are valid for one look at one page. In a script they mean nothing. Playwright MCP prints the real Playwright code of each step under "Ran Playwright code", so the right names are there.
- **"the site's own confirmation"**: a click without an error is not an order.
- **"with another product"**: a script with the first product baked in looks fine until you use it.

## Way 2: from the session file

Claude Code keeps each session as a file with one JSON object per line, in `~/.claude/projects/`, in a folder that is named after your project. The browser steps are in it, with their code:

```python
import json, re, sys

for line in open(sys.argv[1]):                      # ~/.claude/projects/<project>/<session>.jsonl
    for code in dict.fromkeys(re.findall(r"```js\\n(.*?)\\n```", line)):
        print(json.loads(f'"{code}"'))
```

```text
await page.goto('https://www.saucedemo.com');
await page.locator('[data-test="username"]').fill('standard_user');
await page.locator('[data-test="password"]').fill('secret_sauce');
await page.locator('[data-test="login-button"]').click();
await page.locator('[data-test="add-to-cart-sauce-labs-backpack"]').click();
```

That is JavaScript, and a good start for a script. Take care with that file: everything the agent typed is in it, passwords as well. (This one is the public password of a demo shop.)

## Way 3: let something watch

This is the one we built, so read it with that in mind. [nightskill](../developers.md) reads the sessions of Claude Code while you work and makes commands of what it did in a browser:

```bash
pip install "nightskill[lite]"
nightskill watch --connect claude      # once
```

```text
learned saucedemo-place-order
nightskill run saucedemo-place-order --from orders.csv
```

<figure class="ns-fig" markdown>
![A list of 30 orders, 15 of them done after 12 seconds](img/watch-run.jpg)
</figure>

A small model reads each session once, for about a cent or less, to say what the inputs are. A job that only looks something up is then tried with other inputs before it is kept. One that orders or sends is not tried and is marked as such.

## The three compared

| | Ask Claude | Session file | Watch |
| --- | --- | --- | --- |
| Your work | one message | write the script | install once |
| Result | a script that you own | raw steps | a command, also as a tool for Claude |
| Detours of the agent | mostly left out | all in | left out |
| Agents | all | those that keep sessions | Claude Code with Playwright MCP only |

## When a script is the wrong thing

A script repeats. If Claude had to read something and choose, such as "the cheapest one that arrives before Friday", the script does not choose. Keep the agent for that part and give it a script for the rest.

## Questions

### How much faster is it?

In seven jobs the command was 3.5 to 10.8 times faster than the agent, most in jobs with many steps. [The table](browser-agent-cost.md).

### What happens when the site changes?

A script stops. That is right for a button that sends something. For names that change, choose [selectors that survive](selectors-that-survive-a-redesign.md).

### Does it work with Codex or Cursor?

Way 1 works with every agent that can write files.

## Read next

- [Record a browser task and replay it with other inputs](record-browser-task-with-inputs.md): click it yourself once, no agent needed.
- [Run an agent's task again without the LLM](run-agent-task-without-llm.md): the same idea for desktop apps, with cron.
- [Fill a web form from a CSV file](fill-web-form-from-csv.md): run the script for every row of a table.
- [Playwright MCP token usage](playwright-mcp-token-usage.md): where the tokens of the session went.
- [Bulk data entry without duplicates](bulk-data-entry-without-duplicates.md): before you run it on 500 rows.
