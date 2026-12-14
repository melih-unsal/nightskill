---
name: calculator-get-version
description: Open Help > About and return the galculator version text, then close the dialog. Works on Galculator; returns About dialog text including version 2.1.4.
---

# Calculator Get Version

Open Help > About and return the galculator version text, then close the dialog.

Learned automatically by nightskill from Galculator (run `calculator-12141456-e63f`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `calculator_get_version` on the `nightskill-calculator` MCP server
(no arguments).
It returns: About dialog text including version 2.1.4

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Help'
3. Click menu item 'About'
4. Read the result (texts)
5. Click push button 'Close'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#238.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Delete removes a constant permanently
