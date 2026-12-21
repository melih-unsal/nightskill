---
name: gimp-2-10-clothify
description: Applies the Clothify cloth texture filter to the open image. Returns the window title of the edited image. Works on GNU Image Manipulation Program; returns Window title with asterisk after editing.
---

# Gimp 2 10 Clothify

Applies the Clothify cloth texture filter to the open image. Returns the window title of the edited image.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_clothify` on the `nightskill-gimp-2-10` MCP server
(`depth`: Depth, e.g. 3; `elevation`: Elevation, e.g. 45.0; `azimuth`: Azimuth, e.g. 135.0; `blur_y`: Blur Y, e.g. 9; `blur_x`: Blur X, e.g. 9).
It returns: Window title with asterisk after editing.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Artistic'
4. Click menu item 'Clothify...'
5. Type `{depth}` into spin button 'Depth' (replacing its content)
6. Press `Tab`
7. Type `{elevation}` into spin button 'Elevation' (replacing its content)
8. Press `Tab`
9. Type `{azimuth}` into spin button 'Azimuth' (replacing its content)
10. Press `Tab`
11. Type `{blur_y}` into spin button 'Blur Y' (replacing its content)
12. Press `Tab`
13. Type `{blur_x}` into spin button 'Blur X' (replacing its content)
14. Press `Tab`
15. Click push button 'OK'
16. Wait 3.0 s
17. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
