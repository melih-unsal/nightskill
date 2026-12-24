---
name: libreoffice-calc-read-range
description: Selects a given range of cells in the open spreadsheet so its values can be read. Returns the selected range's contents shown in the sheet, with a status bar summary of the selection. Works on LibreOffice Calc; returns what the app shows after the last step.
---

# Libreoffice Calc Read Range

Selects a given range of cells in the open spreadsheet so its values can be read. Returns the selected range's contents shown in the sheet, with a status bar summary of the selection.

Learned automatically by nightskill from LibreOffice Calc (run `taught-set_page_orientation`, 2026-12-24).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_calc_read_range` on the `nightskill-libreoffice-calc` MCP server
(`range`: the cell range to select, as typed in the Name Box (for example A1:B3)).
It returns: what the app shows after the last step

## Steps (what the tool does in the app)

1. Read the result (element of table cell '{range}')

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### libreoffice_calc_write_table -> libreoffice_calc_read_range

1. `libreoffice_calc_write_table` (Writes a table of tab-separated columns and newline-separated rows into the active sheet, startin...): leaves the app ready for `libreoffice_calc_read_range`.
2. `libreoffice_calc_read_range` (Selects a given range of cells in the open spreadsheet so its values can be read): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
libreoffice_calc_write_table(start_cell="A1", table_text="Category\tAmount\nFood\t120.50\nCar\t45\nRent\t800\nBooks\t30.25")
libreoffice_calc_read_range(range="A1:B3")
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
