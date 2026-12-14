---
name: texteditor-convert-to-uppercase
description: Convert all text in the Mousepad document to uppercase using Edit > Select All then Edit > Convert > To Uppercase. Returns the document text afterwards. Works on Mousepad; returns document text after conversion.
---

# Texteditor Convert To Uppercase

Convert all text in the Mousepad document to uppercase using Edit > Select All then Edit > Convert > To Uppercase. Returns the document text afterwards.

Learned automatically by nightskill from Mousepad (run `texteditor-12141635-782a`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `texteditor_convert_to_uppercase` on the `nightskill-texteditor` MCP server
(no arguments).
It returns: document text after conversion

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Edit'
3. Click menu item 'Select All'
4. Click menu 'Edit'
5. Click menu 'Convert'
6. Click menu item 'To Uppercase'
7. Read the result (element of text '')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#750, L2#747.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Close Window ends the editing session
