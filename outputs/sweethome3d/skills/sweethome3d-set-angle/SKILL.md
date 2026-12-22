---
name: sweethome3d-set-angle
description: Sets the angle in degrees of a furniture piece by its row name. Returns the angle shown for it. Works on Sweet Home 3D; returns Window title with the unsaved marker after the change.
---

# Sweethome3D Set Angle

Sets the angle in degrees of a furniture piece by its row name. Returns the angle shown for it.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_set_angle` on the `nightskill-sweethome3d` MCP server
(`item`: Exact name of the furniture table row, e.g. 'Armchair €199.00'; `angle_deg`: Angle in degrees, e.g. 30).
It returns: Window title with the unsaved marker after the change

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click table row '{item}'
3. Press `ctrl+e`
4. Type `{angle_deg}` into spin button 'Angle (°):' (replacing its content)
5. Read the result (texts)
6. Click push button 'OK'
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
