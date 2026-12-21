---
name: gimp-2-10-scale-image-interp
description: Scales the whole image to new pixel dimensions with a chosen interpolation. Returns the window title with the new size. Works on GNU Image Manipulation Program; returns Window title with the new size.
---

# Gimp 2 10 Scale Image Interp

Scales the whole image to new pixel dimensions with a chosen interpolation. Returns the window title with the new size.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_scale_image_interp` on the `nightskill-gimp-2-10` MCP server
(`width`: New width, e.g. 320; `height`: New height, e.g. 200; `interpolation`: Interpolation).
It returns: Window title with the new size

## Steps (what the tool does in the app)

1. Click menu 'Image'
2. Click menu item 'Scale Image...'
3. Type `{width}` into spin button 'Width' (replacing its content)
4. Press `Tab`
5. Type `{height}` into spin button 'Height' (replacing its content)
6. Press `Tab`
7. Choose `{interpolation}` in combo box 'Cubic'
8. Click push button 'Scale'
9. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
