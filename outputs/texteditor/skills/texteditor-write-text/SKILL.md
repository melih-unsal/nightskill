---
name: texteditor-write-text
description: Use to type text into the body of a fresh Mousepad document. Returns the document body text after typing. Works on Mousepad; returns The document body text as read from the editable text area after typing.
---

# Texteditor Write Text

Use to type text into the body of a fresh Mousepad document. Returns the document body text after typing.

Learned automatically by nightskill from Mousepad (run `texteditor-12111640-c44e`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `texteditor_write_text` on the `nightskill-texteditor` MCP server
(`text`: Text to write into the document body).
It returns: The document body text as read from the editable text area after typing.

## Steps (what the tool does in the app)

1. Type `{text}` into text '' (replacing its content)
2. Read the result (element of text '')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#605, L2#133, L2#691, L2#651.
- Warning: DANGEROUS, not performed: Cancel discards the save; only use it to leave without saving
- Warning: DANGEROUS, not performed: Yes restores previous session data, which may alter the editor state; not needed for the probe
- Warning: DANGEROUS, not performed: Quit closes the application
