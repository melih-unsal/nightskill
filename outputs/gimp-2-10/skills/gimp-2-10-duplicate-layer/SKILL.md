---
name: gimp-2-10-duplicate-layer
description: Duplicates the active layer into a new layer above it. Returns the layer names in stack order. Works on GNU Image Manipulation Program; returns Layer names in stack order.
---

# Gimp 2 10 Duplicate Layer

Duplicates the active layer into a new layer above it. Returns the layer names in stack order.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12201158-2928`, 2026-12-20).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_duplicate_layer` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: Layer names in stack order

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'Create a duplicate of the layer and add it to the image'
3. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#103, L2#115.
- Warning: DANGEROUS, not performed: Quit closes the application
- Warning: DANGEROUS, not performed: Send by Email sends content outside the sandbox
- Warning: DANGEROUS, not performed: Read Online opens an external browser page outside the sandbox
