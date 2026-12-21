---
name: gimp-2-10-smooth-keep-edges
description: Smooths the active layer while preserving edges with Symmetric Nearest Neighbor. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns visible text after applying.
---

# Gimp 2 10 Smooth Keep Edges

Smooths the active layer while preserving edges with Symmetric Nearest Neighbor. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_smooth_keep_edges` on the `nightskill-gimp-2-10` MCP server
(`radius`: Radius, e.g. 8; `pairs`: Number of pairs, e.g. 2).
It returns: visible text after applying

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Enhance'
3. Click menu item 'Symmetric Nearest Neighbor...'
4. Type `{radius}` into spin button 'Radius of square pixel region, (width and height will be rad' (replacing its content)
5. Press `Tab`
6. Type `{pairs}` into spin button 'Number of pairs; higher number preserves more acute features' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
