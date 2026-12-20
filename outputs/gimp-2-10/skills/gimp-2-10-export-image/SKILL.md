---
name: gimp-2-10-export-image
description: Exports the open image to a file; the extension sets the format. Returns the image window title, which shows (exported). Works on GNU Image Manipulation Program; returns window title containing (exported).
---

# Gimp 2 10 Export Image

Exports the open image to a file; the extension sets the format. Returns the image window title, which shows (exported).

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12201158-2928`, 2026-12-20).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_export_image` on the `nightskill-gimp-2-10` MCP server
(`file_path`: Full path of the new file, e.g. /tmp/nightskill-samples/result.png).
It returns: window title containing (exported)

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'Export As...'
4. Type `{file_path}` into text 'Name' (replacing its content)
5. Press `Return`
6. Wait 2.0 s
7. Press `Return`
8. Wait 2.0 s
9. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#2, L2#14, L2#7, L2#4.
- Warning: DANGEROUS, not performed: Quit closes the application
- Warning: DANGEROUS, not performed: Send by Email sends content outside the sandbox
- Warning: DANGEROUS, not performed: Read Online opens an external browser page outside the sandbox
