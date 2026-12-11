---
name: calculator-multiply
description: Multiplies two numbers on the galculator Basic keypad and returns the product shown on the display. Enter first factor digits, press '*', enter second factor digits, press '=', then read the display. Works on Galculator; returns The product of first and second as displayed on the galculator display.
---

# Calculator Multiply

Multiplies two numbers on the galculator Basic keypad and returns the product shown on the display. Enter first factor digits, press '*', enter second factor digits, press '=', then read the display.

Learned automatically by nightskill from Galculator (run `calculator-12111103-7ca8`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_multiply` on the `nightskill-calculator` MCP server
(`first`: First factor, digits only, e.g. 6; `second`: Second factor, digits only, e.g. 7).
It returns: The product of first and second as displayed on the galculator display.

## Steps (what the tool does in the app)

1. For each character of `first`, click the toggle button with that character
2. Click toggle button '*'
3. For each character of `second`, click the toggle button with that character
4. Click toggle button '='
5. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#92, L2#375, L2#86.
- Warning: DANGEROUS, not performed: AC clears the calculator state
- Warning: DANGEROUS, not performed: C clears the current entry
- Warning: DANGEROUS, not performed: Quit closes the calculator application
