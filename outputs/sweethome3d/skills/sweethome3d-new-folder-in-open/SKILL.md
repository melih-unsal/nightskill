---
name: sweethome3d-new-folder-in-open
description: Opens the Open dialog and creates a new folder, then cancels. Returns the new folder name in the file name field. Works on Sweet Home 3D; returns File name field value.
---

# Sweethome3D New Folder In Open

Opens the Open dialog and creates a new folder, then cancels. Returns the new folder name in the file name field.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_new_folder_in_open` on the `nightskill-sweethome3d` MCP server
(`folder_name`: Name for the folder, e.g. 'NewFolder').
It returns: File name field value

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'Open...'
4. Click push button 'New Folder'
5. Type `{folder_name}` into text 'File Name:' (replacing its content)
6. Press `Return`
7. Read the result (element of text 'File Name:')
8. Click push button 'Cancel'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
