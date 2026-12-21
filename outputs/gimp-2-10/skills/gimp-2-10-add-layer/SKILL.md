---
name: gimp-2-10-add-layer
description: Adds a new empty layer with the given name on top of the open image. Returns the window title, which shows the new layer count. Works on GNU Image Manipulation Program; returns window title with the layer count.
---

# Gimp 2 10 Add Layer

Adds a new empty layer with the given name on top of the open image. Returns the window title, which shows the new layer count.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_add_layer` on the `nightskill-gimp-2-10` MCP server
(`layer_name`: Name of the new layer, e.g. Sketch).
It returns: window title with the layer count

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Layer'
3. Click menu item 'New Layer...'
4. Type `{layer_name}` into text 'Layer name' (replacing its content)
5. Click push button 'OK'
6. Wait 1.0 s
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#20, L2#2, L2#97, L2#44.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
