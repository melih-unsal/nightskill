---
name: sweethome3d-search-catalog
description: Searches the furniture catalog for a keyword and lists the matching catalog pieces. Returns the names of the matching catalog items; pass one as `piece` to sweethome3d_add_furniture. Works on Sweet Home 3D; returns names of the catalog items matching the keyword.
---

# Sweethome3D Search Catalog

Searches the furniture catalog for a keyword and lists the matching catalog pieces. Returns the names of the matching catalog items; pass one as `piece` to sweethome3d_add_furniture.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_search_catalog` on the `nightskill-sweethome3d` MCP server
(`search_text`: keyword to search in the catalog, e.g. table).
It returns: names of the catalog items matching the keyword

## Steps (what the tool does in the app)

1. Press `Escape`
2. Type `{search_text}` into text 'Search:' (replacing its content)
3. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1, L2#177.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
