---
name: gimp-2-10-image-gradient
description: Visualizes the gradient magnitude or direction of the active layer with the Image Gradient filter. Returns the window title after it is applied. Works on GNU Image Manipulation Program; returns window title after applying Image Gradient.
---

# Gimp 2 10 Image Gradient

Visualizes the gradient magnitude or direction of the active layer with the Image Gradient filter. Returns the window title after it is applied.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_image_gradient` on the `nightskill-gimp-2-10` MCP server
(`output`: Which gradient output to produce).
It returns: window title after applying Image Gradient

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Edge-Detect'
3. Click menu item 'Image Gradient...'
4. Choose `{output}` in combo box 'Magnitude'
5. Click push button 'OK'
6. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
