---
name: gimp-2-10-merge-visible
description: Merges all visible layers of the open image into one layer, choosing how the result is sized. Returns the window title showing the layer count. Works on GNU Image Manipulation Program; returns The window title of the image including its layer count.
---

# Gimp 2 10 Merge Visible

Merges all visible layers of the open image into one layer, choosing how the result is sized. Returns the window title showing the layer count.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_merge_visible` on the `nightskill-gimp-2-10` MCP server
(`merge_type`: How the merged layer is sized).
It returns: The window title of the image including its layer count.

## Steps (what the tool does in the app)

1. Click menu 'Image'
2. Click menu item 'Merge Visible Layers...'
3. Click radio button '{merge_type}'
4. Click push button 'Merge'
5. Wait 1.0 s
6. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#314, L2#479.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
