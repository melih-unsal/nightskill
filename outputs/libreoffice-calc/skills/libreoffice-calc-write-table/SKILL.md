---
name: libreoffice-calc-write-table
description: Writes a table of tab-separated columns and newline-separated rows into the active sheet, starting at a given cell. Returns the sheet with the table filled in from that cell. Works on LibreOffice Calc; returns what the app shows after the last step.
---

# Libreoffice Calc Write Table

Writes a table of tab-separated columns and newline-separated rows into the active sheet, starting at a given cell. Returns the sheet with the table filled in from that cell.

An agent did this task once in LibreOffice Calc, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `libreoffice_calc_write_table` on the `nightskill-libreoffice-calc` MCP server
(`start_cell`: the cell where the table starts (for example A1); `table_text`: the table, columns separated by tabs and rows by new lines (for example Item	Price
Bread	3.20
Milk	1.10)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Type `{table_text}` into table cell '{start_cell}' (replacing its content): types the whole table with tabs between columns and new lines between rows, starting at {start_cell}
2. Read the result (rows)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### libreoffice_calc_write_table -> libreoffice_calc_enter_formula

1. `libreoffice_calc_write_table` (Writes a table of tab-separated columns and newline-separated rows into the active sheet, startin...): leaves the app ready for `libreoffice_calc_enter_formula`.
2. `libreoffice_calc_enter_formula` (Writes a formula into a cell of the open sheet): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
libreoffice_calc_write_table(start_cell="A1", table_text="Category\tAmount\nFood\t120.50\nCar\t450\nRent\t80\nBooks\t30.25")
libreoffice_calc_enter_formula(cell="B7", formula="=SUM(B2:B5)")
```

### libreoffice_calc_write_table -> libreoffice_calc_export_csv

1. `libreoffice_calc_write_table` (Writes a table of tab-separated columns and newline-separated rows into the active sheet, startin...): leaves the app ready for `libreoffice_calc_export_csv`.
2. `libreoffice_calc_export_csv` (Saves the open spreadsheet as a CSV file at a given full path, keeping the CSV format and default...): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
libreoffice_calc_write_table(start_cell="A1", table_text="Category\tAmount\nFood\t120.50\nCar\t450\nRent\t80\nBooks\t30.25")
libreoffice_calc_export_csv(file_path="/tmp/spending.csv")
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
