---
name: calculator-add
description: Add two non-negative integers on the calculator and return the result shown on the display. Works on Galculator; returns The sum shown on the display.
---

# Calculator Add

Add two non-negative integers on the calculator and return the result shown on the display.

Learned automatically by nightskill from Galculator (run `calculator-12141456-e63f`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_add` on the `nightskill-calculator` MCP server
(`a`: First number (digits only); `b`: Second number (digits only)).
It returns: The sum shown on the display

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click toggle button 'C'
3. For each character of `a`, click the toggle button with that character
4. Click toggle button '+'
5. For each character of `b`, click the toggle button with that character
6. Click toggle button '='
7. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#213, L2#235, L2#214.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Delete removes a constant permanently
