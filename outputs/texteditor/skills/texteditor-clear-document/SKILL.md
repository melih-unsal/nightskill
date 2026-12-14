---
name: texteditor-clear-document
description: Delete all text in the document using Edit > Select All followed by Edit > Delete Selection. Returns the document text afterwards (empty). Works on Mousepad; returns The document text after clearing (empty).
---

# Texteditor Clear Document

Delete all text in the document using Edit > Select All followed by Edit > Delete Selection. Returns the document text afterwards (empty).

Learned automatically by nightskill from Mousepad (run `texteditor-12141635-782a`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `texteditor_clear_document` on the `nightskill-texteditor` MCP server
(no arguments).
It returns: The document text after clearing (empty)

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Edit'
3. Click menu item 'Select All'
4. Click menu 'Edit'
5. Click menu item 'Delete Selection'
6. Read the result (element of text '')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#750, L2#773, L2#765.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Close Window ends the editing session
