---
name: calculator-clear
description: Clear the calculator display and reset it to 0. Returns the display value after clearing. Works on Galculator; returns The display value after clearing (0).
---

# Calculator Clear

Clear the calculator display and reset it to 0. Returns the display value after clearing.

Learned automatically by nightskill from Galculator (run `calculator-12141456-e63f`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_clear` on the `nightskill-calculator` MCP server
(no arguments).
It returns: The display value after clearing (0)

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click toggle button 'C'
3. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#2933, L2#214, L2#234.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Delete removes a constant permanently
