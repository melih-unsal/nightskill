---
name: calculator-multiply
description: Multiply two numbers on the galculator main window and return the result shown on the display. Use on a fresh app with display 0. Works on Galculator; returns the product as shown on the calculator display.
---

# Calculator Multiply

Multiply two numbers on the galculator main window and return the result shown on the display. Use on a fresh app with display 0.

Learned automatically by nightskill from Galculator (run `calculator-12111103-7ca8`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_multiply` on the `nightskill-calculator` MCP server
(`first`: first factor, digits only; `second`: second factor, digits only).
It returns: the product as shown on the calculator display

## Steps (what the tool does in the app)

1. For each character of `first`, click the toggle button with that character
2. Click toggle button '*'
3. For each character of `second`, click the toggle button with that character
4. Click toggle button '='
5. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#92, L2#86.
- Warning: DANGEROUS, not performed: AC clears the calculator state
- Warning: DANGEROUS, not performed: C clears the current entry
- Warning: DANGEROUS, not performed: Quit closes the calculator application
