---
name: gimp-2-10-remove-red-eye
description: Removes red eye from the active layer or selection. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns visible text after applying.
---

# Gimp 2 10 Remove Red Eye

Removes red eye from the active layer or selection. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_remove_red_eye` on the `nightskill-gimp-2-10` MCP server
(`red_eye_threshold`: Red eye threshold, e.g. 0.400).
It returns: visible text after applying

**Destructive:** its name says it removes data (gimp_2_10_remove_red_eye). The MCP server marks it with `destructiveHint`, so clients ask
before running it. Confirm with the user before you call it.

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Enhance'
3. Click menu item 'Red Eye Removal...'
4. Type `{red_eye_threshold}` into spin button 'Red eye threshold' (replacing its content)
5. Press `Tab`
6. Click push button 'OK'
7. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
