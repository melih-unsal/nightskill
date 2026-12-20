---
name: gimp-2-10-new-image
description: Creates a blank image with the default 1920x1080 size. Returns the window title with the image size. Works on GNU Image Manipulation Program; returns Window title of the new image.
---

# Gimp 2 10 New Image

Creates a blank image with the default 1920x1080 size. Returns the window title with the image size.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12201158-2928`, 2026-12-20).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_new_image` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: Window title of the new image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'New...'
4. Click push button 'OK'
5. Wait 1.0 s
6. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#29, L2#8, L2#81.
- Warning: DANGEROUS, not performed: Quit closes the application
- Warning: DANGEROUS, not performed: Send by Email sends content outside the sandbox
- Warning: DANGEROUS, not performed: Read Online opens an external browser page outside the sandbox
