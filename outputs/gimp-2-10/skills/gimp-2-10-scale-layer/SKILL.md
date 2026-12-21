---
name: gimp-2-10-scale-layer
description: Scales only the current layer to new pixel dimensions. Returns the window title. Works on GNU Image Manipulation Program; returns window title of the image.
---

# Gimp 2 10 Scale Layer

Scales only the current layer to new pixel dimensions. Returns the window title.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_scale_layer` on the `nightskill-gimp-2-10` MCP server
(`width`: New width in pixels; `height`: New height in pixels).
It returns: window title of the image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Layer'
3. Click menu item 'Scale Layer...'
4. Type `{width}` into spin button 'Width' (replacing its content)
5. Press `Tab`
6. Type `{height}` into spin button 'Height' (replacing its content)
7. Press `Tab`
8. Click push button 'Scale'
9. Wait 1.0 s
10. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
