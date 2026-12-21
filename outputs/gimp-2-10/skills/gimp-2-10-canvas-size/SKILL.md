---
name: gimp-2-10-canvas-size
description: Changes the canvas size of the open image without scaling its content, with an optional offset of the content. Returns the window title showing the new size. Works on GNU Image Manipulation Program; returns The window title of the image including its new dimensions.
---

# Gimp 2 10 Canvas Size

Changes the canvas size of the open image without scaling its content, with an optional offset of the content. Returns the window title showing the new size.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_canvas_size` on the `nightskill-gimp-2-10` MCP server
(`width`: New canvas width in pixels, e.g. 800; `height`: New canvas height in pixels, e.g. 600; `x_offset`: X offset of the content, e.g. 0; `y_offset`: Y offset of the content, e.g. 0).
It returns: The window title of the image including its new dimensions.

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
11. Click push button 'Resize'
12. Wait 1.0 s
13. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#385, L2#662.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
