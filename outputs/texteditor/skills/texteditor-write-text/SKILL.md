---
name: texteditor-write-text
description: Type text into the Mousepad document. Text is appended at the end of existing content. Returns the document text afterwards. Works on Mousepad; returns The document text after typing.
---

# Texteditor Write Text

Type text into the Mousepad document. Text is appended at the end of existing content. Returns the document text afterwards.

Learned automatically by nightskill from Mousepad (run `texteditor-12141635-782a`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `texteditor_write_text` on the `nightskill-texteditor` MCP server
(`text`: Text to type into the document).
It returns: The document text after typing

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text ''
3. Type `{text}` into text ''
4. Read the result (element of text '')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#743, L2#764, L2#754, L2#740.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Close Window ends the editing session
