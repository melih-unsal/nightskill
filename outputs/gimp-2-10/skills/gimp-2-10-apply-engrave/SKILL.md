---
name: gimp-2-10-apply-engrave
description: Gives the active layer an engraved line-art look with a chosen line resolution. Returns the window title after applying. Works on GNU Image Manipulation Program; returns window title after the engrave effect.
---

# Gimp 2 10 Apply Engrave

Gives the active layer an engraved line-art look with a chosen line resolution. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_apply_engrave` on the `nightskill-gimp-2-10` MCP server
(`resolution`: Resolution in pixels, e.g. 10).
It returns: window title after the engrave effect

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Distorts'
3. Click menu item 'Engrave...'
4. Type `{resolution}` into spin button 'Resolution in pixels' (replacing its content)
5. Press `Tab`
6. Click push button 'OK'
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#401.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
