---
name: calculator-sine
description: Compute the sine of a non-negative integer (angle in the current angle unit) in Scientific Mode and return the display value. Works on Galculator; returns Display text showing the sine value (e.g. 0.841470984808 for 1).
---

# Calculator Sine

Compute the sine of a non-negative integer (angle in the current angle unit) in Scientific Mode and return the display value.

Learned automatically by nightskill from Galculator (run `calculator-12141456-e63f`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_sine` on the `nightskill-calculator` MCP server
(`a`: Non-negative integer whose sine is computed).
It returns: Display text showing the sine value (e.g. 0.841470984808 for 1)

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'View'
3. Click radio menu item 'Scientific Mode'
4. Click toggle button 'C'
5. For each character of `a`, click the toggle button with that character
6. Click toggle button 'sin'
7. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#240, L2#221.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Delete removes a constant permanently
