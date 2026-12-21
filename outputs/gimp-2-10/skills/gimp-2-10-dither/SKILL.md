---
name: gimp-2-10-dither
description: Reduces color levels per channel of the open image with dithering. Returns the visible text afterwards. Works on GNU Image Manipulation Program; returns visible text after dither applied.
---

# Gimp 2 10 Dither

Reduces color levels per channel of the open image with dithering. Returns the visible text afterwards.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_dither` on the `nightskill-gimp-2-10` MCP server
(`red_levels`: Red levels, e.g. 6; `green_levels`: Green levels, e.g. 7; `blue_levels`: Blue levels, e.g. 6; `alpha_levels`: Alpha levels, e.g. 256; `matrix`: Dither matrix).
It returns: visible text after dither applied

## Steps (what the tool does in the app)

1. Click menu 'Colors'
2. Click menu item 'Dither...'
3. Choose `{matrix}` in combo box 'Floyd-Steinberg'
4. Type `{red_levels}` into spin button 'Number of levels for red channel' (replacing its content)
5. Press `Tab`
6. Type `{green_levels}` into spin button 'Number of levels for green channel' (replacing its content)
7. Press `Tab`
8. Type `{blue_levels}` into spin button 'Number of levels for blue channel' (replacing its content)
9. Press `Tab`
10. Type `{alpha_levels}` into spin button 'Number of levels for alpha channel' (replacing its content)
11. Press `Tab`
12. Click push button 'OK'
13. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
