---
name: calculator-subtract
description: Subtract the second number from the first on the galculator main window and return the result shown on the display. Use on a fresh app with display 0. Works on Galculator; returns the difference as shown on the calculator display.
---

# Calculator Subtract

Subtract the second number from the first on the galculator main window and return the result shown on the display. Use on a fresh app with display 0.

Learned automatically by nightskill from Galculator (run `calculator-12111103-7ca8`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_subtract` on the `nightskill-calculator` MCP server
(`minuend`: number to subtract from, digits only; `subtrahend`: number to subtract, digits only).
It returns: the difference as shown on the calculator display

## Steps (what the tool does in the app)

1. For each character of `minuend`, click the toggle button with that character
2. Click toggle button '-'
3. For each character of `subtrahend`, click the toggle button with that character
4. Click toggle button '='
5. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#84, L2#89, L2#58, L2#86.
- Warning: DANGEROUS, not performed: AC clears the calculator state
- Warning: DANGEROUS, not performed: C clears the current entry
- Warning: DANGEROUS, not performed: Quit closes the calculator application
