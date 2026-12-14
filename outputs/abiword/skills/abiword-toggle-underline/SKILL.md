---
name: abiword-toggle-underline
description: Toggle the Underline formatting button and return the window title, which shows the modified mark. Works on AbiWord; returns The window title.
---

# Abiword Toggle Underline

Toggle the Underline formatting button and return the window title, which shows the modified mark.

Learned automatically by nightskill from AbiWord (run `abiword-12142221-24a1`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `abiword_toggle_underline` on the `nightskill-abiword` MCP server
(no arguments).
It returns: The window title.

## Steps (what the tool does in the app)

1. Click toggle button 'Underline'
2. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#976.
- Warning: DANGEROUS, not performed: OK would apply a revision mark to the document, changing it beyond the task
- Warning: DANGEROUS, not performed: New Revision starts revision tracking for the document, changing its state beyond the task
