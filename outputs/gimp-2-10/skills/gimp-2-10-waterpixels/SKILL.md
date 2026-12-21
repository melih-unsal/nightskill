---
name: gimp-2-10-waterpixels
description: Splits the active layer into superpixel regions with the Waterpixels filter. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns Visible text after the filter is applied.
---

# Gimp 2 10 Waterpixels

Splits the active layer into superpixel regions with the Waterpixels filter. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_waterpixels` on the `nightskill-gimp-2-10` MCP server
(`superpixel_size`: Superpixel size, e.g. 32; `regularity`: Regularity, e.g. 1.0; `color_mode`: Color mode).
It returns: Visible text after the filter is applied

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Artistic'
3. Click menu item 'Waterpixels...'
4. Type `{superpixel_size}` into spin button '' (replacing its content)
5. Press `Tab`
6. Type `{regularity}` into spin button '' (replacing its content)
7. Press `Tab`
8. Choose `{color_mode}` in combo box 'Average'
9. Click push button 'OK'
10. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
