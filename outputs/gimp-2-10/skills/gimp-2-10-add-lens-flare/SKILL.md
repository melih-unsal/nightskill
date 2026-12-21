---
name: gimp-2-10-add-lens-flare
description: Adds a lens flare at given coordinates. Returns the window title. Works on GNU Image Manipulation Program; returns window title.
---

# Gimp 2 10 Add Lens Flare

Adds a lens flare at given coordinates. Returns the window title.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_add_lens_flare` on the `nightskill-gimp-2-10` MCP server
(`flare_center_x`: X center, e.g. 0.3; `flare_center_y`: Y center, e.g. 0.3).
It returns: window title

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Light and Shadow'
4. Click menu item 'Lens Flare...'
5. Type `{flare_center_x}` into spin button 'X coordinates of the flare center' (replacing its content)
6. Press `Tab`
7. Type `{flare_center_y}` into spin button 'Y coordinates of the flare center' (replacing its content)
8. Press `Tab`
9. Click push button 'OK'
10. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
