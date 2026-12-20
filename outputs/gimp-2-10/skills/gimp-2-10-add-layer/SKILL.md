---
name: gimp-2-10-add-layer
description: Adds a new layer with a given name and opacity to the open image. Returns the window title, which shows the new layer count. Works on GNU Image Manipulation Program; returns The window title showing 2 layers.
---

# Gimp 2 10 Add Layer

Adds a new layer with a given name and opacity to the open image. Returns the window title, which shows the new layer count.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12201158-2928`, 2026-12-20).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_add_layer` on the `nightskill-gimp-2-10` MCP server
(`layer_name`: Name of the new layer, e.g. Layer; `opacity`: Opacity 0 to 100, e.g. 100).
It returns: The window title showing 2 layers.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'Create a new layer and add it to the image'
3. Type `{layer_name}` into text 'Layer name' (replacing its content)
4. Type `{opacity}` into spin button 'Opacity' (replacing its content)
5. Press `Tab`
6. Click push button 'OK'
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#38, L2#44, L2#10.
- Warning: DANGEROUS, not performed: Quit closes the application
- Warning: DANGEROUS, not performed: Send by Email sends content outside the sandbox
- Warning: DANGEROUS, not performed: Read Online opens an external browser page outside the sandbox
