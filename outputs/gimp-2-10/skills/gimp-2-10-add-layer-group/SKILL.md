---
name: gimp-2-10-add-layer-group
description: Adds a new layer group to the open image and returns the image window title, which shows the new layer count. Works on GNU Image Manipulation Program; returns The image window title, which includes the layer count (e.g. '2 layers').
---

# Gimp 2 10 Add Layer Group

Adds a new layer group to the open image and returns the image window title, which shows the new layer count.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_add_layer_group` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: The image window title, which includes the layer count (e.g. '2 layers').

## Steps (what the tool does in the app)

1. Click push button 'Create a new layer group and add it to the image'
2. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#11.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
