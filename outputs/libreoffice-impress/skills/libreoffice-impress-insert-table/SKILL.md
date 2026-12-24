---
name: libreoffice-impress-insert-table
description: Inserts a table with a chosen number of columns and rows into the current slide of the presentation. Returns the slide with the new table selected. Works on LibreOffice Impress; returns what the app shows after the last step.
---

# Libreoffice Impress Insert Table

Inserts a table with a chosen number of columns and rows into the current slide of the presentation. Returns the slide with the new table selected.

An agent did this task once in LibreOffice Impress, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `libreoffice_impress_insert_table` on the `nightskill-libreoffice-impress` MCP server
(`columns`: number of columns in the table (for example 3); `rows`: number of rows in the table (for example 4)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'Insert': open the Insert menu to reach Table
2. Click menu item 'Table...': open the Table dialog from the Insert menu
3. Type `{columns}` into spin button 'Number of columns' (replacing its content): set number of columns to 3
4. Type `{rows}` into spin button 'Number of rows' (replacing its content): set rows to 4 in the Insert Table dialog
5. Click push button 'OK': confirm the table dialog with 3 columns and 4 rows
6. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
