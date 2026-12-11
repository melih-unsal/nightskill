---
name: libreoffice-calc-enter-formula
description: Enter a formula into the currently selected cell of LibreOffice Calc. Use after navigating to the target cell with libreoffice_calc_navigate_to_cell. Types the formula starting with '=' and commits it with Return. Returns the formula text read back from the cell. Works on LibreOffice Calc; returns The formula text read back from the cell after it is entered.
---

# Libreoffice Calc Enter Formula

Enter a formula into the currently selected cell of LibreOffice Calc. Use after navigating to the target cell with libreoffice_calc_navigate_to_cell. Types the formula starting with '=' and commits it with Return. Returns the formula text read back from the cell.

Learned automatically by nightskill from LibreOffice Calc (run `libreoffice--12111124-e000`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_calc_enter_formula` on the `nightskill-libreoffice-calc` MCP server
(`formula`: The formula to enter, starting with '=', e.g. =1+2).
It returns: The formula text read back from the cell after it is entered.

## Steps (what the tool does in the app)

1. Click text ''
2. Press `ctrl+a`
3. Type `{formula}` into text '' (replacing its content)
4. Press `Return`
5. Read the result (element of text '')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#261, L2#245, L2#255, L2#414, L2#420, L2#419.
- Warning: DANGEROUS, not performed: Clear is a destructive toolbar action
- Warning: DANGEROUS, not performed: Exit LibreOffice quits the application
- Warning: DANGEROUS, not performed: Clear button may clear cell contents or formatting
