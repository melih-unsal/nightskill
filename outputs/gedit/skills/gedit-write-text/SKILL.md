---
name: gedit-write-text
description: Write text into the current gedit document (replaces existing content) and return the document text. Works on gedit; returns The text now in the document.
---

# Gedit Write Text

Write text into the current gedit document (replaces existing content) and return the document text.

Learned automatically by nightskill from gedit (run `gedit-12142241-9585`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `gedit_write_text` on the `nightskill-gedit` MCP server
(`text`: Text to write into the document).
It returns: The text now in the document

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text ''
3. Press `ctrl+a`
4. Type `{text}` into text '' (replacing its content)
5. Read the result (element of text '')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1091, L2#1102.
- Warning: DANGEROUS, not performed: Close would exit the editor window and end the session
