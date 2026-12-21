---
name: gimp-2-10-configure-grid
description: Sets the image grid line style, spacing and offsets in GIMP. Returns the window title after the grid dialog closes. Works on GNU Image Manipulation Program; returns window title.
---

# Gimp 2 10 Configure Grid

Sets the image grid line style, spacing and offsets in GIMP. Returns the window title after the grid dialog closes.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_configure_grid` on the `nightskill-gimp-2-10` MCP server
(`style`: Grid line style; `vertical_spacing`: Vertical spacing of grid lines, e.g. 20; `horizontal_spacing`: Horizontal spacing of grid lines, e.g. 20).
It returns: window title

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Image'
3. Click menu item 'Configure Grid...'
4. Choose `{style}` in combo box 'Solid'
5. Type `{vertical_spacing}` into spin button 'Vertical spacing of grid lines.' (replacing its content)
6. Press `Tab`
7. Type `{horizontal_spacing}` into spin button 'Horizontal spacing of grid lines.' (replacing its content)
8. Press `Tab`
9. Click push button 'OK'
10. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
