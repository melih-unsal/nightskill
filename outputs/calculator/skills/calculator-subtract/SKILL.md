---
name: calculator-subtract
description: Subtract the second non-negative integer from the first and return the result shown on the display. Works on Galculator; returns The difference shown on the display.
---

# Calculator Subtract

Subtract the second non-negative integer from the first and return the result shown on the display.

Learned automatically by nightskill from Galculator (run `calculator-12141456-e63f`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_subtract` on the `nightskill-calculator` MCP server
(`a`: Number to subtract from (digits only); `b`: Number to subtract (digits only)).
It returns: The difference shown on the display

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click toggle button 'C'
3. For each character of `a`, click the toggle button with that character
4. Click toggle button '-'
5. For each character of `b`, click the toggle button with that character
6. Click toggle button '='
7. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#228, L2#235.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Delete removes a constant permanently
