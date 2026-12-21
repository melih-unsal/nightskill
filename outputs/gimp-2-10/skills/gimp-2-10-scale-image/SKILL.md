---
name: gimp-2-10-scale-image
description: Scales the entire open image to a given width and height. Returns the window title with the new size. Works on GNU Image Manipulation Program; returns window title showing the new size.
---

# Gimp 2 10 Scale Image

Scales the entire open image to a given width and height. Returns the window title with the new size.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_scale_image` on the `nightskill-gimp-2-10` MCP server
(`width`: New width in pixels; `height`: New height in pixels).
It returns: window title showing the new size

## Steps (what the tool does in the app)

1. Click menu 'Image'
2. Click menu item 'Scale Image...'
3. Type `{width}` into spin button 'Width' (replacing its content)
4. Press `Tab`
5. Type `{height}` into spin button 'Height' (replacing its content)
6. Press `Tab`
7. Click push button 'Scale'
8. Wait 1.0 s
9. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
