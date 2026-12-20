---
name: gimp-2-10-open-image
description: Opens an image file from its full path in a new image window. Returns the window title with the image size. Works on GNU Image Manipulation Program; returns Window title of the opened image, including its size.
---

# Gimp 2 10 Open Image

Opens an image file from its full path in a new image window. Returns the window title with the image size.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12201158-2928`, 2026-12-20).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_open_image` on the `nightskill-gimp-2-10` MCP server
(`file_path`: Full path of the image, e.g. /tmp/nightskill-samples/photo.png).
It returns: Window title of the opened image, including its size

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'Open...'
4. Type `{file_path}` into text 'Location' (replacing its content)
5. Press `Return`
6. Wait 2.0 s
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#127, L2#30, L2#69, L2#86.
- Warning: DANGEROUS, not performed: Quit closes the application
- Warning: DANGEROUS, not performed: Send by Email sends content outside the sandbox
- Warning: DANGEROUS, not performed: Read Online opens an external browser page outside the sandbox
