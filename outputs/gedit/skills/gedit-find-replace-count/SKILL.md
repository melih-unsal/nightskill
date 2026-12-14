---
name: gedit-find-replace-count
description: Find and replace all occurrences and return the status message showing how many were replaced (or that the text was not found). Works on gedit; returns status message such as 'Found and replaced 2 occurrences'.
---

# Gedit Find Replace Count

Find and replace all occurrences and return the status message showing how many were replaced (or that the text was not found).

Learned automatically by nightskill from gedit (run `gedit-12142241-9585`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `gedit_find_replace_count` on the `nightskill-gedit` MCP server
(`find`: text to search for; `replace`: replacement text).
It returns: status message such as 'Found and replaced 2 occurrences'

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click toggle button 'Menu'
3. Click push button 'Find and Replace…'
4. Type `{find}` into combo box 'Find' (replacing its content)
5. Type `{replace}` into combo box 'Replace with' (replacing its content)
6. Click push button 'Replace All'
7. Read the result (texts)
8. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1098, L2#1088, L2#1099.
- Warning: DANGEROUS, not performed: Close would exit the editor window and end the session
