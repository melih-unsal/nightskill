---
name: gimp-2-10-gaussian-blur
description: Applies a Gaussian blur to the active layer of the open image. Returns the window title after the filter is applied. Works on GNU Image Manipulation Program; returns Window title of the image after applying the blur.
---

# Gimp 2 10 Gaussian Blur

Applies a Gaussian blur to the active layer of the open image. Returns the window title after the filter is applied.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_gaussian_blur` on the `nightskill-gimp-2-10` MCP server
(`std_dev_x`: Horizontal standard deviation, e.g. 5; `std_dev_y`: Vertical standard deviation, e.g. 5).
It returns: Window title of the image after applying the blur.

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Blur'
3. Click menu item 'Gaussian Blur...'
4. Type `{std_dev_x}` into spin button 'Standard deviation for the horizontal axis' (replacing its content)
5. Press `Tab`
6. Type `{std_dev_y}` into spin button 'Standard deviation (spatial scale factor)' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661, L2#12.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
