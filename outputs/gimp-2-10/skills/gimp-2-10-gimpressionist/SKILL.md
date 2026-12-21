---
name: gimp-2-10-gimpressionist
description: Repaints the open image with a GIMPressionist preset. Returns the window title of the edited image. Works on GNU Image Manipulation Program; returns Window title with asterisk after editing.
---

# Gimp 2 10 Gimpressionist

Repaints the open image with a GIMPressionist preset. Returns the window title of the edited image.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_gimpressionist` on the `nightskill-gimp-2-10` MCP server
(`preset`: Preset name).
It returns: Window title with asterisk after editing.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Artistic'
4. Click menu item 'GIMPressionist...'
5. Click table cell '{preset}'
6. Click push button 'OK'
7. Wait 10.0 s
8. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
