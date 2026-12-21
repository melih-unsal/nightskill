---
name: gimp-2-10-deinterlace
description: Removes interlacing artifacts from the active layer by interpolating one field. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns visible text after applying.
---

# Gimp 2 10 Deinterlace

Removes interlacing artifacts from the active layer by interpolating one field. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_deinterlace` on the `nightskill-gimp-2-10` MCP server
(`field`: Which field to keep; `direction`: Direction of deinterlacing; `block_size`: Block size of rows/columns, e.g. 1).
It returns: visible text after applying

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Enhance'
3. Click menu item 'Deinterlace...'
4. Choose `{field}` in combo box 'Keep even fields'
5. Choose `{direction}` in combo box 'Horizontal'
6. Type `{block_size}` into spin button 'Block size of deinterlacing rows/columns' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
