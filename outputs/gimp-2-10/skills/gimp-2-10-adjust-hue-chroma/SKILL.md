---
name: gimp-2-10-adjust-hue-chroma
description: Shifts the hue, chroma and lightness of the active layer of the open image. Returns the visible text after the change is applied. Works on GNU Image Manipulation Program; returns Visible text after applying the adjustment.
---

# Gimp 2 10 Adjust Hue Chroma

Shifts the hue, chroma and lightness of the active layer of the open image. Returns the visible text after the change is applied.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_adjust_hue_chroma` on the `nightskill-gimp-2-10` MCP server
(`hue`: Hue adjustment, e.g. 10; `chroma`: Chroma adjustment, e.g. 20; `lightness`: Lightness adjustment, e.g. 5).
It returns: Visible text after applying the adjustment.

## Steps (what the tool does in the app)

1. Click menu 'Colors'
2. Click menu item 'Hue-Chroma...'
3. Type `{hue}` into spin button 'Hue adjustment' (replacing its content)
4. Press `Tab`
5. Type `{chroma}` into spin button 'Chroma adjustment' (replacing its content)
6. Press `Tab`
7. Type `{lightness}` into spin button 'Lightness adjustment' (replacing its content)
8. Press `Tab`
9. Click push button 'OK'
10. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
