---
name: sweethome3d-add-furniture
description: Adds a catalog piece to the home by its name and sets its price, X and Y position (cm) and angle in one call. Returns the furniture table rows with the new piece. Works on Sweet Home 3D; returns The furniture table rows including the added piece with its price and position.
---

# Sweethome3D Add Furniture

Adds a catalog piece to the home by its name and sets its price, X and Y position (cm) and angle in one call. Returns the furniture table rows with the new piece.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_add_furniture` on the `nightskill-sweethome3d` MCP server
(`keyword`: Search words for the catalog, e.g. 'Bar table'; `piece`: Exact catalog piece name to add, e.g. 'Bar table'; `price`: Price of the piece; `x_cm`: X position in cm; `y_cm`: Y position in cm; `angle`: Angle in degrees).
It returns: The furniture table rows including the added piece with its price and position.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Type `{keyword}` into text 'Search:' (replacing its content)
3. Click list item '{piece}'
4. Click push button 'Add catalog selected furniture to home'
5. Double click table row '{piece}'
6. Type `{price}` into spin button 'Price:' (replacing its content)
7. Type `{x_cm}` into spin button 'X (cm):' (replacing its content)
8. Type `{y_cm}` into spin button 'Y (cm):' (replacing its content)
9. Type `{angle}` into spin button 'Angle (°):' (replacing its content)
10. Click push button 'OK'
11. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1, L2#177, L2#81, L2#33, L2#199, L2#171, L2#205, L2#6, L2#10, L2#101, L2#102.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
