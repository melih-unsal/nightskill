---
name: gimp-2-10-set-canvas-size
description: Changes the canvas width, height and offset of the open image and chooses how the new area is filled. Returns the window title with the new size. Works on GNU Image Manipulation Program; returns the image window title with new size.
---

# Gimp 2 10 Set Canvas Size

Changes the canvas width, height and offset of the open image and chooses how the new area is filled. Returns the window title with the new size.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_set_canvas_size` on the `nightskill-gimp-2-10` MCP server
(`width`: new canvas width in pixels; `height`: new canvas height in pixels; `x_offset`: X offset of the layers; `y_offset`: Y offset of the layers; `fill`: fill of the new area).
It returns: the image window title with new size

## Steps (what the tool does in the app)

1. Click menu 'Image'
2. Click menu item 'Canvas Size...'
3. Type `{width}` into spin button 'Width' (replacing its content)
4. Press `Tab`
5. Type `{height}` into spin button 'Height' (replacing its content)
6. Press `Tab`
7. Type `{x_offset}` into spin button 'X' (replacing its content)
8. Press `Tab`
9. Type `{y_offset}` into spin button 'Y' (replacing its content)
10. Press `Tab`
11. Choose `{fill}` in combo box 'Transparency'
12. Click push button 'Resize'
13. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#91.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
