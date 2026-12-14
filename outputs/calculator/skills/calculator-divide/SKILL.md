---
name: calculator-divide
description: Divide the first non-negative integer by the second and return the quotient shown on the display. Works on Galculator; returns The quotient shown on the display.
---

# Calculator Divide

Divide the first non-negative integer by the second and return the quotient shown on the display.

Learned automatically by nightskill from Galculator (run `calculator-12141456-e63f`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_divide` on the `nightskill-calculator` MCP server
(`a`: Dividend (digits only); `b`: Divisor (digits only)).
It returns: The quotient shown on the display

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click toggle button 'C'
3. For each character of `a`, click the toggle button with that character
4. Click toggle button '/'
5. For each character of `b`, click the toggle button with that character
6. Click toggle button '='
7. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#235, L2#3074.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Delete removes a constant permanently
