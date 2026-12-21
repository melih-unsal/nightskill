---
name: gimp-2-10-lens-blur
description: Applies a Lens Blur to the active layer with a blur radius and highlight strength. Returns the window title after applying. Works on GNU Image Manipulation Program; returns Window title after the blur is applied.
---

# Gimp 2 10 Lens Blur

Applies a Lens Blur to the active layer with a blur radius and highlight strength. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_lens_blur` on the `nightskill-gimp-2-10` MCP server
(`blur_radius`: Blur radius, e.g. 10; `highlight_strength`: Relative highlight strength, e.g. 0).
It returns: Window title after the blur is applied

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Blur'
3. Click menu item 'Lens Blur...'
4. Type `{blur_radius}` into spin button 'Blur radius' (replacing its content)
5. Press `Tab`
6. Type `{highlight_strength}` into spin button 'Relative highlight strength' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#12.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
