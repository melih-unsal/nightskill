---
title: Export a web table to CSV when there is no export button
description: "Read a table that is spread over several pages into a CSV file with 30 lines of Playwright, and compare the number of rows with what the site says, so that none is missing."
image: guides/img/table.png
date: 2026-12-25
---

# How to export a web table to CSV when there is no export button

**Short answer.** For one page, select the table with the mouse and paste it into a spreadsheet: that really works. For a table with several pages, use the script below. It reads each page, follows "Next" and compares the number of rows with the total that the site shows. On our test table it wrote
47 of 47 rows from 3 pages.

<figure class="ns-fig" markdown>
![A web page with a table of customers: name, email, city, status](img/table.png)
<figcaption>Page 1 of 3, with 20 rows on each page. The site says "47 customers" below the table.</figcaption>
</figure>

## Try these first

1. **Copy and paste.** Mark the table from the first cell to the last, copy, paste into Excel or LibreOffice Calc.
2. **In Google Sheets**, `=IMPORTHTML("https://...", "table", 1)` reads the first table of a public page. It cannot sign in and does not see tables that a script draws.
3. **Look at the network tab.** Many tables come from an address that returns JSON. If you are allowed to use it, that is cleaner than reading the page.
4. **`?per_page=500`.** Some sites take a page size in the address, and then all of it is one page.

## The script

```python title="table_to_csv.py"
--8<-- "docs/guides/code/table_to_csv.py"
```

```text
$ python table_to_csv.py http://127.0.0.1:8491/table
47 of 47 rows in customers.csv
```

```text
Name,Email,City,Status
Customer 01,c01@example.com,Rome,Active
Customer 02,c02@example.com,Lima,Lead
```

For your table, change the name of the link ("Next") and the sentence with the total ("47 customers").

## The check is the important part

A table that is not complete looks exactly like one that is. These are the ways to lose rows without any error:

| What happens | What you get | What protects you |
| --- | --- | --- |
| The next page is not loaded yet | page 1 twice | compare with the total, look for the same row twice |
| "Next" is a button that turns grey | the last page again and again | check `is_disabled()`, not only whether it is there |
| Rows appear while you scroll | the first 30 | scroll until the number stops growing |
| Only the rows you see are in the page (a virtual list) | other rows at each look | collect rows by a key while you scroll |
| Somebody adds a row while you read | one row twice, none missing, or the reverse | read again when the total changed |

If the site shows no total, read the table twice and compare.

## When "Next" does not change the address

The script waits for the new page to load. If the site only swaps the rows, wait until the first row is another one:

```python
first = table.locator("tbody tr").first.inner_text()
page.get_by_role("button", name="Next").click()
expect(table.locator("tbody tr").first).not_to_have_text(first)
```

## Questions

### Excel shows strange letters

Save with `encoding="utf-8-sig"` in place of `utf-8`. Excel needs that mark at the start of the file to read UTF-8.

### Phone numbers lose their first zero

The CSV has it, Excel drops it when it opens the file. Import the file with "Data, From text" and make the column text.

### Am I allowed to do this?

Your own data in a tool that you pay for: mostly yes. A public site: read its terms and its `robots.txt`, go slowly, and do not collect personal data.

### Can an AI agent do it?

For one page, yes. For 50 pages it reads every row as tokens. In our count a single list with 55 rows came to 13,972 tokens for one look, see [what a page costs an agent](playwright-mcp-token-usage.md). Let the agent write this script instead.

## For apps where you need it every week

[nightskill](../developers.md) is our open source tool that learns to operate an app and gives the result to a coding agent, or to one command that you put into cron: [leads of a CRM as a CSV file](../jobs.md#five-jobs) took 19 seconds that way, with no model. For a one time export the script above is less work.

## Read next

- [Fill a web form from a CSV file](fill-web-form-from-csv.md): the other direction, from a file to the site.
- [Save a login session in Playwright](save-login-session-playwright.md): for a list behind a login.
- [LibreOffice Calc from a script or an agent](libreoffice-calc-ai-agent.md): sort, filter and chart the file.
