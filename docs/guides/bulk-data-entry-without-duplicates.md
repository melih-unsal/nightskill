---
title: Bulk data entry with a script that never enters a row twice
description: "A script stops at row 312 of 500. Which rows are in the app? A small journal answers it. Tested by killing the script in the middle of a row: 19 of 20 entered, none twice, one named to check."
image: guides/img/journal-flow.png
date: 2026-12-25
---

# Bulk data entry with a script that never enters a row twice

**Short answer.** Write one line to a file just before you press Save and one more when the site confirms it. After a crash, rows with both lines are done, rows
with none are safe to do, and a row with only the first line is the one to look at by hand. We killed the script below in the middle of row 8 of 20. The next run
entered the other rows, none of them twice, and named the one to check.

<figure class="ns-fig" markdown>
![Three states of a row: nothing written, sending, done](img/journal-flow.png)
</figure>

## Why "skip the rows that worked" is not enough

There is a moment between the click and the answer. If the power goes there, the row may be in the app or not, and no program can know which. Two shortcuts go wrong:

- **Count the rows and start at row N.** Somebody sorts the file, and N is another row.
- **Write "done" after each row only.** The row of the crash has no line, so it is entered again. That is how an invoice gets paid twice.

So the script writes `sending` first, and it treats that state as "I do not know".

## The script

```python title="fill_with_journal.py"
--8<-- "docs/guides/code/fill_with_journal.py"
```

What matters here:

- **The key of a row is its content**, a hash of all its values. Sort the file or add rows, and it still works. Change a value, and it is a new row.
- **`sending` is written before the click**, not after it.
- **`done` needs the site's own sentence.** No sentence, no `done`.
- **A plain error is not a crash.** When the form refuses a row, the script says so and goes on. That row stays at `sending`, so you look at it, too.

## The test

20 rows, a demo CRM, and `kill -9` at the moment row 8 was being sent:

```text
done    nora.okafor.5@again.example
done    liam.okafor.6@again.example
Killed
```

The end of the journal at that moment:

```json
{"key": "087de0bb8b0d4c72", "status": "done", "email": "liam.okafor.6@again.example"}
{"key": "06e697e0774c586a", "status": "sending", "email": "ada.haas.7@again.example"}
```

The same command again:

```text
LOOK AT THIS ONE FIRST: ada.haas.7@again.example may be in the app already
done    ravi.berg.8@again.example
done    zoe.okafor.9@again.example
...
```

| | In the CRM | Different emails |
| --- | ---: | ---: |
| After the kill | 7 | 7 |
| After the second run | 19 | 19 |
| After a third run | 19 | 19 |

Row 8 was not in the CRM this time: the kill came first. The script does not guess that. You look, and enter it or not.

## Let the app help, when it can

<figure class="ns-fig" markdown>
![A CRM refuses a customer because the email exists already](img/crm-refused.png)
<figcaption>A field that must be unique is the best protection. This CRM refuses the same email.</figcaption>
</figure>

If the app has a unique field, such as an email or an order number, always fill it. If it has none, write your own key into a notes field, for example `import-2026-12 row 0312`. Then a search in
the app answers the question in a second.

## Questions

### Can I just search the app before each row?

Yes, and for a few hundred rows it is a good second check. It costs one more page per row, and a search index that is some seconds late can say "not there" about a row you just added.

### What if two people run it at once?

This script does not protect against that. Give each person a different file.

### Is this the same as an idempotency key?

It is the same idea for an app that has no API. With an API, send an idempotency key, and the server does this for you.

## Already built in

Our own tool, [nightskill](../developers.md), keeps such a journal next to the table: `nightskill run TOOL --from contacts.csv` goes on after a Ctrl-C or a crash, and names the unsure rows. In
three runs of 200 rows each, all 600 records were right and none was there twice. The [page about tables](../tables.md) has the details. If one form is all you have, the 50 lines above are enough.

## Read next

- [Fill a web form from a CSV file](fill-web-form-from-csv.md): the form itself, with a tested script.
- [Save a login session in Playwright](save-login-session-playwright.md): a long run that does not stop at the sign-in page.
- [Export a web table to CSV](web-table-to-csv.md): read the list back and compare it with your file.
