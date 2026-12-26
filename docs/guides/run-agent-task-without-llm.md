---
title: Run an agent's task again without the LLM, on a schedule
description: "An agent made a report from two desktop apps for $0.007. The same job as a saved command: 48 seconds, no model, and with new data in it. How to split thinking from repeating, and put the rest into cron."
image: guides/img/one-command-pdf.jpg
date: 2026-12-25
---

# How to run an agent's task again without the LLM

**Short answer.** Keep the tool calls, drop the model. When an agent finished a job, you have a list of calls with arguments. Save it, replace the values that depend on data by rules ("one row for each category"), and run the list from cron. In our example a monthly report cost $0.007 with an agent. As a saved command it costs
nothing and takes 48 seconds in place of 88.

<video class="ns-video" src="../../videos/one-command.mp4" poster="../../videos/posters/one-command.jpg" controls muted loop playsinline preload="none"
       aria-label="An agent makes a spending report from two desktop apps once, then one command makes it again with new data"></video>

## What an agent really did

The message was "Look up in HomeBank what I spent per category, make a spreadsheet with a chart of it in LibreOffice Calc and save it as a one page PDF." The agent thought, tried and looked for 88 seconds. What it achieved are five calls (shortened here):

```text
1. homebank_spending_per_category(range="All Date")
2. libreoffice_calc_write_table(start_cell="A1", table_text="Category\tExpense (EUR)\nBills\t10078.22\n...")
3. libreoffice_calc_make_chart(range="A1:B6", title="Spending per category")
4. libreoffice_calc_set_page_orientation(orientation="Landscape")
5. libreoffice_calc_export_pdf(file_path="/home/ada/spending.pdf")
```

Nobody has to think about that next month. Only the numbers are new.

## Replaying the calls is not enough

If you run these five calls again, you get last month's report with this month's date. Three things in them are data:

| In the call | What it has to become |
| --- | --- |
| the text of the table | a row for each record that step 1 gives |
| `A1:B6` | down to the row where the table ends |
| the path | the same, or an input |

If you write such a job by hand, this is the whole program:

```python
rows = call("homebank_spending_per_category", range="All Date")
table = "Category\tExpense (EUR)\n" + "\n".join(f"{r['category']}\t{amount(r['expense'])}" for r in rows)
call("libreoffice_calc_write_table", start_cell="A1", table_text=table)
call("libreoffice_calc_make_chart", range=f"A1:B{len(rows) + 1}", title="Spending per category")
call("libreoffice_calc_export_pdf", file_path="/home/ada/spending.pdf")
```

`call` is a function that calls a tool of an MCP server. With FastMCP it is a few lines: [see the test of an MCP server](test-mcp-server.md).

<figure class="ns-fig" markdown>
![Two PDF pages with a table and a pie chart; the second has one more category](img/one-command-pdf.jpg)
<figcaption>Left the agent's PDF, right the command's. Between them somebody bought a bike, and it is a new row and a new slice.</figcaption>
</figure>

## Put it on a schedule

```cron
0 8 1 * *   cd /home/ada/reports && ./month-report.sh || mail -s "month report failed" ada@example.com < /dev/null
```

Four rules for a job that nobody watches:

1. **Exit with an error** when a step fails, and stop there.
2. **No data is an error.** An empty report looks like a quiet month.
3. **Check the result**, not the clicks: the file is there, it is from today, it has one page.
4. **Desktop apps need a screen.** Cron has none: [give the app a screen that nobody sees](run-gui-app-without-screen.md).

## What still needs a model

Reading an email, choosing the right category for a new payment, writing two sentences about the month. Keep one model call for that step and do the rest without one. That is cheaper, and easier to check than an agent that does it all.

## Questions

### Is that not just a macro?

It is, and macros are good. The new part is who writes them: the agent finds the way through the app, and you keep the way.

### Why not let the agent write the script directly?

For a web app or a file that is best, and it can do that well. For a desktop app there is often nothing to script except its window.

### What if the app changes?

Then a step fails and names itself. [What to do then](tools-break-after-app-update.md).

## Saving a job with one command

In our open source tool [nightskill](../developers.md) this is `nightskill job save month-report` after the agent is done, and `nightskill run month-report` from then on. It works out by itself which text follows from which data, with no model, and tells you what it could not explain:

<figure class="ns-fig" markdown>
![A terminal with the five steps of the saved job and the rules for the rows and the end of the table](img/one-command-steps.jpg)
</figure>

Four other jobs that we tried took 11 to 27 seconds and $0 each: [the table](../jobs.md#five-jobs). It needs tools for the apps in question, from the [hub](../hub.md) or learned by nightskill.

## Read next

- [Turn a Claude Code browser session into a script](claude-code-browser-session-to-script.md): the same for a job in the browser.
- [What a browser agent costs](browser-agent-cost.md): what each run with a model costs.
- [HomeBank monthly report](homebank-monthly-report.md): a monthly report from one file.
