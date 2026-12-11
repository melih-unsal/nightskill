---
name: libreoffice-calc-set-cell
description: Set the value of the currently selected cell in LibreOffice Calc. Use after navigating to the target cell. The cell must be selected first via libreoffice_calc_navigate_to_cell; this tool only types the value and commits it with Return. Returns the content read back from the Name Box/cell after commit. Works on LibreOffice Calc; returns The cell content read back after the value is entered, as text.
---

# Libreoffice Calc Set Cell

Set the value of the currently selected cell in LibreOffice Calc. Use after navigating to the target cell. The cell must be selected first via libreoffice_calc_navigate_to_cell; this tool only types the value and commits it with Return. Returns the content read back from the Name Box/cell after commit.

Learned automatically by nightskill from LibreOffice Calc (run `libreoffice--12111124-e000`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_calc_set_cell` on the `nightskill-libreoffice-calc` MCP server
(`value`: The value to type into the selected cell, e.g. 2 or hello world).
It returns: The cell content read back after the value is entered, as text.

## Steps (what the tool does in the app)

1. Click text ''
2. Press `ctrl+a`
3. Type `{value}` into text '' (replacing its content)
4. Press `Return`
5. Read the result (element of text '')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#228, L2#261, L2#245, L2#255, L2#366, L2#274, L2#358.
- Warning: DANGEROUS, not performed: Clear is a destructive toolbar action
- Warning: DANGEROUS, not performed: Exit LibreOffice quits the application
- Warning: DANGEROUS, not performed: Clear button may clear cell contents or formatting
