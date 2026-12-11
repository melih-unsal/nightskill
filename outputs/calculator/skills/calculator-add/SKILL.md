---
name: calculator-add
description: Adds two numbers on the galculator Basic keypad and returns the sum shown on the display. Assumes the calculator is already cleared (use calculator_clear first or create the state in setup). Enter the first number digit by digit, press '+', enter the second number digit by digit, press '=', then read the display. Works on Galculator; returns The result of first + second as displayed on the galculator display.
---

# Calculator Add

Adds two numbers on the galculator Basic keypad and returns the sum shown on the display. Assumes the calculator is already cleared (use calculator_clear first or create the state in setup). Enter the first number digit by digit, press '+', enter the second number digit by digit, press '=', then read the display.

Learned automatically by nightskill from Galculator (run `calculator-12111103-7ca8`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_add` on the `nightskill-calculator` MCP server
(`first`: First operand, digits only, e.g. 2; `second`: Second operand, digits only, e.g. 3).
It returns: The result of first + second as displayed on the galculator display.

## Steps (what the tool does in the app)

1. For each character of `first`, click the toggle button with that character
2. Click toggle button '+'
3. For each character of `second`, click the toggle button with that character
4. Click toggle button '='
5. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#2, L2#1, L2#69, L2#85, L2#75, L2#179, L2#395, L2#84.
- Warning: DANGEROUS, not performed: AC clears the calculator state
- Warning: DANGEROUS, not performed: C clears the current entry
- Warning: DANGEROUS, not performed: Quit closes the calculator application
