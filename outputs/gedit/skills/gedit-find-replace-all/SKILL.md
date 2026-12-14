---
name: gedit-find-replace-all
description: Replace all occurrences of a search text with a replacement text in the current document and return the resulting document text. Works on gedit; returns The document text after replacement.
---

# Gedit Find Replace All

Replace all occurrences of a search text with a replacement text in the current document and return the resulting document text.

Learned automatically by nightskill from gedit (run `gedit-12142241-9585`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `gedit_find_replace_all` on the `nightskill-gedit` MCP server
(`find`: Text to search for; `replace`: Replacement text).
It returns: The document text after replacement

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click toggle button 'Menu'
3. Click push button 'Find and Replace…'
4. Type `{find}` into combo box 'Find' (replacing its content)
5. Type `{replace}` into combo box 'Replace with' (replacing its content)
6. Click push button 'Replace All'
7. Press `Escape`
8. Read the result (element of text '')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1098, L2#1095, L2#1099, L2#1101.
- Warning: DANGEROUS, not performed: Close would exit the editor window and end the session
