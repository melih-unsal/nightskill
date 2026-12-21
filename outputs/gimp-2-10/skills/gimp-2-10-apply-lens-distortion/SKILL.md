---
name: gimp-2-10-apply-lens-distortion
description: Corrects barrel or pincushion lens distortion on the active layer. Returns the window title after applying. Works on GNU Image Manipulation Program; returns window title after the effect.
---

# Gimp 2 10 Apply Lens Distortion

Corrects barrel or pincushion lens distortion on the active layer. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_apply_lens_distortion` on the `nightskill-gimp-2-10` MCP server
(`second_order_distortion`: Second-order distortion amount, e.g. 0.00; `fourth_order_distortion`: Fourth-order distortion amount, e.g. 0.00).
It returns: window title after the effect

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Distorts'
3. Click menu item 'Lens Distortion...'
4. Type `{second_order_distortion}` into spin button 'Amount of second-order distortion' (replacing its content)
5. Press `Tab`
6. Type `{fourth_order_distortion}` into spin button 'Amount of fourth-order distortion' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#401.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
