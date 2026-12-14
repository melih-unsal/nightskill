---
name: texteditor-find-replace-once
description: Replace the first occurrence of a search string with a replacement in the document using the Find and Replace dialog. Returns the document text afterwards. Works on Mousepad; returns The document text after the replacement.
---

# Texteditor Find Replace Once

Replace the first occurrence of a search string with a replacement in the document using the Find and Replace dialog. Returns the document text afterwards.

Learned automatically by nightskill from Mousepad (run `texteditor-12141635-782a`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `texteditor_find_replace_once` on the `nightskill-texteditor` MCP server
(`search`: Text to search for; `replacement`: Replacement text).
It returns: The document text after the replacement

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Search'
3. Click menu item 'Find and Replace...'
4. Type `{search}` into combo box 'Search for'
5. Type `{replacement}` into combo box 'Replace with'
6. Click push button 'Replace'
7. Click push button 'Close'
8. Read the result (element of text '')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#769, L2#762, L2#770, L2#763, L2#771.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Close Window ends the editing session
