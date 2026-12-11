---
name: calculator-clear
description: Clear the galculator display by pressing AC, which resets the whole calculator state to 0. Destructive: it erases any current value. Returns the display after clearing. Works on Galculator; returns the display value after clearing, normally 0.
---

# Calculator Clear

Clear the galculator display by pressing AC, which resets the whole calculator state to 0. Destructive: it erases any current value. Returns the display after clearing.

Learned automatically by nightskill from Galculator (run `calculator-12111103-7ca8`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_clear` on the `nightskill-calculator` MCP server
(no arguments).
It returns: the display value after clearing, normally 0

## Steps (what the tool does in the app)

1. Click toggle button 'AC'
2. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#4, L2#25, L2#383.
- Warning: DANGEROUS, not performed: AC clears the calculator state
- Warning: DANGEROUS, not performed: C clears the current entry
- Warning: DANGEROUS, not performed: Quit closes the calculator application
