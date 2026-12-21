---
name: gimp-2-10-distort-selection
description: Applies the Script-Fu Select > Distort effect to the open image with the given smoothing, granularity, spread and threshold. Returns the window title, which gains an asterisk once the image is modified. Works on GNU Image Manipulation Program; returns The window title of the image after the distort filter ran.
---

# Gimp 2 10 Distort Selection

Applies the Script-Fu Select > Distort effect to the open image with the given smoothing, granularity, spread and threshold. Returns the window title, which gains an asterisk once the image is modified.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_distort_selection` on the `nightskill-gimp-2-10` MCP server
(`smooth`: Smooth amount, e.g. 2; `granularity`: Granularity (1 is low), e.g. 4; `spread`: Spread amount, e.g. 8; `threshold`: Threshold from 1 to 254, e.g. 127).
It returns: The window title of the image after the distort filter ran.

## Steps (what the tool does in the app)

1. Click menu 'Select'
2. Click menu item 'Distort...'
3. Type `{smooth}` into spin button 'Smooth' (replacing its content)
4. Press `Tab`
5. Type `{granularity}` into spin button 'Granularity (1 is low)' (replacing its content)
6. Press `Tab`
7. Type `{spread}` into spin button 'Spread' (replacing its content)
8. Press `Tab`
9. Type `{threshold}` into spin button 'Threshold (bigger 1<-->254 smaller)' (replacing its content)
10. Press `Tab`
11. Click push button 'OK'
12. Wait 2.0 s
13. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#385, L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
