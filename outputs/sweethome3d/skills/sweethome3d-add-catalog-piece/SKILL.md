---
name: sweethome3d-add-catalog-piece
description: Adds a catalog piece to the home, found by search text. Returns the furniture rows. Works on Sweet Home 3D; returns furniture rows including the added piece.
---

# Sweethome3D Add Catalog Piece

Adds a catalog piece to the home, found by search text. Returns the furniture rows.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_add_catalog_piece` on the `nightskill-sweethome3d` MCP server
(`keyword`: search text, e.g. Acacia).
It returns: furniture rows including the added piece

## Steps (what the tool does in the app)

1. Press `Escape`
2. Type `{keyword}` into text 'Search:' (replacing its content)
3. Press `Down`
4. Click push button 'Add catalog selected furniture to home'
5. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1, L2#177, L2#81.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
