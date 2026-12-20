---
name: gimp-2-10-scale-image
description: Scales the open image to a new width and height in pixels. Returns the window title with the new size. Works on GNU Image Manipulation Program; returns Window title with the new image size.
---

# Gimp 2 10 Scale Image

Scales the open image to a new width and height in pixels. Returns the window title with the new size.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12201158-2928`, 2026-12-20).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_scale_image` on the `nightskill-gimp-2-10` MCP server
(`width`: New width in pixels; `height`: New height in pixels).
It returns: Window title with the new image size

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Image'
3. Click menu item 'Scale Image...'
4. Type `{width}` into spin button 'Width' (replacing its content)
5. Press `Tab`
6. Type `{height}` into spin button 'Height' (replacing its content)
7. Press `Tab`
8. Click push button 'Scale'
9. Wait 2.0 s
10. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#24, L2#36, L2#82.
- Warning: DANGEROUS, not performed: Quit closes the application
- Warning: DANGEROUS, not performed: Send by Email sends content outside the sandbox
- Warning: DANGEROUS, not performed: Read Online opens an external browser page outside the sandbox
