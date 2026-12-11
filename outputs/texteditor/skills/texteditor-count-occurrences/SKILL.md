---
name: texteditor-count-occurrences
description: Counts how many times a search term occurs in the Mousepad document body. Use when you need the number of matches of a word in the current document. Returns the occurrence status text shown by Find and Replace, e.g. '2 occurrences' or '0 occurrences'. Does not change the document. Works on Mousepad; returns The live occurrence status text, e.g. '2 occurrences' or '0 occurrences'.
---

# Texteditor Count Occurrences

Counts how many times a search term occurs in the Mousepad document body. Use when you need the number of matches of a word in the current document. Returns the occurrence status text shown by Find and Replace, e.g. '2 occurrences' or '0 occurrences'. Does not change the document.

Learned automatically by nightskill from Mousepad (run `texteditor-12111640-c44e`, 2026-12-11).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `texteditor_count_occurrences` on the `nightskill-texteditor` MCP server
(`search_term`: The word or text to count in the document).
It returns: The live occurrence status text, e.g. '2 occurrences' or '0 occurrences'.

## Steps (what the tool does in the app)

1. Click menu 'Search'
2. Click menu item 'Find and Replace...'
3. Type `{search_term}` into combo box 'Search for' (replacing its content)
4. Wait 1.0 s
5. Read the result (texts)
6. Click push button 'Close'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#679, L2#152, L2#127, L2#121, L2#126, L2#640, L2#583, L2#616, L2#668.
- Warning: DANGEROUS, not performed: Cancel discards the save; only use it to leave without saving
- Warning: DANGEROUS, not performed: Yes restores previous session data, which may alter the editor state; not needed for the probe
- Warning: DANGEROUS, not performed: Quit closes the application
