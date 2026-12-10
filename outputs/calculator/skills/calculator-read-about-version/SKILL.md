---
name: calculator-read-about-version
description: Use to read the galculator version string from the Help > About dialog without changing any calculator state. Returns the version text, expected 2.1.4. Works on Galculator; returns The visible text of the About galculator dialog, including the version 2.1.4.
---

# Calculator Read About Version

Use to read the galculator version string from the Help > About dialog without changing any calculator state. Returns the version text, expected 2.1.4.

Learned automatically by nightskill from Galculator (run `calculator-12101330-f5eb`, 2026-12-10).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_read_about_version` on the `nightskill-calculator` MCP server
(no arguments).
It returns: The visible text of the About galculator dialog, including the version 2.1.4.

## Steps (what the tool does in the app)

1. Click menu 'Help'
2. Click menu item 'About'
3. Wait 0.5 s
4. Read the result (window)
5. Read the result (texts)
6. Click push button 'Close'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#47, L2#46, L2#81.
- Warning: DANGEROUS, not performed: AC clears the calculator state
- Warning: DANGEROUS, not performed: C clears the current entry
- Warning: DANGEROUS, not performed: Quit closes the calculator application
