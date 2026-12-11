---
name: calculator-clear
description: Use to reset the galculator calculator to a clean state with AC. Destructive: discards the whole calculator state. Returns the display text after clearing. Works on Galculator; returns The display text after the calculator state is cleared (expected 0).
---

# Calculator Clear

Use to reset the galculator calculator to a clean state with AC. Destructive: discards the whole calculator state. Returns the display text after clearing.

Learned automatically by nightskill from Galculator (run `calculator-12101330-f5eb`, 2026-12-10).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_clear` on the `nightskill-calculator` MCP server
(no arguments).
It returns: The display text after the calculator state is cleared (expected 0).

## Steps (what the tool does in the app)

1. Click toggle button 'AC'
2. Wait 0.3 s
3. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#25, L2#4, L2#26.
- Warning: DANGEROUS, not performed: AC clears the calculator state
- Warning: DANGEROUS, not performed: C clears the current entry
- Warning: DANGEROUS, not performed: Quit closes the calculator application
