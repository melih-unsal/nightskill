---
name: calculator-multiply
description: Multiply two non-negative integers and return the product shown on the display. Works on Galculator; returns The product shown on the display.
---

# Calculator Multiply

Multiply two non-negative integers and return the product shown on the display.

Learned automatically by nightskill from Galculator (run `calculator-12141456-e63f`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_multiply` on the `nightskill-calculator` MCP server
(`a`: First factor (digits only); `b`: Second factor (digits only)).
It returns: The product shown on the display

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click toggle button 'C'
3. For each character of `a`, click the toggle button with that character
4. Click toggle button '*'
5. For each character of `b`, click the toggle button with that character
6. Click toggle button '='
7. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#243, L2#235.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Delete removes a constant permanently
