---
name: gimp-2-10-merge-down
description: Merges the active layer into the visible layer below it. Returns the window title with the layer count. Works on GNU Image Manipulation Program; returns window title showing 1 layer.
---

# Gimp 2 10 Merge Down

Merges the active layer into the visible layer below it. Returns the window title with the layer count.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12201158-2928`, 2026-12-20).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_merge_down` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: window title showing 1 layer

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'Merge this layer with the first visible layer below it'
3. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#103, L2#115.
- Warning: DANGEROUS, not performed: Quit closes the application
- Warning: DANGEROUS, not performed: Send by Email sends content outside the sandbox
- Warning: DANGEROUS, not performed: Read Online opens an external browser page outside the sandbox
