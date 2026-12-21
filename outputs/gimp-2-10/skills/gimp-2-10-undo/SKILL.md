---
name: gimp-2-10-undo
description: Undoes the last change to the open image. Returns the window title after the undo. Works on GNU Image Manipulation Program; returns Window title after undo.
---

# Gimp 2 10 Undo

Undoes the last change to the open image. Returns the window title after the undo.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_undo` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: Window title after undo

## Steps (what the tool does in the app)

1. Press `ctrl+z`
2. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#90, L2#95.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
