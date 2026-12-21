---
name: gimp-2-10-apply-ripple
description: Applies the Ripple distortion filter with a chosen wave type. Returns the window title. Works on GNU Image Manipulation Program; returns window title.
---

# Gimp 2 10 Apply Ripple

Applies the Ripple distortion filter with a chosen wave type. Returns the window title.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_apply_ripple` on the `nightskill-gimp-2-10` MCP server
(`wave_type`: Wave shape).
It returns: window title

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Distorts'
4. Click menu item 'Ripple...'
5. Choose `{wave_type}` in combo box 'Sine'
6. Click push button 'OK'
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#401.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
