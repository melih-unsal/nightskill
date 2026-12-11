---
name: calculator-divide
description: Divide the first number by the second on the galculator main window and return the quotient shown on the display. Use on a fresh app with display 0. Works on Galculator; returns the quotient as shown on the calculator display.
---

# Calculator Divide

Divide the first number by the second on the galculator main window and return the quotient shown on the display. Use on a fresh app with display 0.

Learned automatically by nightskill from Galculator (run `calculator-12111103-7ca8`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_divide` on the `nightskill-calculator` MCP server
(`dividend`: number to divide, digits only; `divisor`: number to divide by, digits only).
It returns: the quotient as shown on the calculator display

## Steps (what the tool does in the app)

1. For each character of `dividend`, click the toggle button with that character
2. Click toggle button '/'
3. For each character of `divisor`, click the toggle button with that character
4. Click toggle button '='
5. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#401, L2#407.
- Warning: DANGEROUS, not performed: AC clears the calculator state
- Warning: DANGEROUS, not performed: C clears the current entry
- Warning: DANGEROUS, not performed: Quit closes the calculator application
