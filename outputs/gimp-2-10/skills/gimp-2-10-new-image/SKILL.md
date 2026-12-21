---
name: gimp-2-10-new-image
description: Creates a blank image of the given width and height in pixels. Returns the visible text after the image is created. Works on GNU Image Manipulation Program; returns Window title of the new image, showing its size.
---

# Gimp 2 10 New Image

Creates a blank image of the given width and height in pixels. Returns the visible text after the image is created.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_new_image` on the `nightskill-gimp-2-10` MCP server
(`width`: Width in pixels, e.g. 640; `height`: Height in pixels, e.g. 400).
It returns: Window title of the new image, showing its size.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'New...'
4. Type `{width}` into spin button 'Width' (replacing its content)
5. Press `Tab`
6. Type `{height}` into spin button 'Height' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Wait 1.0 s
10. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#2, L2#44.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
