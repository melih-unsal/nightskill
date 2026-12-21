---
name: gimp-2-10-whirl-pinch
description: Applies the Whirl and Pinch distort filter to the open image's layer with the given angle, pinch and radius. Returns the window title, which gains an asterisk once the image is modified. Works on GNU Image Manipulation Program; returns window title of the edited image.
---

# Gimp 2 10 Whirl Pinch

Applies the Whirl and Pinch distort filter to the open image's layer with the given angle, pinch and radius. Returns the window title, which gains an asterisk once the image is modified.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_whirl_pinch` on the `nightskill-gimp-2-10` MCP server
(`whirl_angle`: Whirl angle in degrees, e.g. 90; `pinch_amount`: Pinch amount, e.g. 0; `radius`: Radius, 1.0 is the largest circle, e.g. 1).
It returns: window title of the edited image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Distorts'
4. Click menu item 'Whirl and Pinch...'
5. Type `{whirl_angle}` into spin button 'Whirl angle (degrees)' (replacing its content)
6. Press `Tab`
7. Type `{pinch_amount}` into spin button 'Pinch amount' (replacing its content)
8. Press `Tab`
9. Type `{radius}` into spin button 'Radius (1.0 is the largest circle that fits in the image, an' (replacing its content)
10. Press `Tab`
11. Click push button 'OK'
12. Wait 2.0 s
13. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#12, L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
