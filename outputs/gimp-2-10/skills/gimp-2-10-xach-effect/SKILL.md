---
name: gimp-2-10-xach-effect
description: Applies the Xach-Effect drop shadow and highlight to the open image. Returns the window title after applying. Works on GNU Image Manipulation Program; returns Window title of the edited image.
---

# Gimp 2 10 Xach Effect

Applies the Xach-Effect drop shadow and highlight to the open image. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_xach_effect` on the `nightskill-gimp-2-10` MCP server
(`drop_shadow_blur_radius`: Drop shadow blur radius, e.g. 12; `drop_shadow_opacity`: Drop shadow opacity, e.g. 100).
It returns: Window title of the edited image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Light and Shadow'
4. Click menu item 'Xach-Effect...'
5. Type `{drop_shadow_blur_radius}` into spin button 'Drop shadow blur radius' (replacing its content)
6. Press `Tab`
7. Type `{drop_shadow_opacity}` into spin button 'Drop shadow opacity' (replacing its content)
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
