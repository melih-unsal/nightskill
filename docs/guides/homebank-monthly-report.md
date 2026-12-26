---
title: "HomeBank monthly report: spending per category from the .xhb file"
description: "Read a HomeBank file with 35 lines of Python and print what you spent per category, for one month or all time. Checked against HomeBank's own report. Plus a PDF with a chart from one command."
image: guides/img/homebank-spending.png
date: 2026-12-25
---

# A monthly spending report from HomeBank

**Short answer.** In HomeBank itself: Reports > Statistics, group by category, choose the month, and export it from there. To get it without clicking, read the file: `.xhb` is XML, and the script below prints the sum of each category. For HomeBank's example file it gives the same five amounts as the app.

<figure class="ns-fig" markdown>
![Bar chart: Bills 10,078.22, Automobile 3,418.08, Alimony 1,260, Insurance 1,176, Health-care 405, no category 55](img/homebank-spending.png)
</figure>

## The script

```python title="homebank_spending.py"
--8<-- "docs/guides/code/homebank_spending.py"
```

```text
$ python homebank_spending.py example.xhb
Bills                 10078.22
Automobile             3418.08
Alimony                1260.00
Insurance              1176.00
Health-care             405.00
(no category)            55.00
Total                 16392.30
```

```text
$ python homebank_spending.py example.xhb 2023-02
Automobile              212.46
Bills                   133.97
Alimony                  90.00
Insurance                84.00
(no category)            55.00
Health-care              20.00
Total                   595.43
```

It only reads. Your file is not changed, and it may be open in HomeBank. Save there first.

## What is in an .xhb file

| Tag | What it is | Useful fields |
| --- | --- | --- |
| `<account>` | an account | `key`, `name`, `curr` |
| `<cat>` | a category | `key`, `name`, `parent` |
| `<pay>` | a payee | `key`, `name` |
| `<ope>` | a transaction | `date`, `amount`, `account`, `category`, `wording` |

Four things that you have to know, or the sums are wrong:

- **`date` is a number**, the days since 1 January of the year 1. Python's `date.fromordinal(738182)` is 27 January 2022.
- **Transfers between your own accounts** have a `kxfer` field. They are no spending. Leave them out.
- **A split transaction** has `scat` and `samt` in place of one category and amount, with `||` between the parts.
- **Accounts in other currencies** keep amounts in their own currency. The script adds them as they are. If you spend in two currencies, multiply with the `rate` of the `<cur>` tag.

## Check it once

<figure class="ns-fig" markdown>
![HomeBank with its example file: accounts on the left, scheduled transactions below](img/homebank-window.png)
<figcaption>HomeBank with the example file that comes with it.</figcaption>
</figure>

We compared the script with the app: the five named categories are the same to the cent, 16,337.30 in total. HomeBank's list that we compared with leaves out transactions with no category. The script shows them in a line of their own, because they are mostly ones that you forgot to sort.

Do the same check with your own file before you trust it.

## A PDF each month

```cron
0 8 1 * *   python3 /home/ada/homebank_spending.py /home/ada/money.xhb "$(date -d 'last month' +\%Y-\%m)" > /home/ada/last-month.txt
```

If you want a page with a chart, there is a way through the apps:

<video class="ns-video" src="../../videos/one-command.mp4" poster="../../videos/posters/one-command.jpg" controls muted loop playsinline preload="none"
       aria-label="A spending report from HomeBank in LibreOffice Calc, made once by an agent and then again by one command"></video>

An agent read the report in HomeBank, made a table and a pie chart in LibreOffice Calc and saved a PDF, once, for $0.007. After that the same job is one command that asks no model and takes 48 seconds. [How such a command is made](run-agent-task-without-llm.md).

## Questions

### Can I give my bank data to an AI?

You decide what leaves your computer. This script sends nothing anywhere. If an agent reads the report, the amounts go to the company that runs the model. A saved command without a model sends nothing.

### Can a script add transactions?

Better not into the file: HomeBank keeps sums and links in it that you would have to repeat. Write a CSV or an OFX file and import it in HomeBank, with its check for duplicates.

### Does it work with GnuCash?

Not this script. GnuCash can save as XML or SQLite too, with other names in it, and there is a Python library called `piecash`.

## The command from the video

It is made with [nightskill](../developers.md), our open source tool, and the tools for HomeBank and Calc from its [hub](../hub.md):

```bash
nightskill install homebank
nightskill install libreoffice-calc
```

If a text file each month is all you need, use the script.

## Read next

- [LibreOffice Calc from a script or an agent](libreoffice-calc-ai-agent.md): put the numbers into a sheet with a chart.
- [OpenClaw with desktop apps](openclaw-desktop-apps.md): ask for the report in a chat message.
- [Export a web table to CSV](web-table-to-csv.md): for a bank site that shows a table and has no export.
