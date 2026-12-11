---
name: calculator-subtract
description: Subtracts the second number from the first on the galculator Basic keypad and returns the difference shown on the display. Enter minuend digits, press '-', enter subtrahend digits, press '=', then read the display. Works on Galculator; returns The result of minuend - subtrahend as displayed on the galculator display.
---

# Calculator Subtract

Subtracts the second number from the first on the galculator Basic keypad and returns the difference shown on the display. Enter minuend digits, press '-', enter subtrahend digits, press '=', then read the display.

Learned automatically by nightskill from Galculator (run `calculator-12111103-7ca8`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_subtract` on the `nightskill-calculator` MCP server
(`minuend`: Number to subtract from, digits only, e.g. 9; `subtrahend`: Number to subtract, digits only, e.g. 4).
It returns: The result of minuend - subtrahend as displayed on the galculator display.

## Steps (what the tool does in the app)

1. For each character of `minuend`, click the toggle button with that character
2. Click toggle button '-'
3. For each character of `subtrahend`, click the toggle button with that character
4. Click toggle button '='
5. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#89, L2#84, L2#395, L2#54, L2#27.
- Warning: DANGEROUS, not performed: AC clears the calculator state
- Warning: DANGEROUS, not performed: C clears the current entry
- Warning: DANGEROUS, not performed: Quit closes the calculator application
