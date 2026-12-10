---
name: calculator-subtract
description: Use to subtract two numbers on the galculator calculator. Clears state, enters the minuend, presses '-', enters the subtrahend, presses '=', and returns the difference shown on the display. Works on Galculator; returns The result of minuend - subtrahend as shown on the calculator display.
---

# Calculator Subtract

Use to subtract two numbers on the galculator calculator. Clears state, enters the minuend, presses '-', enters the subtrahend, presses '=', and returns the difference shown on the display.

Learned automatically by nightskill from Galculator (run `calculator-12101330-f5eb`, 2026-12-10).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_subtract` on the `nightskill-calculator` MCP server
(`minuend`: number to subtract from, digits only; `subtrahend`: number to subtract, digits only).
It returns: The result of minuend - subtrahend as shown on the calculator display.

## Steps (what the tool does in the app)

1. Click toggle button 'AC'
2. For each character of `minuend`, click the None with that character
3. Click toggle button '-'
4. For each character of `subtrahend`, click the None with that character
5. Click toggle button '='
6. Wait 0.5 s
7. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#84, L2#89, L2#58, L2#54.
- Warning: DANGEROUS, not performed: AC clears the calculator state
- Warning: DANGEROUS, not performed: C clears the current entry
- Warning: DANGEROUS, not performed: Quit closes the calculator application
