---
name: sweethome3d-list-furniture
description: Lists the furniture of the home with names, prices and X, Y positions. Returns the furniture table rows as JSON records. Works on Sweet Home 3D; returns furniture table rows with name, price, x, y.
---

# Sweethome3D List Furniture

Lists the furniture of the home with names, prices and X, Y positions. Returns the furniture table rows as JSON records.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_list_furniture` on the `nightskill-sweethome3d` MCP server
(no arguments).
It returns: furniture table rows with name, price, x, y

## Steps (what the tool does in the app)

1. Press `Escape`
2. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1, L2#311, L2#323.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
