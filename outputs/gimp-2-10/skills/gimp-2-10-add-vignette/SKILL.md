---
name: gimp-2-10-add-vignette
description: Adds a vignette to the open image with a chosen radius and falloff. Returns the window title after applying. Works on GNU Image Manipulation Program; returns Window title of the edited image.
---

# Gimp 2 10 Add Vignette

Adds a vignette to the open image with a chosen radius and falloff. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_add_vignette` on the `nightskill-gimp-2-10` MCP server
(`vignette_radius`: How far out vignetting goes, e.g. 1.0; `falloff_linearity`: Falloff linearity, e.g. 2.0).
It returns: Window title of the edited image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Light and Shadow'
4. Click menu item 'Vignette...'
5. Wait 2.0 s
6. Type `{vignette_radius}` into spin button 'How far out vignetting goes as portion of half image diagona' (replacing its content)
7. Press `Tab`
8. Type `{falloff_linearity}` into spin button 'Falloff linearity' (replacing its content)
9. Press `Tab`
10. Click push button 'OK'
11. Wait 2.0 s
12. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
