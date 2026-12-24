---
name: libreoffice-calc-read-cell
description: Reads one cell of the open sheet. Returns what the cell shows. Works on LibreOffice Calc; returns what the app shows after the last step.
---

# Libreoffice Calc Read Cell

Reads one cell of the open sheet. Returns what the cell shows.

Learned automatically by nightskill from LibreOffice Calc (run `taught-set_page_orientation`, 2026-12-24).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_calc_read_cell` on the `nightskill-libreoffice-calc` MCP server
(`cell`: the address of the cell (for example B2)).
It returns: what the app shows after the last step

## Steps (what the tool does in the app)

1. Read the result (element of table cell '{cell}')

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### libreoffice_calc_write_table -> libreoffice_calc_read_cell

1. `libreoffice_calc_write_table` (Writes a table of tab-separated columns and newline-separated rows into the active sheet, startin...): leaves the app ready for `libreoffice_calc_read_cell`.
2. `libreoffice_calc_read_cell` (Reads one cell of the open sheet): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
libreoffice_calc_write_table(start_cell="A1", table_text="Category\tAmount\nFood\t120.50\nCar\t450\nRent\t80\nBooks\t30.25")
libreoffice_calc_read_cell(cell="B2")
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
