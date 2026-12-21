---
name: gimp-2-10-open-as-layers
description: Opens an image file as a new layer in the current image, from its full path. Returns the window title with the layer count. Works on GNU Image Manipulation Program; returns Window title showing the layer count.
---

# Gimp 2 10 Open As Layers

Opens an image file as a new layer in the current image, from its full path. Returns the window title with the layer count.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_open_as_layers` on the `nightskill-gimp-2-10` MCP server
(`path`: Path of the image file, full or relative to the folder you work in, e.g. /tmp/nightskill-samples/photo.png).
It returns: Window title showing the layer count.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'Open as Layers...'
4. Type `{path}` into text 'Location' (replacing its content)
5. Press `Return`
6. Wait 2.0 s
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#166.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
