---
name: gimp-2-10-apply-shift
description: Shifts the active layer's pixels randomly along a direction for a jittered look. Returns the visible text after the filter is applied. Works on GNU Image Manipulation Program; returns Visible text after applying the shift filter.
---

# Gimp 2 10 Apply Shift

Shifts the active layer's pixels randomly along a direction for a jittered look. Returns the visible text after the filter is applied.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_apply_shift` on the `nightskill-gimp-2-10` MCP server
(`direction`: Shift direction).
It returns: Visible text after applying the shift filter

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Distorts'
3. Click menu item 'Shift...'
4. Choose `{direction}` in combo box 'Horizontal'
5. Click push button 'OK'
6. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#401.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
