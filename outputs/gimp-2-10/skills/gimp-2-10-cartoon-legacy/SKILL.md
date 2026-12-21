---
name: gimp-2-10-cartoon-legacy
description: Applies the legacy Cartoon filter to the open image. Returns the window title of the edited image. Works on GNU Image Manipulation Program; returns Window title with asterisk after editing.
---

# Gimp 2 10 Cartoon Legacy

Applies the legacy Cartoon filter to the open image. Returns the window title of the edited image.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_cartoon_legacy` on the `nightskill-gimp-2-10` MCP server
(`percent_black`: Percent black, e.g. 0.200; `mask_radius`: Mask radius, e.g. 7.0).
It returns: Window title with asterisk after editing.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Artistic'
4. Click menu item 'Cartoon (legacy)...'
5. Type `{percent_black}` into spin button 'Percent black' (replacing its content)
6. Press `Tab`
7. Type `{mask_radius}` into spin button 'Mask radius' (replacing its content)
8. Press `Tab`
9. Click push button 'OK'
10. Wait 3.0 s
11. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
