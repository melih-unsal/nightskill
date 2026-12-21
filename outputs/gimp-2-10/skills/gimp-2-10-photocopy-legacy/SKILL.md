---
name: gimp-2-10-photocopy-legacy
description: Applies the legacy Photocopy filter to the open image so it looks like a black-and-white photocopy. Returns the window title of the image after the filter, which shows the unsaved-change asterisk. Works on GNU Image Manipulation Program; returns Window title of the edited image.
---

# Gimp 2 10 Photocopy Legacy

Applies the legacy Photocopy filter to the open image so it looks like a black-and-white photocopy. Returns the window title of the image after the filter, which shows the unsaved-change asterisk.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_photocopy_legacy` on the `nightskill-gimp-2-10` MCP server
(`percent_white`: Percent white, e.g. 0.2; `percent_black`: Percent black, e.g. 0.2; `sharpness`: Sharpness, e.g. 0.8; `mask_radius`: Mask radius, e.g. 8.0).
It returns: Window title of the edited image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Artistic'
4. Click menu item 'Photocopy (legacy)...'
5. Type `{percent_white}` into spin button 'Percent white' (replacing its content)
6. Press `Tab`
7. Type `{percent_black}` into spin button 'Percent black' (replacing its content)
8. Press `Tab`
9. Type `{sharpness}` into spin button 'Sharpness' (replacing its content)
10. Press `Tab`
11. Type `{mask_radius}` into spin button 'Mask radius' (replacing its content)
12. Press `Tab`
13. Click push button 'OK'
14. Wait 2.0 s
15. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
