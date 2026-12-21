---
name: gimp-2-10-apply-canvas
description: Gives the image a canvas texture with a chosen light direction. Returns the window title after applying. Works on GNU Image Manipulation Program; returns window title of the edited image.
---

# Gimp 2 10 Apply Canvas

Gives the image a canvas texture with a chosen light direction. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_apply_canvas` on the `nightskill-gimp-2-10` MCP server
(`light_direction`: Light direction).
It returns: window title of the edited image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Artistic'
4. Click menu item 'Apply Canvas...'
5. Choose `{light_direction}` in combo box 'Top-right'
6. Click push button 'OK'
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
