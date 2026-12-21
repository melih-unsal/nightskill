---
name: gimp-2-10-draw-gradient
description: Draw a linear gradient from foreground to background color between two points of the open image. Returns the canvas change report. Works on GNU Image Manipulation Program; returns the canvas change report.
---

# Gimp 2 10 Draw Gradient

Draw a linear gradient from foreground to background color between two points of the open image. Returns the canvas change report.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10+gimp-2-10-12211545-24ab`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_draw_gradient` on the `nightskill-gimp-2-10` MCP server
(`points`: 'x1,y1 x2,y2' in image pixels).
It returns: the canvas change report

## Steps (what the tool does in the app)

1. Click menu 'Tools'
2. Click menu 'Paint Tools'
3. Click menu item 'Gradient'
4. Drag through the points `{points}` on the canvas (image pixels)
5. Press `Return`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#142.
