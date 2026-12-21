---
name: gimp-2-10-fill-polygon
description: Fill a free-form shape given by corner points in image pixels with the foreground color. Returns how much of the canvas changed. Works on GNU Image Manipulation Program; returns the result of the last step.
---

# Gimp 2 10 Fill Polygon

Fill a free-form shape given by corner points in image pixels with the foreground color. Returns how much of the canvas changed.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10+gimp-2-10-12211545-24ab`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_fill_polygon` on the `nightskill-gimp-2-10` MCP server
(`points`: Corner points 'x,y x,y x,y' in image pixels).
It returns: the result of the last step

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Tools'
3. Click menu 'Selection Tools'
4. Click menu item 'Free Select'
5. Click each point `{points}` on the canvas (image pixels)
6. Press `Return`
7. Click menu 'Edit'
8. Click menu item 'Fill with FG Color'
9. Click menu 'Select'
10. Click menu item 'None'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#6, L2#398, L2#427.
