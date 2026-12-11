---
name: calculator-add
description: Add two numbers on the galculator main window and return the result shown on the display. Starts from a cleared display: press AC first is NOT used; the test starts from a fresh app whose display shows 0. Enters the first number digit by digit, '+', the second number digit by digit, '=', then reads the display. Works on Galculator; returns the sum as shown on the calculator display.
---

# Calculator Add

Add two numbers on the galculator main window and return the result shown on the display. Starts from a cleared display: press AC first is NOT used; the test starts from a fresh app whose display shows 0. Enters the first number digit by digit, '+', the second number digit by digit, '=', then reads the display.

Learned automatically by nightskill from Galculator (run `calculator-12111103-7ca8`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_add` on the `nightskill-calculator` MCP server
(`first`: first operand, digits only; `second`: second operand, digits only).
It returns: the sum as shown on the calculator display

## Steps (what the tool does in the app)

1. For each character of `first`, click the toggle button with that character
2. Click toggle button '+'
3. For each character of `second`, click the toggle button with that character
4. Click toggle button '='
5. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#2, L2#3, L2#1, L2#85, L2#407.
- Warning: DANGEROUS, not performed: AC clears the calculator state
- Warning: DANGEROUS, not performed: C clears the current entry
- Warning: DANGEROUS, not performed: Quit closes the calculator application
