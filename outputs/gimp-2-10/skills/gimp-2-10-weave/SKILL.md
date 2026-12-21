---
name: gimp-2-10-weave
description: Applies the Weave woven ribbon texture to the open image. Returns the window title of the edited image. Works on GNU Image Manipulation Program; returns Window title with asterisk after editing.
---

# Gimp 2 10 Weave

Applies the Weave woven ribbon texture to the open image. Returns the window title of the edited image.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_weave` on the `nightskill-gimp-2-10` MCP server
(`thread_intensity`: Thread intensity, e.g. 100.0; `thread_density`: Thread density, e.g. 50.0; `thread_length`: Thread length, e.g. 200.0; `shadow_depth`: Shadow depth, e.g. 75.0; `shadow_darkness`: Shadow darkness, e.g. 75.0; `ribbon_spacing`: Ribbon spacing, e.g. 10.0; `ribbon_width`: Ribbon width, e.g. 30.0).
It returns: Window title with asterisk after editing.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Artistic'
4. Click menu item 'Weave...'
5. Type `{thread_intensity}` into spin button 'Thread intensity' (replacing its content)
6. Press `Tab`
7. Type `{thread_density}` into spin button 'Thread density' (replacing its content)
8. Press `Tab`
9. Type `{thread_length}` into spin button 'Thread length' (replacing its content)
10. Press `Tab`
11. Type `{shadow_depth}` into spin button 'Shadow depth' (replacing its content)
12. Press `Tab`
13. Type `{shadow_darkness}` into spin button 'Shadow darkness' (replacing its content)
14. Press `Tab`
15. Type `{ribbon_spacing}` into spin button 'Ribbon spacing' (replacing its content)
16. Press `Tab`
17. Type `{ribbon_width}` into spin button 'Ribbon width' (replacing its content)
18. Press `Tab`
19. Click push button 'OK'
20. Wait 3.0 s
21. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
