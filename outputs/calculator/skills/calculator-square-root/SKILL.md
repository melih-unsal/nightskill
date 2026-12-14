---
name: calculator-square-root
description: Compute the square root of a non-negative integer and return the result shown on the display. Works on Galculator; returns The display value after taking the square root.
---

# Calculator Square Root

Compute the square root of a non-negative integer and return the result shown on the display.

Learned automatically by nightskill from Galculator (run `calculator-12141456-e63f`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_square_root` on the `nightskill-calculator` MCP server
(`a`: Non-negative integer).
It returns: The display value after taking the square root

## Steps (what the tool does in the app)

1. Click toggle button 'C'
2. For each character of `a`, click the toggle button with that character
3. Click toggle button 'sqrt'
4. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#213, L2#235.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Delete removes a constant permanently
