---
name: libreoffice-impress-export-pdf
description: Exports the open presentation as a PDF file at a path the user gives. Returns the PDF file at that path and closes the export dialog. Works on LibreOffice Impress; returns what the app shows after the last step.
---

# Libreoffice Impress Export Pdf

Exports the open presentation as a PDF file at a path the user gives. Returns the PDF file at that path and closes the export dialog.

An agent did this task once in LibreOffice Impress, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `libreoffice_impress_export_pdf` on the `nightskill-libreoffice-impress` MCP server
(`file_path`: full path of the PDF file to write (for example /tmp/slides.pdf)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click push button 'Export Directly as PDF': open the PDF export dialog from the toolbar button
2. Type `{file_path}` into text 'Name' (replacing its content): enter the full path as the file name
3. Click push button 'Export': confirm the export to the given path
4. Read the result (texts)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### libreoffice_impress_write_slide -> libreoffice_impress_export_pdf

1. `libreoffice_impress_write_slide` (Sets the title and the text of the open slide in LibreOffice Impress, with one line per item in t...): leaves the app ready for `libreoffice_impress_export_pdf`.
2. `libreoffice_impress_export_pdf` (Exports the open presentation as a PDF file at a path the user gives): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
libreoffice_impress_write_slide(title="Spending in 2023", text_lines="Rent\nCar\nFood")
libreoffice_impress_export_pdf(file_path="/tmp/slides.pdf")
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
