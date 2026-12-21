---
name: gimp-2-10-export-image
description: Exports the open image to a file such as PNG at a full path. Returns the window title after exporting. Works on GNU Image Manipulation Program; returns window title after export.
---

# Gimp 2 10 Export Image

Exports the open image to a file such as PNG at a full path. Returns the window title after exporting.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_export_image` on the `nightskill-gimp-2-10` MCP server
(`name`: Path of the file to export, full or relative to the folder you work in, e.g. /tmp/nightskill-samples/result.png).
It returns: window title after export

## Steps (what the tool does in the app)

1. Click menu 'File'
2. Click menu item 'Export As...'
3. Type `{name}` into text 'Name' (replacing its content)
4. Press `Return`
5. Wait 1.0 s
6. Click push button 'Replace' if it shows
7. Wait 1.0 s
8. Press `Return`
9. Wait 1.0 s
10. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
