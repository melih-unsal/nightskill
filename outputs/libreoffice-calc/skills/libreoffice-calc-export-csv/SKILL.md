---
name: libreoffice-calc-export-csv
description: Saves the open spreadsheet as a CSV file at a given full path, keeping the CSV format and default export options. Returns the document saved under that path. Works on LibreOffice Calc; returns what the app shows after the last step.
---

# Libreoffice Calc Export Csv

Saves the open spreadsheet as a CSV file at a given full path, keeping the CSV format and default export options. Returns the document saved under that path.

An agent did this task once in LibreOffice Calc, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `libreoffice_calc_export_csv` on the `nightskill-libreoffice-calc` MCP server
(`file_path`: full path of the CSV file to save, ending in .csv (for example /tmp/spending.csv)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'File': open the File menu to reach Save As
2. Click menu item 'Save As...': open the Save As dialog
3. Type `{file_path}` into text 'Name' (replacing its content): enter the full save path in the Name field
4. Click push button 'Save': click Save to start saving; file type left as it is
5. Click push button 'Use Text CSV Format': keep CSV format for the file
6. Click push button 'OK': confirm the CSV export options with the defaults
7. Read the result (window)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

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
