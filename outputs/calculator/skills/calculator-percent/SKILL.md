---
name: calculator-percent
description: Compute the % function applied to a number and return the display. Works on Galculator; returns The display value after negating the number.
---

# Calculator Percent

Compute the % function applied to a number and return the display.

Learned automatically by nightskill from Galculator (run `calculator-12141456-e63f`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_percent` on the `nightskill-calculator` MCP server
(`a`: Non-negative integer).
It returns: The display value after negating the number

## Steps (what the tool does in the app)

1. Click toggle button 'C'
2. For each character of `a`, click the toggle button with that character
3. Click toggle button '+/-'
4. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#213.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Delete removes a constant permanently
