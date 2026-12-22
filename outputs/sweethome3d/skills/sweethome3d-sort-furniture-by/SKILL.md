---
name: sweethome3d-sort-furniture-by
description: Sorts the furniture list by a chosen column. Returns the furniture table rows in the new order. Works on Sweet Home 3D; returns Furniture table rows in the new order.
---

# Sweethome3D Sort Furniture By

Sorts the furniture list by a chosen column. Returns the furniture table rows in the new order.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_sort_furniture_by` on the `nightskill-sweethome3d` MCP server
(`sort_by`: Sort column).
It returns: Furniture table rows in the new order.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Furniture'
3. Click menu 'Sort by'
4. Click radio menu item '{sort_by}'
5. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
