---
name: gimp-2-10-apply-lighting-effects
description: Applies 3D Lighting Effects to the open image with a chosen observer distance. Returns the window title after applying. Works on GNU Image Manipulation Program; returns Window title of the edited image.
---

# Gimp 2 10 Apply Lighting Effects

Applies 3D Lighting Effects to the open image with a chosen observer distance. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_apply_lighting_effects` on the `nightskill-gimp-2-10` MCP server
(`distance`: Distance of observer from surface, e.g. 0.5).
It returns: Window title of the edited image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Light and Shadow'
4. Click menu item 'Lighting Effects...'
5. Click page tab 'Options'
6. Type `{distance}` into spin button 'Distance' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Wait 3.0 s
10. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
