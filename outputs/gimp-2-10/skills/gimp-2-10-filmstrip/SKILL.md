---
name: gimp-2-10-filmstrip
description: Combines open images into a filmstrip image with height and start index. Returns the window title. Works on GNU Image Manipulation Program; returns Window title.
---

# Gimp 2 10 Filmstrip

Combines open images into a filmstrip image with height and start index. Returns the window title.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_filmstrip` on the `nightskill-gimp-2-10` MCP server
(`height`: Frame height; `start_index`: Start index).
It returns: Window title

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Combine'
3. Click menu item 'Filmstrip...'
4. Type `{height}` into spin button 'Height' (replacing its content)
5. Type `{start_index}` into spin button 'Start index' (replacing its content)
6. Click push button 'OK'
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
