---
name: calculator-divide
description: Divides the first number by the second on the galculator Basic keypad and returns the quotient shown on the display. Enter dividend digits, press '/', enter divisor digits, press '=', then read the display. Works on Galculator; returns The quotient dividend / divisor as displayed on the galculator display.
---

# Calculator Divide

Divides the first number by the second on the galculator Basic keypad and returns the quotient shown on the display. Enter dividend digits, press '/', enter divisor digits, press '=', then read the display.

Learned automatically by nightskill from Galculator (run `calculator-12111103-7ca8`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_divide` on the `nightskill-calculator` MCP server
(`dividend`: Number to be divided, digits only, e.g. 8; `divisor`: Number to divide by, digits only, e.g. 2).
It returns: The quotient dividend / divisor as displayed on the galculator display.

## Steps (what the tool does in the app)

1. For each character of `dividend`, click the toggle button with that character
2. Click toggle button '/'
3. For each character of `divisor`, click the toggle button with that character
4. Click toggle button '='
5. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#401, L2#106.
- Warning: DANGEROUS, not performed: AC clears the calculator state
- Warning: DANGEROUS, not performed: C clears the current entry
- Warning: DANGEROUS, not performed: Quit closes the calculator application
