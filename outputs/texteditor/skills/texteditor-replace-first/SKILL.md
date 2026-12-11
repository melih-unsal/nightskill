---
name: texteditor-replace-first
description: Replaces only the first occurrence of search_term with replace_term in the Mousepad document using the Find and Replace dialog (single Replace button, never Replace All), then reads the document body back. Returns the document text after the replacement. Works on Mousepad; returns The document body text after the first occurrence was replaced.
---

# Texteditor Replace First

Replaces only the first occurrence of search_term with replace_term in the Mousepad document using the Find and Replace dialog (single Replace button, never Replace All), then reads the document body back. Returns the document text after the replacement.

Learned automatically by nightskill from Mousepad (run `texteditor-12111640-c44e`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `texteditor_replace_first` on the `nightskill-texteditor` MCP server
(`search_term`: Text to find (first occurrence is replaced); `replace_term`: Replacement text).
It returns: The document body text after the first occurrence was replaced.

## Steps (what the tool does in the app)

1. Click menu 'Search'
2. Click menu item 'Find and Replace...'
3. Type `{search_term}` into combo box 'Search for' (replacing its content)
4. Type `{replace_term}` into combo box 'Replace with' (replacing its content)
5. Click push button 'Replace'
6. Click push button 'Close'
7. Read the result (element of text '')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#680, L2#141, L2#151, L2#678, L2#150, L2#126, L2#123, L2#665.
- Warning: DANGEROUS, not performed: Cancel discards the save; only use it to leave without saving
- Warning: DANGEROUS, not performed: Yes restores previous session data, which may alter the editor state; not needed for the probe
- Warning: DANGEROUS, not performed: Quit closes the application
