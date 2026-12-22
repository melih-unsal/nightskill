---
name: sweethome3d-zoom-plan-out
description: Zooms the plan view out. Returns the visible text of the window. Works on Sweet Home 3D; returns visible text.
---

# Sweethome3D Zoom Plan Out

Zooms the plan view out. Returns the visible text of the window.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_zoom_plan_out` on the `nightskill-sweethome3d` MCP server
(no arguments).
It returns: visible text

## Steps (what the tool does in the app)

1. Click menu 'Plan'
2. Click menu item 'Zoom out'
3. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
