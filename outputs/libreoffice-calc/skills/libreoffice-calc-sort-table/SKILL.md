---
name: libreoffice-calc-sort-table
description: Sorts a table range in LibreOffice Calc by one chosen column, largest values first, using the Data Sort dialog with Descending. Returns the same range with its rows reordered by that column. Works on LibreOffice Calc; returns what the app shows after the last step.
---

# Libreoffice Calc Sort Table

Sorts a table range in LibreOffice Calc by one chosen column, largest values first, using the Data Sort dialog with Descending. Returns the same range with its rows reordered by that column.

An agent did this task once in LibreOffice Calc, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `libreoffice_calc_sort_table` on the `nightskill-libreoffice-calc` MCP server
(`range`: the table range to sort, as a cell range (for example A1:B5); `column`: the column header to sort by (for example Amount)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click table cell '{range}': select the table range to sort
2. Click menu 'Data': open the Data menu to find Sort
3. Click menu item 'Sort...': open the Sort dialog
4. Choose `{column}` in combo box 'Column': set the first sort key to the column to sort by
5. Click radio button 'Descending': choose Descending so the biggest values come first
6. Click push button 'OK': apply the sort
7. Read the result (rows)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### libreoffice_calc_write_table -> libreoffice_calc_sort_table

1. `libreoffice_calc_write_table` (Writes a table of tab-separated columns and newline-separated rows into the active sheet, startin...): leaves the app ready for `libreoffice_calc_sort_table`.
2. `libreoffice_calc_sort_table` (Sorts a table range in LibreOffice Calc by one chosen column, largest values first, using the Dat...): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
libreoffice_calc_write_table(start_cell="A1", table_text="Category\tAmount\nFood\t120.50\nCar\t450\nRent\t80\nBooks\t30.25")
libreoffice_calc_sort_table(range="A1:B5", column="Amount")  # shows "Amount"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
