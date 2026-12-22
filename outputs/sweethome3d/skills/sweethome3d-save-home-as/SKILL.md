---
name: sweethome3d-save-home-as
description: Saves the home under a new file name. Returns the window title showing the saved name. Works on Sweet Home 3D; returns The window title containing the new file name.
---

# Sweethome3D Save Home As

Saves the home under a new file name. Returns the window title showing the saved name.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_save_home_as` on the `nightskill-sweethome3d` MCP server
(`name`: New file name, e.g. my_home).
It returns: The window title containing the new file name.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'Save as...'
4. Type `{name}` into text 'File Name:' (replacing its content)
5. Click push button 'Save'
6. Click push button 'Overwrite' if it shows
7. Wait 2.0 s
8. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#25, L2#26, L2#145, L2#65.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
