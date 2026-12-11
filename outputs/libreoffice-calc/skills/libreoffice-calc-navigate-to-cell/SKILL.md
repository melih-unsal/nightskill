---
name: libreoffice-calc-navigate-to-cell
description: Use before setting or reading a cell to move the selection to a cell reference such as B1. Returns the Name Box display, which should read the target reference. Works on LibreOffice Calc; returns The Name Box text after navigation, e.g. B1.
---

# Libreoffice Calc Navigate To Cell

Use before setting or reading a cell to move the selection to a cell reference such as B1. Returns the Name Box display, which should read the target reference.

Learned automatically by nightskill from LibreOffice Calc (run `libreoffice--12111124-e000`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_calc_navigate_to_cell` on the `nightskill-libreoffice-calc` MCP server
(`cell`: Cell reference such as B1).
It returns: The Name Box text after navigation, e.g. B1

## Steps (what the tool does in the app)

1. Click text ''
2. Press `ctrl+a`
3. Type `{cell}` into text ''
4. Press `Return`
5. Read the result (element of text '')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#261, L2#255, L2#245, L2#228, L2#432.
- Warning: DANGEROUS, not performed: Clear is a destructive toolbar action
- Warning: DANGEROUS, not performed: Exit LibreOffice quits the application
- Warning: DANGEROUS, not performed: Clear button may clear cell contents or formatting
