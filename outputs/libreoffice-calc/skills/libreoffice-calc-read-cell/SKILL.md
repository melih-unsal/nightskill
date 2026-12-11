---
name: libreoffice-calc-read-cell
description: Use to read the current content of a cell. Navigates to the cell via the Name Box and returns the text of the formula bar field. Works on LibreOffice Calc; returns The formula bar content of the selected cell.
---

# Libreoffice Calc Read Cell

Use to read the current content of a cell. Navigates to the cell via the Name Box and returns the text of the formula bar field.

Learned automatically by nightskill from LibreOffice Calc (run `libreoffice--12111124-e000`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_calc_read_cell` on the `nightskill-libreoffice-calc` MCP server
(`cell`: Cell reference such as A1).
It returns: The formula bar content of the selected cell

## Steps (what the tool does in the app)

1. Click text ''
2. Press `ctrl+a`
3. Type `{cell}` into text '' (replacing its content)
4. Press `Return`
5. Read the result (element of text '')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#261, L2#245, L2#228, L2#432.
- Warning: DANGEROUS, not performed: Clear is a destructive toolbar action
- Warning: DANGEROUS, not performed: Exit LibreOffice quits the application
- Warning: DANGEROUS, not performed: Clear button may clear cell contents or formatting
