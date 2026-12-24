---
name: libreoffice-calc-export-pdf
description: Exports the current spreadsheet as a PDF file at a path the user gives, replacing any existing file there. Returns the PDF file written to that path. Works on LibreOffice Calc; returns what the app shows after the last step.
---

# Libreoffice Calc Export Pdf

Exports the current spreadsheet as a PDF file at a path the user gives, replacing any existing file there. Returns the PDF file written to that path.

An agent did this task once in LibreOffice Calc, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `libreoffice_calc_export_pdf` on the `nightskill-libreoffice-calc` MCP server
(`file_path`: full path of the PDF file to write (for example /tmp/spending.pdf)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click push button 'Export Directly as PDF': open the export-as-PDF dialog
2. Type `{file_path}` into text 'Name' (replacing its content): enter the output path in the Name field
3. Click push button 'Export': press Export to start the export
4. Click push button 'Yes' if it shows: confirm replacing the existing file so the PDF is written
5. Read the result (rows)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### libreoffice_calc_write_table -> libreoffice_calc_export_pdf

1. `libreoffice_calc_write_table` (Writes a table of tab-separated columns and newline-separated rows into the active sheet, startin...): leaves the app ready for `libreoffice_calc_export_pdf`.
2. `libreoffice_calc_export_pdf` (Exports the current spreadsheet as a PDF file at a path the user gives, replacing any existing fi...): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
libreoffice_calc_write_table(start_cell="A1", table_text="Category\tAmount\nFood\t120.50\nCar\t450\nRent\t80\nBooks\t30.25")
libreoffice_calc_export_pdf(file_path="/tmp/spending.pdf")
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
