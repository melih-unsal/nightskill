---
name: gimp-2-10-lower-layer
description: Moves the active layer one step down in the layer stack. Returns the layer names in stack order. Works on GNU Image Manipulation Program; returns layer names in stack order.
---

# Gimp 2 10 Lower Layer

Moves the active layer one step down in the layer stack. Returns the layer names in stack order.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_lower_layer` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: layer names in stack order

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'Lower this layer one step in the layer stack'
3. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#11.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
