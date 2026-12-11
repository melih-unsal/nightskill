---
name: calculator-clear
description: Use to reset the galculator display to 0 before a new calculation. Presses AC, which clears the whole calculator state, and returns the display. Works on Galculator; returns the display value after clearing, expected 0.
---

# Calculator Clear

Use to reset the galculator display to 0 before a new calculation. Presses AC, which clears the whole calculator state, and returns the display.

Learned automatically by nightskill from Galculator (run `calculator-12111103-7ca8`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_clear` on the `nightskill-calculator` MCP server
(no arguments).
It returns: the display value after clearing, expected 0

## Steps (what the tool does in the app)

1. Click toggle button 'AC'
2. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#25, L2#4, L2#8.
- Warning: DANGEROUS, not performed: AC clears the calculator state
- Warning: DANGEROUS, not performed: C clears the current entry
- Warning: DANGEROUS, not performed: Quit closes the calculator application
