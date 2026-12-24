---
description: "Save what your agent did with the learned tools as one command, across apps, and run it again with no model: fresh numbers, no tokens."
---

# One command, no model

Your agent did a job once: it read a report in one app, typed a table into another and exported a PDF. To do the same next
month, it does not have to think again.

```bash
nightskill job save month-report     # what the agent just did
nightskill run month-report          # the same again, with no model
```

`job save` takes the calls the agent made last with the learned tools, in one app or in several, and makes one command of them.
`run` makes those calls again and prints how long each took. It costs nothing, however often you run it.

<video class="ns-video" src="../videos/one-command.mp4" poster="../videos/posters/one-command.jpg" controls muted loop playsinline preload="none"
       aria-label="OpenClaw makes a spending report from HomeBank in LibreOffice Calc once for $0.007; nightskill job save makes one command of it, and the command makes the report again with a new expense in it, for $0"></video>

One real take, sped up: OpenClaw makes the report once with Claude Haiku 5.5, for $0.007 in 88 seconds. Then the same job is one
command: 48 seconds, no model, and an expense that was added in between is a new row and a new slice.

## New data, new result

It is not a replay of old text. The agent read a report like this one in HomeBank:

```json
[{"category": "Bills", "expense": "-10 078,22 EUR"}, {"category": "Automobile", "expense": "-3 418,08 EUR"}]
```

and typed this into a spreadsheet:

```text
Category    Expense (EUR)
Bills       10078.22
Automobile  3418.08
```

`job save` works out how the second follows from the first: a row for each record, the category, then the amount without its minus
sign and with two decimals. It shows you what it found:

```text
1. homebank_spending_per_category(range="All Date")
2. libreoffice_calc_write_table(start_cell="A1", table_text="Category\tExpense (EUR)\n{rows}")
     {rows}: every row that step 1 reads: category | expense
3. libreoffice_calc_make_chart(range="A1:B{end}", title="Spending per Category (All Date)")
     {end}: the row where table_text of step 2 ends - 1
4. libreoffice_calc_set_page_orientation(orientation="Landscape")
5. libreoffice_calc_export_pdf(file_path="/home/ada/spending.pdf")
```

Next month there is a new category, so the table is a row longer and the chart covers it.

It finds rows and lists, also when the agent sorted them, took the first few or left out the total, sums, single values and names
in a sentence, and the cells where a table ends. A link counts only when it gives the text the agent wrote again, character for
character. What it cannot explain stays as it was, and a note says so. No model is asked for this either.

## Values you want to change

```bash
nightskill job save month-report --input month="This Month"
nightskill run month-report month="Last Month"
```

`--input NAME=VALUE` makes an input of that value wherever it is in the calls. Without one on the command line, `run` takes the
value it was saved with.

## Which calls it takes

The calls that worked, back to the first break of five minutes. Look first, then choose:

| | |
| --- | --- |
| `job save NAME --dry-run` | shows the steps, saves nothing |
| `--last N` | the last N calls |
| `--skip STEP` | without this step (repeatable) |
| `--fresh` | opens every desktop app anew at each run |
| `--force` | replaces the job of that name |

A desktop app that was opened by the job is opened anew by each run, so the table does not land in last month's sheet. An app that
was open before the job goes on as it is; `job save` tells you when that is so.

Changes that you or an agent made in such an app since then, and did not save, are not thrown away when the app marks them in its
window title (`*house.xhb`), as most do; LibreOffice does not. A job that only reads there
goes on with them. Another one stops before its first step in that app and asks you to choose:

```bash
nightskill run month-report --keep-open   # go on with the apps as they are
nightskill run month-report --fresh       # open them anew, without those changes
```

You need no agent to make a job: calls made with `nightskill run TOOL` count, too. An agent with a terminal can save the job
itself: "save this as month-report with nightskill job save".

## Five jobs

An agent (Claude Haiku 5.5) did each of these once. Then the job was saved, something in the app was changed, and the job ran
again. One run of each on one computer, nightskill 0.9.22:

| Job | Apps | The agent, once | Changed | The job, no model |
| --- | --- | --- | --- | --- |
| Leads of a CRM as a CSV file | admin panel, LibreOffice Calc | 24 s, $0.0007 | a new lead | 19 s |
| Spending per category on a slide, as PDF | HomeBank, LibreOffice Impress | 38 s, $0.0011 | a new expense | 27 s |
| A calendar page as a picture | Inkscape | 26 s, $0.0006 | `month=2` | 21 s |
| Flight simulations as a CSV file | OpenRocket, LibreOffice Calc | 38 s, $0.0055 | a longer nose cone | 26 s |
| An order on a slide, as PDF | admin panel, LibreOffice Impress | 14 s, $0.0008 | `order=5` | 11 s |

Each file had the new data in it: the lead, the category, February, the new apogees, the other order.

## Run it on a schedule

```cron
0 8 1 * *   cd /home/ada/apps && nightskill run month-report
```

A run stops at the first step that does not work, says which one and why, and ends with an exit code other than 0. When a step
read no rows, nothing is written. If the app changed, `nightskill heal APP` repairs the tool, and the job works again as it is.

## The rest

```text
nightskill job list                  the saved jobs
nightskill job show NAME             its steps, and what each argument is made of
nightskill run NAME --dry-run        the same, with the inputs of this run
nightskill job delete NAME           delete it; the tools stay
```

`run` also prints what the job only looked up, and not what a later step used.

A job is a text file, `~/.nightskill/jobs/NAME.yaml`, that you can read, change and copy to another computer with the same tools. In a
checkout of nightskill, or with `NIGHTSKILL_DATA_DIR` set, it is in `jobs/` of that data folder.

So that a job can be saved afterwards, each app keeps its calls of the last day with their results in
`outputs/APP/mcp_server/calls.jsonl`. Only your user can read the file, it never leaves the computer and is not shared with the
hub. `nightskill policy APP --no-audit` turns it off together with the audit log, `NIGHTSKILL_KEEP_CALLS=0` turns off only this.
