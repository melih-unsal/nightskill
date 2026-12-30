---
description: "Run a learned tool once for each row of a CSV or Excel file: no model, a progress bar, and no row entered twice."
---

# Run a tool for a whole table

A bank export, a list of customers, a price list: `nightskill run` takes a learned tool and calls it once for each row of
the table.

```bash
nightskill run crm_add_contact --from contacts.csv --dry-run     # what would run; enters nothing
nightskill run crm_add_contact --from contacts.csv --limit 1     # one row, then look at it in the app
nightskill run crm_add_contact --from contacts.csv               # the rest
```

No model is asked for any row, so a thousand rows cost as much as one: nothing. The time is the app's own.

The same is on the **Tools** page of `nightskill ui`: choose the file, choose the columns, press Run.

A job that nightskill [learned by watching your agent](jobs.md#without-a-lesson-what-your-agent-does-in-its-browser) takes a table the same way:
`nightskill run add-crm-customer --from leads.csv status=Lead`. A job with a list in it, such as an order of several products, can take that list from one
column instead: `products=@input.csv:Item` ([more](jobs.md#without-a-lesson-what-your-agent-does-in-its-browser)). Or say it
[in your own words](jobs.md#in-your-own-words), and the columns are matched for you.

## Which column goes where

A column with the name of an argument goes there by itself (`First Name` fits `first_name`). For the others you say it:

```bash
nightskill run book_add --from bank.csv --map Datum=date --map Betrag=amount account=Cash
```

`account=Cash` is the same for every row. A column that is not used is named, and an argument the tool needs without a column
stops the run before it starts. Nothing is guessed. A decimal comma (`1.234,50`) is read as a number when the whole column is
written that way.

## No row twice

Next to the table, nightskill keeps a journal of every row it started and how the row ended. The same command again goes on
where it stopped, also after Ctrl-C, a crash or a power cut.

| A row is | What it means | The next run |
| --- | --- | --- |
| done | The tool ran to its end. | leaves it out |
| failed | Nothing was entered, and the reason is in the result. | tries it again |
| unsure | It may be in the app: nightskill or the app stopped in the middle of it. | leaves it out, until you looked and say `--retry-unsure` |

An email, a payment or an order cannot be taken back when a later step does not work. In a job on a website nightskill
looks at what the browser really sent, not at the words of the button. Once something went out, the row is unsure and never
sent a second time by itself. The same when the connection breaks while it is sent, or the window of the site does not close.

A row counts as another row when you change one of its values. After five failures in a row the run stops by itself.

Ctrl-C ends the run after the current row. Pressed twice it ends at once, and that row is unsure.

At the end there is a copy of your table, `contacts.crm_add_contact.csv`, with the status, the reason and the time of each row.
Your own file is not changed.

## Options

| Option | |
| --- | --- |
| `--from FILE` | `.csv`, `.tsv` or `.xlsx` (the first sheet) |
| `--map COLUMN=ARGUMENT` | as often as you need |
| `--dry-run` | shows the columns, the rows that cannot run and the first calls |
| `--limit N` | the next N rows only |
| `--pause SECONDS` | between two rows, for a site that does not like haste |
| `--retry-unsure` | also the rows that are unsure |
| `--encoding` | when the letters come out wrong, for example `cp1254` |
| `--out FILE` | where the result goes |

Desktop apps that do not save by themselves still have to be saved at the end: run the app's save tool, or save in the app.

## Guides

[Fill a web form from a CSV](guides/fill-web-form-from-csv.md), [enter no row twice](guides/bulk-data-entry-without-duplicates.md) and [export a web table to CSV](guides/web-table-to-csv.md), each with a short script.
