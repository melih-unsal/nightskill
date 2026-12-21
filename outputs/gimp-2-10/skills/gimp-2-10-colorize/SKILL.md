---
name: gimp-2-10-colorize
description: Tints the open image with a hue, saturation and lightness. Returns the visible text afterwards. Works on GNU Image Manipulation Program; returns visible text after colorize applied.
---

# Gimp 2 10 Colorize

Tints the open image with a hue, saturation and lightness. Returns the visible text afterwards.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_colorize` on the `nightskill-gimp-2-10` MCP server
(`hue`: Hue, e.g. 0.5; `saturation`: Saturation, e.g. 0.5; `lightness`: Lightness, e.g. 0.0).
It returns: visible text after colorize applied

## Steps (what the tool does in the app)

1. Click menu 'Colors'
2. Click menu item 'Colorize...'
3. Type `{hue}` into spin button 'Hue' (replacing its content)
4. Press `Tab`
5. Type `{saturation}` into spin button 'Saturation' (replacing its content)
6. Press `Tab`
7. Type `{lightness}` into spin button 'Lightness' (replacing its content)
8. Press `Tab`
9. Click push button 'OK'
10. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
