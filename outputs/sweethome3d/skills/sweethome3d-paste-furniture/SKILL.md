---
name: sweethome3d-paste-furniture
description: Pastes the clipboard furniture into the home by selecting a furniture row, copying it and pasting it. Returns the furniture table rows with the new piece. Works on Sweet Home 3D; returns furniture table rows.
---

# Sweethome3D Paste Furniture

Pastes the clipboard furniture into the home by selecting a furniture row, copying it and pasting it. Returns the furniture table rows with the new piece.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_paste_furniture` on the `nightskill-sweethome3d` MCP server
(`item`: Furniture table row name to copy and paste, e.g. 'Coffee table €79.00').
It returns: furniture table rows

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click table row '{item}'
3. Click push button 'Copy'
4. Click table row '{item}'
5. Press `ctrl+v`
6. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
