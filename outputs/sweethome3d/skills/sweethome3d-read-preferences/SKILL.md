---
name: sweethome3d-read-preferences
description: Reads every setting of 'Preferences' without changing it. Works on Sweet Home 3D; returns the settings as one JSON record, numbers with their unit.
---

# Sweethome3D Read Preferences

Reads every setting of 'Preferences' without changing it.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_read_preferences` on the `nightskill-sweethome3d` MCP server
(no arguments).
It returns: the settings as one JSON record, numbers with their unit

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'Edit preferences'
3. Read every field of the open form, tab by tab
4. Click push button 'Cancel'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
