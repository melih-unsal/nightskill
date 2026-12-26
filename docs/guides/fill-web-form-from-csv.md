---
title: How to fill a web form from a CSV or Excel file
description: "Four ways to fill in the same web form for every row of a CSV file, with a tested Playwright script: 20 rows in 8.3 seconds. When an extension is enough and when it is not."
image: guides/img/crm-form.png
date: 2026-12-25
---

# How to fill a web form from a CSV or Excel file

**Short answer.** Look for an import button first. If the site has none, use a browser extension for up to about 50 rows that you want
to watch, and a short Playwright script for more. The script below filled a CRM form for 20 rows in 8.3 seconds, with no AI and no
cost per row. Whatever you use, let it wait for the site's own "was added" message after each row.

<figure class="ns-fig" markdown>
![A customer form of a CRM with the fields name, email, company, city and status](img/crm-form.png)
<figcaption>The form of this guide: a Django admin with five fields and no import button.</figcaption>
</figure>

## Which way fits

| Way | Good for | Weak spot |
| --- | --- | --- |
| The site's own import (CSV, API) | any number of rows | many internal tools have none |
| A browser extension that fills forms | up to about 50 rows, no code, you watch | reads the page with your login: check who makes it and what it may read |
| A Playwright script | hundreds of rows, the same form each time | about 25 lines of Python |
| An AI agent with a browser | a few rows, or rows that need a decision | seconds and tokens for every row |

An Excel file is no problem for any of them: save the sheet as "CSV UTF-8".

## The script

Install Playwright once:

```bash
pip install playwright
python -m playwright install chromium
```

The table has one column for each field:

```text
name,email,company,city
Nora Lind,nora@example.com,Birch Studio,Oslo
Liam Park,liam@example.com,Pine Labs,Porto
```

```python title="fill_from_csv.py"
--8<-- "docs/guides/code/fill_from_csv.py"
```

```bash
python fill_from_csv.py http://localhost:8000/admin/crm/customer/add/ leads.csv
```

```text
1 Nora Lind saved
2 Liam Park saved
...
20 Mia Silva saved
```

To use it on your form, change three things: the labels, the name of the button, and the sentence that the site shows when it worked.

### Why it looks for labels

`get_by_label("Email:")` finds the field the way a person does. It goes on working when the page gets a new design. A path that you
copied from the developer tools often does not: see [which selectors survive a redesign](selectors-that-survive-a-redesign.md).

### Why it waits for a sentence

A click that raises no error proves nothing. When the email is in the CRM already, the page looks like this, and the click was fine:

<figure class="ns-fig" markdown>
![The same form with the message: Customer with this Email already exists](img/crm-refused.png)
<figcaption>Nothing was saved. Only the text on the page says so.</figcaption>
</figure>

## How long does it take?

<figure class="ns-fig" markdown>
![Bar chart: seconds per row, agent 3.9, command 0.6, script 0.4](img/form-time.png)
</figure>

| | Rows | Per row | Model cost |
| --- | ---: | ---: | ---: |
| The script above | 20 | 0.4 s | $0 |
| A command that nightskill recorded | 200 | 0.6 s | $0 |
| Claude Code with Haiku 5.5 and a browser | 10 | 3.9 s | $0.0014 |

All three filled in this form on a local demo CRM, and the records were checked in its database. On a site over the internet the time is
mostly the site's own.

## Before you run it on 500 rows

1. Try one row, then look at it in the app.
2. Decide what happens when it stops at row 312. The script above starts again from row 1. [This one goes on where it stopped and enters no
   row twice](bulk-data-entry-without-duplicates.md).
3. A login? [Sign in once and keep the session](save-login-session-playwright.md).
4. Read the site's terms. Your own back office is one thing, somebody else's site is another.

## Questions

### Can I do this without code?

Yes, with a form filler extension, or by asking an AI agent. An agent reads the file, opens the form and types. That is fine for ten rows. For a
thousand it is slow and you pay for each.

### Does it work with a form that has several pages?

Yes. Put the steps in order: fill, click "Next", wait for something that only the second page has, fill again.

### What about a captcha?

Then the site does not want a script there. Ask its owner for an import or an API.

## The recorded way

<video class="ns-video" src="../../videos/crm.mp4" poster="../../videos/posters/crm.jpg" controls muted loop playsinline preload="none"
       style="max-width: 26rem" aria-label="Claude Code fills in a CRM form once, then a command fills it in for 200 rows of a CSV file with no model"></video>

We make [nightskill](../developers.md), an open source tool that writes such a script for you. Claude Code fills in the form once, nightskill turns the steps
into a command, and `nightskill run add-crm-lead --from leads.csv` does the table. 200 rows took 125 seconds and cost nothing. It needs Claude Code
with Playwright MCP for that first time, and it repeats steps: it does not decide anything. [How it works](../jobs.md).

## Read next

- [Record a browser task and replay it with other inputs](record-browser-task-with-inputs.md): get the script by clicking instead of writing.
- [Playwright: element intercepts pointer events](playwright-intercepts-pointer-events.md): when something lies over the Save button.
- [Export a web table to CSV](web-table-to-csv.md): the other direction, from the site to a file.
- [LibreOffice Calc from a script or an agent](libreoffice-calc-ai-agent.md): prepare the sheet by script.
