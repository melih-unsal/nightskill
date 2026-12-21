---
name: gimp-2-10-unsharp-mask
description: Sharpens the active layer with an unsharp mask. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns visible text after applying.
---

# Gimp 2 10 Unsharp Mask

Sharpens the active layer with an unsharp mask. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_unsharp_mask` on the `nightskill-gimp-2-10` MCP server
(`standard_deviation`: Standard deviation in pixels, e.g. 3.000; `scaling_factor`: Strength of effect, e.g. 0.500).
It returns: visible text after applying

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Enhance'
3. Click menu item 'Sharpen (Unsharp Mask)...'
4. Type `{standard_deviation}` into spin button 'Expressed as standard deviation, in pixels' (replacing its content)
5. Press `Tab`
6. Type `{scaling_factor}` into spin button 'Scaling factor for unsharp-mask, the strength of effect' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#369.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
