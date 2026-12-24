---
name: libreoffice-calc-filter-rows-above
description: Shows only the rows of a table whose value in one column is above a limit, and hides the others. Returns the rows that are left. Works on LibreOffice Calc; returns what the app shows after the last step.
---

# Libreoffice Calc Filter Rows Above

Shows only the rows of a table whose value in one column is above a limit, and hides the others. Returns the rows that are left.

An agent did this task once in LibreOffice Calc, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `libreoffice_calc_filter_rows_above` on the `nightskill-libreoffice-calc` MCP server
(`range`: the cells of the table with its header row (for example A1:B5) (for example A1:B5); `column`: the header of the column to look at (for example Amount); `limit`: rows with a value above this stay (for example 100)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click table cell '{range}': choose the table with its header row
2. Click menu 'Data': open the Data menu
3. Click menu 'More Filters': open the submenu
4. Click menu item 'Standard Filter...': open the filter dialog
5. Choose `{column}` in combo box 'Field name': the column to look at
6. Choose `>` in combo box 'Condition': keep what is above the limit
7. Type `{limit}` into text 'Value' (replacing its content): the limit
8. Click push button 'OK': apply the filter
9. Read the result (rows)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### libreoffice_calc_write_table -> libreoffice_calc_filter_rows_above

1. `libreoffice_calc_write_table` (Writes a table of tab-separated columns and newline-separated rows into the active sheet, startin...): leaves the app ready for `libreoffice_calc_filter_rows_above`.
2. `libreoffice_calc_filter_rows_above` (Shows only the rows of a table whose value in one column is above a limit, and hides the others): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
libreoffice_calc_write_table(start_cell="A1", table_text="Category\tAmount\nFood\t120.50\nCar\t450\nRent\t80\nBooks\t30.25")
libreoffice_calc_filter_rows_above(range="A1:B5", column="Amount", limit="100")  # shows "Amount"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
