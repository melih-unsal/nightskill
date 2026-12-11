---
name: texteditor-read-text
description: Use to read the current body text of the Mousepad document. Returns the document text. Works on Mousepad; returns The full text of the Mousepad document body.
---

# Texteditor Read Text

Use to read the current body text of the Mousepad document. Returns the document text.

Learned automatically by nightskill from Mousepad (run `texteditor-12111640-c44e`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `texteditor_read_text` on the `nightskill-texteditor` MCP server
(no arguments).
It returns: The full text of the Mousepad document body.

## Steps (what the tool does in the app)

1. Read the result (element of text '')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#629, L2#651, L2#133.
- Warning: DANGEROUS, not performed: Cancel discards the save; only use it to leave without saving
- Warning: DANGEROUS, not performed: Yes restores previous session data, which may alter the editor state; not needed for the probe
- Warning: DANGEROUS, not performed: Quit closes the application
