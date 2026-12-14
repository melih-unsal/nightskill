---
name: calculator-cosine
description: Compute the cosine of a non-negative integer (angle in the current angle unit) in Scientific Mode and return the display value. Works on Galculator; returns Display text showing the cosine value (e.g. 0.540302305868 for 1).
---

# Calculator Cosine

Compute the cosine of a non-negative integer (angle in the current angle unit) in Scientific Mode and return the display value.

Learned automatically by nightskill from Galculator (run `calculator-12141456-e63f`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_cosine` on the `nightskill-calculator` MCP server
(`a`: Non-negative integer whose cosine is computed).
It returns: Display text showing the cosine value (e.g. 0.540302305868 for 1)

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'View'
3. Click radio menu item 'Scientific Mode'
4. Click toggle button 'C'
5. For each character of `a`, click the toggle button with that character
6. Click toggle button 'cos'
7. Read the result (text0)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#233, L2#240, L2#221.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Delete removes a constant permanently
