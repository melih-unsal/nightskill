---
name: gimp-2-10-fill-ellipse
description: Fill an ellipse given by two box corners with the foreground color. Returns the draw result. Works on GNU Image Manipulation Program; returns the result of the last step.
---

# Gimp 2 10 Fill Ellipse

Fill an ellipse given by two box corners with the foreground color. Returns the draw result.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10+gimp-2-10-12211545-24ab`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_fill_ellipse` on the `nightskill-gimp-2-10` MCP server
(`box`: 'left,top right,bottom' in image pixels).
It returns: the result of the last step

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Tools'
3. Click menu 'Selection Tools'
4. Click menu item 'Ellipse Select'
5. Drag through the points `{box}` on the canvas (image pixels)
6. Click menu 'Edit'
7. Click menu item 'Fill with FG Color'
8. Click menu 'Select'
9. Click menu item 'None'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#398, L2#427.
