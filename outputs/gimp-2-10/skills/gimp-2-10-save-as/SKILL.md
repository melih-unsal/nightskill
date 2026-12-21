---
name: gimp-2-10-save-as
description: Saves the open image under a new file name. Returns the window title after saving. Works on GNU Image Manipulation Program; returns Window title after saving.
---

# Gimp 2 10 Save As

Saves the open image under a new file name. Returns the window title after saving.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_save_as` on the `nightskill-gimp-2-10` MCP server
(`name`: New file name, e.g. photo_copy.xcf).
It returns: Window title after saving

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'Save As...'
4. Type `{name}` into text 'Name' (replacing its content)
5. Click push button 'Save'
6. Wait 2.0 s
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#126.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
