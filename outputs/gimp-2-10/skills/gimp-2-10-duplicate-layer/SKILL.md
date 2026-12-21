---
name: gimp-2-10-duplicate-layer
description: Duplicates the active layer of the open image. Returns the window title showing the layer count. Works on GNU Image Manipulation Program; returns window title with 2 layers.
---

# Gimp 2 10 Duplicate Layer

Duplicates the active layer of the open image. Returns the window title showing the layer count.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_duplicate_layer` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: window title with 2 layers

## Steps (what the tool does in the app)

1. Click menu 'Layer'
2. Click menu item 'Duplicate Layer'
3. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#39, L2#312.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
