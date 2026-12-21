---
name: gimp-2-10-apply-mosaic
description: Turns the active layer into a mosaic of tiles of a chosen shape and size. Returns the window title after applying. Works on GNU Image Manipulation Program; returns window title after the effect.
---

# Gimp 2 10 Apply Mosaic

Turns the active layer into a mosaic of tiles of a chosen shape and size. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_apply_mosaic` on the `nightskill-gimp-2-10` MCP server
(`tile_type`: Tile shape; `tile_size`: Average tile diameter in pixels, e.g. 15).
It returns: window title after the effect

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Distorts'
3. Click menu item 'Mosaic...'
4. Choose `{tile_type}` in combo box 'Hexagons'
5. Type `{tile_size}` into spin button 'Average diameter of each tile (in pixels)' (replacing its content)
6. Press `Tab`
7. Click push button 'OK'
8. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#424.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
