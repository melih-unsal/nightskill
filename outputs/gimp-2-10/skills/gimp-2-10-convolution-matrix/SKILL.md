---
name: gimp-2-10-convolution-matrix
description: Applies the Convolution Matrix filter to the open image, setting the centre weight of the 5x5 kernel (the other weights stay 0). Returns the window title after applying. Works on GNU Image Manipulation Program; returns window title of the edited image.
---

# Gimp 2 10 Convolution Matrix

Applies the Convolution Matrix filter to the open image, setting the centre weight of the 5x5 kernel (the other weights stay 0). Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_convolution_matrix` on the `nightskill-gimp-2-10` MCP server
(`center_value`: Weight for the centre cell of the matrix, e.g. 2.00).
It returns: window title of the edited image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Generic'
4. Click menu item 'Convolution Matrix...'
5. Type `{center_value}` into spin button '' (replacing its content)
6. Press `Tab`
7. Click push button 'OK'
8. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
