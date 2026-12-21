---
name: gimp-2-10-paint-stroke
description: Paint brush strokes of a given size through points in image pixels with the current foreground color. Returns how much of the canvas changed. Works on GNU Image Manipulation Program; returns the draw result saying how much of the canvas changed.
---

# Gimp 2 10 Paint Stroke

Paint brush strokes of a given size through points in image pixels with the current foreground color. Returns how much of the canvas changed.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10+gimp-2-10-12211545-24ab`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_paint_stroke` on the `nightskill-gimp-2-10` MCP server
(`size`: Brush size, e.g. 12; `points`: Points 'x,y x,y' in image pixels, ';' between strokes).
It returns: the draw result saying how much of the canvas changed

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Tools'
3. Click menu 'Paint Tools'
4. Click menu item 'Paintbrush'
5. Type `{size}` into spin button 'Brush Size' (replacing its content)
6. Press `Tab`
7. Drag through the points `{points}` on the canvas (image pixels)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#84, L2#133.
