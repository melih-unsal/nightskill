---
name: texteditor-write-text
description: Use to write text into the Mousepad document body. Clears existing content first, then types the given text into the editor. Returns the document text read back from the editor. Works on Mousepad; returns The document text as read back from the editor after typing.
---

# Texteditor Write Text

Use to write text into the Mousepad document body. Clears existing content first, then types the given text into the editor. Returns the document text read back from the editor.

Learned automatically by nightskill from Mousepad (run `texteditor-12101351-3b1b`, 2026-12-10).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `texteditor_write_text` on the `nightskill-texteditor` MCP server
(`text`: The text to write into the document).
It returns: The document text as read back from the editor after typing.

## Steps (what the tool does in the app)

1. Type `{text}` into text '' (replacing its content)
2. Read the result (element of text '')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#133, L2#115, L2#120, L2#132, L2#146.
- Warning: DANGEROUS, not performed: Cancel discards the save; only use it to leave without saving
- Warning: click menu 'Edit' -> opened screen 'Untitled 1 - Mousepad'; no visible change
- Warning: DANGEROUS, not performed: Delete Selection removes text
