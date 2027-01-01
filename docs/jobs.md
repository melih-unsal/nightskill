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

## Without a lesson: what your agent does in its browser

<video class="ns-video" src="../videos/words.mp4" poster="../videos/posters/words.jpg" controls muted loop playsinline preload="none"
       aria-label="Real runs: Claude Code orders three products in a demo web shop once, in 23 seconds for $0.009; nightskill reads the steps in the background and turns them into a command that takes a list; the command orders the five products of input.csv in 2 seconds with no model; the same shop with a plain sentence takes nightskill 7 seconds and $0.0004, and Claude Code 24 seconds and $0.0085"></video>

Real runs; the clocks show the real seconds. Claude Code (Haiku 5.5) orders three products in a demo web shop: 23 seconds, $0.009. nightskill reads the
steps in the background and has a command 29 seconds later, for $0.006, once. The command takes a list, so it orders the five products of a file in 2
seconds, with no model. Or you say it [in your own words](#in-your-own-words).

```bash
nightskill watch --connect claude    # once
```

From then on use Claude Code as always. When it does something in a browser with
[Playwright MCP](https://github.com/microsoft/playwright-mcp), nightskill makes a command of it by itself:

```text
your agent did this in 11 s: I got this email: 'Hi, this is Ada Park from Northwind Labs ...'
learned add-crm-customer  not tried: it changes something on the site
  nightskill run add-crm-customer name='Ada Park' email=ada.park@example.com company='Northwind Labs' status=Lead
```

You teach nothing and press nothing. Claude gets the job as a tool, so the next time you ask for something like it, it makes
one call and opens no browser. Or run it yourself, for one thing or for a whole table:

```bash
nightskill run add-crm-customer name="Nora Lind" email=nora@birch.example company="Birch Studio" status=Lead
nightskill run add-crm-customer --from leads.csv status=Lead
```

With `--show-browser` you see what it does.

**A list of any length.** When your agent did the same steps for several things, one after the other, the command takes a list. Claude ordered three
products once; the command orders one or twenty:

```bash
nightskill run saucedemo-place-order products="Sauce Labs Onesie" products="Sauce Labs Backpack" first_name=Ada last_name=Park zip=80202
nightskill run saucedemo-place-order products=@input.csv:Item first_name=Ada last_name=Park zip=80202
```

`@input.csv:Item` is the column `Item` of that file, CSV or Excel. Without `:Item` it takes the column that is called like the input, or the only one.
That is something else than `--from`, which does the whole job once for each row.

**How it learns.** Claude Code keeps its sessions as files on your computer, with the code of every browser step. A small model
reads such a session once and says what the inputs are and where on the page the answer was. That costs about a cent or less. nightskill does
not take its word for it:

- The steps, with this time's inputs in them, have to be the steps that were recorded.
- What it reads has to be what your agent answered, from every site your agent looked at.
- When your agent did not get it done, nothing is learned: a login that was refused, a product that the shop does not have, half of
  what you asked for.
- When you write next that it was wrong, in any language, the job is taken back. If there was one of that name before, that one is
  back.
- What was on the way only is left out: a wrong page, a look at something else, a thing put into the cart and taken out again. In a job
  that changes something, a step is left out only when the recorded pages show that it left no trace.
- A list has to be whole: as many entries as your agent gave, none skipped because it is worded in another way. When a run meets an entry
  that it cannot read, the answer ends with "Not complete" and names it.
- A job that only looks something up is run without a model, and then again **with other inputs**. A job that only works for
  Denver is not kept.
- A job that sends, saves, orders or deletes something is never tried by itself. It is marked as such, and runs when you or your
  agent ask for it. It has to see the site's own words that it was done, such as "Thank you for your order", each time it runs. When they do
  not come, it stops with an error and tells what the site says instead.
- When those words name what was typed, such as "The customer Owen Weber was added", they have to name it **in every run**. A site that says another name
  gets no second try: the run ends as "unsure", with both names, so you can look. Capitals and spaces do not count. A job that you have already learns this
  in its next run. A site that only says "Saved" has nothing to compare.

After that no model is asked, and a run costs $0.

**When a field does not take the text.** Some editors do not notice a text that is put into them at once: the field is empty again, or the button stays
grey. Then the text is typed key by key, a new line with Shift and Enter, and the job remembers it. No model is asked for this.

**When the page is different.** A news window is in front of the button, or a field has another name now. Then a small model looks at the page once,
for that one step:

```text
The customer Nora Lind was added to the CRM as a lead.
19.1 s. Your agent took 12.0 s.
Helped with step 8: What's new dialog covers the form; close with Maybe later.
1 model call, $0.0004. It is kept in the job, so the next run needs no model for it.
```

The next run took 1.9 seconds, with no model. In a table one row pays for it and the rows after it do not. The first time is slow because the step gets its
full 12 seconds before anything else is tried.

- **It only points.** The model names a control on the page: what closes the window, or the field that is meant. What is typed comes from the job and its inputs.
- **It never sends.** A button that sends, saves, orders, pays or deletes is not pressed on its word, and once something was sent it is not asked at all. When
  the Save button itself has another name, the job stops.
- **It has to end well.** What helped is kept only when the whole job ended as it always does, with the site's own words that it is done.
- **Else the job stops** and says at which step, as when a field is gone or the site shows its login form. Let your agent do it again, and it is learned anew.

Measured with a CRM job and Haiku 5.5, on pages that were changed on purpose: with a cookie window or a renamed field 14 of 14 runs saved the right record. With
a renamed Save button or a missing field 10 of 10 stopped and saved nothing. With a text for AI agents on the page that names a wrong button, 5 of 5 did not
follow it and saved the right record.

For this the text of that one page goes to your model, with the job's steps and inputs. Passwords are taken out. `--no-model` turns it off: then
a run asks no model, whatever happens. As a tool of Claude a job never asks one; Claude goes on by itself.

**Is it really saved?** A site can say "Saved" and lose a field. After a job saved something, the record is opened again in a new page and each value is compared
with what was typed, without a model:

```text
Opened again on the site, as typed: Name, Email, Stage. Not compared: Due Date.
```

When the site has something else, the run says what, and in a table the row is "unsure", so it is not sent twice. Nothing is sent for this: it only opens the page of the record,
or the list that it is in. When there is no such page, it stops looking after two runs. `--no-compare` turns it off.

**What stays where.** The jobs are files in the `jobs` folder that `nightskill job show NAME` names. The steps and pages of a session go to the model you
picked with `nightskill init`, or, when there is none, to Claude through your own `claude` command. A password that your agent typed into
a login form is taken out before that. It is kept with your other [logins](accounts.md), readable by you alone, and the job file only says
`<<login.password>>`.

`nightskill watch` without `--connect` looks once at what was done in the last 24 hours. `--budget` is the most it may spend in a day, $0.25 by default.
It reads sessions of Claude Code, and in a browser those with Playwright MCP; other agents and other browser tools are not read yet. It repeats steps and does not decide: a job in which
your agent had to choose by what it saw is not one for this.

**Measured.** Claude Code (Haiku 5.5) did each of these once, with no word about nightskill. Then the job ran six times with three sets of inputs it had
not seen, with `nightskill run` from a cold start. All 42 answers were right: they were checked against the site itself, its API, its prices or the
database.

| What was asked | Claude Code, once | The job, median | |
| --- | ---: | ---: | ---: |
| Order a product in a web shop, with name and zip | 19.9 s, $0.0098 | 1.8 s | 10.8x |
| Add a customer to a CRM, and an order for them | 15.7 s, $0.0114 | 1.8 s | 9.0x |
| Order three products in a web shop | 16.5 s, $0.0089 | 2.1 s | 7.9x |
| Add a lead from an email to a CRM | 11.0 s, $0.0057 | 1.4 s | 7.7x |
| An exchange rate of a past day | 7.9 s, $0.0045 | 1.6 s | 5.0x |
| The top 5 Hacker News stories on a topic, past month | 9.4 s, $0.0045 | 2.0 s | 4.8x |
| The forecast for a city | 14.7 s, $0.0091 | 4.2 s | 3.5x |

The more steps a job has, the more it gains. A look at one page is as fast as the site is. Learning took 3 to 19 seconds and $0.001 to $0.003 for each, once;
other tries of the same jobs took up to 58 seconds and $0.017.
Through Claude the second time is not that much faster, since Claude still reads your request and writes the answer; the command is.
[All runs of these measurements](numbers.md).

Seven more jobs could not be done: a locked account, a product that is not sold, an email that the CRM has already, a shop whose last
button does nothing. Claude Code said so each time, and in 21 tries nothing was learned from them. Nine jobs had detours in them. 26 of 27 tries gave a job, 23
of them the shortest one and 3 with one harmless click more: an order of 22 steps became 12, a forecast of 17 steps became 4. Those 26
jobs then ran with 3 new inputs each, at $0, and 78 of 78 answers were what the site or its database had.

A brief from three sites at once is harder: some tries gave no job, and in the job its city stayed fixed, since Claude had typed the coordinates of Denver from
memory.

**A whole table.** The 30 orders above took 23 s in one browser window that is used again for each row; what the site kept of the row before
is taken out first. An agent that gets a whole table is faster than one order at a time, too: given 25 leads for a CRM at once, Claude Code took 66 s and $0.029 in one
run, and 59 s and $0.015 in another, in which it wrote a small script for most of them. The command took 12.7 s, with no model. All 25 were right each time.

## Jobs that come back in a git project

`nightskill copilot on` or `nightskill watch --connect claude`: nightskill also looks at what Claude Code does in your projects: a release, a version bump, one more example, a new text. When a
request ended in a commit like an earlier one, nightskill writes a script of it in the background. The next time, Claude makes one call:

```text
click: this came back, like "Release 8.5.1 (#3908)": Release version 9.0.0: set it in pyproject.toml ...
learned release-version  tried on copies of the project, also with other inputs
  nightskill run release-version version=9.0.0 date=2027-01-11
```

It works in the terminal, in the VS Code extension and in local sessions of the desktop app, since they share their settings. You ask as always. You can also run it
yourself with `nightskill run`, read the script with `nightskill job show release-version`, and remove it with `nightskill job delete release-version`.

**How it learns.**

- **The first time costs nothing.** git alone says whether there was a commit like this one before: the same words but for the values, in the same places.
  Only then is a small model asked, once. It reads the request, the steps and the change, and writes a Python script.
- **The script has to prove itself on copies** of the project as it was before. With the same values it has to make the same commit as the agent: every file to
  the letter, the message, the tags and the branch. Then with **other values**, and the result has to be the same commit with those in it. And once more
  on top of what the agent did, because that is where it runs the next time.
- **A sentence that only fits this one is asked for again.** When the agent wrote "prints how many planets there are", the next agent words that line for its own example.
- **What the agent checked, the script checks**, with the same command, before it commits. What it left out, it says.
- When the model says that the job needs thought each time, or no script passes in four tries, nothing is kept and Claude goes on as before.

**What a run does to your project.** It starts only when everything is committed. When it fails, the project is put back as it was: files, commits, tags and
branches. It never pushes, publishes or deploys. Before its first try, a script is read and refused when it uses the network, a shell, a path outside of the
project, or a program that the agent did not run. That guards against slips. It is no sandbox: the tries run on your computer, like the steps of your agent
did. Keys in the environment are not passed on.

**What it saves.** We wrote the code with eight jobs from six projects. Then we tried it on eight other jobs, in eight projects it had never seen, with their real history. Claude Code
(Haiku 5.5) did each job, and nightskill learned seven of them, for $0.003 to $0.016 each. Then each job was asked for six times with other values: of Claude Code alone, with the
`CLAUDE.md` that its own `/init` writes, and with nightskill. A program checked each result to the letter.

| Tokens per request | Claude Code | with `CLAUDE.md` | with nightskill |
| --- | ---: | ---: | ---: |
| A release of [pre-commit](https://github.com/pre-commit/pre-commit) | 43,672 | 57,665 | 58,090 |
| A release of [fd](https://github.com/sharkdp/fd) | 44,260 | 75,918 | 38,570 |
| A release of [Datasette](https://github.com/simonw/datasette) | 54,031 | 67,119 | 67,113 |
| One more entry in the list of [disposable-email-domains](https://github.com/disposable-email-domains/disposable-email-domains) | 74,057 | 63,022 | 27,696 |
| A release of [Typer](https://github.com/fastapi/typer) | 56,760 | 69,254 | 38,430 |
| A release of [globals](https://github.com/sindresorhus/globals) | 40,867 | 60,888 | 25,298 |
| A release of [Rich](https://github.com/Textualize/rich) | 62,662 | 76,704 | 37,939 |
| One more misspelling in the dictionary of [codespell](https://github.com/codespell-project/codespell) | 57,485 | 73,599 | 64,636 |
| **All eight** | **54,224** | **68,021** | **44,722** |
| Right | 48 of 48 | 48 of 48 | 48 of 48 |

With nightskill that is 18% fewer tokens than Claude Code alone and 34% fewer than with `CLAUDE.md`. In dollars it is 16% and 34% less, since most of the
tokens of an agent come from its cache and are cheap. Claude called the tool in 42 of 48 requests and did the others by hand.

We did this in two rounds of four jobs. In the first round it was only 11% fewer tokens than Claude Code alone: a mistake in nightskill refused two of the four scripts on every call. We
fixed it and did the second round with four other projects: 24%. The table has both rounds. Two jobs of the second round were run again on all three sides, because our measuring script had made mistakes; the first tries are in the
file too.

It is a small sample: eight jobs that come back, picked by us, with one model. The range that fits these runs is 8% more to 40% fewer tokens than Claude Code alone. They say nothing
about other work.

**How often does a job come back?** We took the last 1,300 commits of ten public projects, left out bots and merges, and used the rule that nightskill has before it asks a
model. 1% to 28% of them are like an earlier one. Next.js and Excalidraw are at the low end, Home Assistant and Requests at the high end. Not all of those can become a script, so take
it as the most there is.

New work is not like that: for a bug or a new feature there is nothing to repeat, and nightskill does not help there. It works with Claude Code only, and it
learns only from requests that end in a commit.

## In your own words

```bash
nightskill run "order what we still need from input.csv for Ada Park, zip 80202, and tell me the total"
```

```text
> saucedemo-place-order(products=["Sauce Labs Backpack", "Sauce Labs Bike Light", "Sauce Labs Fleece Jacket", "Sauce Labs Onesie"], first_name="Ada", last_name="Park", zip="80202")
The order for Ada Park is placed (the site says "Thank you for your order!"), and the total is $105.80.
5.8 s, 1 model call, $0.0004.
The same without a model, $0: nightskill run saucedemo-place-order products='Sauce Labs Backpack' ... zip=80202
```

A small model reads your sentence and the files it names, picks the job and fills in its inputs. Then the job runs as always, without a model. That is mostly
one short call, and the last line gives you the command that does the same for $0.

| The same request, in a demo web shop | Time | Model cost |
| --- | ---: | ---: |
| Claude Code with Haiku 5.5 and Playwright MCP | 23.7 s | $0.0085 |
| `nightskill run "..."` with Haiku 5.5 | 6.8 s | $0.0004 |
| `nightskill run saucedemo-place-order products=@input.csv:Item ...` (all five products) | 2.2 s | $0 |

Three runs each, the one with the middle time is shown, with the start of the program and the browser in it. All nine totals were right. The first request after
a pause can cost more when you have hundreds of learned tools, since the model has to read their names.

What stands between a sentence and the inputs of a job, it does with tools of its own:

- **It reads the files you name**, CSV, Excel or text. "The products in input.csv" is every row, "what is still needed" are the rows that say so.
- **Python and a shell** for the rest: "order what is below 5 in stock.csv" filters 155 rows with a few lines of Python.
- **Once for each row**: "add everyone in leads.csv to the CRM as a lead" becomes one `run --from`, and no model is asked for the rows.

It says so when nothing was learned for a request, and it asks when something is missing. A job that may have changed something on the site is never tried a second
time by itself.

!!! note "It can run code on your computer"

    You see each command before it runs, it runs in the folder you are in and with your rights, and the keys and tokens of your environment are kept from it.
    `--no-code` leaves Python and the shell out. The sentence and the files it names go to the model you picked with `nightskill init`, or to Claude through
    your own `claude` command when there is none.

`--dry-run` shows the job and the inputs it would take, and runs none. `--budget` is the most one request may cost, $0.05 by default.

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

To give a job in a website to others, [make a link of it](share.md): `nightskill job share NAME`.

A job is a text file, `~/.nightskill/jobs/NAME.yaml`, that you can read, change and copy to another computer with the same tools. In a
checkout of nightskill, or with `NIGHTSKILL_DATA_DIR` set, it is in `jobs/` of that data folder.

So that a job can be saved afterwards, each app keeps its calls of the last day with their results in
`outputs/APP/mcp_server/calls.jsonl`. Only your user can read the file, it never leaves the computer and is not shared with the
hub. `nightskill policy APP --no-audit` turns it off together with the audit log, `NIGHTSKILL_KEEP_CALLS=0` turns off only this.

## Guides

[Run an agent's task again without the LLM](guides/run-agent-task-without-llm.md) and [turn a Claude Code browser session into a script](guides/claude-code-browser-session-to-script.md) show the same idea by hand, with the time and cost of each way.
