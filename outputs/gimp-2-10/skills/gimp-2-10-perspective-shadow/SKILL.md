---
name: gimp-2-10-perspective-shadow
description: Adds a perspective shadow to the open image. Returns the window title after applying. Works on GNU Image Manipulation Program; returns Window title of the edited image.
---

# Gimp 2 10 Perspective Shadow

Adds a perspective shadow to the open image. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_perspective_shadow` on the `nightskill-gimp-2-10` MCP server
(`opacity`: Shadow opacity, e.g. 80; `blur_radius`: Blur radius, e.g. 3; `angle`: Shadow angle, e.g. 45.0).
It returns: Window title of the edited image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Light and Shadow'
4. Click menu item 'Perspective...'
5. Type `{opacity}` into spin button 'Opacity' (replacing its content)
6. Press `Tab`
7. Type `{blur_radius}` into spin button 'Blur radius' (replacing its content)
8. Press `Tab`
9. Type `{angle}` into spin button 'Angle' (replacing its content)
10. Press `Tab`
11. Click push button 'OK'
12. Wait 3.0 s
13. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
