---
name: gimp-2-10-fit-canvas-to-layers
description: Resizes the canvas of the open image to fit its layers exactly. Returns the window title with the image size. Works on GNU Image Manipulation Program; returns the image window title with size.
---

# Gimp 2 10 Fit Canvas To Layers

Resizes the canvas of the open image to fit its layers exactly. Returns the window title with the image size.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12201158-2928`, 2026-12-20).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_fit_canvas_to_layers` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: the image window title with size

## Steps (what the tool does in the app)

1. Click menu 'Image'
2. Click menu item 'Fit Canvas to Layers'
3. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#88.
- Warning: DANGEROUS, not performed: Quit closes the application
- Warning: DANGEROUS, not performed: Send by Email sends content outside the sandbox
- Warning: DANGEROUS, not performed: Read Online opens an external browser page outside the sandbox
