---
name: gimp-2-10-new-layer-from-visible
description: Creates a new layer from the visible image content. Returns the window title with the layer count. Works on GNU Image Manipulation Program; returns Window title with the layer count.
---

# Gimp 2 10 New Layer From Visible

Creates a new layer from the visible image content. Returns the window title with the layer count.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_new_layer_from_visible` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: Window title with the layer count

## Steps (what the tool does in the app)

1. Click menu 'Layer'
2. Click menu item 'New from Visible'
3. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#64.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
