---
name: gimp-2-10-round-corners
description: Applies the Script-Fu Select > Rounded Rectangle effect to the open image with the given radius percentage. Returns the window title, which gains an asterisk once the image is modified. Works on GNU Image Manipulation Program; returns The window title of the image after the selection was rounded.
---

# Gimp 2 10 Round Corners

Applies the Script-Fu Select > Rounded Rectangle effect to the open image with the given radius percentage. Returns the window title, which gains an asterisk once the image is modified.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_round_corners` on the `nightskill-gimp-2-10` MCP server
(`radius_percent`: Corner radius in percent, e.g. 50).
It returns: The window title of the image after the selection was rounded.

## Steps (what the tool does in the app)

1. Click menu 'Select'
2. Click menu item 'Rounded Rectangle...'
3. Type `{radius_percent}` into spin button 'Radius (%)' (replacing its content)
4. Press `Tab`
5. Click push button 'OK'
6. Wait 2.0 s
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#385, L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
