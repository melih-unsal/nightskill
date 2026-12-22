---
name: sweethome3d-redo-reset-elevation
description: Resets the elevation of a piece, undoes it and redoes it. Returns the furniture rows. Works on Sweet Home 3D; returns Window title, which gets the unsaved marker '*'.
---

# Sweethome3D Redo Reset Elevation

Resets the elevation of a piece, undoes it and redoes it. Returns the furniture rows.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_redo_reset_elevation` on the `nightskill-sweethome3d` MCP server
(`item`: Exact name of the furniture table row, e.g. 'Armchair €199.00').
It returns: Window title, which gets the unsaved marker '*'

**Destructive:** clicks menu item 'Reset elevation'. The MCP server marks it with `destructiveHint`, so clients ask
before running it. Confirm with the user before you call it.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click table row '{item}'
3. Click menu 'Furniture'
4. Click menu item 'Reset elevation'
5. Click push button 'Undo Reset elevation'
6. Click push button 'Redo Reset elevation'
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
