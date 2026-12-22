---
name: sweethome3d-read-modify-compass
description: Reads the window 'Modify compass' and its fields, without changing anything. Works on Sweet Home 3D; returns one JSON record: each field with its value and unit, each table as a list of its rows.
---

# Sweethome3D Read Modify Compass

Reads the window 'Modify compass' and its fields, without changing anything.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_read_modify_compass` on the `nightskill-sweethome3d` MCP server
(no arguments).
It returns: one JSON record: each field with its value and unit, each table as a list of its rows

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Plan'
3. Click menu item 'Modify compass...'
4. Read every field of the open form, tab by tab
5. Click push button 'Cancel'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
