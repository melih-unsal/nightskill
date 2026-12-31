---
name: typora-add-table
description: Inserts a table with the given number of rows and columns at the end of the open document. Returns the document text with the table cells. Works on Typora; returns All visible text of the document, where the table cells show as the cell marks.
---

# Typora Add Table

Inserts a table with the given number of rows and columns at the end of the open document. Returns the document text with the table cells.

Learned automatically by nightskill from Typora (run `typora-12310324-3594`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `typora_add_table` on the `nightskill-typora` MCP server
(`rows`: Number of rows; `columns`: Number of columns).
It returns: All visible text of the document, where the table cells show as the cell marks.

## Steps (what the tool does in the app)

1. Press `ctrl+End`
2. Press `ctrl+t`
3. Type `{rows}` into entry 'Rows' (replacing its content)
4. Type `{columns}` into entry 'Columns' (replacing its content)
5. Click push button 'OK'
6. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#6, L2#28, L2#43, L2#72, L2#73.
- Warning: DANGEROUS, not performed: Buy License leads to a purchase and is forbidden by the user's rules
- Warning: DANGEROUS, not performed: Print sends the document to a printer outside the sandbox
