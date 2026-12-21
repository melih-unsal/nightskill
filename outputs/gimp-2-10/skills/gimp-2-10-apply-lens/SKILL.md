---
name: gimp-2-10-apply-lens
description: Applies the Apply Lens distortion to the active layer. Returns the window title after applying. Works on GNU Image Manipulation Program; returns Window title after applying.
---

# Gimp 2 10 Apply Lens

Applies the Apply Lens distortion to the active layer. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_apply_lens` on the `nightskill-gimp-2-10` MCP server
(`refraction_index`: Refraction index).
It returns: Window title after applying

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Distorts'
3. Click menu item 'Apply Lens...'
4. Type `{refraction_index}` into spin button '' (replacing its content)
5. Press `Tab`
6. Click push button 'OK'
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
