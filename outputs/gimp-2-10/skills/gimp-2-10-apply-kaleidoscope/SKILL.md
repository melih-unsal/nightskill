---
name: gimp-2-10-apply-kaleidoscope
description: Mirrors the active layer into a symmetric kaleidoscope pattern. Returns the window title after applying. Works on GNU Image Manipulation Program; returns window title after the effect.
---

# Gimp 2 10 Apply Kaleidoscope

Mirrors the active layer into a symmetric kaleidoscope pattern. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_apply_kaleidoscope` on the `nightskill-gimp-2-10` MCP server
(`mirror_count`: Number of mirrors, e.g. 6; `mirror_rotation`: Rotation applied to the mirrors, e.g. 0.00).
It returns: window title after the effect

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Distorts'
3. Click menu item 'Kaleidoscope...'
4. Type `{mirror_count}` into spin button 'Number of mirrors to use' (replacing its content)
5. Press `Tab`
6. Type `{mirror_rotation}` into spin button 'Rotation applied to the mirrors' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#401.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
