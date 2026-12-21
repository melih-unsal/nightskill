---
name: gimp-2-10-mean-curvature-blur
description: Applies a mean curvature blur to the active layer, smoothing while preserving edges. Returns the window title after applying. Works on GNU Image Manipulation Program; returns Window title of the image after applying the blur.
---

# Gimp 2 10 Mean Curvature Blur

Applies a mean curvature blur to the active layer, smoothing while preserving edges. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_mean_curvature_blur` on the `nightskill-gimp-2-10` MCP server
(`iterations`: Number of iterations, e.g. 20).
It returns: Window title of the image after applying the blur.

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Blur'
3. Click menu item 'Mean Curvature Blur...'
4. Type `{iterations}` into spin button 'Controls the number of iterations' (replacing its content)
5. Press `Tab`
6. Click push button 'OK'
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661, L2#12.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
