---
name: gimp-2-10-save-copy
description: Saves a copy of the open image under a new name while keeping the current image open. Returns the status text visible after saving. Works on GNU Image Manipulation Program; returns visible text including the status confirming the copy was saved.
---

# Gimp 2 10 Save Copy

Saves a copy of the open image under a new name while keeping the current image open. Returns the status text visible after saving.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_save_copy` on the `nightskill-gimp-2-10` MCP server
(`name`: File name for the copy, e.g. photo_copy.xcf).
It returns: visible text including the status confirming the copy was saved

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'Save a Copy...'
4. Type `{name}` into text 'Name' (replacing its content)
5. Click push button 'Save'
6. Wait 2.0 s
7. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#127.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
