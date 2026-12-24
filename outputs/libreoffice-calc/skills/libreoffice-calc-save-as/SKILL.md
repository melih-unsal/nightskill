---
name: libreoffice-calc-save-as
description: Saves the open spreadsheet as an ODS file at a given full path, overwriting if needed. Returns the document window titled with the saved file name. Works on LibreOffice Calc; returns what the app shows after the last step.
---

# Libreoffice Calc Save As

Saves the open spreadsheet as an ODS file at a given full path, overwriting if needed. Returns the document window titled with the saved file name.

An agent did this task once in LibreOffice Calc, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `libreoffice_calc_save_as` on the `nightskill-libreoffice-calc` MCP server
(`path`: full file path to save to, ending in .ods (for example /tmp/spending.ods)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'File': open the File menu to reach Save As
2. Click menu item 'Save As...': open the Save As dialog
3. Type `{path}` into text 'Name' (replacing its content): enter the full save path in the Name field
4. Click push button 'Save': save to the typed path; the app warns the file is locked
5. Read the result (window)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### libreoffice_calc_write_table -> libreoffice_calc_save_as

1. `libreoffice_calc_write_table` (Writes a table of tab-separated columns and newline-separated rows into the active sheet, startin...): leaves the app ready for `libreoffice_calc_save_as`.
2. `libreoffice_calc_save_as` (Saves the open spreadsheet as an ODS file at a given full path, overwriting if needed): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
libreoffice_calc_write_table(start_cell="A1", table_text="Category\tAmount\nFood\t120.50\nCar\t450\nRent\t80\nBooks\t30.25")
libreoffice_calc_save_as(path="/tmp/spending.ods")  # shows "spending.ods \u2014 LibreOffice Calc"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
