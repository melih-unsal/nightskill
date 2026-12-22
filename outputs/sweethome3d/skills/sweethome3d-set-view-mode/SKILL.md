---
name: sweethome3d-set-view-mode
description: Switches the 3D view to aerial view or virtual visit. Returns the state of the chosen mode item. Works on Sweet Home 3D; returns checked state of the mode item.
---

# Sweethome3D Set View Mode

Switches the 3D view to aerial view or virtual visit. Returns the state of the chosen mode item.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_set_view_mode` on the `nightskill-sweethome3d` MCP server
(`mode`: 3D view mode).
It returns: checked state of the mode item

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu '3D view'
3. Click radio menu item '{mode}'
4. Click menu '3D view'
5. Read the result (state of menu '3D view')
6. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#310.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
