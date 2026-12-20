---
name: gimp-2-10-new-custom-image
description: Creates a new blank image of a chosen width and height in pixels. Returns the image window title, which shows the new size. Works on GNU Image Manipulation Program; returns The image window title containing the new size, e.g. 800x600.
---

# Gimp 2 10 New Custom Image

Creates a new blank image of a chosen width and height in pixels. Returns the image window title, which shows the new size.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12201158-2928`, 2026-12-20).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_new_custom_image` on the `nightskill-gimp-2-10` MCP server
(`width`: Image width in pixels, e.g. 800; `height`: Image height in pixels, e.g. 600).
It returns: The image window title containing the new size, e.g. 800x600.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'New...'
4. Type `{width}` into spin button 'Width' (replacing its content)
5. Press `Tab`
6. Type `{height}` into spin button 'Height' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#9, L2#29, L2#8, L2#35.
- Warning: DANGEROUS, not performed: Quit closes the application
- Warning: DANGEROUS, not performed: Send by Email sends content outside the sandbox
- Warning: DANGEROUS, not performed: Read Online opens an external browser page outside the sandbox
