---
name: gimp-2-10-apply-spherize
description: Bulges the active layer into a sphere-like shape with the Spherize filter. Returns the visible text after the filter is applied. Works on GNU Image Manipulation Program; returns Visible text after applying the spherize filter.
---

# Gimp 2 10 Apply Spherize

Bulges the active layer into a sphere-like shape with the Spherize filter. Returns the visible text after the filter is applied.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_apply_spherize` on the `nightskill-gimp-2-10` MCP server
(`mode`: Spherize mapping mode).
It returns: Visible text after applying the spherize filter

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Distorts'
3. Click menu item 'Spherize...'
4. Choose `{mode}` in combo box 'Radial'
5. Click push button 'OK'
6. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#401.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
