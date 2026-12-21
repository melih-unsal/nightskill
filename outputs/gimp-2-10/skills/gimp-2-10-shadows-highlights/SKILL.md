---
name: gimp-2-10-shadows-highlights
description: Recovers shadows and highlights of the active layer. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns Visible text after applying the change.
---

# Gimp 2 10 Shadows Highlights

Recovers shadows and highlights of the active layer. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_shadows_highlights` on the `nightskill-gimp-2-10` MCP server
(`shadows_exposure`: Shadows exposure, e.g. 20; `shadows_saturation`: Shadows saturation, e.g. 100; `highlights_exposure`: Highlights exposure, e.g. -20; `highlights_saturation`: Highlights saturation, e.g. 50).
It returns: Visible text after applying the change.

## Steps (what the tool does in the app)

1. Click menu 'Colors'
2. Click menu item 'Shadows-Highlights...'
3. Type `{shadows_exposure}` into spin button 'Adjust exposure of shadows' (replacing its content)
4. Press `Tab`
5. Type `{shadows_saturation}` into spin button 'Adjust saturation of shadows' (replacing its content)
6. Press `Tab`
7. Type `{highlights_exposure}` into spin button 'Adjust exposure of highlights' (replacing its content)
8. Press `Tab`
9. Type `{highlights_saturation}` into spin button 'Adjust saturation of highlights' (replacing its content)
10. Press `Tab`
11. Click push button 'OK'
12. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
