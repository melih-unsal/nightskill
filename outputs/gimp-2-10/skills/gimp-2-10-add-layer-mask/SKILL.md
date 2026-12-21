---
name: gimp-2-10-add-layer-mask
description: Adds a layer mask of the chosen initial type to the active layer of the open image. Returns the window title after the mask is added. Works on GNU Image Manipulation Program; returns Window title of the image after adding the mask.
---

# Gimp 2 10 Add Layer Mask

Adds a layer mask of the chosen initial type to the active layer of the open image. Returns the window title after the mask is added.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_add_layer_mask` on the `nightskill-gimp-2-10` MCP server
(`mask_type`: Initial mask fill).
It returns: Window title of the image after adding the mask

## Steps (what the tool does in the app)

1. Click menu 'Layer'
2. Click menu 'Mask'
3. Click menu item 'Add Layer Mask...'
4. Click radio button '{mask_type}'
5. Press `Return`
6. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#536, L2#542.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
