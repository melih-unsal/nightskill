---
name: calculator-add
description: Use to add two numbers on the galculator calculator. Clears state, enters the first number digit by digit, presses '+', enters the second number, presses '=', and returns the result shown on the display. Works on Galculator; returns The result of first + second as shown on the calculator display.
---

# Calculator Add

Use to add two numbers on the galculator calculator. Clears state, enters the first number digit by digit, presses '+', enters the second number, presses '=', and returns the result shown on the display.

Learned automatically by nightskill from Galculator (run `calculator-12101330-f5eb`, 2026-12-10).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_add` on the `nightskill-calculator` MCP server
(`first`: first operand, digits only; `second`: second operand, digits only).
It returns: The result of first + second as shown on the calculator display.

## Steps (what the tool does in the app)

1. Click toggle button 'AC'
2. For each character of `first`, click the None with that character
3. Click toggle button '+'
4. For each character of `second`, click the None with that character
5. Click toggle button '='
6. Wait 0.5 s
7. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#2, L2#1, L2#3, L2#54, L2#85.
- Warning: DANGEROUS, not performed: AC clears the calculator state
- Warning: DANGEROUS, not performed: C clears the current entry
- Warning: DANGEROUS, not performed: Quit closes the calculator application
