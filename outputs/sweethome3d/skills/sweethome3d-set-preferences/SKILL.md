---
name: sweethome3d-set-preferences
description: Changes application preferences: language, unit, currency, new wall thickness and height. Returns the preference fields read before confirming. Works on Sweet Home 3D; returns JSON record of the Preferences fields.
---

# Sweethome3D Set Preferences

Changes application preferences: language, unit, currency, new wall thickness and height. Returns the preference fields read before confirming.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_set_preferences` on the `nightskill-sweethome3d` MCP server
(`language`: Language; `unit`: Unit; `currency`: Currency; `new_walls_thickness`: New walls thickness, e.g. 7.6; `new_walls_height`: New walls height, e.g. 243.8).
It returns: JSON record of the Preferences fields.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'Preferences...'
4. Choose `{language}` in combo box 'Language'
5. Choose `{unit}` in combo box 'Unit'
6. Choose `{currency}` in combo box 'Currency'
7. Type `{new_walls_thickness}` into text 'New walls thickness' (replacing its content)
8. Type `{new_walls_height}` into text 'New walls height' (replacing its content)
9. Read every field of the open form, tab by tab
10. Click push button 'OK'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
