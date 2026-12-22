---
name: sweethome3d-sort-furniture
description: Sorts the furniture list by name through the Furniture menu. Returns the furniture table rows in the new order. Works on Sweet Home 3D; returns furniture table rows sorted by name.
---

# Sweethome3D Sort Furniture

Sorts the furniture list by name through the Furniture menu. Returns the furniture table rows in the new order.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_sort_furniture` on the `nightskill-sweethome3d` MCP server
(no arguments).
It returns: furniture table rows sorted by name

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Furniture'
3. Click menu 'Sort by'
4. Click radio menu item 'Name'
5. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#309, L2#310.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
