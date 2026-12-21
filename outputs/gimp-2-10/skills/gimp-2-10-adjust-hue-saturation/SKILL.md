---
name: gimp-2-10-adjust-hue-saturation
description: Changes hue, lightness and saturation of the active layer, for the whole image or one color range. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns Visible text after applying the adjustment.
---

# Gimp 2 10 Adjust Hue Saturation

Changes hue, lightness and saturation of the active layer, for the whole image or one color range. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_adjust_hue_saturation` on the `nightskill-gimp-2-10` MCP server
(`color_range`: Color range to adjust; `hue`: Hue, e.g. 10; `saturation`: Saturation, e.g. 20; `lightness`: Lightness, e.g. 0).
It returns: Visible text after applying the adjustment.

## Steps (what the tool does in the app)

1. Click menu 'Colors'
2. Click menu item 'Hue-Saturation...'
3. Click radio button '{color_range}'
4. Type `{hue}` into spin button 'Hue' (replacing its content)
5. Press `Tab`
6. Type `{lightness}` into spin button 'Lightness' (replacing its content)
7. Press `Tab`
8. Type `{saturation}` into spin button 'Saturation' (replacing its content)
9. Press `Tab`
10. Click push button 'OK'
11. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
