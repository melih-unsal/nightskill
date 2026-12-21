---
name: gimp-2-10-merge-down
description: Merges the active layer down into the layer below. Returns the window title with the layer count. Works on GNU Image Manipulation Program; returns window title with 1 layer.
---

# Gimp 2 10 Merge Down

Merges the active layer down into the layer below. Returns the window title with the layer count.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10+gimp-2-10-12211545-24ab`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_merge_down` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: window title with 1 layer

## Steps (what the tool does in the app)

1. Click menu 'Layer'
2. Click menu item 'Merge Down'
3. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#314, L2#479.
