---
name: gimp-2-10-pixelize
description: Pixelizes the active layer into square blocks of a given size. Returns the window title after applying. Works on GNU Image Manipulation Program; returns Window title of the image after applying the filter.
---

# Gimp 2 10 Pixelize

Pixelizes the active layer into square blocks of a given size. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_pixelize` on the `nightskill-gimp-2-10` MCP server
(`block_width`: Block width in pixels, e.g. 16; `block_height`: Block height in pixels, e.g. 16).
It returns: Window title of the image after applying the filter.

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Blur'
3. Click menu item 'Pixelize...'
4. Type `{block_width}` into spin button 'Width of blocks in pixels' (replacing its content)
5. Press `Tab`
6. Type `{block_height}` into spin button 'Height of blocks in pixels' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661, L2#12.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
