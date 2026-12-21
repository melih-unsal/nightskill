---
name: gimp-2-10-median-blur
description: Applies a Median Blur to the active layer to reduce noise while keeping edges. Returns the window title after applying. Works on GNU Image Manipulation Program; returns Window title after the blur is applied.
---

# Gimp 2 10 Median Blur

Applies a Median Blur to the active layer to reduce noise while keeping edges. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_median_blur` on the `nightskill-gimp-2-10` MCP server
(`shape`: Neighborhood shape; `neighborhood_radius`: Neighborhood radius, e.g. 3).
It returns: Window title after the blur is applied

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Blur'
3. Click menu item 'Median Blur...'
4. Choose `{shape}` in combo box 'Circle'
5. Type `{neighborhood_radius}` into spin button 'Neighborhood radius, a negative value will calculate with in' (replacing its content)
6. Press `Tab`
7. Click push button 'OK'
8. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#12.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
